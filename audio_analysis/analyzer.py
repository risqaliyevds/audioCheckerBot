"""Main audio analyzer orchestrating all analysis components."""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from config import config
from .metadata import extract_metadata, AudioMetadata
from .silence import detect_silence, SilenceResult
from .validation import validate_audio, AudioAnalysisResult
from vad import detect_speech, SpeechDetectionResult

logger = logging.getLogger(__name__)


@dataclass
class DatasetStatistics:
    """Dataset-level statistics."""
    total_files: int = 0
    valid_files: int = 0
    invalid_files: int = 0

    # Speech ratio stats
    files_with_low_speech: int = 0  # Below min_speech_ratio threshold
    avg_speech_ratio: float = 0.0

    # Sample rate distribution
    sample_rate_8k: int = 0
    sample_rate_16k: int = 0
    sample_rate_above_16k: int = 0
    sample_rate_below_8k: int = 0

    # Channel distribution
    mono_files: int = 0
    stereo_files: int = 0

    # Duration stats
    total_duration_seconds: float = 0.0
    total_speech_duration_seconds: float = 0.0
    total_non_speech_duration_seconds: float = 0.0

    @property
    def speech_to_total_ratio(self) -> float:
        """Calculate overall speech-to-total duration ratio."""
        if self.total_duration_seconds == 0:
            return 0.0
        return self.total_speech_duration_seconds / self.total_duration_seconds

    def to_dict(self) -> dict:
        """Convert to dictionary for export."""
        return {
            "total_files": self.total_files,
            "valid_files": self.valid_files,
            "invalid_files": self.invalid_files,
            "files_with_low_speech": self.files_with_low_speech,
            "avg_speech_ratio": round(self.avg_speech_ratio, 4),
            "sample_rate_below_8k": self.sample_rate_below_8k,
            "sample_rate_8k": self.sample_rate_8k,
            "sample_rate_16k": self.sample_rate_16k,
            "sample_rate_above_16k": self.sample_rate_above_16k,
            "mono_files": self.mono_files,
            "stereo_files": self.stereo_files,
            "total_duration_hours": round(self.total_duration_seconds / 3600, 2),
            "total_speech_duration_hours": round(self.total_speech_duration_seconds / 3600, 2),
            "total_non_speech_duration_hours": round(self.total_non_speech_duration_seconds / 3600, 2),
            "speech_to_total_ratio": round(self.speech_to_total_ratio, 4),
        }


class AudioAnalyzer:
    """Main analyzer that orchestrates all analysis components."""

    def analyze_file(
        self,
        file_path: Path,
        relative_path: str = "",
    ) -> AudioAnalysisResult:
        """
        Analyze a single audio file.

        Uses Silero VAD for human speech detection and speech ratio calculation.
        Silence detection is kept for informational purposes.

        Args:
            file_path: Path to the audio file
            relative_path: Relative path for reporting

        Returns:
            Complete analysis result
        """
        logger.info(f"Analyzing: {file_path.name}")

        # Extract metadata
        metadata = extract_metadata(file_path, relative_path)

        # Detect silence (informational)
        silence_result = detect_silence(file_path)

        # Detect human speech using Silero VAD
        speech_result = detect_speech(
            file_path,
            threshold=config.audio.vad_threshold,
            min_speech_duration_ms=config.audio.vad_min_speech_duration_ms,
            min_silence_duration_ms=config.audio.vad_min_silence_duration_ms,
        )

        # Validate using speech ratio
        validation = validate_audio(
            metadata,
            silence_result,
            speech_result.speech_duration,
            speech_result.speech_ratio,
        )

        # Build result
        return AudioAnalysisResult(
            file_name=metadata.file_name,
            relative_path=metadata.relative_path,
            duration=metadata.duration,
            speech_duration=speech_result.speech_duration,
            non_speech_duration=speech_result.non_speech_duration,
            speech_ratio=speech_result.speech_ratio,
            silence_duration=silence_result.silence_duration,
            silence_percentage=silence_result.silence_percentage,
            sample_rate=metadata.sample_rate,
            channels=metadata.channels,
            channel_type="mono" if metadata.is_mono else "stereo",
            sample_rate_category=metadata.sample_rate_category,
            is_valid=validation.is_valid,
            invalid_reasons=validation.reasons,
        )

    def calculate_statistics(
        self,
        results: List[AudioAnalysisResult],
    ) -> DatasetStatistics:
        """Calculate dataset-level statistics from analysis results."""
        stats = DatasetStatistics()

        total_speech_ratio = 0.0

        for result in results:
            stats.total_files += 1
            stats.total_duration_seconds += result.duration
            stats.total_speech_duration_seconds += result.speech_duration
            stats.total_non_speech_duration_seconds += result.non_speech_duration

            total_speech_ratio += result.speech_ratio

            # Validity
            if result.is_valid:
                stats.valid_files += 1
            else:
                stats.invalid_files += 1

            # Low speech ratio files
            if result.speech_ratio < config.audio.min_speech_ratio:
                stats.files_with_low_speech += 1

            # Sample rate
            if result.sample_rate < 8000:
                stats.sample_rate_below_8k += 1
            elif result.sample_rate == 8000:
                stats.sample_rate_8k += 1
            elif result.sample_rate == 16000:
                stats.sample_rate_16k += 1
            else:
                stats.sample_rate_above_16k += 1

            # Channels
            if result.channels == 1:
                stats.mono_files += 1
            elif result.channels >= 2:
                stats.stereo_files += 1

        # Calculate average speech ratio
        if stats.total_files > 0:
            stats.avg_speech_ratio = total_speech_ratio / stats.total_files

        return stats
