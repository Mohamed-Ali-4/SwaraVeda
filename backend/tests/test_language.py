"""Which language Vani listens for (app.language) and how the pipeline uses it."""
from contextlib import contextmanager
from uuid import UUID

import pytest
from sqlmodel import Session, select

from app import audio, language, nlp, pipeline
from app.config import settings
from app.models import Dialect, Recording, Segment


@pytest.fixture
def groq(monkeypatch, session: Session, tmp_path):
    """Hosted NLP on, with every network call replaced by a fake that records
    which languages Vani asked for."""
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key")

    @contextmanager
    def shared_session():
        yield session

    monkeypatch.setattr(pipeline, "new_session", shared_session)
    fake = tmp_path / "clip.ogg"
    fake.write_bytes(b"audio")
    monkeypatch.setattr(pipeline, "_prepare_audio", lambda rec, workdir: audio.Prepared(fake, None, False))
    monkeypatch.setattr(audio, "head", lambda src, workdir, seconds: src)

    calls = {"recognise": [], "transcribe": [], "picked_from": None, "whisper_guess": "Sinhala", "pick": "kn"}

    def fake_recognise(data, filename, lang=None):
        calls["recognise"].append(lang)
        if lang is None:
            return {"language": calls["whisper_guess"], "text": "garbled"}
        return {"text": f"text as {lang}"}

    def fake_pick(versions):
        calls["picked_from"] = sorted(versions)
        return calls["pick"], True

    def fake_transcribe(data, filename, lang=None):
        calls["transcribe"].append(lang)
        return [{"seq": 1, "start_ms": 0, "end_ms": 1000, "asr_text": "passage"}], 1.0

    monkeypatch.setattr(nlp, "recognise", fake_recognise)
    monkeypatch.setattr(nlp, "pick_language", fake_pick)
    monkeypatch.setattr(nlp, "transcribe_audio", fake_transcribe)
    return calls


def _recording(client, headers, **fields):
    body = {"title": "Kannada", "audio_url": "https://example.com/a.webm", "consent_public": True, **fields}
    resp = client.post("/recordings", headers=headers, json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _dialect(client, headers, **fields):
    return client.post("/dialects", headers=headers, json={"name": "Some dialect", **fields}).json()["id"]


# ──── choosing the language ────

@pytest.mark.parametrize("script, code", [
    ("Kannada", "kn"), ("kannada", "kn"), ("Odia", "hi"), ("Latin, Bengali", "bn"),
    ("Meitei Mayek, Bengali", "bn"), ("Tibetan, Perso-Arabic", "ur"), ("Tamil, Saurashtra", "ta"),
    ("Devanagari, Telugu, Kannada", "hi"), ("Latin", None), ("Mostly unwritten", None), (None, None),
])
def test_language_from_script(script, code):
    assert language.from_script(script) == code


def test_whisper_language_names_map_to_codes():
    assert language.code_for("Kannada") == "kn"
    assert language.code_for("Nepali (macrolanguage)") == "ne"
    assert language.code_for("Panjabi") == "pa"
    assert language.code_for("Sinhala") == "si"
    assert language.code_for("Japanese") is None


def test_hint_order():
    with_hint = Dialect(name="Tulu", script="Kannada", asr_language="ml")
    script_only = Dialect(name="Sambalpuri", script="Odia")
    unwritten = Dialect(name="Onge", script="Mostly unwritten")
    assert language.hint(Recording(title="r", asr_language="te"), with_hint) == ("te", "chosen")
    assert language.hint(Recording(title="r"), with_hint) == ("ml", "dialect")
    assert language.hint(Recording(title="r"), script_only) == ("hi", "script")
    assert language.hint(Recording(title="r"), unwritten) == (None, "detected")
    assert language.hint(Recording(title="r"), None) == (None, "detected")


# ──── the pipeline ────

def test_foreign_guess_is_replaced_by_the_language_with_real_words(client, auth_headers, groq):
    """The bug this fixes: Kannada with no dialect came out in Sinhala script."""
    rid = _recording(client, auth_headers)
    client.post(f"/recordings/{rid}/transcribe", headers=auth_headers)

    # Whisper's guess first, then every Indian language on the sample.
    assert groq["recognise"][0] is None
    assert sorted(groq["recognise"][1:]) == sorted(language.INDIAN)
    assert groq["picked_from"] == sorted(language.INDIAN)
    assert groq["transcribe"] == ["kn"]
    detail = client.get(f"/recordings/{rid}").json()
    assert detail["latest_job"]["status"] == "completed"
    assert detail["language"] == {"code": "kn", "name": "Kannada", "source": "detected"}


def test_an_indian_guess_is_kept(client, auth_headers, groq):
    groq["whisper_guess"] = "Telugu"
    rid = _recording(client, auth_headers)
    client.post(f"/recordings/{rid}/transcribe", headers=auth_headers)
    assert groq["recognise"] == [None]
    assert groq["transcribe"] == ["te"]


def test_if_vani_cannot_tell_whisper_guesses_as_before(client, auth_headers, groq):
    groq["pick"] = None
    rid = _recording(client, auth_headers)
    client.post(f"/recordings/{rid}/transcribe", headers=auth_headers)
    assert groq["transcribe"] == [None]
    assert client.get(f"/recordings/{rid}").json()["language"] == {"code": None, "name": None, "source": "detected"}


def test_dialect_script_is_used_when_the_dialect_has_no_language(client, auth_headers, groq):
    did = _dialect(client, auth_headers, script="Kannada")
    rid = _recording(client, auth_headers, dialect_id=did)
    client.post(f"/recordings/{rid}/transcribe", headers=auth_headers)
    assert groq["recognise"] == []
    assert groq["transcribe"] == ["kn"]
    assert client.get(f"/recordings/{rid}").json()["language"]["source"] == "script"


def test_contributors_choice_wins_over_the_dialect(client, auth_headers, groq):
    did = _dialect(client, auth_headers, asr_language="kn")
    rid = _recording(client, auth_headers, dialect_id=did, asr_language="ml")
    assert client.get(f"/recordings/{rid}").json()["recording"]["asr_language"] == "ml"
    client.post(f"/recordings/{rid}/transcribe", headers=auth_headers)
    assert groq["transcribe"] == ["ml"]
    assert client.get(f"/recordings/{rid}").json()["language"] == {"code": "ml", "name": "Malayalam", "source": "chosen"}


def test_language_can_be_changed_and_cleared(client, auth_headers):
    rid = _recording(client, auth_headers)
    resp = client.patch(f"/recordings/{rid}", headers=auth_headers, json={"asr_language": "KN"})
    assert resp.json()["asr_language"] == "kn"
    resp = client.patch(f"/recordings/{rid}", headers=auth_headers, json={"asr_language": None})
    assert resp.json()["asr_language"] is None


def test_unknown_language_is_refused(client, auth_headers):
    resp = client.post("/recordings", headers=auth_headers, json={"title": "x", "asr_language": "xx"})
    assert resp.status_code == 422
    rid = _recording(client, auth_headers)
    assert client.patch(f"/recordings/{rid}", headers=auth_headers, json={"asr_language": "klingon"}).status_code == 422


def test_transcribing_again_never_replaces_corrections(client, auth_headers, session, groq):
    rid = _recording(client, auth_headers)
    client.post(f"/recordings/{rid}/transcribe", headers=auth_headers)
    # A wrong draft nobody touched can be replaced.
    assert client.post(f"/recordings/{rid}/transcribe", headers=auth_headers).status_code == 200

    seg = session.exec(select(Segment).where(Segment.recording_id == UUID(rid))).first()
    seg.corrected_text = "fixed by a speaker"
    session.add(seg)
    session.commit()
    resp = client.post(f"/recordings/{rid}/transcribe", headers=auth_headers)
    assert resp.status_code == 409
    session.refresh(seg)
    assert seg.corrected_text == "fixed by a speaker"


# ──── the service calls ────

class FakeResponse:
    def __init__(self, payload, status=200, headers=None):
        self._payload = payload
        self.status_code = status
        self.is_success = status < 400
        self.text = str(payload)
        self.headers = headers or {}

    def json(self):
        return self._payload


def test_recognise_waits_out_the_rate_limit(monkeypatch):
    replies = [FakeResponse({"error": {"message": "slow down"}}, 429, {"retry-after": "2"}),
               FakeResponse({"text": "ok", "language": "Kannada"})]
    waited = []
    monkeypatch.setattr(nlp.httpx, "post", lambda url, **kw: replies.pop(0))
    monkeypatch.setattr(nlp.time, "sleep", waited.append)
    assert nlp.recognise(b"x", "a.ogg")["language"] == "Kannada"
    assert waited == [2.0]


def test_recognise_gives_up_after_a_few_waits(monkeypatch):
    monkeypatch.setattr(nlp.httpx, "post", lambda url, **kw: FakeResponse({"error": {"message": "slow down"}}, 429))
    monkeypatch.setattr(nlp.time, "sleep", lambda s: None)
    with pytest.raises(nlp.NLPError, match="429"):
        nlp.recognise(b"x", "a.ogg")


def test_pick_language_only_accepts_an_offered_code(monkeypatch):
    monkeypatch.setattr(nlp, "_chat_model", None)
    answer = {"content": '{"language": "KN", "sure": true}'}
    monkeypatch.setattr(nlp.httpx, "post", lambda url, **kw: FakeResponse({"choices": [{"message": answer}]}))
    versions = {"kn": ("Kannada", "ನನ್ನ ಹೆಸರು"), "gu": ("Gujarati", "નાનુ હેસલું")}
    assert nlp.pick_language(versions) == ("kn", True)
    answer["content"] = '{"language": "si", "sure": true}'
    assert nlp.pick_language(versions) == (None, True)
