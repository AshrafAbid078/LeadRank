import json
from pathlib import Path

import httpx
from pydantic import SecretStr

from app.config import Settings
from app.services.email import send_reset


def test_local_outbox_contains_link_only_in_development(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        cookie_secure=False,
        reset_delivery="local",
        reset_local_outbox=tmp_path,
        app_origin="http://127.0.0.1:3000",
    )
    send_reset(settings, "owner@example.com", "synthetic-reset-token")
    files = list(tmp_path.glob("*.json"))
    assert len(files) == 1
    assert json.loads(files[0].read_text())["reset_url"].endswith("#token=synthetic-reset-token")
    settings.cookie_secure = True
    send_reset(settings, "owner@example.com", "another-synthetic-token")
    assert len(list(tmp_path.glob("*.json"))) == 1


def test_real_email_is_https_and_owner_only(monkeypatch):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"id": "synthetic"})

    client_type = httpx.Client
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kwargs: client_type(transport=httpx.MockTransport(handler), **kwargs),
    )
    settings = Settings(
        _env_file=None,
        app_origin="https://leadrank.example",
        reset_delivery="resend",
        resend_api_key=SecretStr("test-key"),
        reset_sender="owner@leadrank.example",
        reset_owner_email="owner@example.com",
    )
    send_reset(settings, "other@example.com", "synthetic-token")
    assert requests == []
    send_reset(settings, "owner@example.com", "synthetic-token")
    assert len(requests) == 1
    assert str(requests[0].url) == "https://api.resend.com/emails"
    assert json.loads(requests[0].content)["to"] == ["owner@example.com"]
    settings.cookie_secure = False
    send_reset(settings, "owner@example.com", "synthetic-token")
    assert len(requests) == 1
