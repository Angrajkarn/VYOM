# Connectors Overview

VYOM includes pre-built connectors for popular services, enabling seamless integration with external systems.

## Available Connectors

| Connector | Auth Type | Capabilities | Rate Limits |
|-----------|-----------|--------------|-------------|
| [Gmail](gmail.md) | OAuth2 | Read, send, search, labels | 250/min |
| [GitHub](github.md) | Bearer Token | Repos, Issues, PRs, Actions | 5000/hr |
| [Google Drive](drive.md) | OAuth2 | Files, folders, permissions | 1000/min |
| [Google Calendar](calendar.md) | OAuth2 | Events, calendars, freebusy | 500/min |

## Quick Start

```python
from connectors import create_connector

# Create and initialize
connector = await create_connector("gmail", {
    "credentials_file": "./credentials.json",
    "token_file": "./token_gmail.json",
})

# Use as tool
tool = GmailToolConnector(connector)
result = await tool.execute({
    "action": "list_messages",
    "params": {"query": "from:github.com", "max_results": 10}
})
```

## Connector Interface

All connectors implement a standard interface:

```python
class BaseConnector:
    async def initialize(self) -> bool:
        """Initialize connection and authentication."""
    
    async def close(self):
        """Clean up resources."""
    
    async def execute(self, action: str, params: dict) -> ToolResult:
        """Execute a connector action."""
```

## Configuration

### Environment Variables
```bash
# Gmail
GMAIL_CREDENTIALS_FILE=./credentials.json
GMAIL_TOKEN_FILE=./token_gmail.json

# GitHub
GITHUB_TOKEN=ghp_your-token

# Google Drive
DRIVE_CREDENTIALS_FILE=./credentials.json
DRIVE_TOKEN_FILE=./token_drive.json

# Google Calendar
CALENDAR_CREDENTIALS_FILE=./credentials.json
CALENDAR_TOKEN_FILE=./token_calendar.json
```

### OAuth2 Setup (Google Services)
1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create project or select existing
3. Enable APIs: Gmail API, Drive API, Calendar API
4. Create OAuth 2.0 credentials (Desktop app)
4. Download `credentials.json` to project root
5. Run once to authorize: `python -m apps.api.main`
5. Tokens saved to `token_*.json`

## Using as Tools

Each connector provides a `ToolConnector` wrapper for the agent:

```python
from connectors.gmail import GmailToolConnector
from connectors.github import GitHubToolConnector

gmail_tool = GmailToolConnector(gmail_connector)
github_tool = GitHubToolConnector(github_connector)

# Register with agent
agent.register_tool(gmail_tool)
agent.register_tool(github_tool)
```

## Tool Actions

### Gmail
```python
# List messages
{"action": "list_messages", "params": {"query": "from:github.com", "max_results": 10}}

# Get message
{"action": "get_message", "params": {"message_id": "..."}}

# Send message
{"action": "send_message", "params": {
    "to": "user@example.com",
    "subject": "Hello",
    "body": "Body text",
    "html_body": "<b>HTML</b> body"
}}

# Labels
{"action": "list_labels", "params": {}}
{"action": "modify_labels", "params": {"message_id": "...", "add_labels": ["INBOX"], "remove_labels": ["UNREAD"]}}
```

### GitHub
```python
# Repositories
{"action": "get_repo", "params": {"owner": "octocat", "repo": "Hello-World"}}
{"action": "list_repos", "params": {"owner": "octocat", "type": "all"}}
{"action": "create_repo", "params": {"name": "new-repo", "private": true}}

# Files
{"action": "get_file", "params": {"owner": "...", "repo": "...", "path": "README.md"}}
{"action": "create_or_update_file", "params": {"owner": "...", "repo": "...", "path": "file.txt", "content": "content", "message": "Add file"}}

# Issues
{"action": "list_issues", "params": {"owner": "...", "repo": "...", "state": "open"}}
{"action": "create_issue", "params": {"owner": "...", "repo": "...", "title": "Bug", "body": "Details"}}

# Pull Requests
{"action": "list_pulls", "params": {"owner": "...", "repo": "...", "state": "open"}}
{"action": "create_pull", "params": {"title": "PR", "head": "feature", "base": "main"}}
{"action": "merge_pull", "params": {"owner": "...", "repo": "...", "pull_number": 1, "merge_method": "squash"}}

# Actions
{"action": "run_workflow", "params": {"workflow_id": "ci.yml", "ref": "main", "inputs": {"env": "prod"}}}
```

### Google Drive
```python
# Files
{"action": "list_files", "params": {"query": "name contains 'report'", "page_size": 50}}
{"action": "get_file", "params": {"file_id": "..."}}
{"action": "create_file", "params": {"name": "report.pdf", "mime_type": "application/pdf", "content": "base64..."}}
{"action": "update_file", "params": {"file_id": "...", "content": "new content"}}
{"action": "delete_file", "params": {"file_id": "..."}}
{"action": "copy_file", "params": {"file_id": "...", "name": "copy.pdf"}}

# Folders
{"action": "create_folder", "params": {"name": "Reports", "parents": ["folder_id"]}}
{"action": "list_folder", "params": {"folder_id": "..."}}

# Permissions
{"action": "add_permission", "params": {"file_id": "...", "role": "reader", "type": "anyone"}}
{"action": "list_permissions", "params": {"file_id": "..."}}
{"action": "remove_permission", "params": {"file_id": "...", "permission_id": "..."}}

# Download/Upload
{"action": "download_file", "params": {"file_id": "..."}}
{"action": "upload_file", "params": {"file_path": "/local/file.pdf", "name": "remote.pdf"}}
```

### Google Calendar
```python
# Calendars
{"action": "list_calendars", "params": {}}
{"action": "create_calendar", "params": {"summary": "Team Calendar", "time_zone": "America/New_York"}}

# Events
{"action": "list_events", "params": {"calendar_id": "primary", "time_min": "2024-01-01T00:00:00Z"}}
{"action": "create_event", "params": {
    "summary": "Meeting",
    "start": "2024-01-15T10:00:00",
    "end": "2024-01-15T11:00:00",
    "attendees": ["user@example.com"]
}}
{"action": "update_event", "params": {"calendar_id": "primary", "event_id": "...", "summary": "Updated"}}
{"action": "delete_event", "params": {"calendar_id": "primary", "event_id": "..."}}

# Free/Busy
{"action": "freebusy_query", "params": {
    "time_min": "2024-01-15T09:00:00Z",
    "time_max": "2024-01-15T17:00:00Z",
    "items": [{"id": "primary"}, {"id": "user@example.com"}]
}}

# ACL
{"action": "insert_acl", "params": {"calendar_id": "primary", "scope_type": "user", "scope_value": "user@example.com", "role": "reader"}}
```

## Error Handling

```python
try:
    result = await tool.execute({"action": "send_message", "params": {...}})
    if not result.success:
        logger.error(f"Failed: {result.error}")
        # Handle retry, fallback, etc.
except Exception as e:
    logger.error(f"Connector error: {e}")
```

## Testing Connectors

```python
# Unit test
async def test_gmail_connector():
    connector = GmailConnector(GmailConfig())
    await connector.initialize()
    
    result = await connector.list_messages(query="is:unread", max_results=5)
    assert len(result) <= 5
    
    await connector.close()

# Mock for testing
from unittest.mock import AsyncMock
mock_connector = AsyncMock()
mock_connector.list_messages.return_value = [{"id": "1", "subject": "Test"}]
```

## Best Practices

1. **Initialize once** - Reuse connector instances
2. **Handle rate limits** - Implement exponential backoff
3. **Handle token refresh** - Tokens auto-refresh on 401
4. **Batch operations** - Use batch APIs where available
5. **Monitor quotas** - Track API usage