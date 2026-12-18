"""Google Drive Connector - OAuth2 authenticated Drive operations."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
from googleapiclient.errors import HttpError

from packages.plugin_sdk.base import BaseConnector, ToolResult
from packages.plugin_sdk.manifest import ConnectorSpec

logger = logging.getLogger(__name__)

# Drive API scopes
DRIVE_SCOPES = [
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/drive.metadata.readonly",
    "https://www.googleapis.com/auth/drive.metadata",
]

@dataclass
class DriveConfig:
    """Drive connector configuration."""
    credentials_file: str = "credentials.json"
    token_file: str = "token_drive.json"
    scopes: List[str] = field(default_factory=lambda: DRIVE_SCOPES)

class DriveConnector:
    """Google Drive API connector with OAuth2 authentication."""

    def __init__(self, config: Optional[DriveConfig] = None):
        self.config = config or DriveConfig()
        self._service = None
        self._credentials = None

    async def initialize(self) -> bool:
        """Initialize Drive API service with OAuth2."""
        try:
            creds = None

            # Load existing token
            if os.path.exists(self.config.token_file):
                creds = Credentials.from_authorized_user_file(
                    self.config.token_file, self.config.scopes
                )

            # Refresh or obtain new credentials
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                else:
                    if not os.path.exists(self.config.credentials_file):
                        logger.error(f"Credentials file not found: {self.config.credentials_file}")
                        return False

                    flow = InstalledAppFlow.from_client_secrets_file(
                        self.config.credentials_file, self.config.scopes
                    )
                    creds = flow.run_local_server(port=0)

                # Save credentials
                with open(self.config.token_file, "w") as token:
                    token.write(creds.to_json())

            self._credentials = creds
            self._service = build("drive", "v3", credentials=creds)
            return True

        except Exception as e:
            logger.error(f"Drive initialization failed: {e}")
            return False

    # File operations
    async def list_files(
        self,
        query: str = "",
        page_size: int = 100,
        fields: str = "nextPageToken, files(id, name, mimeType, size, modifiedTime, parents, webViewLink)",
        order_by: str = "modifiedTime desc",
    ) -> List[Dict[str, Any]]:
        """List files matching query."""
        try:
            request = self._service.files().list(
                q=query,
                pageSize=page_size,
                fields=fields,
                orderBy=order_by,
            )
            response = await self._execute_request(request)
            files = response.get("files", [])
            return files
        except HttpError as e:
            logger.error(f"Failed to list files: {e}")
            return []

    async def get_file(self, file_id: str, fields: str = "*") -> Optional[Dict]:
        """Get file metadata by ID."""
        try:
            request = self._service.files().get(fileId=file_id, fields=fields)
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to get file: {e}")
            return None

    async def create_file(
        self,
        name: str,
        mime_type: str = "application/octet-stream",
        parents: Optional[List[str]] = None,
        content: Optional[bytes] = None,
        content_stream: Optional[io.IOBase] = None,
        description: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a new file."""
        try:
            file_metadata = {"name": name}
            if parents:
                file_metadata["parents"] = parents
            if description:
                file_metadata["description"] = description

            media = None
            if content:
                media = MediaIoBaseUpload(
                    io.BytesIO(content),
                    mimetype=mime_type,
                    resumable=True,
                )
            elif content_stream:
                media = MediaIoBaseUpload(
                    content_stream,
                    mimetype=mime_type,
                    resumable=True,
                )

            request = self._service.files().create(
                body=file_metadata,
                media_body=media,
                fields="id, name, mimeType, size, modifiedTime, webViewLink, parents",
            )
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to create file: {e}")
            return {"error": str(e)}

    async def update_file(
        self,
        file_id: str,
        content: Optional[bytes] = None,
        content_stream: Optional[io.IOBase] = None,
        mime_type: Optional[str] = None,
        add_parents: Optional[List[str]] = None,
        remove_parents: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Update file content or metadata."""
        try:
            media = None
            if content:
                media = MediaIoBaseUpload(io.BytesIO(content), mimetype="application/octet-stream", resumable=True)

            request = self._service.files().update(
                fileId=file_id,
                media_body=media,
                addParents=",".join(add_parents) if add_parents else None,
                removeParents=",".join(remove_parents) if remove_parents else None,
                fields="id, name, mimeType, size, modifiedTime, webViewLink, parents",
            )
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to update file: {e}")
            return {"error": str(e)}

    async def delete_file(self, file_id: str) -> bool:
        """Delete a file permanently."""
        try:
            request = self._service.files().delete(fileId=file_id)
            await self._execute_request(request)
            return True
        except HttpError as e:
            logger.error(f"Failed to delete file: {e}")
            return False

    async def copy_file(self, file_id: str, name: Optional[str] = None, parents: Optional[List[str]] = None) -> Dict[str, Any]:
        """Create a copy of a file."""
        try:
            body = {}
            if name:
                body["name"] = name
            if parents:
                body["parents"] = parents

            request = self._service.files().copy(fileId=file_id, body=body, fields="id, name, mimeType, size, modifiedTime, webViewLink, parents")
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to copy file: {e}")
            return {"error": str(e)}

    # Folder operations
    async def create_folder(
        self,
        name: str,
        parents: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Create a new folder."""
        return await self.create_file(
            name=name,
            mime_type="application/vnd.google-apps.folder",
            parents=parents,
        )

    async def list_folder(self, folder_id: str, page_size: int = 100) -> List[Dict[str, Any]]:
        """List contents of a folder."""
        query = f"'{folder_id}' in parents and trashed = false"
        return await self.list_files(query=query, page_size=page_size)

    # Permission operations
    async def add_permission(
        self,
        file_id: str,
        role: str = "reader",  # reader, writer, commenter, owner
        type: str = "anyone",  # user, group, domain, anyone
        email_address: Optional[str] = None,
        domain: Optional[str] = None,
        allow_file_discovery: bool = True,
    ) -> Dict[str, Any]:
        """Add a permission to a file."""
        try:
            permission = {"role": role, "type": type}
            if email_address:
                permission["emailAddress"] = email_address
            if domain:
                permission["domain"] = domain
            if type == "domain":
                permission["allowFileDiscovery"] = allow_file_discovery

            request = self._service.permissions().create(
                fileId=file_id,
                body=permission,
                fields="id",
            )
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to add permission: {e}")
            return {"error": str(e)}

    async def list_permissions(self, file_id: str) -> List[Dict[str, Any]]:
        """List permissions for a file."""
        try:
            request = self._service.permissions().list(fileId=file_id, fields="permissions(id, type, role, emailAddress, domain, allowFileDiscovery)")
            response = await self._execute_request(request)
            return response.get("permissions", [])
        except HttpError as e:
            logger.error(f"Failed to list permissions: {e}")
            return []

    async def remove_permission(self, file_id: str, permission_id: str) -> bool:
        """Remove a permission from a file."""
        try:
            request = self._service.permissions().delete(fileId=file_id, permissionId=permission_id)
            await self._execute_request(request)
            return True
        except HttpError as e:
            logger.error(f"Failed to remove permission: {e}")
            return False

    # Download operations
    async def download_file(self, file_id: str, mime_type: Optional[str] = None) -> bytes:
        """Download file content."""
        try:
            request = self._service.files().export_media(fileId=file_id, mimeType=mime_type) if mime_type else \
                       self._service.files().get_media(fileId=file_id)

            # Execute download in chunks
            downloader = MediaIoBaseDownload(io.BytesIO(), request)
            done = False
            while not done:
                status, done = await asyncio.get_event_loop().run_in_executor(None, downloader.next_chunk)
            return downloader.stream.getvalue()
        except HttpError as e:
            logger.error(f"Failed to download file: {e}")
            return b""

    async def upload_file(
        self,
        file_path: str,
        name: Optional[str] = None,
        mime_type: Optional[str] = None,
        parents: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Upload a local file to Drive."""
        import mimetypes

        if not mime_type:
            mime_type, _ = mimetypes.guess_type(file_path)
            if not mime_type:
                mime_type = "application/octet-stream"

        if not name:
            name = os.path.basename(file_path)

        with open(file_path, "rb") as f:
            content = f.read()

        return await self.create_file(
            name=name,
            mime_type=mime_type,
            parents=parents,
            content=content,
        )

    # Search
    async def search_files(
        self,
        query: str,
        page_size: int = 100,
    ) -> List[Dict[str, Any]]:
        """Search files using Drive query syntax."""
        return await self.list_files(query=query, page_size=page_size)

    async def _execute_request(self, request):
        """Execute Google API request asynchronously."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, request.execute)

    async def close(self):
        """Close the connector."""
        self._service = None
        self._credentials = None


class DriveToolConnector:
    """Drive connector as a VYOM tool."""

    def __init__(self, connector: DriveConnector):
        self.connector = connector

    async def execute(self, input_data: Dict[str, Any]) -> ToolResult:
        """Execute Drive tool action."""
        action = input_data.get("action")
        params = input_data.get("params", {})

        try:
            if action == "list_files":
                result = await self.connector.list_files(**params)
                return ToolResult(success=True, output=result)

            elif action == "get_file":
                result = await self.connector.get_file(**params)
                return ToolResult(success=True, output=result)

            elif action == "create_file":
                result = await self.connector.create_file(**params)
                return ToolResult(success=True, output=result)

            elif action == "update_file":
                result = await self.connector.update_file(**params)
                return ToolResult(success=True, output=result)

            elif action == "delete_file":
                result = await self.connector.delete_file(**params)
                return ToolResult(success=True, output=result)

            elif action == "copy_file":
                result = await self.connector.copy_file(**params)
                return ToolResult(success=True, output=result)

            elif action == "create_folder":
                result = await self.connector.create_folder(**params)
                return ToolResult(success=True, output=result)

            elif action == "list_folder":
                result = await self.connector.list_folder(**params)
                return ToolResult(success=True, output=result)

            elif action == "add_permission":
                result = await self.connector.add_permission(**params)
                return ToolResult(success=True, output=result)

            elif action == "list_permissions":
                result = await self.connector.list_permissions(**params)
                return ToolResult(success=True, output=result)

            elif action == "remove_permission":
                result = await self.connector.remove_permission(**params)
                return ToolResult(success=True, output=result)

            elif action == "download_file":
                result = await self.connector.download_file(**params)
                return ToolResult(success=True, output=result)

            elif action == "upload_file":
                result = await self.connector.upload_file(**params)
                return ToolResult(success=True, output=result)

            elif action == "search_files":
                result = await self.connector.search_files(**params)
                return ToolResult(success=True, output=result)

            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown action: {action}",
                )

        except Exception as e:
            return ToolResult(success=False, error=str(e))


# Connector specification for plugin registry
DRIVE_CONNECTOR_SPEC = ConnectorSpec(
    name="drive",
    description="Google Drive API connector with OAuth2 authentication",
    type="oauth",
    config_schema={
        "type": "object",
        "properties": {
            "credentials_file": {"type": "string", "default": "credentials.json"},
            "token_file": {"type": "string", "default": "token_drive.json"},
            "scopes": {
                "type": "array",
                "items": {"type": "string"},
                "default": [
                    "https://www.googleapis.com/auth/drive.file",
                    "https://www.googleapis.com/auth/drive.readonly",
                ],
            },
        },
        "required": ["credentials_file"],
    },
    capabilities=["files", "folders", "permissions", "search", "upload", "download"],
    rate_limits={"requests_per_minute": 1000},
    auth_config={"type": "oauth2", "scopes": [
        "https://www.googleapis.com/auth/drive.file",
        "https://www.googleapis.com/auth/drive.readonly",
        "https://www.googleapis.com/auth/drive.metadata.readonly",
        "https://www.googleapis.com/auth/drive.metadata",
    ]},
)