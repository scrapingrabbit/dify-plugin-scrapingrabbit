"""Checks the plugin files with Dify's own models and loader, and runs tools against a local fake API."""
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)  # Dify resolves tool file paths relative to the plugin root

from dify_plugin import Tool, ToolProvider  # noqa: E402
from dify_plugin.core.entities.plugin.setup import PluginConfiguration  # noqa: E402
from dify_plugin.core.utils.class_loader import load_single_subclass_from_source  # noqa: E402
from dify_plugin.entities.tool import ToolConfiguration  # noqa: E402
from dify_plugin.errors.tool import ToolProviderCredentialValidationError  # noqa: E402
from scrapingrabbit import ENDPOINTS, ScrapingRabbit  # noqa: E402
from scrapingrabbit.client import DEFAULT_BASE_URL  # noqa: E402

import sr_runtime  # noqa: E402

REQUESTS = []
HOLD = {"seconds": 0.0}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        query = parse_qs(url.query)
        REQUESTS.append({"path": url.path, "query": query, "key": self.headers.get("x-api-key")})
        time.sleep(HOLD["seconds"])
        if self.headers.get("x-api-key") == "sr_live_bad":
            status, body = 401, {"success": False, "code": "INVALID_API_KEY", "message": "Invalid API key"}
        elif query.get("url") == ["nocaptions"]:
            status, body = 404, {"success": False, "code": "UPSTREAM_NOT_FOUND", "message": "This video has no captions"}
        elif url.path == "/v1/account/credits":
            status, body = 200, {"success": True, "data": {"credits": 7}}
        else:
            status, body = 200, {"success": True, "data": {"path": url.path, "query": {k: v[0] for k, v in query.items()}}}
        payload = json.dumps(body).encode()
        try:
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def base_url():
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/v1"
    server.shutdown()


@pytest.fixture(autouse=True)
def fake_api(base_url, monkeypatch):
    REQUESTS.clear()
    HOLD["seconds"] = 0.0
    monkeypatch.setattr(sr_runtime, "make_client", lambda key: ScrapingRabbit(api_key=key, base_url=base_url, max_retries=0))


def load_tool(name):
    return load_single_subclass_from_source(module_name=f"tools.{name}", script_path=str(ROOT / "tools" / f"{name}.py"), parent_type=Tool)


def run(name, params, key="sr_live_test"):
    return list(load_tool(name).from_credentials({"api_key": key}).invoke(params))


def test_manifest_and_provider_validate_with_dify_models():
    manifest = PluginConfiguration(**yaml.safe_load((ROOT / "manifest.yaml").read_text()))
    assert manifest.name == "scrapingrabbit"
    provider = yaml.safe_load((ROOT / "provider" / "scrapingrabbit.yaml").read_text())
    assert provider["tools"] == [f"tools/{e['name']}.yaml" for e in ENDPOINTS]
    assert (ROOT / "_assets" / "icon.png").exists()


def test_every_tool_yaml_validates_and_loads_exactly_one_class():
    for endpoint in ENDPOINTS:
        config = ToolConfiguration(**yaml.safe_load((ROOT / "tools" / f"{endpoint['name']}.yaml").read_text()))
        assert config.identity.name == endpoint["name"]
        assert [p.name for p in config.parameters] == [p["name"] for p in endpoint["params"]]
        cls = load_tool(endpoint["name"])  # raises if the file holds zero or several Tool subclasses
        assert cls.ENDPOINT == endpoint["name"]


def test_generated_files_are_up_to_date(tmp_path):
    # Re-running the generator must not change anything that is committed.
    before = {p.name: p.read_text() for p in (ROOT / "tools").iterdir() if p.is_file()}
    provider_before = (ROOT / "provider" / "scrapingrabbit.yaml").read_text()
    import subprocess

    subprocess.run([sys.executable, str(ROOT / "scripts" / "generate.py")], check=True, capture_output=True)
    assert {p.name: p.read_text() for p in (ROOT / "tools").iterdir() if p.is_file()} == before
    assert (ROOT / "provider" / "scrapingrabbit.yaml").read_text() == provider_before


def test_tool_returns_text_and_json_and_sends_strings():
    messages = run("amazon_best_sellers_viewer", {"category_id": 172282})
    assert REQUESTS[0]["path"] == "/v1/amazon/bestsellers"
    assert REQUESTS[0]["query"]["category_id"] == ["172282"]
    assert REQUESTS[0]["key"] == "sr_live_test"
    text, data = messages[0].message.text, messages[1].message.json_object
    assert json.loads(text) == data and data["query"] == {"category_id": "172282"}


@pytest.mark.parametrize("name, path", [("forexfactory_calendar", "/v1/forexfactory/calendar"), ("investing_economic_calendar", "/v1/investing/economic-calendar")])
def test_calendar_tools_send_the_parameter_named_from(name, path):
    # `from` is a Python keyword: the SDK's argument is `from_`, but Dify passes the API's name.
    run(name, {"from": "2026-12-01", "to": "2026-12-02"})
    assert REQUESTS == [{"path": path, "query": {"from": ["2026-12-01"], "to": ["2026-12-02"]}, "key": "sr_live_test"}]


def test_refusal_raises_with_code_and_not_charged_note():
    with pytest.raises(ValueError, match=r"UPSTREAM_NOT_FOUND: This video has no captions \(failed calls are not charged\)"):
        run("youtube_transcript", {"url": "nocaptions"})


def test_client_timeout_does_not_claim_the_call_was_free(monkeypatch, base_url):
    monkeypatch.setattr(sr_runtime, "make_client", lambda key: ScrapingRabbit(api_key=key, base_url=base_url, max_retries=0, timeout=0.2))
    HOLD["seconds"] = 1.0
    with pytest.raises(ValueError) as caught:
        run("account_credits", {})
    assert "not charged" not in str(caught.value)


def test_missing_required_parameter_fails_without_a_call():
    with pytest.raises(ValueError, match="Missing required parameter"):
        run("youtube_transcript", {"url": "  "})
    assert REQUESTS == []


def test_long_output_text_is_capped(monkeypatch):
    monkeypatch.setattr(sr_runtime, "call", lambda *a: {"items": ["x" * 100] * 2000})
    text = run("account_credits", {})[0].message.text
    assert len(text) <= sr_runtime.MAX_TEXT_CHARS and "[Cut: showing" in text


def test_provider_validates_keys_for_free():
    provider_cls = load_single_subclass_from_source(module_name="provider.scrapingrabbit", script_path=str(ROOT / "provider" / "scrapingrabbit.py"), parent_type=ToolProvider)
    provider_cls().validate_credentials({"api_key": "sr_live_good"})
    assert REQUESTS[-1]["path"] == "/v1/account/credits"
    with pytest.raises(ToolProviderCredentialValidationError, match="INVALID_API_KEY"):
        provider_cls().validate_credentials({"api_key": "sr_live_bad"})


# Dify Marketplace curation policy: 1-3 tags from its controlled vocabulary, utilities/productivity only as a last resort.
MARKETPLACE_TAGS = {
    "agent", "business", "design", "education", "entertainment", "finance", "image", "news", "other", "productivity",
    "rag", "search", "social", "travel", "utilities", "videos", "weather", "llm", "model_provider", "audio", "document",
    "devtools", "database", "security", "translation",
}


def test_tags_follow_the_marketplace_policy():
    manifest_tags = yaml.safe_load((ROOT / "manifest.yaml").read_text())["tags"]
    provider_tags = yaml.safe_load((ROOT / "provider" / "scrapingrabbit.yaml").read_text())["identity"]["tags"]
    for tags in (manifest_tags, provider_tags):
        assert 1 <= len(tags) <= 3 and set(tags) <= MARKETPLACE_TAGS and not {"utilities", "productivity"} & set(tags)
    assert manifest_tags == provider_tags


def test_manifest_has_what_the_marketplace_requires():
    # The Marketplace's pre-check refuses a package without repo or contact. The domain is shown on the plugin's page.
    manifest = yaml.safe_load((ROOT / "manifest.yaml").read_text())
    assert manifest["repo"] == "https://github.com/scrapingrabbit/dify-plugin-scrapingrabbit"
    assert manifest["contact"] == "hello@scrapingrabbit.com"
    assert manifest["network"]["domains"] == [urlparse(DEFAULT_BASE_URL).hostname]
    assert (ROOT / manifest["privacy"]).is_file()
    assert manifest["version"] == manifest["meta"]["version"]
