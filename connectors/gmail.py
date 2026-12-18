"""Gmail Connector - OAuth2 authenticated Gmail operations."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Any, Dict, List, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from packages.plugin_sdk.base import BaseConnector, ToolResult
from packages.plugin_sdk.manifest import ConnectorSpec, Permission
from packages.shared.types import ToolPermission

logger = logging.getLogger(__name__)

# Gmail API scopes
GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.labels",
]

@dataclass
class GmailConfig:
    """Gmail connector configuration."""
    credentials_file: str = "credentials.json"
    token_file: str = "token.json"
    scopes: List[str] = field(default_factory=lambda: GMAIL_SCOPES)
    user_id: str = "me"

class GmailConnector:
    """Gmail API connector with OAuth2 authentication."""

    def __init__(self, config: Optional[GmailConfig] = None):
        self.config = config or GmailConfig()
        self._service = None
        self._credentials = None

    async def initialize(self) -> bool:
        """Initialize Gmail API service with OAuth2."""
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
            self._service = build("gmail", "v1", credentials=creds)
            return True

        except Exception as e:
            logger.error(f"Gmail initialization failed: {e}")
            return False

    async def list_messages(
        self,
        query: str = "",
        max_results: int = 100,
        label_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """List messages matching query."""
        try:
            request = self._service.users().messages().list(
                userId=self.config.user_id,
                q=query,
                maxResults=max_results,
                labelIds=label_ids,
            )
            response = await self._execute_request(request)
            messages = response.get("messages", [])
            return messages
        except HttpError as e:
            logger.error(f"Failed to list messages: {e}")
            return []

    async def get_message(self, message_id: str, format: str = "full") -> Optional[Dict]:
        """Get a specific message by ID."""
        try:
            request = self._service.users().messages().get(
                userId=self.config.user_id,
                id=message_id,
                format=format,
            )
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to get message: {e}")
            return None

    async def send_message(
        self,
        to: str,
        subject: str,
        body: str,
        cc: Optional[List[str]] = None,
        bcc: Optional[List[str]] = None,
        html_body: Optional[str] = None,
        attachments: Optional[List[Dict]] = None,
    ) -> Dict[str, Any]:
        """Send an email message."""
        try:
            message = self._create_message(
                to=to,
                subject=subject,
                body=body,
                cc=cc,
                bcc=bcc,
                html_body=html_body,
                attachments=attachments,
            )

            request = self._service.users().messages().send(
                userId=self.config.user_id,
                body={"raw": base64.urlsafe_b64encode(message.as_bytes()).decode()},
            )

            response = await self._execute_request(request)
            return {"id": response.get("id"), "threadId": response.get("threadId")}

        except HttpError as e:
            logger.error(f"Failed to send message: {e}")
            return {"error": str(e)}

    async def delete_message(self, message_id: str) -> bool:
        """Delete a message permanently."""
        try:
            request = self._service.users().messages().delete(
                userId=self.config.user_id,
                id=message_id,
            )
            await self._execute_request(request)
            return True
        except HttpError as e:
            logger.error(f"Failed to delete message: {e}")
            return False

    async def modify_labels(
        self,
        message_id: str,
        add_labels: Optional[List[str]] = None,
        remove_labels: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Add or remove labels from a message."""
        try:
            body = {}
            if add_labels:
                body["addLabelIds"] = add_labels
            if remove_labels:
                body["removeLabelIds"] = remove_labels

            request = self._service.users().messages().modify(
                userId=self.config.user_id,
                id=message_id,
                body=body,
            )
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to modify labels: {e}")
            return {"error": str(e)}

    async def list_labels(self) -> List[Dict[str, Any]]:
        """List all labels."""
        try:
            request = self._service.users().labels().list(userId=self.config.user_id)
            response = await self._execute_request(request)
            return response.get("labels", [])
        except HttpError as e:
            logger.error(f"Failed to list labels: {e}")
            return []

    async def create_label(
        self,
        name: str,
        label_list_visibility: str = "labelShow",
        message_list_visibility: str = "show",
    ) -> Dict[str, Any]:
        """Create a new label."""
        try:
            body = {
                "name": name,
                "labelListVisibility": label_list_visibility,
                "messageListVisibility": message_list_visibility,
            }
            request = self._service.users().labels().create(
                userId=self.config.user_id,
                body=body,
            )
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to create label: {e}")
            return {"error": str(e)}

    async def search_messages(
        self,
        query: str,
        max_results: int = 100,
    ) -> List[Dict[str, Any]]:
        """Search messages using Gmail search syntax."""
        return await self.list_messages(query=query, max_results=max_results)

    def _create_message(
        self,
        to: str,
        subject: str,
        body: str,
        cc: Optional[List[str]] = None,
        bcc: Optional[List[str]] = None,
        html_body: Optional[str] = None,
        attachments: Optional[List[Dict]] = None,
    ) -> MIMEMultipart:
        """Create a MIME message."""
        if html_body:
            message = MIMEMultipart("alternative")
            message.attach(MIMEText(body, "plain"))
            message.attach(MIMEText(html_body, "html"))
        else:
            message = MIMEMultipart()
            message.attach(MIMEText(body, "plain"))

        message["to"] = to
        message["subject"] = subject

        if cc:
            message["cc"] = ", ".join(cc)
        if bcc:
            message["bcc"] = ", ".join(bcc)

        # Add attachments if provided
        if attachments:
            for attachment in attachments:
                # Handle attachment
                pass

        return message

    async def _execute_request(self, request):
        """Execute Google API request asynchronously."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, request.execute)

    async def close(self):
        """Close the connector."""
        self._service = None
        self._credentials = None


class GmailToolConnector:
    """Gmail connector as a VYOM tool."""

    def __init__(self, connector: GmailConnector):
        self.connector = connector

    async def execute(self, input_data: Dict[str, Any]) -> ToolResult:
        """Execute Gmail tool action."""
        action = input_data.get("action")
        params = input_data.get("params", {})

        try:
            if action == "list_messages":
                result = await self.connector.list_messages(**params)
                return ToolResult(success=True, output=result)

            elif action == "get_message":
                result = await self.connector.get_message(**params)
                return ToolResult(success=True, output=result)

            elif action == "send_message":
                result = await self.connector.send_message(**params)
                return ToolResult(success=True, output=result)

            elif action == "delete_message":
                result = await self.connector.delete_message(**params)
                return ToolResult(success=True, output=result)

            elif action == "modify_labels":
                result = await self.connector.modify_labels(**params)
                return ToolResult(success=True, output=result)

            elif action == "list_labels":
                result = await self.connector.list_labels()
                return ToolResult(success=True, output=result)

            elif action == "create_label":
                result = await self.connector.create_label(**params)
                return ToolResult(success=True, output=result)

            elif action == "search_messages":
                result = await self.connector.search_messages(**params)
                return ToolResult(success=True, output=result)

            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown action: {action}",
                )

        except Exception as e:
            return ToolResult(success=False, error=str(e))


# Connector specification for plugin registry
GMAIL_CONNECTOR_SPEC = ConnectorSpec(
    name="gmail",
    description="Gmail API connector with OAuth2 authentication",
    type="oauth",
    config_schema={
        "type": "object",
        "properties": {
            "credentials_file": {"type": "string", "default": "credentials.json"},
            "token_file": {"type": "string", "default": "token.json"},
            "scopes": {
                "type": "array",
                "items": {"type": "string"},
                "default": GMAIL_SCOPES,
            },
        },
        "required": ["credentials_file"],
    },
    capabilities=["read", "send", "modify", "labels"],
    rate_limits={"requests_per_minute": 250},
    auth_config={"type": "oauth2", "scopes": GMAIL_SCOPES},
)