"""Google Calendar Connector - OAuth2 authenticated Calendar operations."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from packages.plugin_sdk.base import BaseConnector, ToolResult
from packages.plugin_sdk.manifest import ConnectorSpec

logger = logging.getLogger(__name__)

# Calendar API scopes
CALENDAR_SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.events.readonly",
]

@dataclass
class CalendarConfig:
    """Calendar connector configuration."""
    credentials_file: str = "credentials.json"
    token_file: str = "token_calendar.json"
    scopes: List[str] = field(default_factory=lambda: CALENDAR_SCOPES)

class CalendarConnector:
    """Google Calendar API connector with OAuth2 authentication."""

    def __init__(self, config: Optional[CalendarConfig] = None):
        self.config = config or CalendarConfig()
        self._service = None
        self._credentials = None

    async def initialize(self) -> bool:
        """Initialize Calendar API service with OAuth2."""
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
            self._service = build("calendar", "v3", credentials=creds)
            return True

        except Exception as e:
            logger.error(f"Calendar initialization failed: {e}")
            return False

    # Calendar operations
    async def list_calendars(self, min_access_role: str = "reader") -> List[Dict[str, Any]]:
        """List all calendars in the account."""
        try:
            request = self._service.calendarList().list(minAccessRole=min_access_role)
            response = await self._execute_request(request)
            calendars = response.get("items", [])
            return calendars
        except HttpError as e:
            logger.error(f"Failed to list calendars: {e}")
            return []

    async def get_calendar(self, calendar_id: str) -> Optional[Dict]:
        """Get calendar metadata by ID."""
        try:
            request = self._service.calendars().get(calendarId=calendar_id)
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to get calendar: {e}")
            return None

    async def create_calendar(
        self,
        summary: str,
        description: Optional[str] = None,
        time_zone: str = "UTC",
    ) -> Dict[str, Any]:
        """Create a new calendar."""
        try:
            body = {
                "summary": summary,
                "timeZone": time_zone,
            }
            if description:
                body["description"] = description

            request = self._service.calendars().insert(body=body)
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to create calendar: {e}")
            return {"error": str(e)}

    async def delete_calendar(self, calendar_id: str) -> bool:
        """Delete a calendar."""
        try:
            request = self._service.calendars().delete(calendarId=calendar_id)
            await self._execute_request(request)
            return True
        except HttpError as e:
            logger.error(f"Failed to delete calendar: {e}")
            return False

    # Event operations
    async def list_events(
        self,
        calendar_id: str = "primary",
        time_min: Optional[datetime] = None,
        time_max: Optional[datetime] = None,
        max_results: int = 250,
        single_events: bool = True,
        order_by: str = "startTime",
        q: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """List events in a calendar."""
        try:
            params = {
                "calendarId": calendar_id,
                "maxResults": max_results,
                "singleEvents": single_events,
                "orderBy": order_by,
            }
            if time_min:
                params["timeMin"] = time_min.isoformat() + "Z"
            if time_max:
                params["timeMax"] = time_max.isoformat() + "Z"
            if q:
                params["q"] = q

            request = self._service.events().list(**params)
            response = await self._execute_request(request)
            events = response.get("items", [])
            return events
        except HttpError as e:
            logger.error(f"Failed to list events: {e}")
            return []

    async def get_event(self, calendar_id: str, event_id: str) -> Optional[Dict]:
        """Get a specific event by ID."""
        try:
            request = self._service.events().get(calendarId=calendar_id, eventId=event_id)
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to get event: {e}")
            return None

    async def create_event(
        self,
        calendar_id: str = "primary",
        summary: str = "",
        description: Optional[str] = None,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        start_timezone: str = "UTC",
        end_timezone: str = "UTC",
        attendees: Optional[List[str]] = None,
        location: Optional[str] = None,
        recurrence: Optional[List[str]] = None,
        reminders: Optional[List[Dict]] = None,
        color_id: Optional[str] = None,
        transparency: str = "opaque",
        visibility: str = "default",
    ) -> Dict[str, Any]:
        """Create a new event."""
        try:
            if not start or not end:
                return {"error": "Start and end times are required"}

            event = {
                "summary": summary,
                "start": {
                    "dateTime": start.isoformat(),
                    "timeZone": start_timezone,
                },
                "end": {
                    "dateTime": end.isoformat(),
                    "timeZone": end_timezone,
                },
            }

            if description:
                event["description"] = description
            if location:
                event["location"] = location
            if attendees:
                event["attendees"] = [{"email": email} for email in attendees]
            if recurrence:
                event["recurrence"] = recurrence
            if reminders:
                event["reminders"] = {"useDefault": False, "overrides": reminders}
            elif reminders is None:
                event["reminders"] = {"useDefault": True}
            if color_id:
                event["colorId"] = color_id
            if transparency:
                event["transparency"] = transparency
            if visibility:
                event["visibility"] = visibility

            request = self._service.events().insert(calendarId=calendar_id, body=event)
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to create event: {e}")
            return {"error": str(e)}

    async def update_event(
        self,
        calendar_id: str,
        event_id: str,
        summary: Optional[str] = None,
        description: Optional[str] = None,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        start_timezone: Optional[str] = None,
        end_timezone: Optional[str] = None,
        attendees: Optional[List[str]] = None,
        location: Optional[str] = None,
        recurrence: Optional[List[str]] = None,
        reminders: Optional[List[Dict]] = None,
        color_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Update an existing event."""
        try:
            # First get the existing event
            event = await self.get_event(calendar_id, event_id)
            if not event:
                return {"error": "Event not found"}

            # Update fields
            if summary is not None:
                event["summary"] = summary
            if description is not None:
                event["description"] = description
            if start:
                event["start"] = {"dateTime": start.isoformat(), "timeZone": start_timezone or "UTC"}
            if end:
                event["end"] = {"dateTime": end.isoformat(), "timeZone": end_timezone or "UTC"}
            if attendees is not None:
                event["attendees"] = [{"email": email} for email in attendees]
            if recurrence is not None:
                event["recurrence"] = recurrence
            if reminders is not None:
                event["reminders"] = {"useDefault": False, "overrides": reminders}
            if color_id:
                event["colorId"] = color_id

            request = self._service.events().update(
                calendarId=calendar_id,
                eventId=event_id,
                body=event,
            )
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to update event: {e}")
            return {"error": str(e)}

    async def delete_event(self, calendar_id: str, event_id: str, send_updates: str = "all") -> bool:
        """Delete an event."""
        try:
            request = self._service.events().delete(
                calendarId=calendar_id,
                eventId=event_id,
                sendUpdates=send_updates,
            )
            await self._execute_request(request)
            return True
        except HttpError as e:
            logger.error(f"Failed to delete event: {e}")
            return False

    async def get_event(self, calendar_id: str, event_id: str) -> Optional[Dict]:
        """Get a specific event by ID."""
        try:
            request = self._service.events().get(calendarId=calendar_id, eventId=event_id)
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to get event: {e}")
            return None

    async def move_event(self, calendar_id: str, event_id: str, destination_calendar_id: str) -> Dict[str, Any]:
        """Move an event to another calendar."""
        try:
            request = self._service.events().move(
                calendarId=calendar_id,
                eventId=event_id,
                destination=destination_calendar_id,
            )
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to move event: {e}")
            return {"error": str(e)}

    async def watch_events(
        self,
        calendar_id: str,
        webhook_url: str,
        channel_id: Optional[str] = None,
        ttl_seconds: int = 86400,
    ) -> Dict[str, Any]:
        """Set up push notifications for calendar changes."""
        try:
            body = {
                "id": channel_id or f"vyom-{int(time.time())}",
                "type": "web_hook",
                "address": webhook_url,
                "expiration": int((time.time() + ttl_seconds) * 1000),
            }
            request = self._service.events().watch(calendarId=calendar_id, body=body)
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to set up watch: {e}")
            return {"error": str(e)}

    async def stop_watch(self, channel_id: str, resource_id: str) -> bool:
        """Stop watching for changes."""
        try:
            body = {"id": channel_id, "resourceId": resource_id}
            request = self._service.channels().stop(body=body)
            await self._execute_request(request)
            return True
        except HttpError as e:
            logger.error(f"Failed to stop watch: {e}")
            return False

    # Free/busy queries
    async def freebusy_query(
        self,
        time_min: datetime,
        time_max: datetime,
        items: List[Dict[str, str]],
        time_zone: str = "UTC",
    ) -> Dict[str, Any]:
        """Query free/busy information for calendars."""
        try:
            body = {
                "timeMin": time_min.isoformat() + "Z",
                "timeMax": time_max.isoformat() + "Z",
                "timeZone": time_zone,
                "items": [{"id": item["id"]} for item in items],
            }
            request = self._service.freebusy().query(body=body)
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to query freebusy: {e}")
            return {}

    # ACL operations
    async def list_acls(self, calendar_id: str) -> List[Dict[str, Any]]:
        """List access control rules for a calendar."""
        try:
            request = self._service.acl().list(calendarId=calendar_id)
            response = await self._execute_request(request)
            return response.get("items", [])
        except HttpError as e:
            logger.error(f"Failed to list ACLs: {e}")
            return []

    async def insert_acl(
        self,
        calendar_id: str,
        scope_type: str,  # user, group, domain, default
        scope_value: str,
        role: str,  # none, freeBusyReader, reader, writer, owner
    ) -> Dict[str, Any]:
        """Add an access control rule."""
        try:
            body = {
                "scope": {"type": scope_type, "value": scope_value},
                "role": role,
            }
            request = self._service.acl().insert(calendarId=calendar_id, body=body)
            return await self._execute_request(request)
        except HttpError as e:
            logger.error(f"Failed to insert ACL: {e}")
            return {"error": str(e)}

    async def delete_acl(self, calendar_id: str, rule_id: str) -> bool:
        """Delete an access control rule."""
        try:
            request = self._service.acl().delete(calendarId=calendar_id, ruleId=rule_id)
            await self._execute_request(request)
            return True
        except HttpError as e:
            logger.error(f"Failed to delete ACL: {e}")
            return False

    async def _execute_request(self, request):
        """Execute Google API request asynchronously."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, request.execute)

    async def close(self):
        """Close the connector."""
        self._service = None
        self._credentials = None


class CalendarToolConnector:
    """Calendar connector as a VYOM tool."""

    def __init__(self, connector: CalendarConnector):
        self.connector = connector

    async def execute(self, input_data: Dict[str, Any]) -> ToolResult:
        """Execute Calendar tool action."""
        action = input_data.get("action")
        params = input_data.get("params", {})

        try:
            if action == "list_calendars":
                result = await self.connector.list_calendars(**params)
                return ToolResult(success=True, output=result)

            elif action == "get_calendar":
                result = await self.connector.get_calendar(**params)
                return ToolResult(success=True, output=result)

            elif action == "create_calendar":
                result = await self.connector.create_calendar(**params)
                return ToolResult(success=True, output=result)

            elif action == "delete_calendar":
                result = await self.connector.delete_calendar(**params)
                return ToolResult(success=True, output=result)

            elif action == "list_events":
                result = await self.connector.list_events(**params)
                return ToolResult(success=True, output=result)

            elif action == "get_event":
                result = await self.connector.get_event(**params)
                return ToolResult(success=True, output=result)

            elif action == "create_event":
                result = await self.connector.create_event(**params)
                return ToolResult(success=True, output=result)

            elif action == "update_event":
                result = await self.connector.update_event(**params)
                return ToolResult(success=True, output=result)

            elif action == "delete_event":
                result = await self.connector.delete_event(**params)
                return ToolResult(success=True, output=result)

            elif action == "move_event":
                result = await self.connector.move_event(**params)
                return ToolResult(success=True, output=result)

            elif action == "watch_events":
                result = await self.connector.watch_events(**params)
                return ToolResult(success=True, output=result)

            elif action == "stop_watch":
                result = await self.connector.stop_watch(**params)
                return ToolResult(success=True, output=result)

            elif action == "freebusy_query":
                result = await self.connector.freebusy_query(**params)
                return ToolResult(success=True, output=result)

            elif action == "list_acls":
                result = await self.connector.list_acls(**params)
                return ToolResult(success=True, output=result)

            elif action == "insert_acl":
                result = await self.connector.insert_acl(**params)
                return ToolResult(success=True, output=result)

            elif action == "delete_acl":
                result = await self.connector.delete_acl(**params)
                return ToolResult(success=True, output=result)

            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown action: {action}",
                )

        except Exception as e:
            return ToolResult(success=False, error=str(e))


# Connector specification for plugin registry
CALENDAR_CONNECTOR_SPEC = ConnectorSpec(
    name="calendar",
    description="Google Calendar API connector with OAuth2 authentication",
    type="oauth",
    config_schema={
        "type": "object",
        "properties": {
            "credentials_file": {"type": "string", "default": "credentials.json"},
            "token_file": {"type": "string", "default": "token_calendar.json"},
            "scopes": {
                "type": "array",
                "items": {"type": "string"},
                "default": [
                    "https://www.googleapis.com/auth/calendar",
                    "https://www.googleapis.com/auth/calendar.readonly",
                ],
            },
        },
        "required": ["credentials_file"],
    },
    capabilities=["calendars", "events", "freebusy", "acl", "watch"],
    rate_limits={"requests_per_minute": 500},
    auth_config={"type": "oauth2", "scopes": [
        "https://www.googleapis.com/auth/calendar",
        "https://www.googleapis.com/auth/calendar.readonly",
        "https://www.googleapis.com/auth/calendar.events",
        "https://www.googleapis.com/auth/calendar.events.readonly",
    ]},
)