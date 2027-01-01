"""One aggregate key/value representation for both CSV and paginated PDF."""

import json
import re
import textwrap
from typing import Any

from app.services.csv_io import csv_record, safe_text


def entries(value: Any, path: str = "") -> list[tuple[str, str]]:
    if isinstance(value, dict):
        return [
            pair
            for key in sorted(value)
            for pair in entries(value[key], path + "." + key if path else key)
        ]
    if isinstance(value, list):
        return [
            pair for index, item in enumerate(value) for pair in entries(item, f"{path}[{index}]")
        ]
    return [
        (
            path,
            "Unavailable"
            if value is None
            else json.dumps(value, ensure_ascii=True)
            if not isinstance(value, str)
            else value,
        )
    ]


def as_csv(payload: dict[str, Any]) -> str:
    return csv_record(["metric", "value"]) + "".join(
        csv_record(
            [
                safe_text(key),
                value
                if re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", value)
                else safe_text(value),
            ]
        )
        for key, value in entries(payload)
    )


def as_pdf(payload: dict[str, Any]) -> bytes:
    # Built-in PDF Helvetica, ASCII aggregate keys/values. Escape other characters
    # explicitly rather than silently dropping them. No external fonts or network.
    lines = [
        "LeadRank campaign report",
        "Pinned aggregate snapshot; scenario amounts are estimates.",
        "",
    ]
    for key, value in entries(payload):
        text = (key + " = " + value).encode("ascii", "backslashreplace").decode("ascii")
        lines.extend(
            textwrap.wrap(text, width=105, break_long_words=True, break_on_hyphens=False) or [""]
        )
    pages = [lines[start : start + 59] for start in range(0, len(lines), 59)]
    objects: list[bytes] = []
    page_ids = [4 + index * 2 for index in range(len(pages))]
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(
        (
            "<< /Type /Pages /Count "
            + str(len(pages))
            + " /Kids ["
            + " ".join(f"{i} 0 R" for i in page_ids)
            + "] >>"
        ).encode()
    )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for index, page in enumerate(pages):
        commands = ["BT /F1 8 Tf 34 805 Td 12 TL"]
        for line in [f"Page {index + 1} of {len(pages)}", *page]:
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            commands.append("(" + escaped + ") Tj T*")
        commands.append("ET")
        stream = "\n".join(commands).encode("ascii")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {page_ids[index] + 1} 0 R >>".encode()
        )
        objects.append(
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
        )
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    position = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{position}\n%%EOF\n".encode()
    )
    return bytes(output)
