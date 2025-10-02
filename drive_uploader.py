from __future__ import annotations

import asyncio
import os
from typing import Optional, Tuple

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials as UserCredentials
from google.oauth2.service_account import Credentials as ServiceAccountCredentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from storage import Storage


class DriveUploader:
    def __init__(
        self,
        storage: Storage,
        credentials_file: str,
        folder_id: str,
        auth_method: str,
        oauth_client_secrets: str,
        oauth_token_file: str,
    ) -> None:
        self._storage = storage
        self._credentials_file = credentials_file
        self._folder_id = folder_id
        self._auth_method = auth_method
        self._oauth_client_secrets = oauth_client_secrets
        self._oauth_token_file = oauth_token_file
        self._service = None
        self._credentials: Optional[object] = None
        self._lock = asyncio.Lock()

    def is_enabled(self) -> bool:
        if self._auth_method == "service_account":
            return bool(self._credentials_file and os.path.exists(self._credentials_file))
        if self._auth_method == "oauth":
            return bool(self._oauth_client_secrets and os.path.exists(self._oauth_client_secrets))
        return False

    async def start(self, interval: int) -> None:
        if not self.is_enabled():
            return
        await self._ensure_service()
        while True:
            try:
                await self._process_batch()
            except asyncio.CancelledError:  # noqa: PERF203
                raise
            except Exception as exc:  # noqa: BLE001
                print(f"[DriveUploader] Ошибка загрузки: {exc}")
            await asyncio.sleep(max(interval, 60))

    async def _process_batch(self) -> None:
        pending = await self._storage.get_pending_uploads(limit=10)
        for record in pending:
            media_path = record.get("media_path")
            if not media_path or not os.path.exists(media_path):
                continue
            file_id, link = await asyncio.to_thread(self._upload_file, media_path)
            if file_id and link:
                await self._storage.mark_uploaded(
                    chat_id=record["chat_id"],
                    message_id=record["message_id"],
                    drive_file_id=file_id,
                    drive_file_link=link,
                )

    def _upload_file(self, path: str) -> Tuple[Optional[str], Optional[str]]:
        try:
            file_name = os.path.basename(path)
            metadata = {"name": file_name}
            if self._folder_id:
                metadata["parents"] = [self._folder_id]
            media = MediaFileUpload(path, resumable=False)
            service = self._service
            file = (
                service.files()
                .create(
                    body=metadata,
                    media_body=media,
                    fields="id, webViewLink, webContentLink",
                    supportsAllDrives=True,
                )
                .execute()
            )
            file_id = file.get("id")
            link = file.get("webContentLink") or file.get("webViewLink")
            if file_id:
                try:
                    service.permissions().create(
                        fileId=file_id,
                        body={"type": "anyone", "role": "reader"},
                    ).execute()
                except HttpError as perm_error:  # noqa: BLE001
                    print(f"[DriveUploader] Не удалось установить права: {perm_error}")
            return file_id, link
        except Exception as exc:  # noqa: BLE001
            print(f"[DriveUploader] Не удалось загрузить {path}: {exc}")
            return None, None

    async def _ensure_service(self) -> None:
        async with self._lock:
            if self._service is not None:
                return
            scopes = ["https://www.googleapis.com/auth/drive.file"]
            if self._auth_method == "service_account":
                credentials = ServiceAccountCredentials.from_service_account_file(
                    self._credentials_file,
                    scopes=scopes,
                )
            elif self._auth_method == "oauth":
                credentials = self._load_user_credentials(scopes)
            else:
                raise RuntimeError(f"Unsupported Google auth method: {self._auth_method}")

            self._credentials = credentials
            self._service = await asyncio.to_thread(build, "drive", "v3", credentials=credentials)

    def _load_user_credentials(self, scopes: list[str]) -> UserCredentials:
        creds: Optional[UserCredentials] = None
        if self._oauth_token_file and os.path.exists(self._oauth_token_file):
            creds = UserCredentials.from_authorized_user_file(self._oauth_token_file, scopes)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        if not creds or not creds.valid:
            flow = InstalledAppFlow.from_client_secrets_file(self._oauth_client_secrets, scopes)
            creds = flow.run_local_server(port=0)
            if self._oauth_token_file:
                token_dir = os.path.dirname(self._oauth_token_file)
                if token_dir:
                    os.makedirs(token_dir, exist_ok=True)
                with open(self._oauth_token_file, "w", encoding="utf-8") as token_file:
                    token_file.write(creds.to_json())
        return creds
