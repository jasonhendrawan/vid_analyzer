"""
Transcription engine for the Valorant Clip Speech Analyzer.

Wraps the *faster-whisper* library to provide a simple
``TranscriptionEngine.transcribe(audio_path)`` interface that returns
structured segment dictionaries.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import config

logger = logging.getLogger(__name__)


class TranscriptionEngine:
    """Speech-to-text engine backed by ``faster-whisper``.

    The underlying ``WhisperModel`` is **lazy-loaded** on the first call
    to :meth:`transcribe` so that import-time costs stay low and import
    errors can be caught gracefully at runtime.

    Parameters
    ----------
    model_size:
        Whisper model size to load (default from ``config.WHISPER_MODEL``).
    """

    def __init__(self, model_size: Optional[str] = None) -> None:
        self.model_size: str = model_size or config.WHISPER_MODEL
        self._model = None  # lazy-loaded

    # ------------------------------------------------------------------
    # Model loading
    # ------------------------------------------------------------------

    def _load_model(self) -> None:
        """Load the WhisperModel, auto-detecting the best device/compute type.

        Raises
        ------
        ImportError
            If ``faster_whisper`` is not installed.
        """
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            raise ImportError(
                "faster-whisper is not installed.  "
                "Run `pip install faster-whisper` to enable transcription."
            )

        # Device & compute-type selection
        device = "cpu"
        compute_type = "int8"

        try:
            import torch  # noqa: F401 – only used for device probe

            if torch.cuda.is_available():
                device = "cuda"
                compute_type = "float16"
                logger.info("CUDA detected – using GPU acceleration.")
            else:
                logger.info("CUDA not available – falling back to CPU (int8).")
        except ImportError:
            logger.info("torch not installed – defaulting to CPU (int8).")

        logger.info(
            "Loading Whisper model '%s' on %s (%s)…",
            self.model_size,
            device,
            compute_type,
        )

        self._model = WhisperModel(
            self.model_size,
            device=device,
            compute_type=compute_type,
        )
        logger.info("Whisper model loaded successfully.")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def transcribe(self, audio_path: str | Path) -> list[dict]:
        """Transcribe an audio file and return segment dicts.

        Parameters
        ----------
        audio_path:
            Path to a WAV (or any FFmpeg-readable) audio file.

        Returns
        -------
        list[dict]
            Each dict contains ``{"start": float, "end": float, "text": str}``.
        """
        if self._model is None:
            self._load_model()

        audio_path = Path(audio_path)
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        logger.info("Transcribing %s …", audio_path.name)

        segments_iter, info = self._model.transcribe(  # type: ignore[union-attr]
            str(audio_path),
            beam_size=5,
            language="en",
            vad_filter=True,
            initial_prompt=config.WHISPER_INITIAL_PROMPT,
        )

        logger.info(
            "Detected language: %s (probability %.2f)",
            info.language,
            info.language_probability,
        )

        results: list[dict] = []
        for seg in segments_iter:
            results.append(
                {
                    "start": round(seg.start, 3),
                    "end": round(seg.end, 3),
                    "text": seg.text.strip(),
                }
            )

        logger.info("Transcription complete – %d segment(s).", len(results))
        return results
