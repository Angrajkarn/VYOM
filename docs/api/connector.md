# Connector API Reference

Complete reference for VYOM connector framework.

## BaseConnector

Abstract base class for all connectors.

```python
from packages.plugin_sdk.base import BaseConnector
from packages.plugin_sdk.manifest import ConnectorSpec, Permission

class MyConnector(BaseConnector):
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.client = None
    
    @property
    def name(self) -> str:
        return "my_connector"
    
    @property
    def description(self) -> str:
        return "Description of connector"
    
    @property
    def connector_type(self) -> str:
        return "api_key"  # oauth, api_key, basic_auth, custom
    
    @property
    def capabilities(self) -> List[str]:
        return ["read", "write", "search"]
    
    @property
    def rate_limits(self) -> Dict[str, int]:
        return {"requests_per_minute": 60}
    
    async def initialize(self):
        """Initialize connection and authenticate."""
        self.client = httpx.AsyncClient(
            base_url=self.config.get("base_url"),
            headers=self._build_headers(),
            timeout=30.0,
        )
        return await self.connect()
    
    def _build_headers(self) -> Dict[str, str]:
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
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
        """Close connections."""
        if self.client:
            await self.client.aclose()
    
    @abstractmethod
    async def execute(self, action: str, params: Dict[str, Any]) -> ToolResult:
        """Execute connector action."""
        pass
    
    async def health_check(self) -> bool:
        """Check connector health."""
        return await self.connect()
    
    async def shutdown(self):
        await self.disconnect()
```

## ToolResult

```python
@dataclass
class ToolResult:
    success: bool
    output: Any = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    duration_ms: float = 0
```

## ConnectorSpec

```python
@dataclass
class ConnectorSpec:
    name: str
    description: str
    type: Literal["oauth", "api_key", "basic_auth", "custom"]
    config_schema: Dict[str, Any]
    capabilities: List[str] = field(default_factory=list)
    rate_limits: Dict[str, int] = field(default_factory=dict)
    auth_config: Dict[str, Any] = field(default_factory=dict)
```

## Connector Registry

```python
from connectors import get_connector_spec, get_connector_classes, list_connectors, create_connector

# Get spec
spec = get_connector_spec("gmail")

# Get classes
connector_class, tool_class = get_connector_classes("github")

# List all
connectors = list_connectors()

# Create instance
connector = await create_connector("gmail", config)
```

## Built-in Connectors

| Name | Type | Auth | Capabilities |
|------|------|------|--------------|
| gmail | oauth | OAuth2 | read, send, labels, search |
| github | api_key | Bearer token | repos, issues, pulls, actions |
| drive | oauth | OAuth2 | files, folders, permissions, search |
| calendar | oauth | OAuth2 | calendars, events, freebusy, acl |

## Creating Custom Connectors

### Basic Structure

```python
# my_connector.py
from packages.plugin_sdk.base import BaseConnector, ToolResult
from typing import Dict, Any, List, Optional
import httpx

class MyAPIConnector(BaseConnector):
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.client: Optional[httpx.AsyncClient] = None
    
    @property
    def name(self) -> str:
        return "myapi"
    
    @property
    def description(self) -> str:
        return "My Custom API Connector"
    
    @property
    def connector_type(self) -> str:
        return "api_key"
    
    @property
    def capabilities(self) -> List[str]:
        return ["read", "write", "search"]
    
    @property
    def rate_limits(self) -> Dict[str, int]:
        return {"requests_per_minute": 60}
    
    async def initialize(self):
        self.client = httpx.AsyncClient(
            base_url=self.config.get("base_url", "https://api.example.com"),
            headers=self._build_headers(),
            timeout=30.0,
        )
        return await self.connect()
    
    def _build_headers(self) -> Dict[str, str]:
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if self.config.get("api_key"):
            headers["Authorization"] = f"Bearer {self.config['api_key']}"
        return headers
    
    async def connect(self) -> bool:
        try:
            resp = await self.client.get("/health")
            return resp.status_code == 200
        except Exception:
            return False
    
    async def disconnect(self):
        if self.client:
            await self.client.aclose()
    
    async def execute(self, action: str, params: Dict[str, Any]) -> ToolResult:
        try:
            if action == "get_resource":
                return await self._get_resource(params)
            elif action == "create_resource":
                return await self._create_resource(params)
            elif action == "search":
                return await self._search(params)
            return ToolResult(success=False, error=f"Unknown action: {action}")
        except Exception as e:
            return ToolResult(success=False, error=str(e))
    
    async def _get_resource(self, params: Dict) -> ToolResult:
        resource_id = params["id"]
        resp = await self.client.get(f"/resources/{resource_id}")
        return ToolResult(success=True, output=resp.json())
    
    async def health_check(self) -> bool:
        return await self.connect()
    
    async def shutdown(self):
        await self.disconnect()
```

### Manifest Registration

```json
{
  "name": "myapi",
  "version": "1.0.0",
  "description": "MyAPI integration",
  "author": "Your Name",
  "license": "Apache-2.0",
  "plugin_type": "connector",
  "dependencies": ["httpx>=0.27"],
  "python_requires": ">=3.12",
  "system_requires": [],
  "connectors": [
    {
      "name": "myapi",
      "description": "MyAPI integration",
      "type": "api_key",
      "config_schema": {
        "type": "object",
        "properties": {
          "api_key": {"type": "string", "format": "password"},
          "base_url": {"type": "string", "default": "https://api.example.com/v1"}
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
  ],
  "tools": [],
  "config": {
    "enabled": true,
    "config": {},
    "resource_limits": {"max_memory_mb": 128, "max_cpu_percent": 50},
    "network_policy": {"allow_outbound": true, "allowed_domains": ["api.example.com"]},
    "filesystem_policy": {"allow_read": true, "allow_write": false}
  },
  "entry_point": "my_connector:MyAPIConnector",
  "main": null
}
```

## Connector Registration

```python
# In plugin's __init__.py
from .my_connector import MyAPIConnector

def register_plugin(registry):
    registry.register_connector("myapi", MyAPIConnector)
    registry.register_manifest(ConnectorSpec(
        name="myapi",
        description="MyAPI integration",
        type="api_key",
        config_schema={...},
        capabilities=["read", "write", "search"],
        rate_limits={"requests_per_minute": 60},
        auth_config={"type": "bearer_token", "header_name": "Authorization", "prefix": "Bearer"},
    ))
```

## ToolConnector Wrapper

For using connectors as VYOM tools:

```python
class MyToolConnector:
    def __init__(self, connector: MyAPIConnector):
        self.connector = connector
    
    async def execute(self, input_data: Dict[str, Any]) -> ToolResult:
        action = input_data.get("action")
        params = input_data.get("params", {})
        return await self.connector.execute(action, params)
```

### Tool Manifest

```python
MYAPI_TOOL_MANIFEST = ToolManifest(
    name="myapi",
    description="MyAPI integration",
    permission="network",
    input_schema={"type": "object", "properties": {
        "action": {"type": "string", "enum": ["get_resource", "create_resource", "search"]},
        "params": {"type": "object"}
    }},
    output_schema={"type": "object"},
    version="1.0",
    tags=["api", "integration"],
    requires_approval=True,
    timeout_seconds=30,
    max_retries=2,
    deterministic=False,
    examples=[{"action": "get_resource", "params": {"id": "123"}}]
)
```

## Rate Limiting & Retries

```python
class RateLimitedConnector(BaseConnector):
    def __init__(self, config):
        super().__init__(config)
        self._rate_limiter = TokenBucket(rate=60, per=60)  # 60/min
    
    async def execute(self, action, params):
        await self._rate_limiter.acquire()
        return await super().execute(action, params)

class TokenBucket:
    def __init__(self, rate: int, per: int):
        self.rate = rate
        self.per = per
        self.tokens = rate
        self.last_update = time.time()
    
    async def acquire(self):
        while self.tokens <= 0:
            await asyncio.sleep(0.1)
            self._refill()
        self.tokens -= 1
    
    def _refill(self):
        now = time.time()
        elapsed = now - self.last_update
        self.tokens = min(self.rate, self.tokens + elapsed * self.rate / self.per)
        self.last_update = now
```

## OAuth2 Connector Pattern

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
    
    def _build_headers(self):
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
    conn = MyConnector({"api_key": "test-key", "base_url": "https://api.test.com"})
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
```