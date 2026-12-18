# Testing Guide

Comprehensive testing strategy for VYOM.

## Testing Philosophy

- **Unit tests** for individual components
- **Integration tests** for component interactions
- **E2E tests** for critical user flows
- **Property-based testing** for complex logic
- **Contract testing** for API compatibility

## Test Organization

```
tests/
├── unit/                 # Unit tests
│   ├── test_planner.py
│   ├── test_model_router.py
│   ├── test_memory.py
│   └── test_security.py
├── integration/          # Integration tests
│   ├── test_api.py
│   ├── test_browser.py
│   ├── test_scheduler.py
│   └── test_connectors.py
├── e2e/                  # End-to-end tests
│   ├── test_workflows.py
│   └── test_ui.py
├── fixtures/             # Test data
│   ├── sample_workflows.json
│   └── sample_html.html
└── conftest.py           # Shared fixtures
```

## Test Configuration

```ini
# pyproject.toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]
addopts = "-v --strict-markers --strict-config"
markers =
    unit: "Unit tests"
    integration: "Integration tests"
    e2e: "End-to-end tests"
    slow: "Slow tests (>5s)"
    browser: "Requires browser"
    desktop: "Requires desktop"
    network: "Requires network"
```

## Unit Testing

### Basic Patterns

```python
# tests/unit/test_planner.py
import pytest
from packages.planner import LocalCompiler, StructuredPlanner
from packages.shared.types import ToolSpec, ToolPermission, ExecutionMode

class TestLocalCompiler:
    @pytest.fixture
    def tools(self):
        return {
            "count": ToolSpec(
                name="count",
                description="Count words",
                permission=ToolPermission.COMPUTE,
                input_schema={"type": "object"},
                output_schema={"type": "object"},
                deterministic=True,
            ),
            "sort": ToolSpec(
                name="sort",
                description="Sort lines",
                permission=ToolPermission.COMPUTE,
                input_schema={"type": "object"},
                output_schema={"type": "object"},
                deterministic=True,
            ),
        }
    
    @pytest.fixture
    def compiler(self, tools):
        return LocalCompiler(tools)
    
    def test_single_compute_tool(self, compiler):
        plan = compiler.compile("count the words")
        assert plan is not None
        assert len(plan.steps) == 1
        assert plan.steps[0].tool == "count"
        assert plan.mode == ExecutionMode.ULTRA_FAST
    
    def test_sequential_operations(self, compiler):
        plan = compiler.compile("deduplicate then sort then count")
        assert plan is not None
        assert len(plan.steps) == 3
        assert [s.tool for s in plan.steps] == ["deduplicate", "sort", "count"]
        # Check dependencies
        assert plan.steps[1].depends_on == ["step_0"]
        assert plan.steps[2].depends_on == ["step_0", "step_1"]
    
    def test_parallel_operations(self, compiler):
        plan = compiler.compile("count and sort and deduplicate")
        assert len(plan.steps) == 3
        # All in same parallel group
        groups = {s.parallel_group for s in plan.steps}
        assert "compute" in groups
    
    def test_unknown_operation_returns_none(self, compiler):
        plan = compiler.compile("do something unknown then count")
        assert plan is None
    
    def test_arrow_separator(self, compiler):
        plan = compiler.compile("deduplicate → sort")
        assert plan is not None
        assert len(plan.steps) == 2
```

### Async Testing

```python
# tests/unit/test_model_router.py
import pytest
from packages.model_router import ModelRouter, ModelConfig, ProviderConfig, ModelCapability, ExecutionMode

class TestModelRouter:
    @pytest.fixture
    def providers(self):
        return [
            ProviderConfig(
                name="ollama",
                type="ollama",
                base_url="http://localhost:11434",
                models=[
                    ModelConfig(name="llama3.1:8b", provider="ollama",
                               capabilities=[ModelCapability.TEXT, ModelCapability.TOOL_CALLING]),
                ]
            ),
        ]
    
    @pytest.fixture
    def router(self, providers):
        return ModelRouter(providers)
    
    @pytest.mark.asyncio
    async def test_filter_candidates_local_mode(self, router):
        await router.initialize()
        candidates = router._filter_candidates(
            [ModelCapability.TEXT],
            ExecutionMode.FULLY_LOCAL
        )
        ollama_provider = router.providers["ollama"]
        ollama_names = {m.name for m in ollama_provider.models}
        assert all(c.name in ollama_names for c in candidates)
        assert len(candidates) == 2
    
    @pytest.mark.asyncio
    async def test_score_model(self, router):
        await router.initialize()
        model = ModelConfig(
            name="test", provider="ollama",
            capabilities=[ModelCapability.TEXT],
            cost_per_1k_input=0.0, cost_per_1k_output=0.0
        )
        provider = ProviderConfig(name="ollama", type="ollama", base_url="http://localhost:11434", models=[model])
        router = ModelRouter([provider])
        await router.initialize()
        
        score = router._score_model(model, provider, "planning", ExecutionMode.BALANCED, {})
        assert 0 <= score <= 1
```

### Mocking External Dependencies

```python
# tests/unit/test_sources.py
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

@pytest.fixture
def mock_httpx():
    with patch("httpx.AsyncClient") as mock:
        client = AsyncMock()
        mock.return_value.__aenter__.return_value = client
        yield client

@pytest.mark.asyncio
async def test_gmail_connector(mock_httpx):
    from connectors.gmail import GmailConnector, GmailConfig
    
    mock_response = MagicMock()
    mock_response.json.return_value = {"messages": [{"id": "1"}]}
    mock_response.status_code = 200
    mock_httpx.return_value.__aenter__.return_value.get.return_value = mock_response
    
    config = GmailConfig(credentials_file="test.json", token_file="token.json")
    connector = GmailConnector(config)
    # Mock the build() call
    with patch("connectors.gmail.build") as mock_build:
        mock_service = MagicMock()
        mock_service.users().messages().list().execute.return_value = {"messages": [{"id": "1"}]}
        mock_build.return_value = mock_service
        
        await connector.initialize()
        result = await connector.list_messages(query="test", max_results=10)
        
        assert len(result) == 1
        assert result[0]["id"] == "1"
```

### Fixtures

```python
# tests/conftest.py
import pytest
import asyncio
from packages.shared.types import ToolSpec, ToolPermission, ExecutionMode

@pytest.fixture
def sample_tools():
    return {
        "count": ToolSpec(
            name="count", description="Count words",
            permission=ToolPermission.COMPUTE,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            deterministic=True,
        ),
        "deduplicate": ToolSpec(
            name="deduplicate", description="Remove duplicates",
            permission=ToolPermission.COMPUTE,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            deterministic=True,
        ),
        "research": ToolSpec(
            name="research", description="Research URLs",
            permission=ToolPermission.NETWORK,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
        ),
    }

@pytest.fixture
def sample_plan(sample_tools):
    from packages.shared.types import ExecutionPlan, ExecutionStep, StepStatus, ExecutionMode
    return ExecutionPlan(
        objective="test",
        steps=[
            ExecutionStep(id="step_0", tool="deduplicate", description="Dedup", depends_on=[]),
            ExecutionStep(id="step_1", tool="sort", description="Sort", depends_on=["step_0"]),
        ],
        mode=ExecutionMode.BALANCED,
    )

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(autouse=True)
def reset_singletons():
    # Reset any global state between tests
    yield
    # Cleanup if needed
```

## Integration Testing

### API Testing

```python
# tests/integration/test_api.py
import pytest
from httpx import AsyncClient
from apps.api.main import app

@pytest.fixture
async def client():
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client

@pytest.mark.asyncio
async def test_health_check(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"alive": True}

@pytest.mark.asyncio
async def test_create_task(client):
    response = await client.post("/api/tasks", json={
        "goal": "Test task",
        "source": "test data",
        "mode": "balanced"
    })
    assert response.status_code == 201
    data = response.json()
    assert "id" in data

@pytest.mark.asyncio
async def test_get_task(client):
    # Create task first
    create_resp = await client.post("/api/tasks", json={"goal": "Test", "source": "data"})
    task_id = create_resp.json()["id"]
    
    # Get task
    resp = await client.get(f"/api/tasks/{task_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == task_id
```

### Database Testing

```python
# tests/integration/test_core.py
import pytest
from packages.runtime import Store

@pytest.fixture
async def store():
    store = Store(":memory:")
    yield store
    # Cleanup handled by fixture

@pytest.mark.asyncio
async def test_task_lifecycle(store):
    # Create task
    task_id = store.create("Test goal", "source text", None)
    assert task_id is not None
    
    # Get task
    task = store.get(task_id)
    assert task["goal"] == "Test goal"
    assert task["state"] == "queued"
    
    # Control task
    store.control(task_id, "cancel")
    task = store.get(task_id)
    assert task["state"] == "cancelled"

@pytest.mark.asyncio
async def test_workflow_execution(store):
    from packages.core import plan
    from packages.runtime import transform
    
    graph = plan("deduplicate then sort then count")
    task_id = store.create("Test", "apple\nbanana\napple", graph)
    
    # Simulate worker
    from packages.runtime import Store
    await Store(":memory:").worker()
    
    task = store.get(task_id)
    assert task["state"] == "completed"
```

## End-to-End Testing

### Playwright Setup

```python
# tests/e2e/test_workflows.py
import pytest
from playwright.async_api import async_playwright

@pytest.fixture(scope="session")
async def browser():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        yield browser
        await browser.close()

@pytest.fixture
async def page(browser):
    page = await browser.new_page()
    yield page
    await page.close()

@pytest.mark.asyncio
async def test_create_and_run_task(page):
    await page.goto("http://localhost:3000")
    
    # Fill task form
    await page.fill("#goal", "count words in text")
    await page.fill("#source", "hello world hello")
    
    # Click Plan
    await page.click("button:has-text('Plan')")
    await page.wait_for_selector(".execution-plan")
    
    # Verify plan
    assert await page.locator(".step:has-text('count')").count() == 1
    
    # Run task
    await page.click("button:has-text('Run')")
    await page.wait_for_selector(".status-completed")
    
    # Verify result
    result = await page.locator(".result-output").text_content()
    assert "2" in result  # 2 unique words
```

### Visual Regression

```python
# tests/e2e/test_visual.py
import pytest
from playwright.async_api import expect

@pytest.mark.asyncio
async def test_workspace_visual(page):
    await page.goto("http://localhost:3000")
    
    # Snapshot comparison
    await expect(page).to_have_screenshot("workspace-empty.png")
    
    # Add task
    await page.fill("#goal", "test task")
    await page.click("button:has-text('Plan')")
    
    await expect(page).to_have_screenshot("workspace-with-plan.png")
```

## Performance Testing

```python
# tests/performance/test_benchmarks.py
import pytest
import time
from packages.planner import LocalCompiler

class TestPerformance:
    @pytest.fixture
    def compiler(self):
        from packages.planner import LocalCompiler
        from packages.shared.types import ToolSpec, ToolPermission
        
        tools = {
            "count": ToolSpec(name="count", description="", permission=ToolPermission.COMPUTE,
                            input_schema={}, output_schema={}, deterministic=True),
        }
        return LocalCompiler({name: spec for name, spec in tools.items()})
    
    def test_compilation_speed(self, compiler):
        start = time.perf_counter()
        for _ in range(100):
            compiler.compile("count the words")
        elapsed = time.perf_counter() - start
        assert elapsed < 1.0  # 100 compilations in < 1 second
    
    @pytest.mark.asyncio
    async def test_concurrent_planning(self):
        from packages.planner import StructuredPlanner
        from packages.model_router import create_router_from_env
        
        router = create_router_from_env()
        await router.initialize()
        
        planner = StructuredPlanner(tools={}, model_router=router)
        
        start = time.perf_counter()
        tasks = [planner.plan(PlannerRequest(
            objective=f"Task {i}", source="", available_tools=[], mode="balanced"
        )) for i in range(10)]
        
        results = await asyncio.gather(*tasks)
        elapsed = time.perf_counter() - start
        
        assert all(r is not None for r in results)
        assert elapsed < 5.0  # 10 plans in < 5 seconds
```

## CI/CD Integration

```yaml
# .github/workflows/test.yml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install -e ".[dev]"
          playwright install chromium
      
      - name: Run linting
        run: ruff check .
      
      - name: Run type checking
        run: mypy packages/
      
      - name: Run unit tests
        run: pytest tests/unit -v --cov=packages --cov-report=xml
      
      - name: Run integration tests
        run: pytest tests/integration -v
      
      - name: Run E2E tests
        run: |
          npm install -g playwright
          cd apps/web && npm ci && npm run build
          playwright install chromium
          pytest tests/e2e -v
      
      - name: Upload coverage
        uses: codecov/codecov-action@v4
        with:
          files: ./coverage.xml
```

## Test Utilities

```python
# tests/utils.py
import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Any, Dict

@asynccontextmanager
async def temp_db() -> AsyncGenerator[str, None]:
    """Create temporary database for testing."""
    import tempfile
    import os
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        yield f"sqlite:///{db_path}"
    finally:
        os.unlink(db_path)

async def wait_for_condition(
    condition: Callable[[], bool],
    timeout: float = 5.0,
    interval: float = 0.1
) -> bool:
    """Wait for condition to become true."""
    start = time.time()
    while time.time() - start < timeout:
        if await condition() if asyncio.iscoroutinefunction(condition) else condition():
            return True
        await asyncio.sleep(interval)
    return False

def assert_eventually(condition: Callable[[], bool], timeout: float = 5.0):
    """Assert condition becomes true within timeout."""
    start = time.time()
    while time.time() - start < timeout:
        if condition():
            return
        time.sleep(0.1)
    assert False, f"Condition not met within {timeout}s"

def create_mock_response(status: int = 200, json_data: dict = None, text: str = ""):
    """Create mock HTTP response."""
    from unittest.mock import MagicMock
    resp = MagicMock()
    resp.status_code = status
    resp.json.return_value = json_data or {}
    resp.text = text
    resp.raise_for_status = MagicMock()
    if status >= 400:
        from httpx import HTTPStatusError
        resp.raise_for_status.side_effect = HTTPStatusError("Error", request=MagicMock(), response=resp)
    return resp
```