"""HTTP client that can only read from Redmine.

The read-only guarantee lives here: the only HTTP verb this module sends is
GET, through ``_get``. There is no generic request method to call with another
verb, and every path or URL is checked before the request leaves.
"""

import re
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlsplit

import httpx
from mcp.server.mcpserver.exceptions import ToolError

from .config import Settings

API_KEY_HEADER = "X-Redmine-API-Key"
API_PATH_PATTERN = re.compile(r"^/[A-Za-z0-9_\-/]+\.json$")
ATTACHMENT_DOWNLOAD_PREFIX = "/attachments/download/"
UNSAFE_FILE_NAME_CHARACTERS = re.compile(r"[^\w.\-]")
MAX_ATTACHMENT_BYTES = 50 * 1024 * 1024

ERROR_MESSAGES = {
    401: "Redmine rejected the API key.",
    403: "The API key's user is not allowed to see this.",
    404: "Not found in Redmine.",
}


class RedmineError(ToolError):
    """Raised when Redmine answers with an error or a request is refused locally.

    A ``ToolError`` so the message reaches the assistant as the tool's error.
    """


class RedmineReader:
    """Sends GET requests to a single Redmine instance."""

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None) -> None:
        self._origin = _origin_of(settings.redmine_url)
        self._download_path_prefix = urlsplit(settings.redmine_url).path + ATTACHMENT_DOWNLOAD_PREFIX
        self._attachments_dir = settings.attachments_dir
        self._http = httpx.Client(
            base_url=settings.redmine_url,
            headers={API_KEY_HEADER: settings.api_key, "Accept": "application/json"},
            timeout=settings.timeout_seconds,
            follow_redirects=False,
            transport=transport,
        )

    def get_json(self, path: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
        if not API_PATH_PATTERN.fullmatch(path):
            raise RedmineError(f"Refused API path {path!r}.")
        return self._get(path, params).json()

    def download_attachment(self, attachment: Mapping[str, Any]) -> Path:
        content_url = str(attachment["content_url"])
        self._ensure_download_url(content_url)
        if int(attachment.get("filesize", 0)) > MAX_ATTACHMENT_BYTES:
            raise RedmineError(f"Attachment larger than {MAX_ATTACHMENT_BYTES} bytes, not downloaded.")
        target = self._attachments_dir / str(attachment["id"]) / _safe_file_name(str(attachment["filename"]))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self._get(content_url).content)
        return target

    def close(self) -> None:
        self._http.close()

    def _get(self, url: str, params: Mapping[str, Any] | None = None) -> httpx.Response:
        try:
            response = self._http.get(url, params=params)
        except httpx.HTTPError as error:
            raise RedmineError(f"Could not reach Redmine: {error}") from error
        if response.is_error or response.is_redirect:
            raise RedmineError(ERROR_MESSAGES.get(response.status_code, f"Redmine answered HTTP {response.status_code}."))
        return response

    def _ensure_download_url(self, url: str) -> None:
        path = urlsplit(url).path
        if _origin_of(url) != self._origin or not path.startswith(self._download_path_prefix) or ".." in path:
            raise RedmineError(f"Refused download URL outside {self._origin}{self._download_path_prefix}.")


def _origin_of(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def _safe_file_name(file_name: str) -> str:
    base_name = Path(file_name).name or "attachment"
    return UNSAFE_FILE_NAME_CHARACTERS.sub("_", base_name)
