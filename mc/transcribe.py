"""Local speech-to-text via faster-whisper (runs on-device, no audio leaves the box)."""
from __future__ import annotations


class Transcriber:
    def __init__(
        self,
        model_size: str = "base.en",
        device: str = "cpu",
        compute_type: str = "int8",
    ) -> None:
        from faster_whisper import WhisperModel  # heavy import; load lazily
        self._model = WhisperModel(model_size, device=device, compute_type=compute_type)

    def transcribe(self, audio) -> str:
        """Transcribe a float32 mono numpy array sampled at 16 kHz."""
        segments, _ = self._model.transcribe(audio, language="en", beam_size=1)
        return " ".join(seg.text.strip() for seg in segments).strip()
