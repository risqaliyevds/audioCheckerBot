"""Audio validation rules and checks.

Validation is based on speech ratio (using Silero VAD) as the primary criterion.
Silence detection is kept for informational purposes only.
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from config import config
from .metadata import AudioMetadata
from .silence import SilenceResult

logger = logging.getLogger(__name__)


@dataclass
class AudioValidationResult:
    """Result of audio validation."""
    is_valid: bool
    reasons: List[str] = field(default_factory=list)

    def add_reason(self, reason: str):
        """Add an invalidity reason."""
        self.reasons.append(reason)
        self.is_valid = False


def validate_audio(
    metadata: AudioMetadata,
    silence_result: SilenceResult,
    speech_duration: float,
    speech_ratio: float,
) -> AudioValidationResult:
    """
    Validate audio file against all rules.

    An audio is invalid if ANY of the following is true:
    - Speech ratio < minimum (default 50%)
    - Sample rate < 8 kHz
    - No detectable human speech
    - Corrupted or unreadable file

    Note: Silence percentage is NOT used for validation anymore.
          Speech ratio from Silero VAD is the primary validity criterion.

    Args:
        metadata: Audio file metadata
        silence_result: Silence detection result (informational only)
        speech_duration: Duration of detected human speech in seconds
        speech_ratio: Ratio of speech to total duration (0.0 to 1.0)
    """
    result = AudioValidationResult(is_valid=True)

    # Check for read errors
    if metadata.error:
        result.add_reason(f"Corrupted/unreadable: {metadata.error}")
        return result

    # Check sample rate
    if metadata.sample_rate < config.audio.min_valid_sample_rate:
        result.add_reason(
            f"Sample rate too low: {metadata.sample_rate} Hz (min: {config.audio.min_valid_sample_rate} Hz)"
        )

    # Check for speech presence (no human speech detected at all)
    if speech_duration <= 0:
        result.add_reason("No detectable human speech")
        return result  # No need to check ratio if no speech

    # Check speech ratio (main validation criterion)
    min_ratio = config.audio.min_speech_ratio
    if speech_ratio < min_ratio:
        result.add_reason(
            f"Speech ratio too low: {speech_ratio*100:.1f}% "
            f"(min: {min_ratio*100:.0f}%)"
        )

    return result


@dataclass
class AudioAnalysisResult:
    """Complete analysis result for a single audio file."""
    file_name: str
    relative_path: str
    duration: float
    speech_duration: float
    non_speech_duration: float
    speech_ratio: float  # 0.0 to 1.0
    silence_duration: float  # Informational
    silence_percentage: float  # Informational
    sample_rate: int
    channels: int
    channel_type: str  # "mono" or "stereo"
    sample_rate_category: str
    is_valid: bool
    invalid_reasons: List[str]

    def to_dict(self) -> dict:
        """Convert to dictionary for export."""
        return {
            "file_name": self.file_name,
            "relative_path": self.relative_path,
            "duration_seconds": round(self.duration, 2),
            "speech_duration_seconds": round(self.speech_duration, 2),
            "non_speech_duration_seconds": round(self.non_speech_duration, 2),
            "speech_ratio": round(self.speech_ratio, 4),
            "speech_percentage": round(self.speech_ratio * 100, 2),
            "silence_duration_seconds": round(self.silence_duration, 2),
            "silence_percentage": round(self.silence_percentage, 2),
            "sample_rate": self.sample_rate,
            "channels": self.channels,
            "channel_type": self.channel_type,
            "sample_rate_category": self.sample_rate_category,
            "is_valid": self.is_valid,
            "invalid_reasons": "; ".join(self.invalid_reasons) if self.invalid_reasons else "",
        }
