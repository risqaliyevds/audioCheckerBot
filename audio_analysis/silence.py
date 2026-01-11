"""Silence detection using RMS energy analysis."""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

import librosa
import numpy as np

from config import config

logger = logging.getLogger(__name__)


@dataclass
class SilenceResult:
    """Result of silence detection."""
    total_duration: float
    silence_duration: float
    silence_percentage: float
    silent_segments: List[Tuple[float, float]]  # List of (start, end) times


def db_to_amplitude(db: float) -> float:
    """Convert dB to amplitude ratio."""
    return 10 ** (db / 20)


def detect_silence(
    file_path: Path,
    threshold_db: float | None = None,
    frame_length: int = 2048,
    hop_length: int = 512,
) -> SilenceResult:
    """
    Detect silent segments in audio file using RMS energy.

    Args:
        file_path: Path to audio file
        threshold_db: Silence threshold in dB (default from config)
        frame_length: FFT frame length
        hop_length: Hop length between frames

    Returns:
        SilenceResult with detected silent segments
    """
    if threshold_db is None:
        threshold_db = config.audio.silence_threshold_db

    try:
        # Load audio (mono for analysis)
        y, sr = librosa.load(str(file_path), sr=None, mono=True)
        total_duration = librosa.get_duration(y=y, sr=sr)

        # Calculate RMS energy
        rms = librosa.feature.rms(y=y, frame_length=frame_length, hop_length=hop_length)[0]

        # Convert threshold to amplitude
        threshold_amp = db_to_amplitude(threshold_db)

        # Find silent frames
        silent_frames = rms < threshold_amp

        # Convert frame indices to time
        times = librosa.frames_to_time(
            np.arange(len(rms)),
            sr=sr,
            hop_length=hop_length
        )

        # Find continuous silent segments
        silent_segments = []
        in_silence = False
        silence_start = 0.0

        for i, (is_silent, time) in enumerate(zip(silent_frames, times)):
            if is_silent and not in_silence:
                # Start of silent segment
                in_silence = True
                silence_start = time
            elif not is_silent and in_silence:
                # End of silent segment
                in_silence = False
                silent_segments.append((silence_start, time))

        # Handle case where audio ends in silence
        if in_silence:
            silent_segments.append((silence_start, total_duration))

        # Calculate total silence duration
        silence_duration = sum(end - start for start, end in silent_segments)
        silence_percentage = (silence_duration / total_duration * 100) if total_duration > 0 else 0

        return SilenceResult(
            total_duration=total_duration,
            silence_duration=silence_duration,
            silence_percentage=silence_percentage,
            silent_segments=silent_segments,
        )

    except Exception as e:
        logger.error(f"Silence detection failed for {file_path}: {e}")
        return SilenceResult(
            total_duration=0,
            silence_duration=0,
            silence_percentage=0,
            silent_segments=[],
        )


def calculate_silence_percentage(file_path: Path, threshold_db: float | None = None) -> float:
    """Quick function to just get silence percentage."""
    result = detect_silence(file_path, threshold_db)
    return result.silence_percentage
