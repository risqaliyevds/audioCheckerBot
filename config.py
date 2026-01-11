"""Configuration management for Audio Checker Bot."""

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class TelegramConfig:
    """Telegram bot configuration."""
    bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")


@dataclass
class GoogleDriveConfig:
    """Google Drive API configuration."""
    service_account_file: str = os.getenv(
        "GOOGLE_SERVICE_ACCOUNT_FILE",
        "credentials/service_account.json"
    )


@dataclass
class PathConfig:
    """Path configuration."""
    temp_download_path: str = os.getenv("TEMP_DOWNLOAD_PATH", "/tmp/audio_checker")


@dataclass
class AudioAnalysisConfig:
    """Audio analysis thresholds."""
    # Silence detection (informational only, not used for validation)
    silence_threshold_db: float = float(os.getenv("SILENCE_THRESHOLD_DB", "-40"))

    # Sample rate validation
    min_valid_sample_rate: int = int(os.getenv("MIN_VALID_SAMPLE_RATE", "8000"))

    # Speech ratio validation (main validity criterion)
    # Audio is valid if speech_ratio >= min_speech_ratio
    min_speech_ratio: float = float(os.getenv("MIN_SPEECH_RATIO", "0.5"))  # 50% speech required

    # Silero VAD parameters
    vad_threshold: float = float(os.getenv("VAD_THRESHOLD", "0.5"))  # Speech confidence threshold
    vad_min_speech_duration_ms: int = int(os.getenv("VAD_MIN_SPEECH_DURATION_MS", "250"))
    vad_min_silence_duration_ms: int = int(os.getenv("VAD_MIN_SILENCE_DURATION_MS", "100"))


@dataclass
class ProcessingConfig:
    """Processing configuration."""
    worker_count: int = int(os.getenv("WORKER_COUNT", "0"))  # 0 = auto (CPU cores - 1)
    progress_update_interval: int = int(os.getenv("PROGRESS_UPDATE_INTERVAL", "10"))
    max_concurrent_jobs: int = int(os.getenv("MAX_CONCURRENT_JOBS", "2"))


@dataclass
class Config:
    """Main configuration container."""
    telegram: TelegramConfig
    google_drive: GoogleDriveConfig
    paths: PathConfig
    audio: AudioAnalysisConfig
    processing: ProcessingConfig

    @classmethod
    def load(cls) -> "Config":
        """Load configuration from environment."""
        return cls(
            telegram=TelegramConfig(),
            google_drive=GoogleDriveConfig(),
            paths=PathConfig(),
            audio=AudioAnalysisConfig(),
            processing=ProcessingConfig(),
        )


# Global config instance
config = Config.load()
