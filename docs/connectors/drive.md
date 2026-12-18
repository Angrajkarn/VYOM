# Google Drive Connector

OAuth2 authenticated Google Drive API connector for file management, permissions, and search.

## Configuration

```python
from connectors import DriveConnector, DriveConfig

config = DriveConfig(
    credentials_file="credentials.json",
    token_file="token_drive.json",
    scopes=[
        "https://www.googleapis.com/auth/drive.file",
        "https://www.googleapis.com/auth/drive.readonly",
        "https://www.googleapis.com/auth/drive.metadata.readonly",
        "https://www.googleapis.com/auth/drive.metadata",
    ]
)

connector = DriveConnector(config)
await connector.initialize()
```

## Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create project or select existing
3. Enable **Google Drive API**
3. Create OAuth 2.0 credentials (Desktop app)
4. Download as `credentials.json`
4. Run once to authorize: `python -m apps.api.main`
5. Token saved to `token_drive.json`

## Tool Actions

### List Files
```python
result = await tool.execute({
    "action": "list_files",
    "params": {
        "query": "name contains 'report' and mimeType='application/pdf'",
        "page_size": 100,
        "fields": "nextPageToken, files(id, name, mimeType, size, modifiedTime, parents, webViewLink)",
        "order_by": "modifiedTime desc"
    }
})
```

### Get File
```python
result = await tool.execute({
    "action": "get_file",
    "params": {"file_id": "1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms"}
})
```

### Create File
```python
result = await tool.execute({
    "action": "create_file",
    "params": {
        "name": "report.pdf",
        "mime_type": "application/pdf",
        "parents": ["folder_id_1", "folder_id_2"],
        "content": "base64_encoded_content",
        "description": "Monthly report"
    }
})
```

### Update File
```python
result = await tool.execute({
    "action": "update_file",
    "params": {
        "file_id": "file_id",
        "content": "new_content_bytes",
        "mime_type": "text/plain",
        "add_parents": ["new_folder_id"],
        "remove_parents": ["old_folder_id"]
    }
})
```

### Delete File
```python
result = await tool.execute({
    "action": "delete_file",
    "params": {"file_id": "file_id"}
})
```

### Copy File
```python
result = await tool.execute({
    "action": "copy_file",
    "params": {
        "file_id": "source_file_id",
        "name": "copy_name.pdf",
        "parents": ["target_folder_id"]
    }
})
```

### Folder Operations

#### Create Folder
```python
result = await tool.execute({
    "action": "create_folder",
    "params": {
        "name": "Project Files",
        "parents": ["parent_folder_id"]
    }
})
```

#### List Folder Contents
```python
result = await tool.execute({
    "action": "list_folder",
    "params": {"folder_id": "folder_id", "page_size": 100}
})
```

### Permission Operations

#### Add Permission
```python
result = await tool.execute({
    "action": "add_permission",
    "params": {
        "file_id": "file_id",
        "role": "reader",        # reader, writer, commenter, owner
        "type": "user",          # user, group, domain, anyone
        "email_address": "user@example.com",
        "domain": "example.com",  # For type=domain
        "allow_file_discovery": True
    }
})
```

#### List Permissions
```python
result = await tool.execute({
    "action": "list_permissions",
    "params": {"file_id": "file_id"}
})
```

#### Remove Permission
```python
result = await tool.execute({
    "action": "remove_permission",
    "params": {"file_id": "file_id", "permission_id": "permission_id"}
})
```

### Download Operations
```python
# Download file content
result = await tool.execute({
    "action": "download_file",
    "params": {
        "file_id": "file_id",
        "mime_type": "application/pdf"  # Optional: for export
    }
})
```

### Upload Local File
```python
result = await tool.execute({
    "action": "upload_file",
    "params": {
        "file_path": "/local/path/report.pdf",
        "name": "report.pdf",
        "mime_type": "application/pdf",
        "parents": ["folder_id"]
    }
})
```

### Search Files
```python
result = await tool.execute({
    "action": "search_files",
    "params": {
        "query": "name contains 'report' and mimeType='application/pdf'",
        "page_size": 50
    }
})
```

## Configuration

```python
config = DriveConfig(
    credentials_file="credentials.json",
    token_file="token_drive.json",
    scopes=[
        "https://www.googleapis.com/auth/drive.file",
        "https://www.googleapis.com/auth/drive.readonly",
        "https://www.googleapis.com/auth/drive.metadata.readonly",
        "https://www.googleapis.com/auth/drive.metadata",
    ]
)

connector = DriveConnector(config)
await connector.initialize()
```

## Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create project or select existing
3. Enable **Google Drive API**
4. Create OAuth 2.0 credentials (Desktop app)
4. Download as `credentials.json`
4. Run once to authorize: `python -m apps.api.main`
5. Token saved to `token_drive.json`

## Connector Spec

```python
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
                    "https://www.googleapis.com/auth/drive.metadata.readonly",
                    "https://www.googleapis.com/auth/drive.metadata",
                ],
            },
        },
        "required": ["credentials_file"],
    },
    capabilities=["files", "folders", "permissions", "search", "upload", "download"],
    rate_limits={"requests_per_minute": 1000},
    auth_config={"type": "oauth2", "scopes": [...]},
)
```

## Query Syntax

Common query patterns:
```
name contains 'report'              # Name contains
mimeType='application/pdf'          # Exact mime type
'folder_id' in parents              # In folder
trashed = false                     # Not trashed
modifiedTime > '2024-01-01T00:00:00'  # Modified after
size > 1000000                      # Larger than 1MB
```

## Error Handling

```python
try:
    result = await tool.execute({"action": "create_file", "params": {...}})
    if not result.success:
        if "quota" in result.error.lower():
            await asyncio.sleep(60)  # Rate limit
        elif "not found" in result.error.lower():
            # Handle missing file
except Exception as e:
    logger.error(f"Drive error: {e}")
```

## Rate Limits

- **Queries**: 1000 requests/100 seconds/user
- **Uploads**: 1200 insertions/minute
- **Downloads**: Unlimited (with reasonable use)

Monitor via `X-RateLimit-Remaining` header.