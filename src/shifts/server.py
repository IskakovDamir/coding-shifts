"""Calls to `who-europe-mcp` over MCP (stdio), with every result stored next to its request and retrieval time.

Copied from central-asia-yll (src/cayll/server.py) on 2026-12-08.

Results go to ``data/raw/`` (kept out of git because of the WHO Mortality Database terms) and each stored file is
listed in ``data/manifest.csv`` (in git) with its SHA-256, so a number can be traced to the exact stored answer.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import sys
from contextlib import AsyncExitStack
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Self

from mcp.client import Client
from mcp.client.stdio import StdioServerParameters

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "manifest.csv"
MANIFEST_FIELDS = ["path", "sha256", "retrieved_at", "tool", "arguments", "source_files"]


def utc_now() -> str:
    """Current UTC time, ISO 8601 with seconds."""
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def slug(text: str) -> str:
    """A file-name-safe version of a query."""
    return re.sub(r"[^A-Za-z0-9.+-]+", "_", text).strip("_") or "all"


def server_command() -> str:
    """The who-europe-mcp executable installed next to this Python."""
    found = shutil.which("who-europe-mcp", path=str(Path(sys.executable).parent))
    if not found:
        raise RuntimeError("who-europe-mcp is not installed in this environment; run `uv pip install -e .`.")
    return found


def _source_files(result: dict[str, Any]) -> str:
    source = result.get("source") or result.get("deaths_source") or {}
    if not isinstance(source, dict):
        return ""
    files = source.get("files") or []
    return ";".join(f"{f.get('file')}@{f.get('last_modified')}" for f in files)


PASSED_ON = ("WHO_EUROPE_MCP_CACHE_DIR", "TMPDIR")


def server_env(extra: dict[str, str] | None = None) -> dict[str, str] | None:
    """The environment of the server process.

    The MCP client passes only a few variables by default, so the server's cache setting is passed on here.
    """
    if extra:
        return {**os.environ, **extra}
    passed = {k: os.environ[k] for k in PASSED_ON if k in os.environ}
    if not passed:
        return None
    from mcp.client.stdio import get_default_environment

    return {**get_default_environment(), **passed}


class Server:
    """One MCP session to who-europe-mcp that stores every answer."""

    def __init__(self, env: dict[str, str] | None = None) -> None:
        self._env = env
        self._stack = AsyncExitStack()
        self.client: Client | None = None
        self._manifest_rows: list[dict[str, str]] = []

    async def __aenter__(self) -> Self:
        # Extra environment variables (such as the path of a local life table) stay out of the stored arguments.
        params = StdioServerParameters(command=server_command(), args=[], env=server_env(self._env))
        self.client = await self._stack.enter_async_context(Client(params))
        return self

    async def __aexit__(self, *exc: object) -> None:
        self.flush()
        await self._stack.aclose()

    async def call(self, tool: str, arguments: dict[str, Any], store_as: Path) -> dict[str, Any]:
        """Call a tool, store its structured answer under ``data/raw/<store_as>``, and return it."""
        assert self.client is not None
        retrieved_at = utc_now()
        result = await self.client.call_tool(tool, arguments)
        if result.is_error:
            raise RuntimeError(f"{tool}({arguments}) failed: {result.content[0].text}")
        content = result.structured_content or {}
        record = {"tool": tool, "arguments": arguments, "retrieved_at": retrieved_at, "result": content}
        path = RAW / store_as
        path.parent.mkdir(parents=True, exist_ok=True)
        data = json.dumps(record, sort_keys=True).encode()
        path.write_bytes(data)
        self._manifest_rows.append(
            {
                "path": str(path.relative_to(ROOT)),
                "sha256": hashlib.sha256(data).hexdigest(),
                "retrieved_at": retrieved_at,
                "tool": tool,
                "arguments": json.dumps(arguments, sort_keys=True),
                "source_files": _source_files(content),
            }
        )
        return content

    def flush(self) -> None:
        """Merge new manifest rows into data/manifest.csv (one row per stored path)."""
        if not self._manifest_rows:
            return
        rows: dict[str, dict[str, str]] = {}
        if MANIFEST.exists():
            with MANIFEST.open(newline="") as handle:
                rows = {r["path"]: r for r in csv.DictReader(handle)}
        rows.update({r["path"]: r for r in self._manifest_rows})
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        with MANIFEST.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS)
            writer.writeheader()
            for key in sorted(rows):
                writer.writerow(rows[key])
        self._manifest_rows.clear()


def load(store_as: Path) -> dict[str, Any]:
    """Read a stored answer back."""
    return json.loads((RAW / store_as).read_text())["result"]
