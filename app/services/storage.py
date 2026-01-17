from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import BinaryIO

import boto3

from app.config import settings


class StorageService:
    def __init__(self) -> None:
        self.mode = settings.storage_mode
        self.upload_dir = Path(settings.upload_dir)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self._s3 = None

    def _client(self):
        if self._s3 is None:
            self._s3 = boto3.client(
                "s3",
                endpoint_url=settings.minio_endpoint,
                aws_access_key_id=settings.minio_access_key,
                aws_secret_access_key=settings.minio_secret_key,
                use_ssl=settings.minio_secure,
            )
        return self._s3

    async def save_file(self, session_id: int, filename: str, file: BinaryIO) -> str:
        if self.mode == "minio":
            key = f"{session_id}/{filename}"
            file.seek(0)
            await asyncio.to_thread(self._client().upload_fileobj, file, settings.minio_bucket, key)
            return key

        session_dir = self.upload_dir / str(session_id)
        session_dir.mkdir(parents=True, exist_ok=True)
        path = session_dir / filename
        file.seek(0)
        with open(path, "wb") as out_file:
            out_file.write(file.read())
        return str(path)
