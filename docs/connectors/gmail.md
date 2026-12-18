# Gmail Connector

OAuth2 authenticated Gmail API connector for reading, sending, and managing emails.

## Configuration

```python
from connectors import GmailConnector, GmailConfig

config = GmailConfig(
    credentials_file="credentials.json",
    token_file="token_gmail.json",
    scopes=[
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/gmail.send",
        "https://www.googleapis.com/auth/gmail.modify",
        "https://www.googleapis.com/auth/gmail.labels",
    ]
)

connector = GmailConnector(config)
await connector.initialize()
```

## Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create project or select existing
3. Enable **Gmail API**
4. Create OAuth 2.0 credentials (Desktop app)
5. Download as `credentials.json`
6. Run once to authorize: `python -m apps.api.main`
6. Token saved to `token_gmail.json`

## Tool Actions

### List Messages
```python
result = await tool.execute({
    "action": "list_messages",
    "params": {
        "query": "from:github.com is:unread",
        "max_results": 100,
        "label_ids": ["INBOX"]
    }
})
```

### Get Message
```python
result = await tool.execute({
    "action": "get_message",
    "params": {"message_id": "18f9c2d3e4f5"}
})
```

### Send Message
```python
result = await tool.execute({
    "action": "send_message",
    "params": {
        "to": "recipient@example.com",
        "subject": "Hello from VYOM",
        "body": "Plain text body",
        "html_body": "<b>HTML</b> body with <a href='...'>links</a>",
        "cc": ["cc@example.com"],
        "bcc": ["bcc@example.com"],
        "attachments": [
            {"filename": "report.pdf", "content": "base64...", "mime_type": "application/pdf"}
        ]
    }
})
```

### Delete Message
```python
result = await tool.execute({
    "action": "delete_message",
    "params": {"message_id": "..."}
})
```

### Modify Labels
```python
result = await tool.execute({
    "action": "modify_labels",
    "params": {
        "message_id": "18f9c2d3e4f5",
        "add_labels": ["IMPORTANT", "STARRED"],
        "remove_labels": ["UNREAD"]
    }
})
```

### List Labels
```python
result = await tool.execute({
    "action": "list_labels",
    "params": {}
})
```

### Create Label
```python
result = await tool.execute({
    "action": "create_label",
    "params": {
        "name": "VYOM/Automated",
        "label_list_visibility": "labelShow",
        "message_list_visibility": "show"
    }
})
```

## Search Syntax

Gmail search query syntax:
```
from:user@example.com          # From specific sender
to:user@example.com            # To specific recipient
subject:"meeting"              # Subject contains
has:attachment                 # Has attachments
is:unread                      # Unread messages
is:starred                     # Starred messages
label:important                # Has label
before:2024/01/01              # Before date
after:2024/01/01               # After date
older_than:7d                  # Older than 7 days
newer_than:1d                  # Newer than 1 day
larger:10M                     # Larger than 10MB
```

## Configuration

```python
config = GmailConfig(
    credentials_file="credentials.json",
    token_file="token_gmail.json",
    scopes=[
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/gmail.send",
        "https://www.googleapis.com/auth/gmail.modify",
        "https://www.googleapis.com/auth/gmail.labels",
    ]
)
```

## Connector Spec

```python
GMAIL_CONNECTOR_SPEC = ConnectorSpec(
    name="gmail",
    description="Gmail API connector with OAuth2 authentication",
    type="oauth",
    config_schema={
        "type": "object",
        "properties": {
            "credentials_file": {"type": "string", "default": "credentials.json"},
            "token_file": {"type": "string", "default": "token_gmail.json"},
            "scopes": {
                "type": "array",
                "items": {"type": "string"},
                "default": [
                    "https://www.googleapis.com/auth/gmail.readonly",
                    "https://www.googleapis.com/auth/gmail.send",
                    "https://www.googleapis.com/auth/gmail.modify",
                    "https://www.googleapis.com/auth/gmail.labels",
                ],
            },
        },
        "required": ["credentials_file"],
    },
    capabilities=["read", "send", "modify", "labels"],
    rate_limits={"requests_per_minute": 250},
    auth_config={"type": "oauth2", "scopes": [...]},
)
```

## Error Handling

```python
try:
    result = await tool.execute({"action": "send_message", "params": {...}})
    if not result.success:
        if "quota" in result.error.lower():
            # Handle rate limit
            await asyncio.sleep(60)
        elif "auth" in result.error.lower():
            # Re-authenticate
            await connector.initialize()
except Exception as e:
    logger.error(f"Gmail error: {e}")
```

## Rate Limits

- **Read operations**: 250 requests/minute
- **Send operations**: 100 requests/minute
- **Batch operations**: 1000/day quota

Monitor via `X-RateLimit-Remaining` header in responses.