import json

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from redmine_mcp_readonly.tools import ISSUE_INCLUDES, MAX_PAGE_SIZE


def last_request(fake_redmine):
    return fake_redmine.requests[-1]


def test_get_issue_includes_journals_and_attachments(call_tool, fake_redmine):
    call_tool("get_issue", {"issue_id": 42})
    request = last_request(fake_redmine)
    assert request.url.path == "/issues/42.json"
    assert request.url.params["include"] == ISSUE_INCLUDES


def test_list_issues_translates_filters(call_tool, fake_redmine):
    call_tool("list_issues", {"project": "website", "status": "all", "assigned_to_me": True, "limit": 500})
    params = last_request(fake_redmine).url.params
    assert params["project_id"] == "website"
    assert params["status_id"] == "*"
    assert params["assigned_to_id"] == "me"
    assert params["limit"] == str(MAX_PAGE_SIZE)


def test_search_issues_is_scoped_to_a_project(call_tool, fake_redmine):
    call_tool("search_issues", {"query": "checkout", "project": "website"})
    request = last_request(fake_redmine)
    assert request.url.path == "/projects/website/search.json"
    assert request.url.params["issues"] == "1"


def test_get_attachment_returns_a_local_path(call_tool, settings):
    result = call_tool("get_attachment", {"attachment_id": 7})
    payload = json.loads(result.content[0].text)
    assert payload["local_path"].startswith(str(settings.attachments_dir))


def test_invalid_project_identifier_is_refused_before_any_request(call_tool, fake_redmine):
    with pytest.raises(ToolError, match="Invalid project identifier"):
        call_tool("list_versions", {"project": "../admin"})
    assert fake_redmine.requests == []
