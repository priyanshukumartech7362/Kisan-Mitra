"""Text-to-Speech (gTTS) helper with graceful fallback."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Optional, Tuple

from src.config import ALL_LANGUAGES


def synthesize_speech(
    text: str,
    language: str,
    tts_cls: Optional[object] = None,
) -> Tuple[Optional[str], Optional[bytes], bool]:
    """Synthesize spoken advice to a temporary MP3 file using gTTS.

    Returns (audio_path, audio_bytes, tts_failed).
    Audio files live strictly in the OS temp directory so user audio is not persisted in the repo.
    """
    if not text or not text.strip():
        return None, None, True

    lang_code = ALL_LANGUAGES.get(language, ALL_LANGUAGES["en"])["tts_lang"]
    try:
        if tts_cls is None:
            from gtts import gTTS  # type: ignore

            tts_cls = gTTS
        tts = tts_cls(text=text.strip(), lang=lang_code, slow=False)  # type: ignore[operator]
        tmp = tempfile.NamedTemporaryFile(prefix="kisan_mitra_", suffix=".mp3", delete=False)
        tmp_path = Path(tmp.name)
        tmp.close()
        tts.save(str(tmp_path))
        audio_bytes = tmp_path.read_bytes()
        return str(tmp_path), audio_bytes, False
    except Exception:
        return None, None, True
