"""Human Speech Detection using Silero VAD.

Silero VAD detects human speech segments, not just audio activity.
This replaces energy-based detection with neural network-based
human voice detection for accurate speech ratio calculation.
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple, Optional

import torch
import librosa
import numpy as np

logger = logging.getLogger(__name__)

# Global model instance (loaded once)
_model = None
_get_speech_timestamps = None


def _load_model():
    """Load Silero VAD model (cached globally)."""
    global _model, _get_speech_timestamps

    if _model is None:
        logger.info("Loading Silero VAD model...")
        _model, utils = torch.hub.load(
            repo_or_dir='snakers4/silero-vad',
            model='silero_vad',
            force_reload=False,
            trust_repo=True
        )
        (_get_speech_timestamps, _, _, _, _) = utils
        logger.info("Silero VAD model loaded successfully")

    return _model, _get_speech_timestamps


def _load_audio(file_path: str, sampling_rate: int = 16000) -> torch.Tensor:
    """
    Load audio file using librosa and convert to torch tensor.

    This avoids the torchaudio dependency issue with torchcodec.
    """
    # Load audio with librosa (handles most formats via ffmpeg/soundfile)
    y, sr = librosa.load(str(file_path), sr=sampling_rate, mono=True)

    # Convert to torch tensor
    wav = torch.from_numpy(y).float()

    return wav


@dataclass
class SpeechDetectionResult:
    """Result of human speech detection."""
    total_duration: float
    speech_duration: float
    non_speech_duration: float
    speech_ratio: float  # 0.0 to 1.0
    speech_percentage: float  # 0 to 100
    speech_segments: List[Tuple[float, float]]  # List of (start, end) times in seconds

    @property
    def has_speech(self) -> bool:
        """Check if any human speech was detected."""
        return self.speech_duration > 0


def detect_speech(
    file_path: Path,
    threshold: float = 0.5,
    min_speech_duration_ms: int = 250,
    min_silence_duration_ms: int = 100,
    sampling_rate: int = 16000,
) -> SpeechDetectionResult:
    """
    Detect human speech regions using Silero VAD neural network.

    Silero VAD specifically detects human speech, filtering out:
    - Silence
    - Background noise
    - Music
    - Tones/beeps
    - Most synthetic artifacts

    Args:
        file_path: Path to audio file
        threshold: Speech confidence threshold (0.0-1.0). Higher = stricter.
                   Default 0.5 works well for most cases.
        min_speech_duration_ms: Minimum speech segment duration
        min_silence_duration_ms: Minimum gap between speech segments
        sampling_rate: Target sample rate for VAD (16000 recommended)

    Returns:
        SpeechDetectionResult with detected human speech segments
    """
    try:
        # Load the model
        model, get_speech_timestamps = _load_model()

        # Load audio using librosa (avoids torchaudio/torchcodec issue)
        wav = _load_audio(str(file_path), sampling_rate=sampling_rate)

        # Get total duration
        total_samples = len(wav)
        total_duration = total_samples / sampling_rate

        if total_samples == 0:
            return SpeechDetectionResult(
                total_duration=0,
                speech_duration=0,
                non_speech_duration=0,
                speech_ratio=0,
                speech_percentage=0,
                speech_segments=[],
            )

        # Detect speech timestamps
        speech_timestamps = get_speech_timestamps(
            wav,
            model,
            threshold=threshold,
            min_speech_duration_ms=min_speech_duration_ms,
            min_silence_duration_ms=min_silence_duration_ms,
            sampling_rate=sampling_rate,
        )

        # Convert sample indices to time segments
        speech_segments = []
        speech_samples = 0

        for segment in speech_timestamps:
            start_time = segment['start'] / sampling_rate
            end_time = segment['end'] / sampling_rate
            speech_segments.append((start_time, end_time))
            speech_samples += segment['end'] - segment['start']

        # Calculate durations
        speech_duration = speech_samples / sampling_rate
        non_speech_duration = total_duration - speech_duration
        speech_ratio = speech_duration / total_duration if total_duration > 0 else 0
        speech_percentage = speech_ratio * 100

        logger.debug(
            f"Speech detection for {file_path.name}: "
            f"{speech_duration:.1f}s speech / {total_duration:.1f}s total "
            f"({speech_percentage:.1f}%)"
        )

        return SpeechDetectionResult(
            total_duration=total_duration,
            speech_duration=speech_duration,
            non_speech_duration=non_speech_duration,
            speech_ratio=speech_ratio,
            speech_percentage=speech_percentage,
            speech_segments=speech_segments,
        )

    except Exception as e:
        logger.error(f"Speech detection failed for {file_path}: {e}")
        # Return zero results on error
        return SpeechDetectionResult(
            total_duration=0,
            speech_duration=0,
            non_speech_duration=0,
            speech_ratio=0,
            speech_percentage=0,
            speech_segments=[],
        )


def detect_leading_noise(
    file_path: Path,
    max_leading_duration: float = 2.0,
) -> Optional[float]:
    """
    Detect leading non-speech audio (noise, beeps, TTS artifacts).

    Returns the duration of leading non-speech that could be trimmed.
    """
    try:
        result = detect_speech(file_path)

        if not result.speech_segments:
            return None

        first_speech_start = result.speech_segments[0][0]

        # Only flag if leading noise is significant but not too long
        if 0.1 < first_speech_start <= max_leading_duration:
            return first_speech_start

        return None

    except Exception as e:
        logger.error(f"Leading noise detection failed: {e}")
        return None
