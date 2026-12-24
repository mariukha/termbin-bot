from functools import lru_cache

FALLBACK_LANGUAGE = "en"


@lru_cache(maxsize=1)
def _whisper(model_name: str):
    # Importing whisper pulls in torch, so wait until the first voice message.
    import whisper

    return whisper.load_model(model_name)


def transcribe(path: str, model_name: str) -> str:
    return _whisper(model_name).transcribe(path)["text"].strip()


def detect_language(text: str) -> str:
    """Language code for gTTS, or English when the language is unknown to it."""
    from gtts.lang import tts_langs
    from langdetect import LangDetectException, detect

    try:
        language = detect(text)
    except LangDetectException:
        return FALLBACK_LANGUAGE
    return language if language in tts_langs() else FALLBACK_LANGUAGE


def synthesize(text: str, path: str) -> None:
    from gtts import gTTS

    gTTS(text=text, lang=detect_language(text)).save(path)
