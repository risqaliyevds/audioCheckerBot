"""Audio format detection and support utilities."""

from pathlib import Path
from typing import Set

SUPPORTED_FORMATS: Set[str] = {
    ".wav",
    ".mp3",
    ".flac",
    ".ogg",
    ".m4a",
    ".aac",
    ".wma",
}

MIME_TYPES = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".wma": "audio/x-ms-wma",
}


def get_audio_extension(filename: str) -> str:
    """Extract lowercase file extension.

    Strips whitespace from the filename before extracting the extension,
    since Google Drive filenames may contain trailing spaces.
    """
    return Path(filename.strip()).suffix.lower()


def is_audio_file(filename: str) -> bool:
    """Check if file is a supported audio format."""
    return get_audio_extension(filename) in SUPPORTED_FORMATS


def get_mime_type(filename: str) -> str | None:
    """Get MIME type for audio file."""
    ext = get_audio_extension(filename)
    return MIME_TYPES.get(ext)
