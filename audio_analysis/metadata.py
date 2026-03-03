"""Audio metadata extraction."""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import librosa
import soundfile as sf

logger = logging.getLogger(__name__)


@dataclass
class AudioMetadata:
    """Container for audio file metadata."""
    file_path: str
    file_name: str
    relative_path: str
    duration: float  # seconds
    sample_rate: int
    channels: int
    bit_depth: Optional[int] = None
    format: Optional[str] = None
    error: Optional[str] = None

    @property
    def is_mono(self) -> bool:
        return self.channels == 1

    @property
    def is_stereo(self) -> bool:
        return self.channels == 2

    @property
    def sample_rate_category(self) -> str:
        """Categorize sample rate."""
        if self.sample_rate < 8000:
            return "<8kHz"
        elif self.sample_rate == 8000:
            return "8kHz"
        elif self.sample_rate == 16000:
            return "16kHz"
        else:
            return ">16kHz"


def extract_metadata(file_path: Path, relative_path: str = "") -> AudioMetadata:
    """Extract metadata from audio file."""
    try:
        # Get basic info using soundfile (faster, but only supports WAV/FLAC/OGG)
        info = sf.info(str(file_path))

        return AudioMetadata(
            file_path=str(file_path),
            file_name=file_path.name,
            relative_path=relative_path or file_path.name,
            duration=info.duration,
            sample_rate=info.samplerate,
            channels=info.channels,
            bit_depth=info.subtype_info if hasattr(info, "subtype_info") else None,
            format=info.format,
        )
    except Exception as e:
        # Expected for MP3/M4A/AAC — soundfile (libsndfile) doesn't support them
        logger.debug(f"soundfile metadata failed for {file_path.name}, using librosa fallback: {e}")
        # Try with librosa as fallback
        try:
            y, sr = librosa.load(str(file_path), sr=None, mono=False)
            if y.ndim == 1:
                channels = 1
            else:
                channels = y.shape[0]
            duration = librosa.get_duration(y=y, sr=sr)

            return AudioMetadata(
                file_path=str(file_path),
                file_name=file_path.name,
                relative_path=relative_path or file_path.name,
                duration=duration,
                sample_rate=sr,
                channels=channels,
            )
        except Exception as e2:
            logger.error(f"Fallback extraction also failed: {e2}")
            return AudioMetadata(
                file_path=str(file_path),
                file_name=file_path.name,
                relative_path=relative_path or file_path.name,
                duration=0,
                sample_rate=0,
                channels=0,
                error=str(e2),
            )
