# Calendar Automation Examples

Examples for automating Google Calendar with VYOM.

## Setup

```python
tools = {
    "calendar": ToolSpec(
        name="calendar",
        description="Google Calendar operations",
        permission=ToolPermission.NETWORK,
        input_schema={"type": "object", "properties": {"calendar_id": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
]
```

## List Calendars

```python
graph = Graph(steps=[
    Step(id="list", tool="calendar", input={"action": "list_calendars", "params": {}}),
    Step(id="filter", tool="transform", needs=["list"],
         input={"script": "return {calendars: list.filter(c => c.accessRole === 'owner' || c.accessRole === 'writer')}"}),
    Step(id="display", tool="transform", needs=["filter"],
         input={"script": "return {summary: calendars.map(c => `${c.summary} (${c.id})`).join('\\n')}"}),
])
```

## Event Management

### Create Event
```python
graph = Graph(steps=[
    Step(id="create", tool="calendar", 
         input={"action": "create_event", "params": {
             "summary": "Team Meeting",
             "description": "Weekly sync",
             "start": "2024-01-15T10:00:00",
             "end": "2024-01-15T11:00:00",
             "start_timezone": "America/New_York",
             "end_timezone": "America/New_York",
             "attendees": ["alice@example.com", "bob@example.com"],
             "location": "Conference Room A",
             "reminders": [
                 {"method": "email", "minutes": 1440},
                 {"method": "popup", "minutes": 30}
             ],
             "color_id": "1"
         }}),
])
```

### Update Event
```python
graph = Graph(steps=[
    Step(id="update", tool="calendar",
         input={"action": "update_event", "params": {
             "calendar_id": "primary",
             "event_id": "event_id_here",
             "summary": "Updated Meeting Title",
             "start": "2024-01-15T10:30:00",
             "end": "2024-01-15T11:30:00",
             "location": "New Location"
         }}),
])
```

### Delete Event
```python
graph = Graph(steps=[
    Step(id="delete", tool="calendar",
         input={"action": "delete_event", "params": {
             "calendar_id": "primary",
             "event_id": "event_id_here",
             "send_updates": "all"
         }}),
])
```

### Move Event
```python
graph = Graph(steps=[
    Step(id="move", tool="calendar",
         input={"action": "move_event", "params": {
             "calendar_id": "primary",
             "event_id": "event_id",
             "destination_calendar_id": "other_calendar_id"
         }}),
])
```

## Free/Busy Queries

```python
graph = Graph(steps=[
    Step(id="freebusy", tool="calendar",
         input={"action": "freebusy_query", "params": {
             "time_min": "2024-01-15T09:00:00Z",
             "time_max": "2024-01-15T17:00:00Z",
             "items": [
                 {"id": "primary"},
                 {"id": "user@example.com"}
             ],
             "time_zone": "America/New_York"
         }}),
    Step(id="analyze", tool="transform", needs=["freebusy"],
         input={"script": "return {busy_slots: freebusy.calendars.primary.busy}"}),
])
```

## Recurring Events

```python
graph = Graph(steps=[
    Step(id="create_recurring", tool="calendar",
         input={"action": "create_event", "params": {
             "summary": "Weekly Team Sync",
             "start": "2024-01-15T10:00:00",
             "end": "2024-01-15T11:00:00",
             "recurrence": ["RRULE:FREQ=WEEKLY;BYDAY=MO,WE;UNTIL=20241231"],
             "attendees": ["team@company.com"]
         }}),
])
```

### Recurrence Rules
```python
# Weekly on Monday and Wednesday
"RRULE:FREQ=WEEKLY;BYDAY=MO,WE"

# Monthly on first Friday
"RRULE:FREQ=MONTHLY;BYDAY=1FR"

# Yearly on December 25
"RRULE:FREQ=YEARLY;BYMONTH=12;BYMONTHDAY=25"

# Daily for 10 occurrences
"RRULE:FREQ=DAILY;COUNT=10"

# Every weekday
"RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"
```

## Reminders

```python
reminders = [
    {"method": "email", "minutes": 1440},  # 1 day before
    {"method": "popup", "minutes": 30},    # 30 min before
    {"method": "email", "minutes": 60},    # 1 hour before
]

# Use in create_event
reminders = [
    {"method": "email", "minutes": 1440},
    {"method": "popup", "minutes": 30}
]
```

## Attendees

```python
attendees = [
    "user1@example.com",
    {"email": "user2@example.com", "optional": True},
    {"email": "user3@example.com", "responseStatus": "tentative"}
]

# In create_event
"attendees": ["user1@example.com", "user2@example.com"]
```

## Free/Busy Queries

```python
graph = Graph(steps=[
    Step(id="freebusy", tool="calendar",
         input={"action": "freebusy_query", "params": {
             "time_min": "2024-01-15T09:00:00Z",
             "time_max": "2024-01-15T17:00:00Z",
             "items": [{"id": "primary"}, {"id": "user@example.com"}],
             "time_zone": "America/New_York"
         }}),
    Step(id="analyze", tool="transform", needs=["freebusy"],
         input={"script": "return {busy_slots: freebusy.calendars.primary.busy}"}),
])
```

## Calendar ACL (Access Control)

```python
graph = Graph(steps=[
    Step(id="list_acls", tool="calendar",
         input={"action": "list_acls", "params": {"calendar_id": "primary"}}),
    Step(id="add_acl", tool="calendar",
         input={"action": "insert_acl", "params": {
             "calendar_id": "primary",
             "scope_type": "user",
             "scope_value": "user@example.com",
             "role": "writer"  # none, freeBusyReader, reader, writer, owner
         }}),
    Step(id="delete_acl", tool="calendar",
         input={"action": "delete_acl", "params": {
             "calendar_id": "primary",
             "rule_id": "rule_id"
         }}),
])
```

## Watch for Changes

```python
graph = Graph(steps=[
    Step(id="watch", tool="calendar",
         input={"action": "watch_events", "params": {
             "calendar_id": "primary",
             "webhook_url": "https://your-domain.com/webhook/calendar",
             "channel_id": "vyom-calendar-123",
             "ttl_seconds": 86400
         }}),
    Step(id="stop_watch", tool="calendar",
         input={"action": "stop_watch", "params": {
             "channel_id": "vyom-calendar-123",
             "resource_id": "resource_id_from_watch"
         }}),
])
```

## Event Recurrence Examples

```python
# Daily for 10 days
recurrence = ["RRULE:FREQ=DAILY;COUNT=10"]

# Weekly on Mon/Wed/Fri
recurrence = ["RRULE:FREQ=WEEKLY;BYDAY=MO,WE,FR"]

# Monthly on last Friday
recurrence = ["RRULE:FREQ=MONTHLY;BYDAY=-1FR"]

# Yearly on specific date
recurrence = ["RRULE:FREQ=YEARLY;BYMONTH=12;BYMONTHDAY=25"]

# Every 2 weeks on Tuesday
recurrence = ["RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=TU"]
```

## Attachments

```python
# Note: Attachments require upload to Drive first
attachments = [
    {"fileId": "drive_file_id", "title": "Agenda.pdf"},
    {"fileId": "drive_file_id_2", "title": "Notes.docx"}
]

# In create_event
"attachments": attachments
```

## Conference Calls

```python
# Google Meet automatically added
"conferenceData": {
    "createRequest": {
        "requestId": "unique-request-id",
        "conferenceSolutionKey": {"type": "hangoutsMeet"}
    }
}
```

## Time Zones

```python
# Always specify timezone for events
start_timezone = "America/New_York"
end_timezone = "America/Los_Angeles"

# Or use UTC
start = "2024-01-15T15:00:00Z"  # UTC
```

## Batch Operations

```python
# Create multiple events
events = [
    {"summary": f"Meeting {i}", "start": f"2024-01-{i:02d}T10:00:00", "end": f"2024-01-{i:02d}T11:00:00"}
    for i in range(1, 6)
]

graph = Graph(steps=[
    Step(id="create_batch", tool="calendar",
         input={"action": "batch_create", "params": {"events": events}}),
])
```

## Error Handling

```python
graph = Graph(steps=[
    Step(id="create", tool="calendar",
         input={"action": "create_event", "params": {...}}),
    Step(id="handle_error", tool="transform", needs=["create"],
         input={"script": """
             if (!create.success) {
                 if (create.error.includes('401')) return {action: 'reauth'};
                 if (create.error.includes('quota')) return {action: 'wait', delay: 60000};
                 return {action: 'retry', delay: 5000};
             }
             return {action: 'continue'};
         """}),
    Step(id="retry", tool="calendar", needs=["handle_error"],
         condition="{{handle_error.action === 'retry'}}",
         input={"action": "create_event", "params": {...}}),
])
```