# Model Router API Reference

The Model Router provides dynamic model selection across multiple providers.

## ModelRouter

```python
from packages.model_router import ModelRouter, create_router_from_env
from packages.shared.types import ModelConfig, ProviderConfig, ModelCapability, ExecutionMode

router = create_router_from_env()
await router.initialize()
```

## Configuration

### ProviderConfig

```python
@dataclass
class ProviderConfig:
    name: str
    type: str  # openai, anthropic, ollama, vllm, gemini, etc.
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    models: List[ModelConfig] = field(default_factory=list)
    headers: Dict[str, str] = field(default_factory=dict)
    rate_limit_rpm: int = 60
    rate_limit_tpm: int = 100000
```

### ModelConfig

```python
@dataclass
class ModelConfig:
    name: str
    provider: str
    capabilities: List[ModelCapability]
    max_tokens: int = 4096
    temperature: float = 0.0
    timeout_seconds: int = 60
    cost_per_1k_input: float = 0.0
    cost_per_1k_output: float = 0.0
    context_window: int = 128000
    supports_streaming: bool = True
    supports_parallel_tool_calls: bool = True
```

### ModelCapability

```python
class ModelCapability(Enum):
    TEXT = "text"
    VISION = "vision"
    TOOL_CALLING = "tool_calling"
    STRUCTURED_OUTPUT = "structured_output"
    REASONING = "reasoning"
    CODE = "code"
```

## Creating a Router

### From Environment Variables

```python
router = create_router_from_env()
await router.initialize()
```

Environment variables:
```bash
# OpenAI / Compatible
VYOM_OPENAI_URL=https://api.openai.com/v1
VYOM_OPENAI_KEY=sk-...
VYOM_OPENAI_MODEL=gpt-4o-mini

# Anthropic
VYOM_ANTHROPIC_URL=https://api.anthropic.com
VYOM_ANTHROPIC_KEY=sk-ant-...
VYOM_ANTHROPIC_MODEL=claude-3-5-sonnet-20241022

# Ollama (local)
VYOM_OLLAMA_URL=http://localhost:11434
VYOM_OLLAMA_MODEL=llama3.1:8b

# Google Gemini
VYOM_GEMINI_URL=https://generativelanguage.googleapis.com
VYOM_GEMINI_KEY=...
VYOM_GEMINI_MODEL=gemini-1.5-flash
```

### Manual Configuration

```python
providers = [
    ProviderConfig(
        name="openai",
        type="openai",
        base_url="https://api.openai.com/v1",
        api_key="sk-...",
        models=[
            ModelConfig(
                name="gpt-4o-mini",
                provider="openai",
                capabilities=[ModelCapability.TEXT, ModelCapability.TOOL_CALLING, ModelCapability.VISION],
                cost_per_1k_input=0.00015,
                cost_per_1k_output=0.0006,
                context_window=128000,
            ),
        ]
    ),
]

router = ModelRouter(providers)
await router.initialize()
```

## Core Methods

### `initialize()`
Initializes provider connections.

```python
await router.initialize()
```

### `close()`
Closes all provider connections.

```python
await router.close()
```

### `route(task_type, required_caps, mode, context) -> RoutingDecision`
Selects optimal model for task.

```python
routing = await router.route(
    task_type="planning",
    required_caps=[ModelCapability.TOOL_CALLING, ModelCapability.STRUCTURED_OUTPUT],
    mode=ExecutionMode.BALANCED,
    context={"objective": "Research companies", "estimated_tokens": 2000}
)

# Returns RoutingDecision
# {
#   model: ModelConfig,
#   provider: ProviderConfig,
#   reasoning: "Selected gpt-4o-mini...",
#   estimated_cost: 0.001,
#   estimated_latency_ms: 500
# }
```

### `call(routing, request) -> ProviderResponse`
Execute request using routed model.

```python
request = ProviderRequest(
    model=routing.model.name,
    messages=[
        {"role": "system", "content": "You are a planner..."},
        {"role": "user", "content": "Create a plan for..."}
    ],
    temperature=0.0,
    max_tokens=4096,
    response_format={"type": "json_schema", "json_schema": {...}}
)

response = await router.call(routing, request)
# Returns ProviderResponse with content, tool_calls, usage, latency_ms
```

### `call_structured(provider_name, model_name, prompt, schema, ...) -> Dict`
Call model with structured output and parse JSON.

```python
result = await router.call_structured(
    provider_name="openai",
    model_name="gpt-4o-mini",
    prompt="Return JSON with fields...",
    schema={"type": "object", "properties": {...}},
    temperature=0.0,
    max_tokens=4096
)
# Returns parsed Dict
```

## RoutingDecision

```python
@dataclass
class RoutingDecision:
    model: ModelConfig
    provider: ProviderConfig
    reasoning: str
    estimated_cost: float
    estimated_latency_ms: int
```

## ProviderRequest

```python
@dataclass
class ProviderRequest:
    model: str
    messages: List[Dict[str, str]]
    temperature: float = 0.0
    max_tokens: int = 4096
    tools: Optional[List[Dict]] = None
    tool_choice: Optional[str] = None
    response_format: Optional[Dict] = None
    stream: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)
```

## ProviderResponse

```python
@dataclass
class ProviderResponse:
    content: str
    tool_calls: Optional[List[Dict]] = None
    usage: Dict[str, int] = field(default_factory=dict)
    latency_ms: int = 0
    model: str = ""
    provider: str = ""
```

## Metrics

```python
router.get_metrics()
# Returns:
# {
#   "gpt-4o-mini": {
#     "total_calls": 150,
#     "success_rate": 0.99,
#     "avg_latency_ms": 1200,
#     "total_cost": 0.45,
#     "total_tokens": 500000
#   },
#   ...
# }
```

```python
router.get_available_models()
# Returns list of all models with capabilities and metrics
```

## Built-in Providers

| Provider | Type | Base URL | Capabilities |
|----------|------|----------|--------------|
| openai | openai | https://api.openai.com/v1 | text, tool_calling, vision, structured |
| anthropic | anthropic | https://api.anthropic.com | text, tool_calling, vision, reasoning |
| ollama | ollama | http://localhost:11434 | text, tool_calling, code |
| gemini | gemini | https://generativelanguage.googleapis.com | text, tool_calling, vision |
| together | openai | https://api.together.xyz | text, tool_calling |
| groq | openai | https://api.groq.com | text, tool_calling |
| openrouter | openai | https://openrouter.ai/api/v1 | text, tool_calling, vision |
| deepseek | openai | https://api.deepseek.com | text, tool_calling |

## Environment Variables

```bash
# OpenAI / Compatible
VYOM_OPENAI_URL=https://api.openai.com/v1
VYOM_OPENAI_KEY=sk-...
VYOM_OPENAI_MODEL=gpt-4o-mini

# Anthropic
VYOM_ANTHROPIC_URL=https://api.anthropic.com
VYOM_ANTHROPIC_KEY=sk-ant-...
VYOM_ANTHROPIC_MODEL=claude-3-5-sonnet-20241022

# Ollama (local)
VYOM_OLLAMA_URL=http://localhost:11434
VYOM_OLLAMA_MODEL=llama3.1:8b

# Gemini
VYOM_GEMINI_URL=https://generativelanguage.googleapis.com
VYOM_GEMINI_KEY=...
VYOM_GEMINI_MODEL=gemini-1.5-flash
```

## Custom Providers

```python
class CustomProvider(BaseProvider):
    async def complete(self, request: ProviderRequest) -> ProviderResponse:
        # Custom implementation
        pass
    
    async def stream(self, request: ProviderRequest) -> AsyncIterator[str]:
        # Streaming implementation
        pass
    
    async def structured_complete(self, request: ProviderRequest, schema: Dict) -> ProviderResponse:
        # Structured output
        pass

# Register
router = ModelRouter(providers=[
    ProviderConfig(name="custom", type="custom", base_url="...", api_key="...", models=[...])
])
```

## Streaming

```python
async for chunk in router.stream(request):
    print(chunk, end="", flush=True)

# Or with provider directly
async for chunk in provider.stream(request):
    print(chunk, end="", flush=True)
```

## Error Handling

```python
try:
    response = await router.call(routing, request)
except httpx.TimeoutException:
    # Timeout handling
except httpx.HTTPStatusError as e:
    if e.response.status_code == 429:
        # Rate limited - retry with backoff
    elif e.response.status_code == 401:
        # Auth error
    raise
```

## Metrics

```python
metrics = router.get_metrics()
# {
#   "gpt-4o-mini": {
#     "total_calls": 150,
#     "success_rate": 0.99,
#     "avg_latency_ms": 1200,
#     "total_cost": 0.45,
#     "total_tokens": 500000
#   }
# }

models = router.get_available_models()
# List of all models with capabilities and metrics
```

## Cost Tracking

```python
# Per-call cost estimation
routing = await router.route(...)
print(f"Estimated cost: ${routing.estimated_cost:.4f}")

# Actual cost from response
response = await router.call(routing, request)
cost = (response.usage.get("input_tokens", 0) * model.cost_per_1k_input +
        response.usage.get("output_tokens", 0) * model.cost_per_1k_output) / 1000
```

## Shutdown

```python
await router.close()
# Closes all provider connections
```