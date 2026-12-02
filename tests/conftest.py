import asyncio
from pathlib import Path
from typing import Any

import httpx
import pytest

from redmine_mcp_readonly.client import RedmineReader
from redmine_mcp_readonly.config import Settings
from redmine_mcp_readonly.server import build_server

REDMINE_URL = "https://redmine.example.test"
API_KEY = "test-api-key"
ATTACHMENT_ID = 7
ATTACHMENT = {
    "id": ATTACHMENT_ID,
    "filename": "capture.png",
    "filesize": 4,
    "content_url": f"{REDMINE_URL}/attachments/download/{ATTACHMENT_ID}/capture.png",
}
CANNED_RESPONSES: dict[str, Any] = {
    f"/attachments/{ATTACHMENT_ID}.json": {"attachment": ATTACHMENT},
    "/users/current.json": {"user": {"id": 1, "login": "tester"}},
}


class RecordingRedmine:
    """Fake Redmine that answers every request and remembers them."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        if path.startswith("/attachments/download/"):
            return httpx.Response(200, content=b"\x89PNG")
        if path.startswith("/issues/") and path != "/issues.json":
            return httpx.Response(200, json={"issue": {"id": int(Path(path).stem)}})
        return httpx.Response(200, json=CANNED_RESPONSES.get(path, {"total_count": 0}))


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        redmine_url=REDMINE_URL,
        api_key=API_KEY,
        attachments_dir=tmp_path / "attachments",
        timeout_seconds=5.0,
    )


@pytest.fixture
def fake_redmine() -> RecordingRedmine:
    return RecordingRedmine()


@pytest.fixture
def reader(settings: Settings, fake_redmine: RecordingRedmine) -> RedmineReader:
    return RedmineReader(settings, transport=httpx.MockTransport(fake_redmine.handle))


@pytest.fixture
def call_tool(reader: RedmineReader):
    server = build_server(reader)

    def call(name: str, arguments: dict[str, Any] | None = None):
        return asyncio.run(server.call_tool(name, arguments or {}))

    return call
