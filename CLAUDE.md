# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Telegram Bot that analyzes audio datasets stored in Google Drive folders, producing dataset-level statistics and per-audio metadata. The bot validates audio quality using Silero VAD for speech detection and outputs results as XML and Excel files. Users can also send audio files directly to the bot for single-file analysis.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run locally (requires .env with TELEGRAM_BOT_TOKEN)
python main.py

# Docker deployment
docker-compose up -d --build

# View logs
docker-compose logs -f
```

## Architecture

**Request Flow:**
1. User sends `/analyze <folder_url>` or audio file directly
2. `bot/handlers.py` validates input and creates `AnalysisJob`
3. `bot/queue.py` manages concurrent jobs (max 2 by default)
4. `drive/client.py` downloads files with caching by file ID
5. `audio_analysis/analyzer.py` orchestrates analysis via `ProcessPoolExecutor`
6. `exporters/` generate XML and Excel output files

**Key Components:**
- `config.py` - Dataclass-based config loaded from environment at import time
- `bot/queue.py` - Async job queue with `JobStatus` enum (PENDING/RUNNING/COMPLETED/FAILED/CANCELLED)
- `audio_analysis/validation.py` - `AudioAnalysisResult` dataclass with `to_dict()` for multiprocessing
- `drive/client.py` - `DriveClient` with lazy-loaded service, recursive folder listing

## Configuration

Environment variables (see `.env.example`):
- `TELEGRAM_BOT_TOKEN` - Bot token from @BotFather
- `GOOGLE_SERVICE_ACCOUNT_FILE` - Path to service account JSON (default: `credentials/service_account.json`)
- `MIN_VALID_SAMPLE_RATE` - Default: 8000
- `MIN_SPEECH_RATIO` - Default: 0.5 (50% speech required for validity)
- `VAD_THRESHOLD` - Silero VAD confidence threshold (default: 0.5)
- `VAD_MIN_SPEECH_DURATION_MS` - Default: 250
- `VAD_MIN_SILENCE_DURATION_MS` - Default: 100 (gap between speech segments)
- `WORKER_COUNT` - Default: 0 (auto = CPU cores - 1)
- `MAX_CONCURRENT_JOBS` - Default: 2 (max simultaneous analysis jobs)
- `SILENCE_THRESHOLD_DB` - Default: -40 (informational only)

## Audio Validation Rules

An audio file is **invalid** if:
- Speech ratio < 50% (main criterion, uses Silero VAD)
- Sample rate < 8 kHz
- Corrupted or unreadable

Note: Silence percentage is calculated and reported but is informational only - it does not affect validity.

## Key Implementation Details

- **Multi-user support**: Async job queue in `bot/queue.py` handles concurrent requests (configurable via `MAX_CONCURRENT_JOBS`)
- **Multiprocessing**: `ProcessPoolExecutor` for parallel file analysis; worker function `analyze_single_file` returns dict for pickling
- **Progress updates**: `ProgressTracker` edits same Telegram message every 10 seconds
- **Caching**: Downloaded files cached by Drive file ID in temp directory
- **Direct file analysis**: Users can send audio files directly for instant single-file analysis
- **VAD model loading**: Silero VAD model is loaded once globally in `vad/detector.py` via `torch.hub.load()` and cached
- **Audio loading**: Uses librosa for audio file loading (avoids torchaudio/torchcodec dependency issues)
- **Supported formats**: WAV, MP3, FLAC, OGG, M4A, AAC, WMA (via `utils/audio_formats.py`)
