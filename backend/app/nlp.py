"""Hosted NLP: transcription and translation via Groq, embeddings via Hugging
Face Inference. Nothing is loaded into memory, so the full pipeline runs on a
free-tier server."""
import json
import logging
import math
import time

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

class NLPError(RuntimeError):
    pass


def transcription_enabled() -> bool:
    return bool(settings.GROQ_API_KEY)


def translation_enabled() -> bool:
    return bool(settings.GROQ_API_KEY)


def embeddings_enabled() -> bool:
    return bool(settings.HF_TOKEN)


def _groq_headers() -> dict:
    return {"Authorization": f"Bearer {settings.GROQ_API_KEY}"}


def _raise_for(resp: httpx.Response, service: str) -> None:
    if resp.is_success:
        return
    try:
        detail = resp.json().get("error", {})
        detail = detail.get("message") if isinstance(detail, dict) else detail
    except ValueError:
        detail = resp.text[:200]
    raise NLPError(f"{service} returned {resp.status_code}: {detail}")


# How long to wait for the transcription service's rate limit to clear. Vani
# may send a dozen short requests while working out a recording's language.
RATE_LIMIT_WAITS = (5, 15, 30)


def recognise(audio: bytes, filename: str, language: str | None = None) -> dict:
    """Whisper's full answer: text, segments, duration and, when no language
    was given, the language it detected (by name, e.g. "Kannada")."""
    data = {
        "model": settings.GROQ_ASR_MODEL,
        "response_format": "verbose_json",
        "temperature": "0",
    }
    if language:
        data["language"] = language
    for wait in (*RATE_LIMIT_WAITS, None):
        resp = httpx.post(
            f"{settings.GROQ_BASE_URL.rstrip('/')}/audio/transcriptions",
            headers=_groq_headers(),
            data=data,
            files={"file": (filename, audio)},
            timeout=300,
        )
        if resp.status_code != 429 or wait is None:
            break
        try:
            wait = min(60.0, max(float(resp.headers.get("retry-after", wait)), 1.0))
        except ValueError:
            pass
        logger.info("Transcription service is rate limited; retrying in %.0f s", wait)
        time.sleep(wait)
    _raise_for(resp, "Transcription service")
    return resp.json()


def transcribe_audio(audio: bytes, filename: str, language: str | None = None) -> tuple[list[dict], float | None]:
    """Returns (segments, duration_seconds). Segments carry seq, start_ms,
    end_ms and asr_text, the same shape the local worker produces."""
    body = recognise(audio, filename, language)

    segments = []
    for seg in body.get("segments") or []:
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        segments.append({
            "seq": len(segments) + 1,
            "start_ms": int(seg["start"] * 1000),
            "end_ms": int(seg["end"] * 1000),
            "asr_text": text,
        })
    duration = body.get("duration")
    if not segments and (body.get("text") or "").strip():
        segments.append({
            "seq": 1,
            "start_ms": 0,
            "end_ms": int((duration or 0) * 1000),
            "asr_text": body["text"].strip(),
        })
    logger.info("Transcribed %d segments (language=%s)", len(segments), body.get("language"))
    return segments, duration


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def _sentence_vector(item) -> list[float]:
    # Sentence-transformer models return one vector per input; plain
    # transformer models return one per token, which we mean-pool.
    if item and isinstance(item[0], list):
        dim = len(item[0])
        return [sum(tok[i] for tok in item) / len(item) for i in range(dim)]
    return item


def embed_texts(texts: list[str]) -> list[list[float]]:
    url = f"{settings.HF_INFERENCE_URL}/models/{settings.EMBEDDING_MODEL}/pipeline/feature-extraction"
    vectors: list[list[float]] = []
    for i in range(0, len(texts), 32):
        batch = texts[i:i + 32]
        resp = httpx.post(
            url,
            headers={"Authorization": f"Bearer {settings.HF_TOKEN}"},
            json={"inputs": batch},
            timeout=60,
        )
        _raise_for(resp, "Embedding service")
        vectors.extend(_normalize(_sentence_vector(v)) for v in resp.json())
    return vectors


TRANSLATE_PROMPT = """You help archive endangered Indian dialects. Translate the
transcribed speech below into natural English, and transliterate it into Latin
script (ISO 15919 style, no diacritics needed). The text may be a dialect of
{dialect}{script} and may contain transcription errors; translate the most
likely meaning. Reply with JSON only: {{"translation_en": "...", "transliteration": "..."}}"""


# Groq retires chat models from time to time. When the configured one is gone,
# translation switches to the best chat model the key can still use.
_PREFERRED_CHAT = ("llama-3.3-70b", "llama-4-maverick", "gpt-oss-120b", "llama-4-scout", "qwen", "kimi", "gpt-oss", "llama")
_NOT_CHAT = ("whisper", "guard", "tts", "playai", "orpheus", "embed", "compound", "distil")
_chat_model: str | None = None


def _model_gone(resp: httpx.Response) -> bool:
    if resp.status_code not in (400, 404):
        return False
    body = resp.text.lower()
    return "model" in body and any(w in body for w in ("does not exist", "decommissioned", "not found", "no access"))


def _pick_chat_model() -> str | None:
    resp = httpx.get(f"{settings.GROQ_BASE_URL.rstrip('/')}/models", headers=_groq_headers(), timeout=30)
    if not resp.is_success:
        return None
    ids = [m.get("id", "") for m in resp.json().get("data", []) if m.get("active", True)]
    ids = [i for i in ids if i and not any(w in i.lower() for w in _NOT_CHAT)]
    for want in _PREFERRED_CHAT:
        for i in ids:
            if want in i.lower():
                return i
    return ids[0] if ids else None


def _chat(payload: dict) -> httpx.Response:
    global _chat_model
    url = f"{settings.GROQ_BASE_URL.rstrip('/')}/chat/completions"
    resp = httpx.post(url, headers=_groq_headers(), json={**payload, "model": _chat_model or settings.GROQ_LLM_MODEL}, timeout=60)
    if _model_gone(resp):
        replacement = _pick_chat_model()
        if replacement and replacement != (_chat_model or settings.GROQ_LLM_MODEL):
            logger.warning("Chat model %s is unavailable; using %s", _chat_model or settings.GROQ_LLM_MODEL, replacement)
            _chat_model = replacement
            resp = httpx.post(url, headers=_groq_headers(), json={**payload, "model": replacement}, timeout=60)
    return resp


PICK_LANGUAGE_PROMPT = """One audio clip was transcribed several times by a speech recogniser,
each time told to expect a different language. Told the wrong language, it still
writes the sounds down, spelled in that language's script, so most versions are
sounds without meaning. Told the right language, it writes real words and sentences.

Which version is made of real, meaningful words in the language it is labelled
with? The speech may be a dialect, so judge by real words, not perfect grammar.
If none is clearly real, pick the version whose words come closest to a real
language. Reply with JSON only: {"language": "<code>", "sure": true or false}"""


def pick_language(versions: dict[str, tuple[str, str]]) -> tuple[str | None, bool]:
    """versions maps a language code to (language name, transcript). Returns
    the code whose transcript is real language, and whether the model is sure."""
    lines = "\n".join(f"{code} ({name}): {text}" for code, (name, text) in versions.items())
    resp = _chat({
        "messages": [
            {"role": "system", "content": PICK_LANGUAGE_PROMPT},
            {"role": "user", "content": lines},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0,
    })
    _raise_for(resp, "Language check")
    try:
        out = json.loads(resp.json()["choices"][0]["message"]["content"])
    except (ValueError, KeyError, IndexError, TypeError):
        raise NLPError("Language check returned an unreadable answer")
    code = str(out.get("language") or "").strip().lower()
    return (code if code in versions else None), bool(out.get("sure"))


def translate_text(text: str, dialect: str | None = None, script: str | None = None) -> dict:
    system = TRANSLATE_PROMPT.format(
        dialect=dialect or "an Indian language",
        script=f" written in {script} script" if script else "",
    )
    resp = _chat({
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": text},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
    })
    _raise_for(resp, "Translation service")
    content = resp.json()["choices"][0]["message"]["content"]
    try:
        out = json.loads(content)
    except ValueError:
        raise NLPError("Translation service returned an unreadable answer")
    return {
        "translation_en": (out.get("translation_en") or "").strip() or None,
        "transliteration": (out.get("transliteration") or "").strip() or None,
    }
