"""Telegram bot command handlers."""

import asyncio
import logging
import os
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from typing import List

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from config import config
from drive import DriveClient
from audio_analysis import AudioAnalyzer
from audio_analysis.validation import AudioAnalysisResult
from audio_analysis.analyzer import DatasetStatistics
from exporters import export_to_excel
from .progress import ProgressTracker
from .queue import JobQueue, AnalysisJob, JobStatus

logger = logging.getLogger(__name__)

# Global instances
job_queue = JobQueue(max_concurrent=config.processing.max_concurrent_jobs)
drive_client = DriveClient()
analyzer = AudioAnalyzer()


def analyze_single_file(file_path: str, relative_path: str) -> dict:
    """Worker function for multiprocessing - analyzes a single file."""
    result = AudioAnalyzer().analyze_file(Path(file_path), relative_path)
    return result.to_dict()


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command."""
    welcome_message = (
        "<b>🔊 Audio Dataset Analyzer Bot</b>\n\n"
        "I analyze audio datasets and single audio files.\n\n"
        "<b>Batch Analysis (Google Drive):</b>\n"
        "/analyze <code>&lt;folder_id_or_url&gt;</code>\n\n"
        "<b>Single File Analysis:</b>\n"
        "Just send me any audio file directly!\n\n"
        "<b>Commands:</b>\n"
        "/analyze - Analyze Google Drive folder\n"
        "/status - Check job status\n"
        "/cancel - Cancel pending job"
    )
    await update.message.reply_text(welcome_message, parse_mode="HTML")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    await start_command(update, context)


async def analyze_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /analyze command."""
    if not context.args:
        await update.message.reply_text(
            "Please provide a Google Drive folder ID or URL.\n\n"
            "Example: /analyze 1ABC123xyz..."
        )
        return

    folder_input = context.args[0]
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    # Try to get folder info
    try:
        folder_info = drive_client.get_folder_info(folder_input)
        folder_name = folder_info.get("name", "Unknown")
        folder_id = folder_info.get("id")
    except Exception as e:
        await update.message.reply_text(
            f"❌ Could not access folder: {e}\n\n"
            "Make sure the folder is shared with the service account."
        )
        return

    # Create job
    job = AnalysisJob.create(
        chat_id=chat_id,
        user_id=user_id,
        folder_id=folder_id,
        folder_name=folder_name,
    )

    # Add to queue
    await job_queue.add_job(job)
    position = job_queue.get_queue_position(job.id)

    status_msg = f"📋 Job queued: <code>{job.id}</code>\n"
    status_msg += f"Folder: {folder_name}\n"
    if position > 0:
        status_msg += f"Queue position: {position + 1}\n"
    else:
        status_msg += "Starting soon...\n"

    await update.message.reply_text(status_msg, parse_mode="HTML")


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /status command."""
    user_id = update.effective_user.id
    jobs = job_queue.get_user_jobs(user_id)

    if not jobs:
        await update.message.reply_text("No jobs found.")
        return

    # Show recent jobs
    recent_jobs = sorted(jobs, key=lambda j: j.created_at, reverse=True)[:5]

    lines = ["<b>Your recent jobs:</b>\n"]
    for job in recent_jobs:
        status_emoji = {
            JobStatus.PENDING: "⏳",
            JobStatus.RUNNING: "🔄",
            JobStatus.COMPLETED: "✅",
            JobStatus.FAILED: "❌",
            JobStatus.CANCELLED: "🚫",
        }.get(job.status, "❓")

        lines.append(f"{status_emoji} <code>{job.id}</code> - {job.folder_name}")
        if job.status == JobStatus.PENDING:
            pos = job_queue.get_queue_position(job.id)
            lines.append(f"   Queue position: {pos + 1}")

    await update.message.reply_text("\n".join(lines), parse_mode="HTML")


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /cancel command."""
    if not context.args:
        await update.message.reply_text("Usage: /cancel <job_id>")
        return

    job_id = context.args[0]
    if await job_queue.cancel_job(job_id):
        await update.message.reply_text(f"✅ Job {job_id} cancelled.")
    else:
        await update.message.reply_text(f"❌ Could not cancel job {job_id}. It may already be running or completed.")


async def handle_audio_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle audio files sent directly to the bot for manual analysis."""
    # Get the audio file (could be audio, voice, or document)
    if update.message.audio:
        file = update.message.audio
        file_name = file.file_name or "audio.mp3"
    elif update.message.voice:
        file = update.message.voice
        file_name = "voice.ogg"
    elif update.message.document:
        file = update.message.document
        file_name = file.file_name or "document"
        # Check if it's an audio file
        from utils import is_audio_file
        if not is_audio_file(file_name):
            await update.message.reply_text(
                "❌ This doesn't appear to be an audio file.\n"
                "Supported formats: WAV, MP3, FLAC, OGG, M4A, AAC, WMA"
            )
            return
    else:
        return

    # Send processing message
    processing_msg = await update.message.reply_text("🔄 Analyzing audio file...")

    try:
        # Download the file
        telegram_file = await file.get_file()

        # Create temp file
        temp_dir = Path(config.paths.temp_download_path)
        temp_dir.mkdir(parents=True, exist_ok=True)
        local_path = temp_dir / f"manual_{update.effective_user.id}_{file_name}"

        await telegram_file.download_to_drive(local_path)

        # Analyze the file
        loop = asyncio.get_event_loop()
        result_dict = await loop.run_in_executor(
            None,
            partial(analyze_single_file, str(local_path), file_name)
        )

        # Format the result as text
        result_text = format_manual_analysis_result(result_dict, file_name)

        # Edit the processing message with results
        await processing_msg.edit_text(result_text, parse_mode="HTML")

        # Cleanup temp file
        try:
            local_path.unlink()
        except Exception:
            pass

    except Exception as e:
        logger.exception(f"Manual analysis failed for {file_name}")
        await processing_msg.edit_text(
            f"❌ Analysis failed: {e}\n\n"
            "Make sure the file is a valid audio file."
        )


def escape_html(text: str) -> str:
    """Escape HTML special characters for Telegram."""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def format_manual_analysis_result(result: dict, file_name: str) -> str:
    """Format analysis result as readable text message."""
    # Escape filename for HTML
    file_name = escape_html(file_name)

    # Validity status
    if result["is_valid"]:
        status = "✅ VALID"
        status_detail = "This audio meets all quality requirements."
    else:
        status = "❌ INVALID"
        status_detail = escape_html(result["invalid_reasons"]) if result["invalid_reasons"] else "Unknown reason"

    # Format duration nicely
    duration_sec = result["duration_seconds"]
    if duration_sec >= 3600:
        duration_str = f"{duration_sec/3600:.1f} hours"
    elif duration_sec >= 60:
        duration_str = f"{duration_sec/60:.1f} minutes"
    else:
        duration_str = f"{duration_sec:.1f} seconds"

    speech_sec = result["speech_duration_seconds"]
    if speech_sec >= 60:
        speech_str = f"{speech_sec/60:.1f} minutes"
    else:
        speech_str = f"{speech_sec:.1f} seconds"

    # Sample rate formatting
    sr = result["sample_rate"]
    if sr >= 1000:
        sr_str = f"{sr/1000:.1f} kHz"
    else:
        sr_str = f"{sr} Hz"

    # Get speech ratio (use the field if available, otherwise calculate)
    speech_ratio = result.get("speech_ratio", 0)
    if speech_ratio == 0 and result["duration_seconds"] > 0:
        speech_ratio = result["speech_duration_seconds"] / result["duration_seconds"]
    speech_percentage = speech_ratio * 100

    # Build the message
    lines = [
        f"<b>🔊 Audio Analysis: {file_name}</b>",
        "",
        f"<b>Status:</b> {status}",
    ]

    if not result["is_valid"]:
        lines.append(f"<b>Reason:</b> {status_detail}")

    lines.extend([
        "",
        "<b>📊 Audio Properties</b>",
        f"• Duration: {duration_str}",
        f"• Sample Rate: {sr_str} ({escape_html(result['sample_rate_category'])})",
        f"• Channels: {result['channels']} ({escape_html(result['channel_type'])})",
        "",
        "<b>🎤 Human Speech Analysis (Silero VAD)</b>",
        f"• Speech Duration: {speech_str}",
        f"• Speech Ratio: {speech_percentage:.1f}%",
        f"• Non-speech: {result.get('non_speech_duration_seconds', duration_sec - speech_sec):.1f}s",
    ])

    # Add quality indicators
    lines.extend([
        "",
        "<b>📋 Validation Results</b>",
    ])

    # Sample rate check
    if sr < 8000:
        lines.append("⚠️ Sample rate below 8kHz")
    elif sr == 8000:
        lines.append("✓ 8kHz - Telephone quality")
    elif sr == 16000:
        lines.append("✓ 16kHz - Wideband quality")
    else:
        lines.append("✓ High quality sample rate")

    # Speech ratio check (main validation)
    min_speech_ratio = config.audio.min_speech_ratio
    if result["speech_duration_seconds"] <= 0:
        lines.append("⚠️ No human speech detected")
    elif speech_ratio < min_speech_ratio:
        lines.append(f"⚠️ Speech ratio too low ({speech_percentage:.1f}% is below {min_speech_ratio*100:.0f}%)")
    else:
        lines.append(f"✓ Speech ratio OK ({speech_percentage:.1f}% meets {min_speech_ratio*100:.0f}% threshold)")

    # Informational: silence (not used for validation)
    lines.extend([
        "",
        "<b>ℹ️ Additional Info</b>",
        f"• Silence: {result['silence_percentage']:.1f}% (informational)",
    ])

    return "\n".join(lines)


async def process_analysis_job(job: AnalysisJob):
    """Process an analysis job (called by job queue)."""
    from telegram import Bot

    bot = Bot(token=config.telegram.bot_token)

    # Send initial message
    progress_msg = await bot.send_message(
        chat_id=job.chat_id,
        text="🔊 Starting analysis...",
        parse_mode="HTML",
    )

    progress_tracker = ProgressTracker(bot, job.chat_id, progress_msg.message_id)

    try:
        # List files
        await bot.edit_message_text(
            chat_id=job.chat_id,
            message_id=progress_msg.message_id,
            text="📂 Scanning folder for audio files...",
        )

        files = list(drive_client.list_audio_files(job.folder_id))

        if not files:
            await bot.edit_message_text(
                chat_id=job.chat_id,
                message_id=progress_msg.message_id,
                text="❌ No audio files found in the folder.",
            )
            return

        # Estimate total duration (rough estimate: 2 min per file average)
        estimated_hours = len(files) * 2 / 60
        progress_tracker.set_total(len(files), estimated_hours)

        # Download and analyze files
        results: List[AudioAnalysisResult] = []
        processed_duration = 0.0

        # Determine worker count
        worker_count = config.processing.worker_count
        if worker_count <= 0:
            worker_count = max(1, os.cpu_count() - 1)

        with ProcessPoolExecutor(max_workers=worker_count) as executor:
            for i, drive_file in enumerate(files):
                try:
                    # Download file
                    local_path = drive_client.download_file(drive_file)

                    # Analyze in process pool
                    loop = asyncio.get_event_loop()
                    result_dict = await loop.run_in_executor(
                        executor,
                        partial(analyze_single_file, str(local_path), drive_file.path)
                    )

                    # Reconstruct result
                    result = AudioAnalysisResult(
                        file_name=result_dict["file_name"],
                        relative_path=result_dict["relative_path"],
                        duration=result_dict["duration_seconds"],
                        speech_duration=result_dict["speech_duration_seconds"],
                        non_speech_duration=result_dict.get("non_speech_duration_seconds", 0),
                        speech_ratio=result_dict.get("speech_ratio", 0),
                        silence_duration=result_dict["silence_duration_seconds"],
                        silence_percentage=result_dict["silence_percentage"],
                        sample_rate=result_dict["sample_rate"],
                        channels=result_dict["channels"],
                        channel_type=result_dict["channel_type"],
                        sample_rate_category=result_dict["sample_rate_category"],
                        is_valid=result_dict["is_valid"],
                        invalid_reasons=result_dict["invalid_reasons"].split("; ") if result_dict["invalid_reasons"] else [],
                    )

                    results.append(result)
                    processed_duration += result.duration / 3600

                    # Update progress
                    await progress_tracker.update(
                        processed_files=i + 1,
                        processed_duration_hours=processed_duration,
                        current_file=drive_file.name,
                    )

                except Exception as e:
                    logger.error(f"Failed to process {drive_file.name}: {e}")
                    await progress_tracker.increment_error()

        # Calculate statistics
        statistics = analyzer.calculate_statistics(results)

        # Update with actual duration
        progress_tracker.state.total_duration_hours = statistics.total_duration_seconds / 3600

        # Export results
        output_dir = Path(tempfile.mkdtemp())
        excel_path = export_to_excel(results, statistics, output_dir / f"{job.folder_name}_analysis.xlsx", job.folder_name)

        job.result_excel_path = str(excel_path)

        # Send final update
        await progress_tracker.send_final_update(success=True)

        # Send Excel file
        await bot.send_document(chat_id=job.chat_id, document=open(excel_path, "rb"), filename=excel_path.name)

    except Exception as e:
        logger.exception(f"Job {job.id} failed")
        await progress_tracker.send_final_update(success=False)
        await bot.send_message(
            chat_id=job.chat_id,
            text=f"❌ Analysis failed: {e}",
        )
        raise


def setup_handlers(application: Application):
    """Setup all bot command handlers."""
    # Command handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("analyze", analyze_command))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(CommandHandler("cancel", cancel_command))

    # Audio file handler for manual analysis
    application.add_handler(MessageHandler(
        filters.AUDIO | filters.VOICE | filters.Document.AUDIO,
        handle_audio_file
    ))

    # Set job processor
    job_queue.set_processor(process_analysis_job)
