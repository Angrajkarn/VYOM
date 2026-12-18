# Creating Connectors

Guide to developing connector plugins for VYOM to integrate with external services.

## Overview

Connectors provide standardized interfaces to external services (APIs, databases, SaaS platforms). Each connector:
- Handles authentication (OAuth2, API keys, etc.)
- Provides typed actions
- Handles rate limiting and retries
- Manages connection lifecycle

## Connector Structure

```python
from packages.plugin_sdk.base import BaseConnector, ToolResult
from typing import Dict, Any, List, Optional

class MyConnector(BaseConnector):
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.client = None
    
    @property
    def name(self) -> str:
        return "myapi"
    
    @property
    def description(self) -> str:
        return "Integration with MyAPI service"
    
    @property
    def connector_type(self) -> str:
        return "api_key"  # oauth, api_key, basic_auth, custom
    
    @property
    def capabilities(self) -> List[str]:
        return ["read", "write", "search", "webhook"]
    
    @property
    def rate_limits(self) -> Dict[str, int]:
        return {"requests_per_minute": 60}
    
    @property
    def auth_config(self) -> Dict[str, Any]:
        return {
            "type": "bearer_token",
            "header_name": "Authorization",
            "prefix": "Bearer"
        }
    
    async def initialize(self):
        """Initialize HTTP client and validate config."""
        import httpx
        self.client = httpx.AsyncClient(
            base_url=self.config.get("base_url", "https://api.example.com"),
            headers=self._build_headers(),
            timeout=httpx.Timeout(30.0),
        )
    
    def _build_headers(self) -> Dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if self.config.get("api_key"):
            headers["Authorization"] = f"Bearer {self.config['api_key']}"
        return headers
    
    async def connect(self) -> bool:
        """Establish and verify connection."""
        try:
            resp = await self.client.get("/health")
            return resp.status_code == 200
        except Exception:
            return False
    
    async def disconnect(self):
        """Clean up connections."""
        if self.client:
            await self.client.aclose()
    
    async def execute(self, action: str, params: Dict[str, Any]) -> ToolResult:
        """Execute a connector action."""
        try:
            if action == "get_resource":
                return await self._get_resource(params)
            elif action == "create_resource":
                return await self._create_resource(params)
            elif action == "update_resource":
                return await self._update_resource(params)
            elif action == "delete_resource":
                return await self._delete_resource(params)
            elif action == "search":
                return await self._search(params)
            return ToolResult(success=False, error=f"Unknown action: {action}")
        except Exception as e:
            return ToolResult(success=False, error=str(e))
    
    async def health_check(self) -> bool:
        """Check if connector is healthy."""
        try:
            return await self.connect()
        except Exception:
            return False
    
    # Action implementations
    async def _get_resource(self, params: Dict) -> ToolResult:
        resource_id = params["id"]
        resp = await self.client.get(f"/resources/{resource_id}")
        return ToolResult(success=True, output=resp.json())
    
    async def _create_resource(self, params: Dict) -> ToolResult:
        data = params["data"]
        resp = await self.client.post("/resources", json=data)
        return ToolResult(success=True, output=resp.json())
    
    async def _search(self, params: Dict) -> ToolResult:
        query = params["query"]
        filters = params.get("filters", {})
        resp = await self.client.get("/search", params={"q": query, **filters})
        return ToolResult(success=True, output=resp.json())
    
    async def shutdown(self):
        await self.disconnect()
```

## Connector Manifest

```json
{
  "connectors": [
    {
      "name": "myapi",
      "description": "Integration with MyAPI service",
      "type": "api_key",
      "config_schema": {
        "type": "object",
        "properties": {
          "api_key": {"type": "string", "description": "API key from MyAPI dashboard"},
          "base_url": {"type": "string", "default": "https://api.example.com/v1"},
          "timeout": {"type": "integer", "default": 30}
        },
        "required": ["api_key"]
      },
      "capabilities": ["read", "write", "search"],
      "rate_limits": {"requests_per_minute": 60},
      "auth_config": {
        "type": "bearer_token",
        "header_name": "Authorization",
        "prefix": "Bearer"
      }
    }
  ]
}
```

## Connector Spec

```python
from packages.plugin_sdk.manifest import ConnectorSpec

CONNECTOR_SPEC = ConnectorSpec(
    name="myapi",
    description="MyAPI integration for resource management",
    type="api_key",
    config_schema={
        "type": "object",
        "properties": {
            "api_key": {"type": "string", "format": "password"},
            "base_url": {"type": "string", "default": "https://api.example.com/v1"},
            "timeout": {"type": "integer", "default": 30, "minimum": 5, "maximum": 300}
        },
        "required": ["api_key"]
    },
    capabilities=["read", "write", "search"],
    rate_limits={"requests_per_minute": 60, "requests_per_hour": 1000},
    auth_config={
        "type": "bearer_token",
        "header_name": "Authorization",
        "prefix": "Bearer"
    }
)
```

## Authentication Types

### API Key
```python
auth_config = {
    "type": "api_key",
    "header_name": "X-API-Key",
    "prefix": ""  # or "ApiKey "
}
```

### OAuth2
```python
auth_config = {
    "type": "oauth2",
    "authorization_url": "https://auth.example.com/oauth/authorize",
    "token_url": "https://auth.example.com/oauth/token",
    "scopes": ["read", "write"],
    "refresh_threshold_seconds": 300
}
```

### Basic Auth
```python
auth_config = {
    "type": "basic_auth",
    "username_field": "username",
    "password_field": "password"
}
```

### Custom Auth
```python
auth_config = {
    "type": "custom",
    "handler": "my_plugin.auth.CustomAuthHandler"
}
```

## Rate Limiting

```python
class MyConnector(BaseConnector):
    # Declare limits
    @property
    def rate_limits(self) -> Dict[str, int]:
        return {
            "requests_per_minute": 60,
            "requests_per_hour": 1000,
            "requests_per_day": 10000
        }
    
    async def execute(self, action: str, params: Dict) -> ToolResult:
        # Built-in rate limiting via base class
        await self._check_rate_limit()
        return await self._execute(action, params)
    
    async def _check_rate_limit(self):
        # Implements token bucket algorithm
        # Raises RateLimitExceeded if exceeded
        pass
```

## Pagination Handling

```python
async def _paginate(self, path: str, params: Dict) -> List[Dict]:
    all_results = []
    page = 1
    while True:
        params["page"] = page
        params["per_page"] = 100
        resp = await self.client.get(path, params=params)
        data = resp.json()
        results = data.get("items", data)
        if not results:
            break
        all_results.extend(results)
        if len(results) < 100:
            break
        page += 1
    return all_results
```

## Error Handling

```python
async def execute(self, action: str, params: Dict) -> ToolResult:
    try:
        return await self._execute(action, params)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 429:
            # Rate limited - retry after
            retry_after = int(e.response.headers.get("Retry-After", 60))
            return ToolResult(
                success=False,
                error=f"Rate limited, retry after {retry_after}s",
                metadata={"retry_after": retry_after, "retryable": True}
            )
        elif e.response.status_code == 401:
            # Token expired - try refresh
            await self._refresh_token()
            return await self.execute(action, params)
        return ToolResult(success=False, error=f"HTTP {e.response.status_code}: {e.response.text}")
    except httpx.TimeoutException:
        return ToolResult(success=False, error="Request timeout", metadata={"retryable": True})
    except httpx.NetworkError as e:
        return ToolResult(success=False, error=f"Network error: {e}", metadata={"retryable": True})
    except Exception as e:
        return ToolResult(success=False, error=f"Unexpected error: {e}")
```

## OAuth2 Implementation

```python
class OAuth2Connector(BaseConnector):
    def __init__(self, config):
        super().__init__(config)
        self.token_data = None
    
    async def _ensure_token(self):
        if not self.token_data or self._is_token_expired():
            await self._refresh_token()
    
    async def _refresh_token(self):
        data = {
            "grant_type": "refresh_token",
            "refresh_token": self.token_data["refresh_token"],
            "client_id": self.config["client_id"],
            "client_secret": self.config["client_secret"],
        }
        resp = await self.client.post(self.config["token_url"], data=data)
        self.token_data = resp.json()
        self.token_data["expires_at"] = time.time() + self.token_data["expires_in"]
    
    def _build_headers(self) -> Dict[str, str]:
        self._ensure_token()
        return {"Authorization": f"Bearer {self.token_data['access_token']}"}
```

## Webhook Support

```python
class WebhookConnector(BaseConnector):
    async def register_webhook(self, url: str, events: List[str]) -> ToolResult:
        resp = await self.client.post("/webhooks", json={
            "url": url,
            "events": events,
            "secret": self.config.get("webhook_secret")
        })
        return ToolResult(success=True, output=resp.json())
    
    async def verify_webhook(self, payload: bytes, signature: str) -> bool:
        # Verify HMAC signature
        expected = hmac.new(
            self.config["webhook_secret"].encode(),
            payload,
            hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature)
```

## Testing Connectors

```python
@pytest.fixture
async def connector():
    conn = MyConnector({"api_key": "test-key"})
    await conn.initialize()
    yield conn
    await conn.shutdown()

@pytest.mark.asyncio
async def test_get_resource(connector):
    with patch.object(connector.client, "get") as mock_get:
        mock_get.return_value.json.return_value = {"id": "1", "name": "Test"}
        mock_get.return_value.status_code = 200
        
        result = await connector.execute("get_resource", {"id": "1"})
        assert result.success
        assert result.output["id"] == "1"

@pytest.mark.asyncio
async def test_rate_limiting(connector):
    # Test rate limit handling
    with patch.object(connector, "_check_rate_limit", side_effect=RateLimitExceeded):
        result = await connector.execute("get_resource", {"id": "1"})
        assert not result.success
        assert result.metadata.get("retryable")
```

## Publishing Connectors

1. Package as Python package
2. Include manifest.json with connector spec
3. Publish to PyPI or private registry
4. Users install via `pip install vyom-connector-myservice`
5. Auto-discovered by VYOM registry