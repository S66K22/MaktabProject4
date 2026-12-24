"""Small read-only client for the documented stateless Divar MCP endpoint.

No upstream repository implementation is copied. This adapter supports JSON and
SSE JSON-RPC responses; it does not implement a general-purpose MCP host.
"""

import json
from datetime import UTC, datetime
from urllib.parse import urlsplit

import requests
from pydantic import BaseModel, ConfigDict, Field, model_validator

ENDPOINT = "https://divar-mcp.mmdju2.workers.dev/mcp"


class DivarSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)

    query: str = Field(min_length=1, max_length=300)
    city: str = Field(min_length=1, max_length=100)
    category: str = Field(min_length=1, max_length=100)
    min_price_toman: int | None = Field(default=None, ge=0)
    max_price_toman: int | None = Field(default=None, ge=0)
    limit: int = Field(default=5, ge=1, le=10)

    @model_validator(mode="after")
    def check_budget(self):
        if (
            self.min_price_toman is not None
            and self.max_price_toman is not None
            and self.min_price_toman > self.max_price_toman
        ):
            raise ValueError("Minimum price exceeds maximum price")
        return self


class DivarMCPError(RuntimeError):
    """Transport, protocol, or upstream tool failure; never a no-results signal."""


class DivarMCPClient:
    def __init__(self, session=None, timeout=15):
        self.session = session if session is not None else requests.Session()
        self.timeout = timeout
        self.headers = {"Accept": "application/json, text/event-stream"}
        self._next_id = 0
        self._initialized = False

    def close(self):
        self.session.close()

    def _rpc(self, method, params=None, notification=False):
        self._next_id += 1
        request = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notification:
            request["id"] = self._next_id
        try:
            response = self.session.post(
                ENDPOINT,
                json=request,
                headers=self.headers,
                timeout=self.timeout,
                allow_redirects=False,
            )
            response.raise_for_status()
            if response.is_redirect:
                raise DivarMCPError("Unexpected redirect from MCP endpoint")
            if response.headers.get("Mcp-Session-Id"):
                self.headers["Mcp-Session-Id"] = response.headers["Mcp-Session-Id"]
            if notification:
                return None
            if "text/event-stream" in response.headers.get("Content-Type", ""):
                messages = []
                for event in response.text.replace("\r\n", "\n").split("\n\n"):
                    data = "\n".join(
                        line[5:].lstrip()
                        for line in event.splitlines()
                        if line.startswith("data:")
                    )
                    if data:
                        messages.append(json.loads(data))
            else:
                messages = [response.json()]
            for message in messages:
                if not isinstance(message, dict) or message.get("id") != request["id"]:
                    continue
                if "error" in message:
                    raise DivarMCPError("MCP server returned a protocol error")
                if message.get("jsonrpc") != "2.0" or not isinstance(
                    message.get("result"), dict
                ):
                    raise DivarMCPError("Malformed MCP result")
                return message["result"]
            raise DivarMCPError("No matching MCP response ID")
        except (requests.RequestException, ValueError) as exc:
            raise DivarMCPError(
                "MCP request failed or returned malformed JSON"
            ) from exc

    def discover(self):
        if not self._initialized:
            result = self._rpc(
                "initialize",
                {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "project4-phase0", "version": "0.1.0"},
                },
            )
            version = result.get("protocolVersion")
            if version not in {"2025-03-26", "2025-06-18", "2025-11-25"}:
                raise DivarMCPError("Unsupported MCP protocol version")
            self.headers["MCP-Protocol-Version"] = version
            self._rpc("notifications/initialized", notification=True)
            self._initialized = True
        result = self._rpc("tools/list")
        if result.get("nextCursor"):
            raise DivarMCPError(
                "Paginated discovery is not supported by this Phase 0 adapter"
            )
        tools = result.get("tools")
        if not isinstance(tools, list) or any(
            not isinstance(t, dict) or "name" not in t for t in tools
        ):
            raise DivarMCPError("Malformed tool inventory")
        return tools

    def suggest(self, query: str, city: str):
        """Resolve category/city candidates without choosing ambiguous matches."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a nonempty string")
        if not isinstance(city, str) or not city.strip():
            raise ValueError("city must be an explicit nonempty string")
        if "divar_suggest" not in {t["name"] for t in self.discover()}:
            raise DivarMCPError("divar_suggest is unavailable")
        result = self._rpc(
            "tools/call",
            {"name": "divar_suggest", "arguments": {"query": query, "city": city}},
        )
        if result.get("isError"):
            raise DivarMCPError("Divar suggestion failed")
        data = result.get("structuredContent")
        if data is None:
            try:
                data = json.loads(
                    "\n".join(
                        b.get("text", "")
                        for b in result.get("content", [])
                        if b.get("type") == "text"
                    )
                )
            except (TypeError, ValueError) as exc:
                raise DivarMCPError("Malformed suggestions") from exc
        if not isinstance(data, dict):
            raise DivarMCPError("Malformed suggestions")
        return {
            k: data.get(k)
            for k in (
                "city_resolved",
                "city_matches",
                "category_matches",
                "guessed_category",
                "category_filters",
            )
        }

    def search(self, request: DivarSearchRequest):
        if not isinstance(request, DivarSearchRequest):
            raise TypeError("request must be DivarSearchRequest")
        if "search_ads" not in {t["name"] for t in self.discover()}:
            raise DivarMCPError("search_ads is unavailable")
        result = self._rpc(
            "tools/call",
            {"name": "search_ads", "arguments": request.model_dump(exclude_none=True)},
        )
        if result.get("isError"):
            raise DivarMCPError("Divar search failed; this is not an empty result")
        data = result.get("structuredContent")
        if data is None:
            blocks = result.get("content", [])
            text = [b.get("text", "") for b in blocks if b.get("type") == "text"]
            try:
                data = json.loads("\n".join(text))
            except (ValueError, TypeError) as exc:
                raise DivarMCPError("Expected structured search data") from exc
        if not isinstance(data, dict) or not isinstance(data.get("items"), list):
            raise DivarMCPError("Unrecognized search schema; inspect live tool output")
        ads = []
        for ad in data["items"]:
            if not isinstance(ad, dict):
                raise DivarMCPError("Malformed listing")
            url = ad.get("url")
            parsed = urlsplit(url) if isinstance(url, str) else None
            price = ad.get("price_toman")
            if (
                not parsed
                or parsed.scheme != "https"
                or parsed.hostname != "divar.ir"
                or not parsed.path.startswith("/v/")
                or parsed.username
                or parsed.password
                or not isinstance(ad.get("title"), str)
                or (price is not None and (type(price) is not int or price < 0))
            ):
                raise DivarMCPError("Invalid listing URL, title, or price")
            ads.append(
                {
                    k: ad.get(k)
                    for k in (
                        "title",
                        "url",
                        "price_toman",
                        "price_is_placeholder",
                        "price_note",
                    )
                }
            )
        return {
            "status": (
                "filter_not_applied"
                if data.get("filters_not_applied") or data.get("city_applied") is False
                else ("success" if ads else "no_results")
            ),
            "mode": "live",
            "source_url": ENDPOINT,
            "retrieved_at": datetime.now(UTC).isoformat(),
            "currency": "Toman",
            "price_kind": "seller_asking_price",
            "ads": ads,
            "filters_not_applied": data.get("filters_not_applied", []),
        }
