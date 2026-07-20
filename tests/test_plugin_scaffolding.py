import importlib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_marketplace_json_declares_the_nanodesu_plugin():
    path = REPO_ROOT / ".claude-plugin" / "marketplace.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["name"] == "nanodesu"
    assert isinstance(data.get("description"), str) and data["description"]
    assert data["plugins"][0]["name"] == "nanodesu"
    assert data["plugins"][0]["source"] == "./plugin"


def test_plugin_manifest_has_required_fields():
    path = REPO_ROOT / "plugin" / ".claude-plugin" / "plugin.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["name"] == "nanodesu"
    assert "description" in data
    assert "version" in data


def test_mcp_config_declares_stdio_server_using_plugin_root_variable():
    path = REPO_ROOT / "plugin" / ".mcp.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    server = data["mcpServers"]["nanodesu"]
    assert server["type"] == "stdio"
    assert server["command"] == "uv"
    assert "${CLAUDE_PLUGIN_ROOT}/server/nanodesu_mcp.py" in server["args"]


def test_plugin_server_package_is_importable():
    module = importlib.import_module("plugin.server")
    assert module is not None


def test_readme_documents_plugin_install_commands():
    path = REPO_ROOT / "README.md"
    text = path.read_text(encoding="utf-8")
    assert "/plugin marketplace add Chang-Jin-Lee/nanodesu" in text
    assert "/plugin install nanodesu@nanodesu" in text
