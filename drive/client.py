"""Google Drive API client for audio file access."""

import hashlib
import io
import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Generator

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

from config import config
from utils import is_audio_file

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]


@dataclass
class DriveFile:
    """Represents a file in Google Drive."""
    id: str
    name: str
    mime_type: str
    size: int
    path: str  # Relative path within the folder


class DriveClient:
    """Google Drive API client using Service Account authentication."""

    def __init__(self):
        self._service = None
        self._cache_dir = Path(config.paths.temp_download_path)
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    @property
    def service(self):
        """Lazy-load Drive service."""
        if self._service is None:
            credentials = service_account.Credentials.from_service_account_file(
                config.google_drive.service_account_file,
                scopes=SCOPES
            )
            self._service = build("drive", "v3", credentials=credentials)
        return self._service

    def extract_folder_id(self, folder_input: str) -> str:
        """Extract folder ID from URL or return as-is if already an ID."""
        # Match Google Drive folder URL patterns
        patterns = [
            r"folders/([a-zA-Z0-9_-]+)",
            r"id=([a-zA-Z0-9_-]+)",
            r"^([a-zA-Z0-9_-]{25,})$",  # Direct ID
        ]
        for pattern in patterns:
            match = re.search(pattern, folder_input)
            if match:
                return match.group(1)
        return folder_input

    def list_audio_files(
        self,
        folder_id: str,
        path_prefix: str = ""
    ) -> Generator[DriveFile, None, None]:
        """Recursively list all audio files in a folder."""
        folder_id = self.extract_folder_id(folder_id)

        query = f"'{folder_id}' in parents and trashed = false"
        page_token = None

        while True:
            response = self.service.files().list(
                q=query,
                spaces="drive",
                fields="nextPageToken, files(id, name, mimeType, size)",
                pageToken=page_token,
                pageSize=1000
            ).execute()

            for file in response.get("files", []):
                # Strip whitespace from filename (Google Drive may have trailing spaces)
                clean_name = file["name"].strip()
                file_path = f"{path_prefix}/{clean_name}" if path_prefix else clean_name

                if file["mimeType"] == "application/vnd.google-apps.folder":
                    # Recursively process subfolders
                    yield from self.list_audio_files(file["id"], file_path)
                elif is_audio_file(clean_name):
                    yield DriveFile(
                        id=file["id"],
                        name=clean_name,
                        mime_type=file["mimeType"],
                        size=int(file.get("size", 0)),
                        path=file_path
                    )
                else:
                    logger.warning(
                        f"Skipping non-audio file: '{file['name']}' "
                        f"(mimeType={file['mimeType']})"
                    )

            page_token = response.get("nextPageToken")
            if not page_token:
                break

    def download_file(self, file: DriveFile) -> Path:
        """Download file to local cache, using hash-based caching."""
        # Create cache path based on file ID
        cache_path = self._cache_dir / f"{file.id}_{file.name}"

        if cache_path.exists():
            logger.debug(f"Using cached file: {file.name}")
            return cache_path

        logger.info(f"Downloading: {file.name}")

        request = self.service.files().get_media(fileId=file.id)
        buffer = io.BytesIO()
        downloader = MediaIoBaseDownload(buffer, request)

        done = False
        while not done:
            _, done = downloader.next_chunk()

        buffer.seek(0)
        cache_path.write_bytes(buffer.read())

        return cache_path

    def get_folder_info(self, folder_id: str) -> dict:
        """Get folder metadata."""
        folder_id = self.extract_folder_id(folder_id)
        return self.service.files().get(
            fileId=folder_id,
            fields="id, name, mimeType"
        ).execute()

    def clear_cache(self):
        """Clear downloaded file cache."""
        import shutil
        if self._cache_dir.exists():
            shutil.rmtree(self._cache_dir)
            self._cache_dir.mkdir(parents=True, exist_ok=True)
