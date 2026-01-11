"""Progress tracking and Telegram updates."""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Optional

from telegram import Bot

from config import config

logger = logging.getLogger(__name__)


@dataclass
class ProgressState:
    """Current progress state."""
    total_files: int = 0
    processed_files: int = 0
    total_duration_hours: float = 0.0
    processed_duration_hours: float = 0.0
    current_file: str = ""
    start_time: float = field(default_factory=time.time)
    errors: int = 0

    @property
    def percentage(self) -> float:
        """Calculate completion percentage."""
        if self.total_files == 0:
            return 0.0
        return (self.processed_files / self.total_files) * 100

    @property
    def eta_seconds(self) -> Optional[float]:
        """Estimate time remaining in seconds."""
        if self.processed_files == 0:
            return None
        elapsed = time.time() - self.start_time
        rate = self.processed_files / elapsed
        remaining = self.total_files - self.processed_files
        return remaining / rate if rate > 0 else None


class ProgressTracker:
    """Tracks analysis progress and updates Telegram messages."""

    def __init__(self, bot: Bot, chat_id: int, message_id: int):
        self.bot = bot
        self.chat_id = chat_id
        self.message_id = message_id
        self.state = ProgressState()
        self._last_update_time = 0.0
        self._update_interval = config.processing.progress_update_interval
        self._lock = asyncio.Lock()

    def set_total(self, total_files: int, total_duration_hours: float):
        """Set total counts for progress calculation."""
        self.state.total_files = total_files
        self.state.total_duration_hours = total_duration_hours
        self.state.start_time = time.time()

    async def update(
        self,
        processed_files: int,
        processed_duration_hours: float,
        current_file: str = "",
    ):
        """Update progress state and optionally update Telegram message."""
        async with self._lock:
            self.state.processed_files = processed_files
            self.state.processed_duration_hours = processed_duration_hours
            self.state.current_file = current_file

            # Rate-limit updates
            now = time.time()
            if now - self._last_update_time >= self._update_interval:
                await self._send_update()
                self._last_update_time = now

    async def increment_error(self):
        """Increment error count."""
        async with self._lock:
            self.state.errors += 1

    async def _send_update(self):
        """Send progress update to Telegram."""
        message = self._format_progress_message()
        try:
            await self.bot.edit_message_text(
                chat_id=self.chat_id,
                message_id=self.message_id,
                text=message,
                parse_mode="HTML",
            )
        except Exception as e:
            logger.warning(f"Failed to update progress message: {e}")

    def _format_progress_message(self) -> str:
        """Format progress message with visual bar."""
        state = self.state

        # Progress bar
        bar_width = 20
        filled = int(bar_width * state.percentage / 100)
        bar = "█" * filled + "░" * (bar_width - filled)

        # ETA
        eta = state.eta_seconds
        if eta is not None:
            minutes = int(eta // 60)
            seconds = int(eta % 60)
            eta_str = f"{minutes}m {seconds}s"
        else:
            eta_str = "calculating..."

        # Build message
        lines = [
            "<b>🔊 Analyzing audio dataset...</b>",
            "",
            f"Progress: {bar} {state.percentage:.1f}%",
            f"Files: {state.processed_files} / {state.total_files}",
            f"Duration: {state.processed_duration_hours:.1f} / {state.total_duration_hours:.1f} hours",
            f"ETA: ~{eta_str}",
        ]

        if state.current_file:
            lines.append(f"\n📄 Current: {state.current_file[:40]}...")

        if state.errors > 0:
            lines.append(f"\n⚠️ Errors: {state.errors}")

        return "\n".join(lines)

    async def send_final_update(self, success: bool = True):
        """Send final completion message."""
        elapsed = time.time() - self.state.start_time
        minutes = int(elapsed // 60)
        seconds = int(elapsed % 60)

        # Format duration as hours and minutes
        total_minutes = int(self.state.processed_duration_hours * 60)
        if total_minutes >= 60:
            hours = total_minutes // 60
            mins = total_minutes % 60
            duration_str = f"{hours}h {mins}m"
        else:
            duration_str = f"{total_minutes}m"

        if success:
            message = (
                f"<b>✅ Analysis complete!</b>\n\n"
                f"Files processed: {self.state.processed_files}\n"
                f"Duration: {duration_str}\n"
                f"Time taken: {minutes}m {seconds}s\n"
                f"Errors: {self.state.errors}"
            )
        else:
            message = (
                f"<b>❌ Analysis failed</b>\n\n"
                f"Files processed: {self.state.processed_files} / {self.state.total_files}\n"
                f"Errors: {self.state.errors}"
            )

        try:
            await self.bot.edit_message_text(
                chat_id=self.chat_id,
                message_id=self.message_id,
                text=message,
                parse_mode="HTML",
            )
        except Exception as e:
            logger.error(f"Failed to send final update: {e}")
