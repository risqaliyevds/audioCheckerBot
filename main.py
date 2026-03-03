"""Main entry point for the Audio Checker Telegram Bot."""

import asyncio
import logging
import sys
import warnings
from pathlib import Path

from telegram import Update
from telegram.ext import Application, ContextTypes

from config import config
from bot.handlers import setup_handlers, job_queue

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)

# Reduce noise from libraries
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

# Suppress repetitive librosa/soundfile warnings that flood the logs
# (PySoundFile fallback to audioread for MP3/M4A/AAC — expected behavior)
warnings.filterwarnings("ignore", message="PySoundFile failed.*", category=UserWarning)
warnings.filterwarnings("ignore", message="librosa.core.audio.__audioread_load", category=FutureWarning)

logger = logging.getLogger(__name__)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    """Handle errors in the telegram bot polling/dispatch."""
    logger.error(f"Telegram error: {context.error}", exc_info=False)


async def post_init(application: Application):
    """Initialize after application startup."""
    # Start job queue processor
    asyncio.create_task(job_queue.start_processing())
    logger.info("Job queue processor started")


async def shutdown(application: Application):
    """Cleanup on shutdown."""
    await job_queue.shutdown()
    logger.info("Bot shutdown complete")


def main():
    """Start the bot."""
    # Validate config
    if not config.telegram.bot_token:
        logger.error("TELEGRAM_BOT_TOKEN not set")
        sys.exit(1)

    if not Path(config.google_drive.service_account_file).exists():
        logger.warning(
            f"Service account file not found: {config.google_drive.service_account_file}"
        )

    # Create temp directory
    Path(config.paths.temp_download_path).mkdir(parents=True, exist_ok=True)

    # Build application
    application = (
        Application.builder()
        .token(config.telegram.bot_token)
        .post_init(post_init)
        .post_shutdown(shutdown)
        .build()
    )

    # Setup handlers
    setup_handlers(application)

    # Register error handler to prevent noisy unhandled exception logs
    application.add_error_handler(error_handler)

    # Run
    logger.info("Starting Audio Checker Bot...")
    application.run_polling(allowed_updates=["message"])


if __name__ == "__main__":
    main()
