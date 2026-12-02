# redmine-mcp-readonly

A read-only [MCP](https://modelcontextprotocol.io) server for Redmine. An AI assistant can read issues through it; it **cannot create, change or delete anything** in Redmine.

## Why it cannot write

- `RedmineReader` (`src/redmine_mcp_readonly/client.py`) is the only code that talks to Redmine, and the only HTTP verb it sends is `GET`. There is no generic request method another verb could go through.
- API paths must match `/<letters, digits, -, _, />.json`; attachment downloads must stay on the Redmine origin under `/attachments/download/`. Redirects are never followed, so the API key never leaves the Redmine host.
- Every tool is annotated `readOnlyHint`.
- `tests/test_read_only_guarantee.py` fails if any write verb or generic request call appears in the source, and checks that every tool sends only `GET` requests.

Redmine still applies the API key user's permissions: the server sees what that user sees.

## Tools

| Tool | Redmine endpoint |
|---|---|
| `get_issue` | `/issues/{id}.json` with journals (private notes included when visible), attachments, relations, subtasks, watchers |
| `list_issues` | `/issues.json` (project, status, assigned to me, sort, pagination) |
| `search_issues` | `/search.json` or `/projects/{project}/search.json`, issues only |
| `get_attachment` | `/attachments/{id}.json`, then downloads the file to a local cache |
| `get_current_user` | `/users/current.json` |
| `list_projects` | `/projects.json` |
| `list_versions` | `/projects/{project}/versions.json` |
| `list_time_entries` | `/time_entries.json` (issue, project, date range) |

## Install

```bash
pipx install git+https://github.com/nmetahri/redmine-mcp-server-readonly.git
```

## Configure

Environment variables, read at startup:

| Variable | Required | Default |
|---|---|---|
| `REDMINE_URL` | yes | |
| `REDMINE_API_KEY` | yes | |
| `REDMINE_ATTACHMENTS_DIR` | no | `~/.cache/redmine-mcp-readonly/attachments` |
| `REDMINE_TIMEOUT` | no | `30` (seconds) |

Keep the API key out of files: export it from a secret manager (for example [claude-secrets](https://github.com/AmphiBee/claude-secrets)) so the server inherits it from the shell.

Register it in Claude Code (stdio, started on demand):

```bash
claude mcp add redmine --scope user -- redmine-mcp-readonly
```

## Develop

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
```

## Credits

Forked from [jztan/redmine-mcp-server](https://github.com/jztan/redmine-mcp-server) (MIT), then rewritten from scratch as a minimal read-only server.
