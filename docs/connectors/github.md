# GitHub Connector

GitHub API connector with token authentication for repositories, issues, pull requests, Actions, and more.

## Configuration

```python
from connectors import GitHubConnector, GitHubConfig

config = GitHubConfig(
    token="ghp_your-personal-access-token",
    base_url="https://api.github.com",
    timeout=30,
    per_page=100
)

connector = GitHubConnector(config)
await connector.initialize()
```

## Setup

1. Generate Personal Access Token at [GitHub Settings > Developer settings > Personal access tokens](https://github.com/settings/tokens)
2. Select scopes:
   - `repo` - Full repository access
   - `workflow` - GitHub Actions
   - `admin:org` - Organization management
   - `read:org` - Read organization data
3. Set `GITHUB_TOKEN` environment variable or pass in config

## Tool Actions

### Repository Operations

#### Get Repository
```python
result = await tool.execute({
    "action": "get_repo",
    "params": {"owner": "octocat", "repo": "Hello-World"}
})
```

#### List Repositories
```python
result = await tool.execute({
    "action": "list_repos",
    "params": {
        "owner": "octocat",        # Optional: user/org
        "type": "all",             # all, public, private, forks, sources, member
        "sort": "updated",         # created, updated, pushed, full_name
        "direction": "desc",       # asc, desc
        "per_page": 100
    }
})
```

#### Create Repository
```python
result = await tool.execute({
    "action": "create_repo",
    "params": {
        "name": "new-repo",
        "description": "My new repository",
        "private": False,
        "auto_init": True,
        "org": "my-org"  # Optional: create in organization
    }
})
```

#### Delete Repository
```python
result = await tool.execute({
    "action": "delete_repo",
    "params": {"owner": "owner", "repo": "repo-name"}
})
```

### File Operations

#### Get File
```python
result = await tool.execute({
    "action": "get_file",
    "params": {
        "owner": "owner",
        "repo": "repo",
        "path": "path/to/file.py",
        "ref": "main"  # Optional: branch/tag/commit
    }
})
```

#### Create/Update File
```python
result = await tool.execute({
    "action": "create_or_update_file",
    "params": {
        "owner": "owner",
        "repo": "repo",
        "path": "path/to/file.py",
        "content": "print('hello world')",
        "message": "Add new file",
        "branch": "feature-branch",  # Optional
        "sha": "existing-file-sha",  # Required for updates
        "committer": {"name": "Bot", "email": "bot@example.com"},
        "author": {"name": "Author", "email": "author@example.com"}
    }
})
```

#### Delete File
```python
result = await tool.execute({
    "action": "delete_file",
    "params": {
        "owner": "owner",
        "repo": "repo",
        "path": "path/to/file.py",
        "message": "Remove file",
        "sha": "file-sha",
        "branch": "feature-branch"
    }
})
```

### Issue Operations

#### List Issues
```python
result = await tool.execute({
    "action": "list_issues",
    "params": {
        "owner": "owner",
        "repo": "repo",
        "state": "open",        # open, closed, all
        "labels": ["bug", "enhancement"],
        "assignee": "octocat",
        "per_page": 100
    }
})
```

#### Create Issue
```python
result = await tool.execute({
    "action": "create_issue",
    "params": {
        "owner": "owner",
        "repo": "repo",
        "title": "Bug: Login fails",
        "body": "Steps to reproduce:\n1. ...\n2. ...",
        "assignees": ["octocat"],
        "labels": ["bug", "high-priority"],
        "milestone": 1
    }
})
```

#### Update Issue
```python
result = await tool.execute({
    "action": "update_issue",
    "params": {
        "owner": "owner",
        "repo": "repo",
        "issue_number": 123,
        "title": "Updated title",
        "state": "closed",
        "assignees": ["user1", "user2"],
        "labels": ["bug", "fixed"]
    }
})
```

### Pull Request Operations

#### List Pull Requests
```python
result = await tool.execute({
    "action": "list_pulls",
    "params": {
        "owner": "owner",
        "repo": "repo",
        "state": "open",      # open, closed, all
        "head": "feature-branch",
        "base": "main",
        "per_page": 100
    }
})
```

#### Create Pull Request
```python
result = await tool.execute({
    "action": "create_pull",
    "params": {
        "owner": "owner",
        "repo": "repo",
        "title": "Add new feature",
        "head": "feature-branch",
        "base": "main",
        "body": "Description of changes",
        "draft": False
    }
})
```

#### Merge Pull Request
```python
result = await tool.execute({
    "action": "merge_pull",
    "params": {
        "owner": "owner",
        "repo": "repo",
        "pull_number": 42,
        "commit_title": "Merge PR #42",
        "commit_message": "Merge feature branch",
        "merge_method": "squash"  # merge, squash, rebase
    }
})
```

### GitHub Actions

#### List Workflows
```python
result = await tool.execute({
    "action": "list_workflows",
    "params": {"owner": "owner", "repo": "repo"}
})
```

#### Trigger Workflow
```python
result = await tool.execute({
    "action": "run_workflow",
    "params": {
        "owner": "owner",
        "repo": "repo",
        "workflow_id": "ci.yml",
        "ref": "main",
        "inputs": {"environment": "production", "version": "1.0.0"}
    }
})
```

#### List Workflow Runs
```python
result = await tool.execute({
    "action": "list_workflow_runs",
    "params": {
        "owner": "owner",
        "repo": "repo",
        "workflow_id": "ci.yml",  # Optional
        "status": "completed",    # completed, in_progress, queued
        "per_page": 50
    }
})
```

### Search Operations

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

## Configuration

```python
config = GitHubConfig(
    token="ghp_your-personal-access-token",
    base_url="https://api.github.com",
    timeout=30,
    per_page=100
)

connector = GitHubConnector(config)
await connector.initialize()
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
            "per_page": {"type": "integer", "default": 100},
        },
        "required": ["token"],
    },
    capabilities=["repos", "issues", "pulls", "actions", "search", "files"],
    rate_limits={"requests_per_hour": 5000},
    auth_config={"type": "bearer_token"},
)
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

## Rate Limits

- **Authenticated**: 5,000 requests/hour
- **Search API**: 30 requests/minute
- **GraphQL**: 5,000 points/hour

Check headers:
```python
# X-RateLimit-Limit: 5000
# X-RateLimit-Remaining: 4999
# X-RateLimit-Reset: 1699999999
```

## Best Practices

1. **Use appropriate scopes** - Minimal required scopes
2. **Handle rate limits** - Exponential backoff on 403
3. **Batch operations** - Use batch APIs where possible
4. **Cache results** - Reduce API calls
5. **Handle pagination** - Use `per_page` and iterate