# 🎮 VID ANALYZER — Valorant Clip Speech Analyzer

Analyze speech in your Valorant gameplay clips to find specific phrases and visualize your most-used words — all through a sleek, locally-hosted web dashboard.

## ✨ Features

- **Automatic Speech-to-Text** — Transcribes all your clips using [faster-whisper](https://github.com/SYSTRAN/faster-whisper), a fast and accurate speech recognition model that runs 100% locally
- **Keyword Detection** — Finds clips where you say specific phrases like *"I'm the goat"*, *"I'm the best"*, *"kalma"*, *"I'm him"*
- **Word Frequency Charts** — Visualizes your most-used words and phrases across all clips
- **Video Playback** — Watch matched clips directly in the browser with highlighted transcriptions
- **Batch Processing** — Process hundreds of clips with a single click, with resumable progress tracking
- **Dark Gaming UI** — Neon-accented glassmorphism dashboard inspired by Valorant's aesthetic

## 📋 Prerequisites

Before you begin, make sure you have the following installed:

| Requirement | Version | Check Command |
|---|---|---|
| **Python** | 3.10+ | `python --version` |
| **FFmpeg** | Any recent | `ffmpeg -version` |
| **GPU (optional)** | NVIDIA CUDA | `nvidia-smi` |

### Installing FFmpeg

- **Windows**: Download from [ffmpeg.org](https://ffmpeg.org/download.html) and add to PATH, or use `winget install FFmpeg`
- **macOS**: `brew install ffmpeg`
- **Linux**: `sudo apt install ffmpeg`

### GPU Support (Recommended)

If you have an NVIDIA GPU, `faster-whisper` will automatically use it for much faster processing (~5-10x speedup). Make sure you have:
- NVIDIA GPU drivers installed
- CUDA Toolkit (the `faster-whisper` package handles cuDNN automatically)

If no GPU is available, it will fall back to CPU processing (slower but still works).

## 🚀 Installation & Setup

### 1. Clone the repository

```bash
git clone https://github.com/jasonhendrawan/vid_analyzer.git
cd vid_analyzer
```

### 2. Create a virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

This installs:
- `flask` — Web framework for the local dashboard
- `faster-whisper` — Speech-to-text engine (will download the model on first run)

### 4. Run the application

```bash
python app.py
```

The app will start on **http://localhost:5000**. Open it in your browser.

## 🎯 Usage

### Step 1: Process Your Clips

1. Navigate to the **Processing** page (`/processing`)
2. Enter the **full path** to your Valorant clips folder (e.g., `D:\Valorant\Clips`)
3. Click **Start Processing**
4. Watch the progress bar as each clip is:
   - Audio extracted via FFmpeg
   - Transcribed by Whisper
   - Analyzed for keyword matches

> **💡 Tip**: Processing is resumable! If you stop and restart, already-completed clips will be skipped.

### Step 2: View the Dashboard

Navigate to the **Dashboard** (`/`) to see:
- **Total clips processed** and **keywords found**
- **Most used phrase** across all clips
- **Top Words bar chart** — your most frequent words
- **Keyword Distribution** — donut chart of keyword matches
- **Recent Matches** — latest clips containing your keywords

### Step 3: Browse & Search Clips

Navigate to the **Clips** page (`/clips`) to:
- **Search** across all transcriptions
- **Filter** by keyword using the chip buttons
- **Click any clip** to open a detail modal with:
  - Embedded video player
  - Full transcription with highlighted keyword matches

## ⚙️ Configuration

Edit [`config.py`](config.py) to customize:

```python
# Path to your clips folder
CLIPS_FOLDER = "./clips"

# Keywords to detect (hardcoded)
KEYWORDS = [
    "im the goat",
    "im the best",
    "kalma",
    "im him",
]

# Whisper model size: 'tiny', 'base', 'small', 'medium', 'large-v2'
# Larger = more accurate but slower
WHISPER_MODEL = "small"
```

### Whisper Model Sizes

| Model | Speed | Accuracy | VRAM | Best For |
|---|---|---|---|---|
| `tiny` | ⚡⚡⚡ | ⭐ | ~1GB | Quick testing |
| `base` | ⚡⚡ | ⭐⭐ | ~1GB | Basic use |
| **`small`** | ⚡ | ⭐⭐⭐ | ~2GB | **Recommended default** |
| `medium` | 🐢 | ⭐⭐⭐⭐ | ~5GB | Noisy audio |
| `large-v2` | 🐢🐢 | ⭐⭐⭐⭐⭐ | ~10GB | Maximum accuracy |

## 📁 Project Structure

```
vid_analyzer/
├── app.py                  # Flask app — routes & background processing
├── config.py               # Configuration constants
├── requirements.txt        # Python dependencies
│
├── core/
│   ├── __init__.py
│   ├── database.py         # SQLite schema, queries, FTS5 search
│   ├── audio.py            # FFmpeg audio extraction
│   ├── transcriber.py      # Whisper transcription engine
│   └── analyzer.py         # Keyword matching & word frequency
│
├── static/
│   ├── css/
│   │   └── style.css       # Dark gaming-themed dashboard styles
│   └── js/
│       ├── dashboard.js    # Chart rendering & stats
│       └── clips.js        # Clip browser & search
│
├── templates/
│   ├── base.html           # Base template (sidebar nav, layout)
│   ├── dashboard.html      # Dashboard with charts
│   ├── clips.html          # Clip browser with search/filter
│   └── processing.html     # Batch processing control
│
├── data/                   # SQLite database (auto-created)
├── temp_audio/             # Temporary audio files (auto-created, auto-cleaned)
└── clips/                  # Default clips folder (configurable)
```

## 🛠️ Tech Stack

| Component | Technology | Why |
|---|---|---|
| Backend | **Flask** (Python) | Simple, lightweight, perfect for local tools |
| Speech-to-Text | **faster-whisper** | 4-8x faster than OpenAI Whisper, same accuracy |
| Audio Extraction | **FFmpeg** (subprocess) | Industry standard, zero Python deps |
| Database | **SQLite + FTS5** | Zero setup, full-text search, resumable processing |
| Frontend Charts | **Chart.js** | Lightweight (60KB), beautiful charts |
| Styling | **Vanilla CSS** | Dark glassmorphism theme, no build step |

## 🔧 Troubleshooting

### "FFmpeg not found"
Make sure FFmpeg is installed and on your system PATH:
```bash
ffmpeg -version
```

### "No module named 'faster_whisper'"
Make sure you've activated your virtual environment and installed dependencies:
```bash
pip install -r requirements.txt
```

### Processing is slow
- Use a GPU if available (NVIDIA CUDA)
- Try the `base` model instead of `small` for faster (but less accurate) processing
- Make sure no other GPU-heavy applications are running

### Keywords not detected
- The keyword matching is case-insensitive and flexible
- Whisper may transcribe slightly differently (e.g., "I'm" vs "im")
- Try upgrading to the `medium` model for better accuracy on noisy audio

## 📄 License

This project is for personal use.
