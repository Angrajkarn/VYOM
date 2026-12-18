"""GitHub Connector - GitHub API operations with authentication."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import httpx

from packages.plugin_sdk.base import BaseConnector, ToolResult
from packages.plugin_sdk.manifest import ConnectorSpec, Permission
from packages.shared.types import ToolPermission

logger = logging.getLogger(__name__)

# GitHub API base URL
GITHUB_API_URL = "https://api.github.com"

@dataclass
class GitHubConfig:
    """GitHub connector configuration."""
    token: Optional[str] = None  # Personal access token or GitHub App token
    base_url: str = GITHUB_API_URL
    timeout: int = 30
    per_page: int = 100

class GitHubConnector:
    """GitHub API connector with token authentication."""

    def __init__(self, config: Optional[GitHubConfig] = None):
        self.config = config or GitHubConfig()
        self._client: Optional[httpx.AsyncClient] = None

    async def initialize(self) -> bool:
        """Initialize HTTP client with authentication."""
        if not self.config.token:
            # Try to get token from environment
            self.config.token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN")

        if not self.config.token:
            logger.warning("No GitHub token provided. Some operations may be limited.")
            # Continue without auth for public operations

        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.config.token:
            headers["Authorization"] = f"Bearer {self.config.token}"

        self._client = httpx.AsyncClient(
            base_url=self.config.base_url,
            headers=headers,
            timeout=self.config.timeout,
        )
        return True

    async def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict] = None,
        json: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Make HTTP request to GitHub API."""
        if not self._client:
            await self.initialize()

        url = path if path.startswith("/") else f"/{path}"
        response = await self._client.request(
            method=method,
            url=url,
            params=params,
            json=json,
        )
        response.raise_for_status()
        return response.json()

    # Repository operations
    async def get_repo(self, owner: str, repo: str) -> Dict[str, Any]:
        """Get repository information."""
        return await self._request("GET", f"/repos/{owner}/{repo}")

    async def list_repos(
        self,
        owner: Optional[str] = None,
        type: str = "all",
        sort: str = "updated",
        direction: str = "desc",
        per_page: int = 100,
    ) -> List[Dict[str, Any]]:
        """List repositories for user or organization."""
        if owner:
            path = f"/users/{owner}/repos" if not self._is_org(owner) else f"/orgs/{owner}/repos"
        else:
            path = "/user/repos"

        params = {
            "type": type,
            "sort": sort,
            "direction": direction,
            "per_page": per_page,
        }
        return await self._request("GET", path, params=params)

    async def create_repo(
        self,
        name: str,
        description: Optional[str] = None,
        private: bool = False,
        auto_init: bool = True,
        org: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a new repository."""
        if org:
            path = f"/orgs/{org}/repos"
        else:
            path = "/user/repos"

        data = {
            "name": name,
            "description": description,
            "private": private,
            "auto_init": auto_init,
        }
        return await self._request("POST", path, json=data)

    async def delete_repo(self, owner: str, repo: str) -> bool:
        """Delete a repository."""
        try:
            await self._request("DELETE", f"/repos/{owner}/{repo}")
            return True
        except Exception:
            return False

    # File operations
    async def get_file(
        self,
        owner: str,
        repo: str,
        path: str,
        ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get file contents."""
        params = {"ref": ref} if ref else None
        return await self._request("GET", f"/repos/{owner}/{repo}/contents/{path}", params={"ref": ref} if ref else None)

    async def create_or_update_file(
        self,
        owner: str,
        repo: str,
        path: str,
        content: str,
        message: str,
        branch: Optional[str] = None,
        sha: Optional[str] = None,
        committer: Optional[Dict[str, str]] = None,
        author: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Create or update a file."""
        content_b64 = base64.b64encode(content.encode()).decode()
        data = {
            "message": message,
            "content": content_b64,
        }
        if branch:
            data["branch"] = branch
        if sha:
            data["sha"] = sha
        if committer:
            data["committer"] = committer
        if author:
            data["author"] = author

        return await self._request("PUT", f"/repos/{owner}/{repo}/contents/{path}", json=data)

    async def delete_file(
        self,
        owner: str,
        repo: str,
        path: str,
        message: str,
        sha: str,
        branch: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Delete a file."""
        data = {"message": message, "sha": sha}
        if branch:
            data["branch"] = branch
        return await self._request("DELETE", f"/repos/{owner}/{repo}/contents/{path}", json=data)

    # Issue operations
    async def list_issues(
        self,
        owner: str,
        repo: str,
        state: str = "open",
        labels: Optional[List[str]] = None,
        assignee: Optional[str] = None,
        per_page: int = 100,
    ) -> List[Dict[str, Any]]:
        """List issues."""
        params = {"state": state, "per_page": 100}
        if labels:
            params["labels"] = ",".join(labels)
        if assignee:
            params["assignee"] = assignee
        return await self._request("GET", f"/repos/{owner}/{repo}/issues", params=params)

    async def create_issue(
        self,
        owner: str,
        repo: str,
        title: str,
        body: Optional[str] = None,
        assignees: Optional[List[str]] = None,
        labels: Optional[List[str]] = None,
        milestone: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Create an issue."""
        data = {"title": title}
        if body:
            data["body"] = body
        if assignees:
            data["assignees"] = assignees
        if labels:
            data["labels"] = labels
        if milestone:
            data["milestone"] = milestone

        return await self._request("POST", f"/repos/{owner}/{repo}/issues", json=data)

    async def update_issue(
        self,
        owner: str,
        repo: str,
        issue_number: int,
        title: Optional[str] = None,
        body: Optional[str] = None,
        state: Optional[str] = None,
        assignees: Optional[List[str]] = None,
        labels: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Update an issue."""
        data = {}
        if title:
            data["title"] = title
        if body:
            data["body"] = body
        if state:
            data["state"] = state
        if assignees:
            data["assignees"] = assignees
        if labels:
            data["labels"] = labels

        return await self._request("PATCH", f"/repos/{owner}/{repo}/issues/{issue_number}", json=data)

    # Pull Request operations
    async def list_pulls(
        self,
        owner: str,
        repo: str,
        state: str = "open",
        head: Optional[str] = None,
        base: Optional[str] = None,
        per_page: int = 100,
    ) -> List[Dict[str, Any]]:
        """List pull requests."""
        params = {"state": state, "per_page": 100}
        if head:
            params["head"] = head
        if base:
            params["base"] = base
        return await self._request("GET", f"/repos/{owner}/{repo}/pulls", params=params)

    async def create_pull(
        self,
        owner: str,
        repo: str,
        title: str,
        head: str,
        base: str,
        body: Optional[str] = None,
        draft: bool = False,
    ) -> Dict[str, Any]:
        """Create a pull request."""
        data = {
            "title": title,
            "head": head,
            "base": base,
            "draft": draft,
        }
        if body:
            data["body"] = body
        return await self._request("POST", f"/repos/{owner}/{repo}/pulls", json=data)

    async def merge_pull(
        self,
        owner: str,
        repo: str,
        pull_number: int,
        commit_title: Optional[str] = None,
        commit_message: Optional[str] = None,
        merge_method: str = "merge",
    ) -> Dict[str, Any]:
        """Merge a pull request."""
        data = {"merge_method": merge_method}
        if commit_title:
            data["commit_title"] = commit_title
        if commit_message:
            data["commit_message"] = commit_message
        return await self._request("PUT", f"/repos/{owner}/{repo}/pulls/{pull_number}/merge", json=data)

    # Workflow/Action operations
    async def list_workflows(self, owner: str, repo: str) -> List[Dict[str, Any]]:
        """List GitHub Actions workflows."""
        return await self._request("GET", f"/repos/{owner}/{repo}/actions/workflows")

    async def run_workflow(
        self,
        owner: str,
        repo: str,
        workflow_id: str,
        ref: str,
        inputs: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Trigger a workflow run."""
        data = {"ref": ref}
        if inputs:
            data["inputs"] = inputs
        return await self._request("POST", f"/repos/{owner}/{repo}/actions/workflows/{workflow_id}/dispatches", json=data)

    async def list_workflow_runs(
        self,
        owner: str,
        repo: str,
        workflow_id: Optional[str] = None,
        status: Optional[str] = None,
        per_page: int = 100,
    ) -> List[Dict[str, Any]]:
        """List workflow runs."""
        path = f"/repos/{owner}/{repo}/actions/runs"
        if workflow_id:
            path = f"/repos/{owner}/{repo}/actions/workflows/{workflow_id}/runs"

        params = {"per_page": per_page}
        if status:
            params["status"] = status
        return await self._request("GET", path, params=params)

    # Search
    async def search_code(
        self,
        query: str,
        per_page: int = 100,
    ) -> Dict[str, Any]:
        """Search code."""
        params = {"q": query, "per_page": per_page}
        return await self._request("GET", "/search/code", params=params)

    async def search_repos(
        self,
        query: str,
        per_page: int = 100,
    ) -> Dict[str, Any]:
        """Search repositories."""
        params = {"q": query, "per_page": per_page}
        return await self._request("GET", "/search/repositories", params=params)

    async def search_issues(
        self,
        query: str,
        per_page: int = 100,
    ) -> Dict[str, Any]:
        """Search issues."""
        params = {"q": query, "per_page": per_page}
        return await self._request("GET", "/search/issues", params=params)

    def _is_org(self, name: str) -> bool:
        """Check if name is an organization (simplified)."""
        # In practice, you'd check via API
        return False

    async def close(self):
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None


class GitHubToolConnector:
    """GitHub connector as a VYOM tool."""

    def __init__(self, connector: GitHubConnector):
        self.connector = connector

    async def execute(self, input_data: Dict[str, Any]) -> ToolResult:
        """Execute GitHub tool action."""
        action = input_data.get("action")
        params = input_data.get("params", {})

        try:
            if action == "get_repo":
                result = await self.connector.get_repo(**params)
                return ToolResult(success=True, output=result)

            elif action == "list_repos":
                result = await self.connector.list_repos(**params)
                return ToolResult(success=True, output=result)

            elif action == "create_repo":
                result = await self.connector.create_repo(**params)
                return ToolResult(success=True, output=result)

            elif action == "get_file":
                result = await self.connector.get_file(**params)
                return ToolResult(success=True, output=result)

            elif action == "create_or_update_file":
                result = await self.connector.create_or_update_file(**params)
                return ToolResult(success=True, output=result)

            elif action == "delete_file":
                result = await self.connector.delete_file(**params)
                return ToolResult(success=True, output=result)

            elif action == "list_issues":
                result = await self.connector.list_issues(**params)
                return ToolResult(success=True, output=result)

            elif action == "create_issue":
                result = await self.connector.create_issue(**params)
                return ToolResult(success=True, output=result)

            elif action == "update_issue":
                result = await self.connector.update_issue(**params)
                return ToolResult(success=True, output=result)

            elif action == "list_pulls":
                result = await self.connector.list_pulls(**params)
                return ToolResult(success=True, output=result)

            elif action == "create_pull":
                result = await self.connector.create_pull(**params)
                return ToolResult(success=True, output=result)

            elif action == "merge_pull":
                result = await self.connector.merge_pull(**params)
                return ToolResult(success=True, output=result)

            elif action == "list_workflows":
                result = await self.connector.list_workflows(**params)
                return ToolResult(success=True, output=result)

            elif action == "run_workflow":
                result = await self.connector.run_workflow(**params)
                return ToolResult(success=True, output=result)

            elif action == "list_workflow_runs":
                result = await self.connector.list_workflow_runs(**params)
                return ToolResult(success=True, output=result)

            elif action == "search_code":
                result = await self.connector.search_code(**params)
                return ToolResult(success=True, output=result)

            elif action == "search_repos":
                result = await self.connector.search_repos(**params)
                return ToolResult(success=True, output=result)

            elif action == "search_issues":
                result = await self.connector.search_issues(**params)
                return ToolResult(success=True, output=result)

            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown action: {action}",
                )

        except Exception as e:
            return ToolResult(success=False, error=str(e))


# Connector specification for plugin registry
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