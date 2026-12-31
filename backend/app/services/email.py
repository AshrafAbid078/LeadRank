import json
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

import httpx

from app.config import Settings


def send_reset(settings: Settings, recipient: str, raw: str) -> None:
    link = settings.app_origin.rstrip("/") + "/reset-password#token=" + quote(raw)
    if settings.reset_delivery == "local" and not settings.cookie_secure:
        directory = Path(settings.reset_local_outbox)
        directory.mkdir(parents=True, exist_ok=True)
        with (directory / (uuid4().hex + ".json")).open("x", encoding="utf-8") as handle:
            json.dump({"to": recipient, "reset_url": link}, handle)
        return
    if (
        settings.reset_delivery == "resend"
        and settings.cookie_secure
        and settings.resend_api_key is not None
        and recipient == settings.reset_owner_email.strip().lower()
        and settings.app_origin.startswith("https://")
    ):
        with httpx.Client(timeout=8) as client:
            response = client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": "Bearer " + settings.resend_api_key.get_secret_value()},
                json={
                    "from": settings.reset_sender,
                    "to": [recipient],
                    "subject": "Reset your LeadRank password",
                    "text": "Set a new password within 20 minutes: " + link,
                },
            )
            response.raise_for_status()
