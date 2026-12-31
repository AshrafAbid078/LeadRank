import asyncio
import tempfile

import pytest
from campaign_helpers import command, create, csv_bytes, upload
from starlette.requests import ClientDisconnect, Request

from app.services.csv_io import parse_csv, uploaded_csv


def test_disconnected_multipart_closes_spooled_raw_files(monkeypatch):
    files = []

    def spool(*args, **kwargs):
        handle = tempfile.SpooledTemporaryFile(*args, **kwargs)
        files.append(handle)
        return handle

    monkeypatch.setattr("starlette.formparsers.SpooledTemporaryFile", spool)
    body = (
        b'--boundary\r\nContent-Disposition: form-data; name="file"; filename="ignored.csv"\r\nContent-Type: text/csv\r\n\r\n'
        + b"x" * 2_000_000
    )
    consumed = False

    async def receive():
        nonlocal consumed
        if not consumed:
            consumed = True
            return {"type": "http.request", "body": body, "more_body": True}
        raise ClientDisconnect()

    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/",
            "headers": [(b"content-type", b"multipart/form-data; boundary=boundary")],
        },
        receive,
    )

    async def run():
        async with uploaded_csv(request):
            pytest.fail("An incomplete upload must not reach CSV parsing.")

    with pytest.raises(ClientDisconnect):
        asyncio.run(run())
    assert files and all(handle.closed for handle in files)


def test_no_partial_replacement_zero_eligible_and_fake_multipart(campaign_browser):
    browser = campaign_browser
    created = create(browser)
    previewed = upload(browser, created).json()
    prior_id = previewed["import_preview"]["id"]
    malformed = upload(browser, previewed, b"customer_id,previous\nGOOD,0\nBAD,0,extra\n")
    assert malformed.status_code == 400
    current = browser.request("GET", "/campaigns/" + created["id"]).json()
    assert current["import_preview"]["id"] == prior_id

    def excluded(rows):
        for row in rows:
            row["do_not_contact"] = ""
        return rows

    rejected = upload(browser, current, csv_bytes(browser, excluded)).json()
    preview = rejected["import_preview"]
    assert preview["counts"]["eligible"] == 0
    response = command(
        browser,
        "/campaigns/" + created["id"] + "/imports/" + preview["id"] + "/accept",
        {"counts": preview["counts"]},
        revision=rejected["revision"],
    )
    assert response.status_code == 409
    spoofed = browser.request(
        "POST",
        "/campaigns",
        content=b"x" * 9000,
        headers={"Content-Type": "multipart/form-data; boundary=fake"},
    )
    assert spoofed.status_code == 413


def test_duplicates_across_processing_chunks_and_phone_like_ids():
    import io

    payload = (
        b"customer_id,previous\n"
        + b"".join(f"ID_{index},0\n".encode() for index in range(2001))
        + b" ID_0 ,NaN\n01234567890,0\n"
    )
    parsed = parse_csv(io.BytesIO(payload), ("previous",))
    assert parsed.counts == dict(total=2003, eligible=2000, duplicate=2, invalid=1, restricted=0)
