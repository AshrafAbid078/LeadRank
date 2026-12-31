import csv
import hashlib
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

COLUMNS = (
    "age",
    "job",
    "marital",
    "education",
    "default",
    "housing",
    "loan",
    "contact",
    "month",
    "day_of_week",
    "duration",
    "campaign",
    "pdays",
    "previous",
    "poutcome",
    "emp.var.rate",
    "cons.price.idx",
    "cons.conf.idx",
    "euribor3m",
    "nr.employed",
    "y",
)
ORDINAL = "row_ordinal"


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def read_source(path: Path, source: dict) -> tuple[bytes, bytes, list[bytes]]:
    archive = path.read_bytes()
    if sha256(archive) != source["archive_sha256"]:
        raise ValueError("UCI archive SHA-256 does not match the pinned source.")

    with ZipFile(BytesIO(archive)) as outer:
        nested = outer.read(source["inner_archive"])
    with ZipFile(BytesIO(nested)) as inner:
        member = inner.read(source["member"])

    # The verified UCI file has one record per physical line. Decode only the header.
    header, *records = member.splitlines(keepends=True)
    parsed_header = next(csv.reader([header.decode(source["encoding"]).strip()], delimiter=";"))
    if tuple(parsed_header) != COLUMNS:
        raise ValueError("The source header does not match bank-additional-full.")
    if len(records) != source["rows"]:
        raise ValueError("The source row count does not match the pinned source.")
    return member, header, records
