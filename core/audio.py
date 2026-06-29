"""
Audio extraction utilities for the Valorant Clip Speech Analyzer.

Uses FFmpeg (via subprocess) to convert video files to 16 kHz mono WAV
files suitable for Whisper transcription.
"""

from __future__ import annotations

import logging
import subprocess
import uuid
from pathlib import Path
from typing import Optional

import config

logger = logging.getLogger(__name__)


class FFmpegNotFoundError(RuntimeError):
    """Raised when the ``ffmpeg`` binary cannot be located on the system."""


# ---------------------------------------------------------------------------
# Directory helpers
# ---------------------------------------------------------------------------

def ensure_temp_dir() -> Path:
    """Create the temporary audio directory if it does not exist.

    Returns
    -------
    Path
        The resolved path to the temp audio directory.
    """
    temp_dir = Path(config.TEMP_AUDIO_DIR)
    temp_dir.mkdir(parents=True, exist_ok=True)
    return temp_dir


# ---------------------------------------------------------------------------
# Audio extraction
# ---------------------------------------------------------------------------

def extract_audio(video_path: str | Path, output_path: Optional[str | Path] = None) -> Path:
    """Extract audio from a video file to a 16 kHz mono WAV.

    Parameters
    ----------
    video_path:
        Path to the source video file (.mp4, .mkv, .avi, .mov, …).
    output_path:
        Optional explicit output path.  When *None*, a unique filename is
        generated inside :pydata:`config.TEMP_AUDIO_DIR`.

    Returns
    -------
    Path
        The path to the extracted WAV file.

    Raises
    ------
    FFmpegNotFoundError
        If ``ffmpeg`` is not installed / not on ``PATH``.
    RuntimeError
        If the FFmpeg process exits with a non-zero return code.
    FileNotFoundError
        If *video_path* does not exist.
    """
    video_path = Path(video_path)
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    if output_path is None:
        temp_dir = ensure_temp_dir()
        output_path = temp_dir / f"{uuid.uuid4().hex}.wav"
    else:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd: list[str] = [
        "ffmpeg",
        "-i", str(video_path),
        "-vn",                          # drop video stream
        "-acodec", "pcm_s16le",         # 16-bit signed PCM
        "-ar", str(config.AUDIO_SAMPLE_RATE),
        "-ac", "1",                     # mono
        "-y",                           # overwrite without asking
        str(output_path),
    ]

    logger.info("Extracting audio: %s -> %s", video_path.name, output_path.name)

    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except FileNotFoundError:
        raise FFmpegNotFoundError(
            "ffmpeg is not installed or not on PATH. "
            "Install it from https://ffmpeg.org/download.html and ensure "
            "the binary is accessible from your terminal."
        )

    if result.returncode != 0:
        stderr_text = result.stderr.decode(errors="replace")
        logger.error("FFmpeg failed (rc=%d): %s", result.returncode, stderr_text)
        raise RuntimeError(
            f"FFmpeg exited with code {result.returncode}. "
            f"stderr: {stderr_text[:500]}"
        )

    logger.info("Audio extracted successfully: %s", output_path.name)
    return output_path
