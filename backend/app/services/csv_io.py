import csv
import io
import math
import re
from collections import Counter
from collections.abc import AsyncGenerator, AsyncIterator, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, BinaryIO

from fastapi import HTTPException, Request
from starlette.datastructures import FormData, UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from leadrank_model.schema import CATEGORICAL_DOMAINS, INTEGER_MINIMUMS

MAX_BYTES = 10_000_000
MAX_ROWS = 50_000
csv.field_size_limit(MAX_BYTES)
ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}", re.ASCII)
PHONE_PATTERN = re.compile(r"[0-9]{10,15}", re.ASCII)


@asynccontextmanager
async def uploaded_csv(request: Request) -> AsyncIterator[BinaryIO]:
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data"):
        raise HTTPException(415, "Upload one multipart CSV file in the file field.")
    size = 0

    async def bounded_stream() -> AsyncGenerator[bytes, None]:
        nonlocal size
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_BYTES + 65_536:
                raise HTTPException(413, "CSV exceeds the upload limit.")
            yield chunk

    form: FormData | None = None
    try:
        form = await MultiPartParser(
            request.headers, bounded_stream(), max_files=1, max_fields=0
        ).parse()
        items = form.multi_items()
        if len(items) != 1 or items[0][0] != "file" or not isinstance(items[0][1], UploadFile):
            raise HTTPException(400, "Upload exactly one file field.")
        upload = items[0][1]
        if upload.size is None or upload.size > MAX_BYTES:
            raise HTTPException(413, "CSV exceeds the upload limit.")
        if upload.content_type not in {"text/csv", "application/csv", "application/vnd.ms-excel"}:
            raise HTTPException(415, "The file must use a CSV media type.")
        yield upload.file
    except MultiPartException as exc:
        raise HTTPException(400, "Malformed multipart upload.") from exc
    finally:
        if form is not None:
            await form.close()


def strict_lines(text: io.TextIOWrapper) -> Iterator[str]:
    state = "start"
    for line in text:
        for char in line:
            if char == "\x00":
                raise ValueError("Invalid CSV control character.")
            if state == "quoted":
                if char == '"':
                    state = "after"
            elif state == "after":
                if char == '"':
                    state = "quoted"
                elif char == ",":
                    state = "start"
                elif char in "\r\n":
                    state = "start"
                else:
                    raise ValueError("Ambiguous CSV quoting.")
            elif char == '"':
                if state != "start":
                    raise ValueError("Ambiguous CSV quoting.")
                state = "quoted"
            elif char in ",\r\n":
                state = "start"
            else:
                state = "plain"
        yield line
    if state == "quoted":
        raise ValueError("Unclosed CSV quote.")


@dataclass
class ParsedCSV:
    rows: list[tuple[str, dict[str, Any]]]
    errors: list[tuple[int, str, str, str]]
    counts: dict[str, int]
    warnings: list[str]
    quality: dict[str, Any]


def parse_csv(file: BinaryIO, fields: tuple[str, ...]) -> ParsedCSV:
    text = io.TextIOWrapper(file, encoding="utf-8-sig", newline="")
    errors: list[tuple[int, str, str, str]] = []
    candidates: list[tuple[int, str, dict[str, Any], bool, bool]] = []
    seen: Counter[str] = Counter()
    quality: dict[str, Any] = {
        "rows_examined": 0,
        "fields": {field: {"missing": 0, "unknown": 0, "unseen": 0} for field in fields},
    }
    try:
        reader = csv.reader(strict_lines(text), strict=True)
        raw_header = next(reader, None)
        if not raw_header:
            raise ValueError("Missing header.")
        header = [value.strip() for value in raw_header]
        required = {"customer_id", *fields}
        if (
            any(not value for value in header)
            or len(set(header)) != len(header)
            or not required <= set(header)
        ):
            raise ValueError("Missing or repeated columns.")
        extras = set(header) - required - {"do_not_contact"}
        warnings = ["Undeclared columns were discarded."] if extras else []
        positions = {
            name: header.index(name) for name in required | ({"do_not_contact"} & set(header))
        }
        for record, values in enumerate(reader, 2):
            if record - 1 > MAX_ROWS:
                raise HTTPException(413, "CSV exceeds 50,000 data records.")
            if len(values) != len(header):
                raise ValueError("Incorrect field count.")
            row = {name: values[index].strip() for name, index in positions.items()}
            quality["rows_examined"] += 1
            for field in fields:
                value = row[field].lower()
                quality["fields"][field]["missing"] += int(not value)
                quality["fields"][field]["unknown"] += int(value == "unknown")
                quality["fields"][field]["unseen"] += int(
                    bool(value)
                    and field in CATEGORICAL_DOMAINS
                    and value not in CATEGORICAL_DOMAINS[field]
                )
            identity = row["customer_id"]
            if identity:
                seen[identity] += 1
            invalid = False
            restricted = False

            def issue(column: str, code: str, hint: str) -> None:
                nonlocal invalid
                errors.append((record, column, code, hint))
                invalid = True

            if not ID_PATTERN.fullmatch(identity) or PHONE_PATTERN.fullmatch(identity):
                issue(
                    "customer_id",
                    "invalid_id",
                    "Use 1–64 opaque ASCII letters, digits, hyphens or underscores, without personal identifiers.",
                )
            features: dict[str, Any] = {}
            for field in fields:
                value = row[field]
                if field in CATEGORICAL_DOMAINS:
                    category = value.lower()
                    if category not in CATEGORICAL_DOMAINS[field]:
                        issue(field, "invalid_category", "Use a category from the sample schema.")
                    else:
                        features[field] = category
                else:
                    try:
                        number = float(value)
                    except (ValueError, OverflowError):
                        number = math.nan
                    if (
                        not value
                        or not math.isfinite(number)
                        or not number.is_integer()
                        or number < INTEGER_MINIMUMS.get(field, 0)
                        or number > 9_007_199_254_740_991
                    ):
                        issue(
                            field,
                            "invalid_integer",
                            "Use a finite whole number in the allowed range.",
                        )
                    else:
                        features[field] = int(number)
            if "do_not_contact" in row:
                flag = row["do_not_contact"].lower()
                if flag not in {"true", "false", "1", "0"}:
                    issue("do_not_contact", "invalid_flag", "Use true, false, 1 or 0.")
                else:
                    restricted = flag in {"true", "1"}
                    if restricted:
                        errors.append(
                            (
                                record,
                                "do_not_contact",
                                "restricted",
                                "This record is excluded from calling.",
                            )
                        )
            candidates.append((record, identity, features, invalid, restricted))
        counts = dict(total=len(candidates), eligible=0, duplicate=0, invalid=0, restricted=0)
        rows = []
        for record, identity, features, invalid, restricted in candidates:
            if identity and seen[identity] > 1:
                counts["duplicate"] += 1
                errors.append(
                    (
                        record,
                        "customer_id",
                        "duplicate_id",
                        "Every occurrence of this ID is excluded.",
                    )
                )
            elif invalid:
                counts["invalid"] += 1
            elif restricted:
                counts["restricted"] += 1
            else:
                counts["eligible"] += 1
                rows.append((identity, features))
        return ParsedCSV(rows, errors, counts, warnings, quality)
    except (UnicodeError, csv.Error, ValueError) as exc:
        raise HTTPException(
            400, "CSV structure, encoding or required headers are invalid. No rows were saved."
        ) from exc
    finally:
        text.detach()


def safe_text(value: str) -> str:
    candidate = value
    while candidate and (
        candidate[0].isspace() or ord(candidate[0]) < 32 or ord(candidate[0]) == 127
    ):
        candidate = candidate[1:]
    if candidate.startswith(("=", "+", "-", "@")) or any(ord(c) < 32 for c in value[:1]):
        return "'" + value
    return value


def csv_record(values: list[Any]) -> str:
    buffer = io.StringIO(newline="")
    csv.writer(buffer).writerow(values)
    return buffer.getvalue()
