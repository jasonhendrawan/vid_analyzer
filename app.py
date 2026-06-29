"""
Flask application for the Valorant Clip Speech Analyzer.

Provides:
* **Page routes** – server-rendered HTML via Jinja2
* **API routes**  – JSON endpoints consumed by the frontend
* **Background processing** – threaded pipeline (extract → transcribe → analyse)
* **Video serving** – streams clip files to the browser
"""

from __future__ import annotations

import logging
import mimetypes
import os
import threading
from pathlib import Path
from typing import Any, Optional

from flask import (
    Flask,
    jsonify,
    render_template,
    request,
    send_from_directory,
)

import config
from core.analyzer import find_keyword_matches, get_word_frequencies_from_text
from core.audio import FFmpegNotFoundError, ensure_temp_dir, extract_audio
from core.database import (
    add_clip,
    add_keyword_match,
    add_transcription,
    get_clip,
    get_clips,
    get_keyword_stats,
    get_processing_progress,
    get_word_frequencies,
    init_db,
    update_clip_status,
)
from core.transcriber import TranscriptionEngine

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Flask app setup
# ---------------------------------------------------------------------------

app = Flask(__name__)
app.secret_key = config.SECRET_KEY

# ---------------------------------------------------------------------------
# CORS helper (simple implementation – no extra dependency)
# ---------------------------------------------------------------------------

@app.after_request
def _add_cors_headers(response):  # type: ignore[no-untyped-def]
    """Attach permissive CORS headers to every response."""
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response

# ---------------------------------------------------------------------------
# Global processing state
# ---------------------------------------------------------------------------

_processing_lock = threading.Lock()

processing_status: dict[str, Any] = {
    "is_running": False,
    "total": 0,
    "completed": 0,
    "failed": 0,
    "current_file": None,
    "error": None,
}

# Lazy-loaded transcription engine (shared across requests / threads)
_engine: Optional[TranscriptionEngine] = None


def _get_engine() -> TranscriptionEngine:
    """Return (and lazily create) the global transcription engine."""
    global _engine
    if _engine is None:
        _engine = TranscriptionEngine()
    return _engine


# ---------------------------------------------------------------------------
# Supported video extensions
# ---------------------------------------------------------------------------

VIDEO_EXTENSIONS: frozenset[str] = frozenset({".mp4", ".avi", ".mkv", ".mov"})


def _scan_video_files(folder: str | Path) -> list[Path]:
    """Recursively find video files in *folder*."""
    folder = Path(folder)
    if not folder.is_dir():
        raise NotADirectoryError(f"Clips folder does not exist: {folder}")

    files: list[Path] = []
    for p in sorted(folder.rglob("*")):
        if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS:
            files.append(p)
    return files


# ---------------------------------------------------------------------------
# Background processing
# ---------------------------------------------------------------------------

def process_clips(clip_ids: list[int]) -> None:
    """Process a list of pending clips in the background.

    For each clip:
    1. Update status → ``processing``
    2. Extract audio (FFmpeg)
    3. Transcribe (faster-whisper)
    4. Run keyword analysis
    5. Persist results & update status → ``completed``

    On error the clip status becomes ``failed`` and processing
    continues with the next clip.
    """
    global processing_status

    engine = _get_engine()

    with _processing_lock:
        processing_status["is_running"] = True
        processing_status["total"] = len(clip_ids)
        processing_status["completed"] = 0
        processing_status["failed"] = 0
        processing_status["error"] = None

    for clip_id in clip_ids:
        clip = get_clip(clip_id)
        if clip is None:
            continue

        filename = clip["filename"]
        file_path = clip["file_path"]

        with _processing_lock:
            processing_status["current_file"] = filename

        logger.info("Processing clip %d: %s", clip_id, filename)
        update_clip_status(clip_id, "processing")

        audio_path: Optional[Path] = None
        try:
            # 1. Extract audio
            audio_path = extract_audio(file_path)

            # 2. Transcribe
            segments = engine.transcribe(audio_path)

            # 3. Combine full text for keyword + frequency analysis
            full_text = " ".join(seg["text"] for seg in segments)

            # 4. Save transcription segments & keyword matches
            for seg in segments:
                seg_id = add_transcription(
                    clip_id,
                    seg["start"],
                    seg["end"],
                    seg["text"],
                )

                matches = find_keyword_matches(seg["text"])
                for match in matches:
                    add_keyword_match(
                        clip_id,
                        str(match["keyword"]),
                        int(match["count"]),
                        segment_id=seg_id,
                    )

            # 5. Also store clip-level keyword counts
            clip_level_matches = find_keyword_matches(full_text)
            for match in clip_level_matches:
                add_keyword_match(
                    clip_id,
                    str(match["keyword"]),
                    int(match["count"]),
                    segment_id=None,
                )

            update_clip_status(clip_id, "completed")
            with _processing_lock:
                processing_status["completed"] += 1

            logger.info("Clip %d completed.", clip_id)

        except Exception as exc:
            logger.exception("Failed to process clip %d: %s", clip_id, exc)
            update_clip_status(clip_id, "failed")
            with _processing_lock:
                processing_status["failed"] += 1
                processing_status["error"] = str(exc)

        finally:
            # Clean up temp audio
            if audio_path and audio_path.exists():
                try:
                    audio_path.unlink()
                except OSError:
                    pass

    with _processing_lock:
        processing_status["is_running"] = False
        processing_status["current_file"] = None

    logger.info("Background processing finished.")


# =========================================================================
# PAGE ROUTES (return HTML)
# =========================================================================

@app.route("/")
def dashboard() -> str:
    """Render the main dashboard page."""
    return render_template("dashboard.html")


@app.route("/clips")
def clips_page() -> str:
    """Render the clips browser page."""
    return render_template("clips.html")


@app.route("/clips/<int:clip_id>")
def clip_detail_page(clip_id: int) -> str:
    """Render the single-clip detail page."""
    clip = get_clip(clip_id)
    if clip is None:
        return render_template("404.html"), 404  # type: ignore[return-value]
    return render_template("clip_detail.html", clip=clip)


@app.route("/processing")
def processing_page() -> str:
    """Render the processing status page."""
    return render_template("processing.html")


# =========================================================================
# API ROUTES (return JSON)
# =========================================================================

@app.route("/api/process/start", methods=["POST"])
def api_process_start():  # type: ignore[no-untyped-def]
    """Start processing clips found in the supplied folder.

    Expects JSON body: ``{"folder_path": "/absolute/path/to/clips"}``.
    """
    with _processing_lock:
        if processing_status["is_running"]:
            return jsonify({"error": "Processing is already running."}), 409

    data = request.get_json(silent=True) or {}
    folder_path: str = data.get("folder_path", config.CLIPS_FOLDER)

    try:
        video_files = _scan_video_files(folder_path)
    except NotADirectoryError as exc:
        return jsonify({"error": str(exc)}), 400

    if not video_files:
        return jsonify({"error": "No video files found in the specified folder."}), 404

    # Insert new files into DB (skip duplicates via UNIQUE constraint)
    existing = {c["file_path"] for c in get_clips()}
    new_clip_ids: list[int] = []
    for vf in video_files:
        fp = str(vf.resolve())
        if fp not in existing:
            cid = add_clip(vf.name, fp, duration=None)
            new_clip_ids.append(cid)

    # Collect all pending clips (including previously failed ones)
    pending = get_clips(status="pending")
    pending_ids = [c["id"] for c in pending]

    if not pending_ids:
        return jsonify({"message": "All clips are already processed.", "added": 0}), 200

    thread = threading.Thread(
        target=process_clips,
        args=(pending_ids,),
        daemon=True,
    )
    thread.start()

    return jsonify({
        "message": "Processing started.",
        "added": len(new_clip_ids),
        "queued": len(pending_ids),
    }), 202


@app.route("/api/process/status")
def api_process_status():  # type: ignore[no-untyped-def]
    """Return current processing progress."""
    with _processing_lock:
        status_snapshot = dict(processing_status)

    db_progress = get_processing_progress()
    status_snapshot.update(db_progress)
    return jsonify(status_snapshot)


@app.route("/api/stats")
def api_stats():  # type: ignore[no-untyped-def]
    """Return keyword stats, word frequencies, and dashboard summary data."""
    keyword_stats = get_keyword_stats()
    word_freq = get_word_frequencies(limit=50)
    progress = get_processing_progress()

    # Build keyword distribution dict {keyword: total_count}
    keyword_distribution = {ks["keyword"]: ks["total_count"] for ks in keyword_stats}
    total_keywords_found = sum(ks["total_count"] for ks in keyword_stats)
    most_used = keyword_stats[0]["keyword"] if keyword_stats else "—"

    # Determine processing status label
    if progress.get("processing", 0) > 0:
        proc_status = "processing"
    elif progress.get("completed", 0) > 0:
        proc_status = "idle"
    else:
        proc_status = "idle"

    # Recent matches: clips that have keyword matches, most recent first
    matched_clips = get_clips(status="completed")
    recent_matches = []
    for clip in matched_clips[:10]:
        clip_detail = get_clip(clip["id"])
        if clip_detail and clip_detail.get("keyword_matches"):
            unique_keywords = list({m["keyword"] for m in clip_detail["keyword_matches"]})
            if unique_keywords:
                recent_matches.append({
                    "id": clip["id"],
                    "filename": clip["filename"],
                    "keywords": unique_keywords,
                })

    return jsonify({
        "keyword_stats": keyword_stats,
        "word_frequencies": word_freq,
        "top_words": word_freq,
        "keyword_distribution": keyword_distribution,
        "total_clips": progress.get("completed", 0),
        "keywords_found": total_keywords_found,
        "most_used_phrase": most_used,
        "processing_status": proc_status,
        "recent_matches": recent_matches,
    })


@app.route("/api/search")
def api_search():  # type: ignore[no-untyped-def]
    """Full-text search across transcriptions.

    Query param: ``?q=<search term>``.
    """
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"error": "Missing search query parameter 'q'."}), 400

    clips = get_clips(search=query)
    return jsonify({"results": clips, "query": query})


@app.route("/api/clips")
def api_clips():  # type: ignore[no-untyped-def]
    """Return clips with optional filters.

    Query params: ``?keyword=X&status=Y&search=Z``
    """
    keyword = request.args.get("keyword")
    status = request.args.get("status")
    search = request.args.get("search")

    clips = get_clips(status=status, keyword=keyword, search=search)

    # Enrich each clip with its matched keywords list
    enriched = []
    for clip in clips:
        detail = get_clip(clip["id"])
        clip_dict = dict(clip)
        if detail and detail.get("keyword_matches"):
            clip_dict["keywords"] = list({m["keyword"] for m in detail["keyword_matches"]})
        else:
            clip_dict["keywords"] = []
        clip_dict["duration"] = clip.get("duration_seconds")
        enriched.append(clip_dict)

    return jsonify({"clips": enriched})


@app.route("/api/clips/<int:clip_id>")
def api_clip_detail(clip_id: int):  # type: ignore[no-untyped-def]
    """Return a single clip with transcriptions and keyword matches."""
    clip = get_clip(clip_id)
    if clip is None:
        return jsonify({"error": "Clip not found."}), 404

    # Add combined transcription text and keywords list for the frontend modal
    if clip.get("transcriptions"):
        clip["transcription"] = " ".join(t["text"] for t in clip["transcriptions"])
    else:
        clip["transcription"] = ""

    if clip.get("keyword_matches"):
        clip["keywords"] = list({m["keyword"] for m in clip["keyword_matches"]})
    else:
        clip["keywords"] = []

    clip["duration"] = clip.get("duration_seconds")
    return jsonify(clip)


# =========================================================================
# VIDEO SERVING
# =========================================================================

@app.route("/video/<path:filename>")
def serve_video(filename: str):  # type: ignore[no-untyped-def]
    """Serve a video file from the clips folder.

    The *filename* is resolved relative to ``config.CLIPS_FOLDER``.
    """
    clips_folder = Path(config.CLIPS_FOLDER).resolve()
    requested = (clips_folder / filename).resolve()

    # Security: ensure the resolved path is still inside clips_folder
    if not str(requested).startswith(str(clips_folder)):
        return jsonify({"error": "Access denied."}), 403

    if not requested.is_file():
        return jsonify({"error": "File not found."}), 404

    mime, _ = mimetypes.guess_type(str(requested))
    return send_from_directory(
        str(requested.parent),
        requested.name,
        mimetype=mime or "application/octet-stream",
    )


# =========================================================================
# Startup
# =========================================================================

def _startup() -> None:
    """Run once when the module is first loaded."""
    logger.info("Initialising database …")
    init_db()

    logger.info("Ensuring temp audio directory exists …")
    ensure_temp_dir()

    clips_dir = Path(config.CLIPS_FOLDER)
    clips_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Startup complete.  Ready to serve requests.")


_startup()


# ---------------------------------------------------------------------------
# Entry-point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
