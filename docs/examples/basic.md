# Basic Examples

Simple examples to get started with VYOM.

## Hello World

```python
from packages.agent_core import create_agent_core
from packages.shared.types import ToolSpec, ToolPermission, ExecutionMode

# Define simple tools
tools = {
    "hello": ToolSpec(
        name="hello",
        description="Say hello",
        permission=ToolPermission.COMPUTE,
        input_schema={"type": "object", "properties": {"name": {"type": "string"}}},
        output_schema={"type": "object", "properties": {"greeting": {"type": "string"}}},
        deterministic=True,
    ),
}

# Create agent
agent = create_agent_core(tools=tools)
await agent.initialize()

# Create and run plan
plan = await agent.create_plan(
    objective="Say hello to the world",
    source="",
    mode=ExecutionMode.ULTRA_FAST,
)

result = await agent.execute_plan(plan, tool_executor=my_executor)
print(result)
```

## Text Processing

```python
tools = {
    "count": ToolSpec(
        name="count",
        description="Count words, lines, characters",
        permission=ToolPermission.COMPUTE,
        input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
        output_schema={"type": "object"},
        deterministic=True,
    ),
    "deduplicate": ToolSpec(
        name="deduplicate",
        description="Remove duplicate lines",
        permission=ToolPermission.COMPUTE,
        input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
        output_schema={"type": "object"},
        deterministic=True,
    ),
    "sort": ToolSpec(
        name="sort",
        description="Sort lines alphabetically",
        permission=ToolPermission.COMPUTE,
        input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
        output_schema={"type": "object"},
        deterministic=True,
    ),
}

# Use with agent
source_text = """apple
banana
apple
cherry
banana
date"""

plan = await agent.create_plan(
    objective="Deduplicate then sort and count",
    source=source_text,
    mode=ExecutionMode.ULTRA_FAST,
)

result = await agent.execute_plan(plan, tool_executor=executor)
# Output: cherry, date (sorted unique lines) + counts
```

## File Processing

```python
tools = {
    "file": ToolSpec(
        name="file",
        description="Read file from inbox",
        permission=ToolPermission.FILES,
        input_schema={"type": "object", "properties": {"path": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
    "count": ToolSpec(
        name="count",
        description="Count words, lines, characters",
        permission=ToolPermission.COMPUTE,
        input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
        output_schema={"type": "object"},
        deterministic=True,
    ),
}

# Process file
source = ""  # Will be read from file
plan = await agent.create_plan(
    objective="Read file then count words",
    source="",  # Empty - will use file tool
    mode=ExecutionMode.BALANCED,
)

# Or with explicit graph
from packages.core import Graph, Step

graph = Graph(steps=[
    Step(tool="file", description="Read input.txt"),
    Step(tool="count", description="Count content", needs=[0]),
])

plan = await agent.create_plan(
    objective="Process file",
    source="",
    mode=ExecutionMode.BALANCED,
    graph=graph,
)
```

## Web Research

```python
tools = {
    "research": ToolSpec(
        name="research",
        description="Research approved URLs",
        permission=ToolPermission.NETWORK,
        input_schema={"type": "object", "properties": {"urls": {"type": "array", "items": {"type": "string"}}}},
        output_schema={"type": "object"},
    ),
    "extract": ToolSpec(
        name="extract",
        description="Extract data from HTML",
        permission=ToolPermission.BROWSER,
        input_schema={"type": "object", "properties": {"html": {"type": "string"}, "selector": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
    "file": ToolSpec(
        name="file",
        description="Write file to outbox",
        permission=ToolPermission.FILES,
        input_schema={"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
}

# Research task
source = """
Research these companies and save funding data:
https://crunchbase.com/organization/openai
https://crunchbase.com/organization/anthropic
https://crunchbase.com/organization/google-deepmind
"""

plan = await agent.create_plan(
    objective="Research companies and save funding data as CSV",
    source=source,
    mode=ExecutionMode.RESEARCH,
)
```

## Browser Automation

```python
tools = {
    "snapshot": ToolSpec(
        name="snapshot",
        description="Capture page screenshot + accessibility tree",
        permission=ToolPermission.BROWSER,
        input_schema={"type": "object", "properties": {"html": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
    "page": ToolSpec(
        name="page",
        description="Fetch exact public URL",
        permission=ToolPermission.NETWORK,
        input_schema={"type": "object", "properties": {"url": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
}

# Browser task
plan = await agent.create_plan(
    objective="Navigate to GitHub trending page and capture top 5 repos",
    source="",
    mode=ExecutionMode.COMPUTER_USE,
)

# Or explicit browser actions
from packages.core import Graph, Step

graph = Graph(steps=[
    Step(tool="page", description="Navigate to GitHub trending", input={"url": "https://github.com/trending"}),
    Step(tool="snapshot", description="Capture trending page", needs=[0]),
    Step(tool="extract", description="Extract repo names", needs=[1], input={"selector": ".repo-link"}),
])

plan = await agent.create_plan(
    objective="Get GitHub trending repos",
    source="",
    mode=ExecutionMode.COMPUTER_USE,
    graph=graph,
)
```

## Desktop Automation

```python
tools = {
    "desktop": ToolSpec(
        name="desktop",
        description="Preview text in isolated desktop",
        permission=ToolPermission.DESKTOP,
        input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
    "file": ToolSpec(
        name="file",
        description="Read/write files",
        permission=ToolPermission.FILES,
        input_schema={"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
}

# Desktop preview
plan = await agent.create_plan(
    objective="Preview markdown file in desktop editor",
    source="# Hello World\n\nThis is a test.",
    mode=ExecutionMode.COMPUTER_USE,
)
```

## Scheduled Workflow

```python
from packages.scheduler import create_scheduler, Schedule

scheduler = create_scheduler(workflow_executor=my_executor)
await scheduler.initialize()

# Daily report at 6 AM UTC
schedule = Schedule(
    cron_expression="0 6 * * *",
    timezone="UTC",
    config={
        "workflow_id": "daily-report",
        "input_data": {"date": "{{now}}"},
    }
)

await scheduler.add_trigger(schedule)
```

## Multi-step Pipeline

```python
from packages.core import Graph, Step

# Complex pipeline: fetch -> process -> analyze -> store
graph = Graph(steps=[
    # Step 0: Fetch data
    Step(tool="research", description="Fetch company data", input={"urls": ["url1", "url2"]}),
    
    # Step 1: Extract key data (depends on step 0)
    Step(tool="extract", description="Extract key metrics", needs=[0], 
         input={"selector": ".financial-data"}),
    
    # Step 2: Transform data (depends on step 1)
    Step(tool="transform", description="Calculate ratios", needs=[1],
         input={"script": "return {pe_ratio: input.price / input.earnings}"}),
    
    # Step 3: Save results (depends on step 2)
    Step(tool="file", description="Save analysis", needs=[2],
         input={"path": "analysis_{{date}}.json", "content": "{{step_2}}"}),
])

plan = await agent.create_plan(
    objective="Analyze company financials",
    source="Company URLs...",
    mode=ExecutionMode.BALANCED,
    graph=graph,
)
```

## Parallel Processing

```python
# Steps 1 and 2 run in parallel (same parallel_group)
# Step 3 waits for both
graph = Graph(steps=[
    Step(id="step_0", tool="research", description="Research A", parallel_group="research"),
    Step(id="step_1", tool="research", description="Research B", parallel_group="research"),
    Step(id="step_2", tool="research", description="Research C", parallel_group="research"),
    Step(id="step_3", tool="deduplicate", description="Combine results", needs=["step_0", "step_1", "step_2"]),
])
```

## Conditional Execution

```python
graph = Graph(steps=[
    Step(id="check", tool="extract", description="Check condition", input={"selector": ".status"}),
    Step(id="branch_true", tool="tool_a", description="If true", needs=["check"]),
    Step(id="branch_false", tool="tool_b", description="If false", needs=["check"]),
    # Condition handled by condition node
])

# Or with explicit condition node
from packages.shared.types import ExecutionStep, StepStatus

# Condition evaluated at runtime based on step output
```

## Error Handling

```python
graph = Graph(steps=[
    Step(id="fetch", tool="research", description="Fetch data", max_retries=3),
    Step(id="process", tool="transform", description="Process", needs=["fetch"]),
    Step(id="fallback", tool="file", description="Save error log", needs=["process"],
         # Only runs if process fails (configured via error handler)
         error_handler="on_error_save_log"),
])

# Error handler defined in workflow
error_handlers = [
    {
        "step_ids": ["process"],
        "type": "fallback",
        "config": {"fallback_step_id": "fallback"}
    }
]
```

## Next Steps

- [Web Research Example](/examples/web-research.md) - Detailed web scraping
- [File Processing](/examples/file-processing.md) - File operations
- [Workflow Builder](/frontend/workflow-builder.md) - Visual workflow creation