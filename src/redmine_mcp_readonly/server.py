"""Entry point: builds the MCP server and runs it over stdio."""

import logging
import sys

from mcp.server.mcpserver import MCPServer

from .client import RedmineReader
from .config import ConfigurationError, load_settings
from .tools import register_tools

SERVER_NAME = "redmine-readonly"
INSTRUCTIONS = (
    "Read-only access to Redmine. Nothing in Redmine can be created, changed or deleted "
    "through this server: to post a note or change an issue, write the text and let the user do it."
)


def build_server(reader: RedmineReader) -> MCPServer:
    server = MCPServer(name=SERVER_NAME, instructions=INSTRUCTIONS)
    register_tools(server, reader)
    return server


def main() -> None:
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        settings = load_settings()
    except ConfigurationError as error:
        sys.exit(f"redmine-mcp-readonly: {error}")
    reader = RedmineReader(settings)
    try:
        build_server(reader).run("stdio")
    finally:
        reader.close()
