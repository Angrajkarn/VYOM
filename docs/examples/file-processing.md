# File Processing Examples

Examples for working with files, documents, and data processing.

## Basic File Operations

```python
tools = {
    "file": ToolSpec(
        name="file",
        description="Read/write files from inbox",
        permission=ToolPermission.FILES,
        input_schema={"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}, "operation": {"type": "string", "enum": ["read", "write", "append"]}}},
        output_schema={"type": "object"},
    ),
]
```

## Read/Write Files

```python
# Read file
plan = await agent.create_plan(
    objective="Read config file and parse JSON",
    source="",
    mode=ExecutionMode.BALANCED,
)

# Or explicit graph
graph = Graph(steps=[
    Step(id="read", tool="file", input={"path": "config.json", "operation": "read"}),
    Step(id="parse", tool="transform", needs=["read"],
         input={"script": "return JSON.parse(read)"}),
    Step(id="validate", tool="transform", needs=["parse"],
         input={"script": "return {valid: !!parsed.api_key, config: parsed}"}),
])
```

## CSV Processing

```python
graph = Graph(steps=[
    Step(id="read_csv", tool="file", input={"path": "data.csv", "operation": "read"}),
    Step(id="parse", tool="transform", needs=["read_csv"],
         input={"script": "return {rows: parseCSV(read_csv)}"}),
    Step(id="filter", tool="transform", needs=["parse"],
         input={"script": "return {filtered: rows.filter(r => r.status === 'active')}"}),
    Step(id="aggregate", tool="transform", needs=["filter"],
         input={"script": "return {total: filtered.length, sum: filtered.reduce((a,b) => a + b.amount, 0)}"}),
    Step(id="output", tool="file", needs=["aggregate"],
         input={"path": "summary.json", "content": "{{aggregate}}"}),
])
```

## JSON Processing

```python
graph = Graph(steps=[
    Step(id="read", tool="file", input={"path": "data.json", "operation": "read"}),
    Step(id="query", tool="transform", needs=["read"],
         input={"script": "return {items: JSON.parse(read).items.filter(i => i.active)}"}),
    Step(id="transform", needs=["query"],
         input={"script": "return {items: query.items.map(i => ({id: i.id, name: i.name.toUpperCase()}))}"}),
    Step(id="write", tool="file", needs=["transform"],
         input={"path": "output.json", "operation": "write", "content": "{{transform}}"}),
])
```

## PDF Processing

```python
tools = {
    "file": ToolSpec(
        name="file",
        description="File operations including PDF text extraction",
        permission=ToolPermission.FILES,
        input_schema={"type": "object", "properties": {"path": {"type": "string"}, "operation": {"type": "string", "enum": ["read", "extract_text", "extract_images"]}}},
        output_schema={"type": "object"},
    ),
]

graph = Graph(steps=[
    Step(id="extract", tool="file", input={"path": "report.pdf", "operation": "extract_text"}),
    Step(id="chunk", needs=["extract"],
         input={"script": "return {chunks: chunkText(extract, 1000)}"}),
    Step(id="search", needs=["chunk"],
         input={"script": "return {matches: chunk.filter(c => c.includes('revenue'))}"}),
])
```

## Image Processing (OCR)

```python
tools = {
    "file": ToolSpec(
        name="file",
        description="File operations including OCR",
        permission=ToolPermission.FILES,
        input_schema={"type": "object", "properties": {"path": {"type": "string"}, "operation": {"type": "string", "enum": ["read", "extract_text", "ocr"]}}},
        output_schema={"type": "object"},
    ),
    "ocr": ToolSpec(
        name="ocr",
        description="OCR image to text",
        permission=ToolPermission.FILES,
        input_schema={"type": "object", "properties": {"image_path": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
]

graph = Graph(steps=[
    Step(id="ocr", tool="ocr", input={"image_path": "receipt.jpg"}),
    Step(id="parse", needs=["ocr"],
         input={"script": "return {items: parseReceipt(ocr)}"}),
    Step(id="save", tool="file", needs=["parse"],
         input={"path": "receipt_{{date}}.json", "content": "{{parse}}"}),
])
```

## Batch Processing

```python
# Process all files in directory
graph = Graph(steps=[
    Step(id="list", tool="file", input={"path": "/data/incoming", "operation": "list"}),
    Step(id="process", tool="transform", needs=["list"],
         input={"script": "return {files: list.filter(f => f.endsWith('.json') || f.endsWith('.csv'))}"}),
    Step(id="process_each", tool="transform", needs=["process"],
         # This would be expanded into parallel steps per file
         input={"script": "return {jobs: files.map(f => ({path: f, action: 'process'}))}"}),
])
```

## Data Validation

```python
graph = Graph(steps=[
    Step(id="read", tool="file", input={"path": "data.json", "operation": "read"}),
    Step(id="validate", needs=["read"],
         input={"script": "return {valid: validateSchema(JSON.parse(read), schema), errors: validationErrors}"}),
    Step(id="branch", tool="transform", needs=["validate"],
         input={"script": "return valid ? {valid: true, data: JSON.parse(read)} : {valid: false, errors: errors}"}),
    Step(id="valid_path", tool="transform", needs=["branch"],
         input={"script": "return branch.valid ? branch.data : null"}),
    Step(id="invalid_path", tool="file", needs=["branch"],
         input={"path": "errors_{{date}}.log", "operation": "write", "content": "{{branch.errors}}"}),
])
```

## Archive/Compression

```python
tools = {
    "file": ToolSpec(
        name="file",
        description="File operations including archive",
        permission=ToolPermission.FILES,
        input_schema={"type": "object", "properties": {"paths": {"type": "array", "items": {"type": "string"}}, "operation": {"type": "string", "enum": ["zip", "unzip"]}, "output_path": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
]

# Zip files
plan = await agent.create_plan(
    objective="Archive log files",
    source="",
    mode=ExecutionMode.BALANCED,
)

# Or explicit
graph = Graph(steps=[
    Step(id="zip", tool="file", input={"paths": ["logs/*.log"], "operation": "zip", "output_path": "logs_{{date}}.zip"}),
    Step(id="verify", needs=["zip"],
         input={"script": "return {size: zip.size, files: zip.files.length}"}),
])
```

## Streaming Large Files

```python
# For large files, stream processing
graph = Graph(steps=[
    Step(id="stream", tool="file", input={"path": "large.csv", "operation": "stream"}),
    Step(id="process_chunks", needs=["stream"],
         input={"script": "return {chunks: streamChunks(stream, 10000)}"}),
    Step(id="process_each", needs=["stream"],
         # This would expand to parallel processing
         input={"script": "return {jobs: chunks.map(c => ({chunk: c, processor: 'transform'}))}"}),
])
```

## Data Quality Checks

```python
graph = Graph(steps=[
    Step(id="load", tool="file", input={"path": "data.csv", "operation": "read"}),
    Step(id="profile", needs=["load"],
         input={"script": "return {profile: profileData(load)}"}),
    Step(id="checks", needs=["profile"],
         input={"script": "return {nulls: checkNulls(profile), duplicates: checkDuplicates(profile), outliers: checkOutliers(profile)}"}),
    Step(id="report", tool="file", needs=["checks"],
         input={"path": "quality_report_{{date}}.md", "content": "# Quality Report\n\n{{checks}}"}),
])
```

## Incremental Processing

```python
graph = Graph(steps=[
    Step(id="last_processed", tool="file", input={"path": "state/last_processed.txt", "operation": "read"}),
    Step(id="find_new", needs=["last_processed"],
         input={"script": "return {new_files: listFiles().filter(f => f.modified > last_processed)}"}),
    Step(id="process_new", needs=["find_new"], parallel_group="process",
         input={"script": "return {results: new_files.map(f => processFile(f))}"}),
    Step(id="update_state", tool="file", needs=["process_new"],
         input={"path": "state/last_processed.txt", "operation": "write", "content": "{{now}}"}),
])
```