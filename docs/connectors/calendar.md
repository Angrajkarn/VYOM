# Google Calendar Connector

OAuth2 authenticated Google Calendar API connector for calendar and event management.

## Configuration

```python
from connectors import CalendarConnector, CalendarConfig

config = CalendarConfig(
    credentials_file="credentials.json",
    token_file="token_calendar.json",
    scopes=[
        "https://www.googleapis.com/auth/calendar",
        "https://www.googleapis.com/auth/calendar.readonly",
        "https://www.googleapis.com/auth/calendar.events",
        "https://www.googleapis.com/auth/calendar.events.readonly",
    ]
)

connector = CalendarConnector(config)
await connector.initialize()
```

## Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create project or select existing
3. Enable **Google Calendar API**
4. Create OAuth 2.0 credentials (Desktop app)
4. Download as `credentials.json`
4. Run once to authorize: `python -m apps.api.main`
5. Token saved to `token_calendar.json`

## Tool Actions

### Calendar Operations

#### List Calendars
```python
result = await tool.execute({
    "action": "list_calendars",
    "params": {"min_access_role": "reader"}
})
```

#### Get Calendar
```python
result = await tool.execute({
    "action": "get_calendar",
    "params": {"calendar_id": "primary"}
})
```

#### Create Calendar
```python
result = await tool.execute({
    "action": "create_calendar",
    "params": {
        "summary": "Team Calendar",
        "description": "Team events and meetings",
        "time_zone": "America/New_York"
    }
})
```

#### Delete Calendar
```python
result = await tool.execute({
    "action": "delete_calendar",
    "params": {"calendar_id": "calendar_id"}
})
```

### Event Operations

#### List Events
```python
result = await tool.execute({
    "action": "list_events",
    "params": {
        "calendar_id": "primary",
        "time_min": "2024-01-01T00:00:00Z",
        "time_max": "2024-01-31T23:59:59Z",
        "max_results": 250,
        "single_events": True,
        "order_by": "startTime",
        "q": "meeting"
    }
})
```

#### Get Event
```python
result = await tool.execute({
    "action": "get_event",
    "params": {"calendar_id": "primary", "event_id": "event_id"}
})
```

#### Create Event
```python
result = await tool.execute({
    "action": "create_event",
    "params": {
        "calendar_id": "primary",
        "summary": "Team Meeting",
        "description": "Weekly team sync",
        "start": "2024-01-15T10:00:00",
        "end": "2024-01-15T11:00:00",
        "start_timezone": "America/New_York",
        "end_timezone": "America/New_York",
        "attendees": ["user1@example.com", "user2@example.com"],
        "location": "Conference Room A",
        "recurrence": ["RRULE:FREQ=WEEKLY;BYDAY=MO"],
        "reminders": [
            {"method": "email", "minutes": 1440},  # 1 day before
            {"method": "popup", "minutes": 30}      # 30 min before
        ],
        "color_id": "1",  # 1-11
        "transparency": "opaque",  # opaque, transparent
        "visibility": "default"     # default, public, private
    }
})
```

#### Update Event
```python
result = await tool.execute({
    "action": "update_event",
    "params": {
        "calendar_id": "primary",
        "event_id": "event_id",
        "summary": "Updated Meeting Title",
        "start": "2024-01-15T10:30:00",
        "end": "2024-01-15T11:30:00",
        "attendees": ["new@example.com"],
        "location": "New Location"
    }
})
```

#### Delete Event
```python
result = await tool.execute({
    "action": "delete_event",
    "params": {
        "calendar_id": "primary",
        "event_id": "event_id",
        "send_updates": "all"  # all, externalOnly, none
    }
})
```

#### Get Event
```python
result = await tool.execute({
    "action": "get_event",
    "params": {"calendar_id": "primary", "event_id": "event_id"}
})
```

#### Move Event
```python
result = await tool.execute({
    "action": "move_event",
    "params": {
        "calendar_id": "primary",
        "event_id": "event_id",
        "destination_calendar_id": "other_calendar_id"
    }
})
```

### Free/Busy Queries

```python
result = await tool.execute({
    "action": "freebusy_query",
    "params": {
        "time_min": "2024-01-15T09:00:00Z",
        "time_max": "2024-01-15T17:00:00Z",
        "items": [
            {"id": "primary"},
            {"id": "user@example.com"}
        ],
        "time_zone": "America/New_York"
    }
})
```

### Watch/Notifications

```python
# Set up push notifications
result = await tool.execute({
    "action": "watch_events",
    "params": {
        "calendar_id": "primary",
        "webhook_url": "https://your-domain.com/webhook/calendar",
        "channel_id": "vyom-calendar-123",
        "ttl_seconds": 86400  # 24 hours
    }
})

# Stop watching
result = await tool.execute({
    "action": "stop_watch",
    "params": {
        "channel_id": "vyom-calendar-123",
        "resource_id": "resource_id_from_watch"
    }
})
```

### ACL Operations

```python
# List ACLs
result = await tool.execute({
    "action": "list_acls",
    "params": {"calendar_id": "primary"}
})

# Add ACL
result = await tool.execute({
    "action": "insert_acl",
    "params": {
        "calendar_id": "primary",
        "scope_type": "user",        # user, group, domain, default
        "scope_value": "user@example.com",
        "role": "reader"             # none, freeBusyReader, reader, writer, owner
    }
})

# Delete ACL
result = await tool.execute({
    "action": "delete_acl",
    "params": {"calendar_id": "primary", "rule_id": "rule_id"}
})
```

## Configuration

```python
config = CalendarConfig(
    credentials_file="credentials.json",
    token_file="token_calendar.json",
    scopes=[
        "https://www.googleapis.com/auth/calendar",
        "https://www.googleapis.com/auth/calendar.readonly",
        "https://www.googleapis.com/auth/calendar.events",
        "https://www.googleapis.com/auth/calendar.events.readonly",
    ]
)

connector = CalendarConnector(config)
await connector.initialize()
```

## Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create project or select existing
3. Enable **Google Calendar API**
4. Create OAuth 2.0 credentials (Desktop app)
4. Download as `credentials.json`
4. Run once to authorize: `python -m apps.api.main`
5. Token saved to `token_calendar.json`

## Connector Spec

```python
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
                    "https://www.googleapis.com/auth/calendar.events",
                    "https://www.googleapis.com/auth/calendar.events.readonly",
                ],
            },
        },
        "required": ["credentials_file"],
    },
    capabilities=["calendars", "events", "freebusy", "acl", "watch"],
    rate_limits={"requests_per_minute": 500},
    auth_config={"type": "oauth2", "scopes": [...]},
)
```

## Event Recurrence (RRULE)

```python
# Weekly on Monday and Wednesday
recurrence = ["RRULE:FREQ=WEEKLY;BYDAY=MO,WE"]

# Monthly on first Friday
recurrence = ["RRULE:FREQ=MONTHLY;BYDAY=1FR"]

# Yearly on specific date
recurrence = ["RRULE:FREQ=YEARLY;BYMONTH=12;BYMONTHDAY=25"]

# Custom with count
recurrence = ["RRULE:FREQ=DAILY;COUNT=10"]
```

## Event Reminders

```python
reminders = [
    {"method": "email", "minutes": 1440},    # 1 day before
    {"method": "popup", "minutes": 30},      # 30 min before
    {"method": "sms", "minutes": 60},        # 1 hour before (if configured)
]

# Use default reminders
reminders = None  # Uses calendar default
```

## Attendees

```python
attendees = [
    {"email": "user1@example.com", "responseStatus": "needsAction"},
    {"email": "user2@example.com", "optional": True, "responseStatus": "tentative"},
]

# Automatic email invitations sent
```

## Error Handling

```python
try:
    result = await tool.execute({"action": "create_event", "params": {...}})
    if not result.success:
        if "quota" in result.error.lower():
            await asyncio.sleep(60)  # Rate limit
        elif "401" in result.error or "403" in result.error:
            await connector.initialize()  # Re-authenticate
except Exception as e:
    logger.error(f"Calendar error: {e}")
```

## Rate Limits

- **Calendar API**: 500 requests/minute/user
- **Watch channels**: 10,000 per project
- **Freebusy queries**: 20/minute

Monitor via headers:
```
X-RateLimit-Limit: 500
X-RateLimit-Remaining: 499
X-RateLimit-Reset: 1699999999
```

## Best Practices

1. **Batch operations** - Group multiple operations
2. **Handle 401/403** - Auto-reauthenticate
2. **Use batch requests** - For bulk operations
3. **Cache calendar list** - Avoid repeated list calls
4. **Handle timezone** - Always specify timeZone
4. **Respect rate limits** - Exponential backoff on 429