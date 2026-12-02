"""MCP tools. Each one reads from Redmine through ``RedmineReader`` and nothing else."""

import re
from datetime import date
from typing import Any, Literal

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from .client import RedmineError, RedmineReader

ISSUE_INCLUDES = "journals,attachments,relations,children,watchers"
PROJECT_IDENTIFIER_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_\-]*$")
DEFAULT_PAGE_SIZE = 25
MAX_PAGE_SIZE = 100
STATUS_FILTERS = {"open": "open", "closed": "closed", "all": "*"}

READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=True,
)

IssueStatus = Literal["open", "closed", "all"]


def register_tools(server: MCPServer, reader: RedmineReader) -> None:
    """Expose the read-only tools on ``server``."""

    @server.tool(annotations=READ_ONLY)
    def get_issue(issue_id: int) -> dict[str, Any]:
        """Get one issue with its journals (private notes included when visible), attachments, relations, subtasks and watchers."""
        return reader.get_json(f"/issues/{issue_id}.json", {"include": ISSUE_INCLUDES})["issue"]

    @server.tool(annotations=READ_ONLY)
    def list_issues(
        project: str | None = None,
        status: IssueStatus = "open",
        assigned_to_me: bool = False,
        sort: str = "updated_on:desc",
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
    ) -> dict[str, Any]:
        """List issues, newest update first. `project` is a project identifier or numeric id."""
        params: dict[str, Any] = {"status_id": STATUS_FILTERS[status], "sort": sort, **_page(limit, offset)}
        if project:
            params["project_id"] = _project(project)
        if assigned_to_me:
            params["assigned_to_id"] = "me"
        return reader.get_json("/issues.json", params)

    @server.tool(annotations=READ_ONLY)
    def search_issues(
        query: str,
        project: str | None = None,
        open_only: bool = False,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Full-text search in issue subjects, descriptions and notes."""
        path = f"/projects/{_project(project)}/search.json" if project else "/search.json"
        params: dict[str, Any] = {"q": query, "issues": 1, **_page(limit, offset)}
        if open_only:
            params["open_issues"] = 1
        return reader.get_json(path, params)

    @server.tool(annotations=READ_ONLY)
    def get_attachment(attachment_id: int) -> dict[str, Any]:
        """Download an attachment to a local cache and return its metadata and local path (readable with Read)."""
        attachment = reader.get_json(f"/attachments/{attachment_id}.json")["attachment"]
        local_path = reader.download_attachment(attachment)
        return {"attachment": attachment, "local_path": str(local_path)}

    @server.tool(annotations=READ_ONLY)
    def get_current_user() -> dict[str, Any]:
        """Get the Redmine user the API key belongs to."""
        return reader.get_json("/users/current.json")["user"]

    @server.tool(annotations=READ_ONLY)
    def list_projects(limit: int = DEFAULT_PAGE_SIZE, offset: int = 0) -> dict[str, Any]:
        """List the projects visible to the API key's user."""
        return reader.get_json("/projects.json", _page(limit, offset))

    @server.tool(annotations=READ_ONLY)
    def list_versions(project: str) -> dict[str, Any]:
        """List a project's versions (milestones, releases)."""
        return reader.get_json(f"/projects/{_project(project)}/versions.json")

    @server.tool(annotations=READ_ONLY)
    def list_time_entries(
        issue_id: int | None = None,
        project: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
    ) -> dict[str, Any]:
        """List time entries, filtered by issue, project and date range."""
        params: dict[str, Any] = _page(limit, offset)
        if issue_id is not None:
            params["issue_id"] = issue_id
        if project:
            params["project_id"] = _project(project)
        if from_date:
            params["from"] = from_date.isoformat()
        if to_date:
            params["to"] = to_date.isoformat()
        return reader.get_json("/time_entries.json", params)


def _page(limit: int, offset: int) -> dict[str, int]:
    return {"limit": min(max(limit, 1), MAX_PAGE_SIZE), "offset": max(offset, 0)}


def _project(project: str) -> str:
    if not PROJECT_IDENTIFIER_PATTERN.fullmatch(project):
        raise RedmineError(f"Invalid project identifier {project!r}.")
    return project
