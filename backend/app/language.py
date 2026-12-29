"""Which language Vani listens for when it transcribes a recording.

Whisper writes in the script of the language it is told to expect. Left to
guess, it often mistakes a short Indian-language clip for a language of
somewhere else (Kannada heard as Sinhala, for example) and the transcript
comes out in the wrong script, useless to the people correcting it. So Vani
always settles on a language first, in this order:

1. the language the contributor picked for the recording;
2. the dialect's language, set by an admin (Manage, "Compare languages");
3. a language that writes the dialect's script, if the dialect has one;
4. otherwise it works the language out: Whisper's own guess is kept if it is
   an Indian language or English. If not, the first seconds are transcribed
   as each Indian language Whisper knows, and a language model says which
   version is real words rather than sounds spelled in a foreign script.
   (Whisper's confidence scores can't tell: spelling Kannada sounds in
   Gujarati letters scores as well as writing real Kannada.)
"""
import logging
import re
from pathlib import Path

from app import audio, nlp
from app.models import Dialect, Recording

logger = logging.getLogger(__name__)

# Whisper's Indian languages (it has no Odia, Konkani, Manipuri or Santali).
INDIAN = {
    "hi": "Hindi", "bn": "Bengali", "ta": "Tamil", "te": "Telugu", "kn": "Kannada",
    "ml": "Malayalam", "mr": "Marathi", "gu": "Gujarati", "pa": "Punjabi", "ur": "Urdu",
    "as": "Assamese", "ne": "Nepali",
}
NAMES = {**INDIAN, "en": "English", "si": "Sinhala", "sa": "Sanskrit"}
# What Vani may listen for when it works the language out itself.
ACCEPTED = set(INDIAN) | {"en"}
# Languages a contributor or admin may choose.
CHOOSABLE = set(NAMES)

# Whisper reports the language it detected by name.
_BY_NAME = {name.lower(): code for code, name in NAMES.items()}
_BY_NAME.update({"panjabi": "pa", "nepali (macrolanguage)": "ne", "bangla": "bn"})

# A dialect's script, as written on the shelf, to the Whisper language that
# writes it. Whisper has no Odia; on 100 FLEURS Odia utterances Hindi needed
# the least correction (CER 37.7% against 44.6% with automatic detection; see
# docs/paper), so Odia-script dialects are heard as Hindi.
SCRIPTS = {
    "kannada": "kn", "telugu": "te", "tamil": "ta", "malayalam": "ml",
    "devanagari": "hi", "bengali": "bn", "bangla": "bn", "assamese": "as",
    "gujarati": "gu", "gurmukhi": "pa", "perso-arabic": "ur", "urdu": "ur",
    "nastaliq": "ur", "odia": "hi", "oriya": "hi",
}

# How much of the recording to try each language on.
SAMPLE_SECONDS = 20


def code_for(name: str | None) -> str | None:
    """Whisper's language name ("Kannada") or code ("kn") as a code."""
    if not name:
        return None
    key = name.strip().lower()
    return key if key in NAMES else _BY_NAME.get(key)


def from_script(script: str | None) -> str | None:
    """The language for the first script on the list that Whisper writes,
    e.g. "Latin, Bengali" -> "bn"."""
    for part in re.split(r"[,;/]|\band\b", (script or "").lower()):
        code = SCRIPTS.get(part.split("(")[0].strip())
        if code:
            return code
    return None


def hint(rec: Recording, dialect: Dialect | None) -> tuple[str | None, str]:
    """(language, where it came from) before listening; (None, "detected")
    means Vani has to work it out."""
    if rec.asr_language:
        return rec.asr_language, "chosen"
    if dialect and dialect.asr_language:
        return dialect.asr_language, "dialect"
    if dialect and (code := from_script(dialect.script)):
        return code, "script"
    return None, "detected"


def detect(path: Path, workdir: Path) -> str | None:
    """Works out the language of a prepared recording. None if it can't."""
    sample = audio.head(path, workdir, SAMPLE_SECONDS)
    data = sample.read_bytes()
    guess = nlp.recognise(data, sample.name).get("language")
    code = code_for(guess)
    if code in ACCEPTED:
        logger.info("Language: Whisper heard %s", guess)
        return code

    versions = {}
    for c in INDIAN:
        text = (nlp.recognise(data, sample.name, c).get("text") or "").strip()
        if text:
            versions[c] = (INDIAN[c], text[:400])
    if not versions:
        return None
    try:
        picked, sure = nlp.pick_language(versions)
    except nlp.NLPError:
        logger.exception("Language check failed; keeping Whisper's guess (%s)", guess)
        return None
    logger.info("Language: Whisper guessed %s; real words in %s (sure=%s)", guess, picked, sure)
    return picked
