# API and extension guide

GET /openapi.json gives the machine-readable contract. All writes require X-VYOM set to 1, Content-Length up to 600000 bytes, and a matching Origin when present. The supported interface is loopback HTTP. A custom header protects against simple cross-origin form submissions. It is not authentication.

```sh
curl -fsS -H 'Content-Type: application/json' -H 'X-VYOM: 1' \
  -d '{"goal":"deduplicate then count","source":"one\none\ntwo"}' \
  http://127.0.0.1:8080/api/tasks
```

| Method and path | Contract |
|---|---|
| POST /api/plan | Task JSON → validated graph, null for model planning, 422 for an unsupported task |
| POST /api/tasks | Task JSON → 201 with id. Optional due is a Unix UTC timestamp in seconds. |
| GET /api/tasks | Latest 200 summaries, stop flag, tool permissions, configured model host |
| GET /api/tasks/{id} | Goal, source, graph, state, timestamps, epoch, outputs keyed by step index and ordered events |
| POST /api/tasks/{id}/{action} | Send {}. Approve awaiting requests, pause queued or running work, resume paused work, cancel unfinished work, retry failed work or delete terminal tasks. Use lowercase verbs approve, pause, resume, cancel, retry, delete. Invalid transitions return 409. |
| POST /api/system/stop or /api/system/start | Send {}. Engage or release the global stop. |
| GET /api/memory?q=term&tool=count | Rank up to 20 matches among the last 1000 completed tasks by word overlap and cosine similarity of character trigrams. Tool filter optional. No source text is indexed. |
| GET /api/flows | Map of saved names to graphs |
| POST /api/flows?name=clean | Graph JSON → saved. Duplicate names return 409. |
| POST /api/remove-flow?name=clean | Send {} to remove the named graph |

A task has a goal (1–500 characters), source (up to 100000 characters) and optional graph. Graphs have one steps array with 1–12 objects containing tool and optional needs. Each needs array has up to eight distinct zero-based earlier indices. Inputs concatenate in specified order separated by newlines. Empty needs reads the source. Network and file operations must be roots. A step may consume and produce at most 200000 characters. The execution timeout is 15 seconds per asynchronous attempt. Two retries cover timeouts and HTTP transport failures. CPU-bound plugins must enforce their own limits.

## Runtime options

* A task accepts mode (balanced, fast, local, deep or economy), priority from −5 to 5, runs from 1 to 100, interval_s of 60 to 2592000 seconds for repeats and retention in seconds up to 31536000. Zero retention keeps the record. The task detail includes remaining and next_id. Each repeat is independently approved for sensitive tools.
* Steps accept require_text for a case-sensitive input condition. Unmet conditions fail that step. Already running siblings can still finish. Set each_line to true for up to 500 separately verified pure transformations joined by newlines. A review step enters the review state. Inspect review_input before posting approve. A subsequent approval may still be required for sensitive operations.
* POST /api/events/{name} accepts a JSON object with source and a unique token for the saved workflow. Replays return the original task ID and duplicate=true, even if the task has expired. The token is hashed and delivery receipts persist separately. Use unique workflow names without slashes.
* POST /api/memory/semantic accepts query and optional tool. Requires a configured local embedding model and operator permission.
* GET /metrics provides Prometheus text with completion, failure, cancellation, retry, tool timing, model call and reported token counters plus current queue counts. The model call counter measures planning attempts including requests rejected by provider validation. Empty counters appear after first use.

See the [operator guide](configuration.md) for Google API scopes, MCP, access control and desktop requirements.

## Add a trusted Python tool

Register reviewed code at process startup, following connectors/sources.py. Each operation has a version, permission (compute, files, browser, desktop or network), async string transformation and synchronous verifier. For example, add this to a module imported by apps/api/main.py.

```python
from packages.core import Tool, register, patterns

async def reverse_lines(text: str) -> str:
    return "\n".join(reversed(text.split("\n")))

def verified(text: str, result: str) -> bool:
    return result.split("\n")[::-1] == text.split("\n")

register("reverse", Tool(reverse_lines, verified, "compute", "1.0"))
patterns["reverse"] = "reverse"
```

Compute tools must be pure, deterministic and safe on untrusted text. Fail with an exception on missing evidence. Keep secrets and raw inputs out of errors. Add refusal, timeout, retry and verification tests. Remove registration and restart to disable a tool. Saved flows depend on their tool names. Export affected flows before changes. This is an in-process interface for trusted code only. There is no sandbox for third-party packages.
