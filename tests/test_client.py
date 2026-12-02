import httpx
import pytest

from redmine_mcp_readonly.client import MAX_ATTACHMENT_BYTES, RedmineError, RedmineReader
from tests.conftest import API_KEY, ATTACHMENT, REDMINE_URL


def reader_answering(settings, status_code: int, **response_kwargs) -> RedmineReader:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, **response_kwargs)

    return RedmineReader(settings, transport=httpx.MockTransport(handle))


def test_sends_the_api_key_header(reader, fake_redmine):
    reader.get_json("/users/current.json")
    assert fake_redmine.requests[0].headers["X-Redmine-API-Key"] == API_KEY


@pytest.mark.parametrize(
    "path",
    ["/issues/../users.json", "/issues/1.json?key=x", "issues.json", "/issues/1", "//evil.test/x.json"],
)
def test_refuses_paths_outside_the_json_api(reader, fake_redmine, path):
    with pytest.raises(RedmineError):
        reader.get_json(path)
    assert fake_redmine.requests == []


def test_never_follows_redirects(settings):
    reader = reader_answering(settings, 302, headers={"Location": "https://elsewhere.test/"})
    with pytest.raises(RedmineError):
        reader.get_json("/issues/1.json")


@pytest.mark.parametrize(
    ("status_code", "message"),
    [(401, "rejected the API key"), (403, "not allowed"), (404, "Not found"), (500, "HTTP 500")],
)
def test_turns_http_errors_into_readable_messages(settings, status_code, message):
    reader = reader_answering(settings, status_code)
    with pytest.raises(RedmineError, match=message):
        reader.get_json("/issues/1.json")


def test_downloads_an_attachment_under_a_safe_name(reader):
    attachment = {**ATTACHMENT, "filename": "../../etc/pass wd"}
    path = reader.download_attachment(attachment)
    assert path.name == "pass_wd"
    assert path.parent.name == str(ATTACHMENT["id"])
    assert path.read_bytes() == b"\x89PNG"


@pytest.mark.parametrize(
    "content_url",
    [
        "https://elsewhere.test/attachments/download/7/capture.png",
        f"{REDMINE_URL}/issues/7.json",
        f"{REDMINE_URL}/attachments/download/../../users/current.json",
    ],
)
def test_refuses_downloads_outside_redmine_attachments(reader, fake_redmine, content_url):
    with pytest.raises(RedmineError):
        reader.download_attachment({**ATTACHMENT, "content_url": content_url})
    assert fake_redmine.requests == []


def test_refuses_oversized_attachments(reader, fake_redmine):
    with pytest.raises(RedmineError):
        reader.download_attachment({**ATTACHMENT, "filesize": MAX_ATTACHMENT_BYTES + 1})
    assert fake_redmine.requests == []
