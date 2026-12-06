"""Shared code for every ScrapingRabbit tool. Tool files subclass EndpointTool and set ENDPOINT.

Tool files must `import sr_runtime` (not `from sr_runtime import EndpointTool`): Dify's loader takes every Tool
subclass it finds in a tool file's namespace, and an imported base class would count as a second one.
"""
import json
from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage
from scrapingrabbit import ENDPOINTS, ScrapingRabbit, ScrapingRabbitError

BY_NAME = {endpoint["name"]: endpoint for endpoint in ENDPOINTS}
# Dify passes tool output to the model; cap it so one call can't flood the context.
MAX_TEXT_CHARS = 60_000


def make_client(api_key: str) -> ScrapingRabbit:
    return ScrapingRabbit(api_key=api_key)


def call(api_key: str, name: str, params: dict[str, Any]) -> Any:
    endpoint = BY_NAME[name]
    known = {p["name"] for p in endpoint["params"]}
    # Every API parameter is a string; Dify forms and models sometimes send numbers.
    clean = {k: str(v) for k, v in params.items() if k in known and v is not None and str(v).strip() != ""}
    missing = [p["name"] for p in endpoint["params"] if p["required"] and p["name"] not in clean]
    if missing:
        raise ValueError(f"Missing required parameter(s): {', '.join(missing)}")
    try:
        return getattr(make_client(api_key), name)(**clean)
    except ScrapingRabbitError as error:
        # Only a refusal from the API (it has an HTTP status) is known to be free; a client-side timeout may still be charged.
        free = " (failed calls are not charged)" if error.status is not None else ""
        raise ValueError(f"{error}{free}") from None


def as_text(data: Any) -> str:
    text = json.dumps(data, ensure_ascii=False)
    if len(text) <= MAX_TEXT_CHARS:
        return text
    note = f"\n[Cut: showing {MAX_TEXT_CHARS} of {len(text)} characters of JSON. The last record is incomplete.]"
    return text[: MAX_TEXT_CHARS - len(note)] + note


class EndpointTool(Tool):
    ENDPOINT = ""

    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        data = call(self.runtime.credentials.get("api_key", ""), self.ENDPOINT, tool_parameters)
        yield self.create_text_message(as_text(data))
        # Workflows read the structured result from the JSON output; Dify needs a dict or list there.
        yield self.create_json_message(data if isinstance(data, (dict, list)) else {"result": data})
