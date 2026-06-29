"""
Configuration settings for the Valorant Clip Speech Analyzer.

All application-wide constants and tunable parameters live here.
Override values via environment variables where noted, or edit directly.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

#: Default folder that contains raw Valorant clip files.
CLIPS_FOLDER: str = "./clips"

#: SQLite database file location (relative to project root).
DATABASE_PATH: str = "data/vid_analyzer.db"

#: Temporary directory used to store extracted WAV audio files.
TEMP_AUDIO_DIR: str = "temp_audio"

# ---------------------------------------------------------------------------
# Whisper / Transcription
# ---------------------------------------------------------------------------

#: faster-whisper model size.  Options: 'tiny', 'base', 'small', 'medium', 'large-v2'.
WHISPER_MODEL: str = "small"

#: Audio sample rate (Hz) used when extracting audio via FFmpeg.
AUDIO_SAMPLE_RATE: int = 16_000

#: Initial prompt fed to Whisper to bias recognition towards gaming vocabulary.
#: Keeping common Valorant / FPS callouts here dramatically improves accuracy.
WHISPER_INITIAL_PROMPT: str = (
    "Valorant, ace, clutch, headshot, one-tap, operator, vandal, phantom, "
    "sheriff, knife, spike, defuse, plant, rotate, lurk, entry, trade, "
    "flash, smoke, molly, wall, ult, ultimate, eco, save, force buy, "
    "thrifty, flawless, team ace, I'm the goat, I'm the best, kalma, "
    "I'm him, GG, easy, diff, let's go, nice, insane, cracked, goated"
)

# ---------------------------------------------------------------------------
# Keyword Detection
# ---------------------------------------------------------------------------

#: Hard-coded keywords / phrases the analyser searches for in transcriptions.
KEYWORDS: list[str] = [
    "im the goat",
    "im the best",
    "kalma",
    "im him",
]

# ---------------------------------------------------------------------------
# Flask
# ---------------------------------------------------------------------------

#: Flask secret key – override in production via the SECRET_KEY env-var.
SECRET_KEY: str = "dev-secret-change-me-in-production"
