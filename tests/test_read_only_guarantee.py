"""The guarantee this project exists for: nothing can be written to Redmine."""

import asyncio
import re
from pathlib import Path

from redmine_mcp_readonly.server import build_server

SOURCE_DIR = Path(__file__).resolve().parent.parent / "src" / "redmine_mcp_readonly"
FORBIDDEN_HTTP_CALLS = re.compile(r"\.(post|put|patch|delete|request|send|stream)\(|\bmethod\s*=")

SAMPLE_ARGUMENTS = {
    "get_issue": {"issue_id": 42},
    "list_issues": {"project": "website", "status": "all", "assigned_to_me": True},
    "search_issues": {"query": "checkout", "project": "website", "open_only": True},
    "get_attachment": {"attachment_id": 7},
    "get_current_user": {},
    "list_projects": {},
    "list_versions": {"project": "website"},
    "list_time_entries": {"issue_id": 42, "from_date": "2026-01-01", "to_date": "2026-01-31"},
}


def test_source_contains_no_write_capable_http_call():
    offenders = [
        f"{path.name}:{number}: {line.strip()}"
        for path in SOURCE_DIR.rglob("*.py")
        for number, line in enumerate(path.read_text().splitlines(), start=1)
        if FORBIDDEN_HTTP_CALLS.search(line)
    ]
    assert offenders == []


def test_every_tool_is_covered_by_this_test(reader):
    tool_names = {tool.name for tool in asyncio.run(build_server(reader).list_tools())}
    assert tool_names == set(SAMPLE_ARGUMENTS)


def test_every_tool_is_annotated_read_only(reader):
    for tool in asyncio.run(build_server(reader).list_tools()):
        assert tool.annotations.read_only_hint is True, tool.name
        assert tool.annotations.destructive_hint is False, tool.name


def test_every_tool_sends_only_get_requests(call_tool, fake_redmine):
    for name, arguments in SAMPLE_ARGUMENTS.items():
        result = call_tool(name, arguments)
        assert not result.is_error, name

    assert fake_redmine.requests
    assert {request.method for request in fake_redmine.requests} == {"GET"}
