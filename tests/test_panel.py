"""Control panel checks: security guards and .env editing. Uses a temporary .env, starts no services.

    pytest tests/test_panel.py
"""
import pytest
from fastapi.testclient import TestClient

from devops import panel

BASE = f"http://127.0.0.1:{panel.PANEL_PORT}"
AUTH = {"X-Panel-Token": panel.TOKEN}


@pytest.fixture
def client(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("# comment kept\nNEO4J_URI=bolt://localhost:7687\nNEO4J_PASSWORD=old-secret-1234\n"
                   "GROQ_API_KEY=gsk_abcdefghijklmnop\nGROQ_MODEL=openai/gpt-oss-120b\n", encoding="utf-8")
    monkeypatch.setattr(panel, "ENV_PATH", env)
    return TestClient(panel.app, base_url=BASE)


def test_api_requires_token(client):
    assert client.get("/api/status").status_code == 401
    assert client.get("/api/status", headers={"X-Panel-Token": "wrong"}).status_code == 401


def test_foreign_host_is_rejected(client):
    other = TestClient(panel.app, base_url="http://evil.example:8090")
    assert other.get("/", headers=AUTH).status_code == 400


def test_page_embeds_token(client):
    assert panel.TOKEN in client.get("/").text


def test_secrets_are_never_returned(client):
    fields = {f["key"]: f for f in client.get("/api/env", headers=AUTH).json()["fields"]}
    assert fields["NEO4J_PASSWORD"]["value"] == "" and fields["NEO4J_PASSWORD"]["is_set"]
    assert fields["GROQ_API_KEY"]["hint"].endswith("mnop")
    assert "old-secret" not in client.get("/api/env", headers=AUTH).text


def test_save_updates_values_and_keeps_secrets_and_comments(client):
    r = client.put("/api/env", headers=AUTH, json={"values": {
        "NEO4J_DATABASE": "test", "NEO4J_PASSWORD": "", "GROQ_MODEL": "openai/gpt-oss-20b"}})
    assert r.status_code == 200 and r.json()["saved"] == ["GROQ_MODEL", "NEO4J_DATABASE"]
    text = panel.ENV_PATH.read_text(encoding="utf-8")
    assert "# comment kept" in text
    assert "NEO4J_PASSWORD=old-secret-1234" in text          # empty secret = unchanged
    assert "GROQ_MODEL=openai/gpt-oss-20b" in text
    assert "NEO4J_DATABASE=test" in text
    assert (panel.ENV_PATH.parent / ".env.bak").exists()      # backup of the previous file


def test_password_with_special_characters_round_trips(client):
    client.put("/api/env", headers=AUTH, json={"values": {"NEO4J_PASSWORD": 'p@ss w#rd"1'}})
    assert panel.read_env()["NEO4J_PASSWORD"] == 'p@ss w#rd"1'


@pytest.mark.parametrize("values", [
    {"NOT_A_SETTING": "x"},
    {"NEO4J_URI": "http://evil"},
    {"NEO4J_DATABASE": "test\nGROQ_API_KEY=stolen"},
    {"GROQ_MODEL": "some-other-model"},
])
def test_invalid_settings_are_rejected(client, values):
    assert client.put("/api/env", headers=AUTH, json={"values": values}).status_code == 400


def test_only_known_services_and_tasks(client):
    assert client.post("/api/services/rm-rf/start", headers=AUTH).status_code == 404
    assert client.post("/api/jobs/anything/run", headers=AUTH).status_code == 404


def test_status_lists_services_and_tasks(client):
    st = client.get("/api/status", headers=AUTH).json()
    assert {s["name"] for s in st["services"]} == {"backend", "frontend"}
    assert "seed" in {j["name"] for j in st["jobs"]}
