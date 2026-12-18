# GitHub Automation Examples

Examples for automating GitHub operations with VYOM.

## Setup

```python
tools = {
    "github": ToolSpec(
        name="github",
        description="GitHub API operations",
        permission=ToolPermission.NETWORK,
        input_schema={"type": "object", "properties": {"owner": {"type": "string"}, "repo": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
]
```

## Repository Operations

### Get Repository
```python
graph = Graph(steps=[
    Step(id="get_repo", tool="github",
         input={"action": "get_repo", "params": {"owner": "octocat", "repo": "Hello-World"}}),
])
```

### List Repositories
```python
graph = Graph(steps=[
    Step(id="list", tool="github",
         input={"action": "list_repos", "params": {
             "owner": "octocat",
             "type": "all",        # all, public, private, forks, sources, member
             "sort": "updated",     # created, updated, pushed, full_name
             "direction": "desc",   # asc, desc
             "per_page": 100
         }}),
])
```

### Create Repository
```python
graph = Graph(steps=[
    Step(id="create", tool="github",
         input={"action": "create_repo", "params": {
             "name": "my-new-repo",
             "description": "My new repository",
             "private": False,
             "auto_init": True,
             "org": "my-org"  # Optional: create in organization
         }}),
])
```

### Delete Repository
```python
graph = Graph(steps=[
    Step(id="delete", tool="github",
         input={"action": "delete_repo", "params": {
             "owner": "owner", "repo": "repo-name"
         }}),
])
```

## File Operations

### Get File
```python
graph = Graph(steps=[
    Step(id="get_file", tool="github",
         input={"action": "get_file", "params": {
             "owner": "owner", "repo": "repo", "path": "path/to/file.py", "ref": "main"
         }}),
])
```

### Create/Update File
```python
graph = Graph(steps=[
    Step(id="create", tool="github",
         input={"action": "create_or_update_file", "params": {
             "owner": "owner", "repo": "repo",
             "path": "path/to/file.py",
             "content": "print('hello world')",
             "message": "Add new file",
             "branch": "feature-branch",  # Optional
             "sha": "existing-file-sha",  # Required for updates
             "committer": {"name": "Bot", "email": "bot@example.com"},
             "author": {"name": "Author", "email": "author@example.com"}
         }}),
])
```

### Delete File
```python
graph = Graph(steps=[
    Step(id="delete", tool="github",
         input={"action": "delete_file", "params": {
             "owner": "owner", "repo": "repo",
             "path": "path/to/file.py",
             "message": "Remove file",
             "sha": "file-sha",
             "branch": "feature-branch"
         }}),
])
```

## Issue Operations

### List Issues
```python
graph = Graph(steps=[
    Step(id="list", tool="github",
         input={"action": "list_issues", "params": {
             "owner": "owner", "repo": "repo",
             "state": "open",           # open, closed, all
             "labels": ["bug", "enhancement"],
             "assignee": "octocat",
             "per_page": 100
         }}),
])
```

### Create Issue
```python
graph = Graph(steps=[
    Step(id="create", tool="github",
         input={"action": "create_issue", "params": {
             "owner": "owner", "repo": "repo",
             "title": "Bug: Login fails",
             "body": "Steps to reproduce:\n1. ...\n2. ...",
             "assignees": ["octocat"],
             "labels": ["bug", "high-priority"],
             "milestone": 1
         }}),
])
```

### Update Issue
```python
graph = Graph(steps=[
    Step(id="update", tool="github",
         input={"action": "update_issue", "params": {
             "owner": "owner", "repo": "repo", "issue_number": 123,
             "title": "Updated title",
             "body": "Updated description",
             "state": "closed",
             "assignees": ["user1"],
             "labels": ["bug", "fixed"]
         }}),
])
```

## Pull Request Operations

### List Pull Requests
```python
graph = Graph(steps=[
    Step(id="list", tool="github",
         input={"action": "list_pulls", "params": {
             "owner": "owner", "repo": "repo",
             "state": "open",        # open, closed, all
             "head": "feature-branch",
             "base": "main",
             "per_page": 100
         }}),
])
```

### Create Pull Request
```python
graph = Graph(steps=[
    Step(id="create_pr", tool="github",
         input={"action": "create_pull", "params": {
             "owner": "owner", "repo": "repo",
             "title": "Add new feature",
             "head": "feature-branch",
             "base": "main",
             "body": "Description of changes",
             "draft": False
         }}),
])
```

### Merge Pull Request
```python
graph = Graph(steps=[
    Step(id="merge", tool="github",
         input={"action": "merge_pull", "params": {
             "owner": "owner", "repo": "repo", "pull_number": 42,
             "commit_title": "Merge PR #42",
             "commit_message": "Merge feature branch",
             "merge_method": "squash"  # merge, squash, rebase
         }}),
])
```

## GitHub Actions

### List Workflows
```python
graph = Graph(steps=[
    Step(id="list", tool="github",
         input={"action": "list_workflows", "params": {"owner": "owner", "repo": "repo"}}),
])
```

### Trigger Workflow
```python
graph = Graph(steps=[
    Step(id="trigger", tool="github",
         input={"action": "run_workflow", "params": {
             "owner": "owner", "repo": "repo",
             "workflow_id": "ci.yml",
             "ref": "main",
             "inputs": {"environment": "production", "version": "1.0.0"}
         }}),
])
```

### List Workflow Runs
```python
graph = Graph(steps=[
    Step(id="list_runs", tool="github",
         input={"action": "list_workflow_runs", "params": {
             "owner": "owner", "repo": "repo",
             "workflow_id": "ci.yml",  # Optional
             "status": "completed",    # completed, in_progress, queued
             "per_page": 50
         }}),
])
```

## Search Operations

```python
# Search code
result = await tool.execute({
    "action": "search_code",
    "params": {"query": "repo:owner/repo function", "per_page": 50}
})

# Search repositories
result = await tool.execute({
    "action": "search_repos",
    "params": {"query": "topic:python stars:>1000", "per_page": 50}
})

# Search issues
result = await tool.execute({
    "action": "search_issues",
    "params": {"query": "repo:owner/repo is:issue is:open bug", "per_page": 50}
})
```

## Connector Spec

```python
GITHUB_CONNECTOR_SPEC = ConnectorSpec(
    name="github",
    description="GitHub API connector with token authentication",
    type="api_key",
    config_schema={
        "type": "object",
        "properties": {
            "token": {"type": "string", "description": "GitHub personal access token"},
            "base_url": {"type": "string", "default": "https://api.github.com"},
            "timeout": {"type": "integer", "default": 30},
            "per_page": {"type": "integer", "default": 100}
        },
        "required": ["token"],
    },
    capabilities=["repos", "issues", "pulls", "actions", "search", "files"],
    rate_limits={"requests_per_hour": 5000},
    auth_config={"type": "bearer_token"},
)
```

## Rate Limits

- **Authenticated**: 5,000 requests/hour
- **Search API**: 30 requests/minute
- **GraphQL**: 5,000 points/hour

Check headers:
```
X-RateLimit-Limit: 5000
X-RateLimit-Remaining: 4999
X-RateLimit-Reset: 1699999999
```

## Error Handling

```python
try:
    result = await tool.execute({"action": "create_repo", "params": {...}})
    if not result.success:
        if "403" in str(result.error):
            # Rate limited or permission denied
        elif "422" in str(result.error):
            # Validation error (repo exists, etc.)
except Exception as e:
    logger.error(f"GitHub error: {e}")
```

## Best Practices

1. **Use appropriate scopes** - Minimal required scopes
2. **Handle rate limits** - Exponential backoff on 403
3. **Batch operations** - Use batch APIs where available
4. **Cache results** - Reduce API calls
5. **Handle pagination** - Use `per_page` and iterate