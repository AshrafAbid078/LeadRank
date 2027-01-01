from datetime import datetime, timedelta
from typing import Any, BinaryIO
from uuid import UUID, uuid4

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from app.api.dependencies import connection
from app.config import Settings
from app.services import campaigns
from app.services.csv_io import parse_csv
from app.services.idempotency import fingerprint
from leadrank_model.pipeline import LinearModel


def schema_id(model: LinearModel) -> str:
    return fingerprint(
        {"format": "leadrank-leads-v1", "version": model.version, "fields": model.fields}
    )[:24]


def preview(
    settings: Settings,
    owner: UUID,
    campaign: UUID,
    expected: int,
    file: BinaryIO,
    model: LinearModel,
    timestamp: datetime,
) -> dict[str, Any]:
    with connection(settings) as db:
        row = campaigns.get(db, owner, campaign)
        campaigns.revision_matches(row, expected)
        if row["state"] != "Draft":
            raise HTTPException(409, "Return to Draft before replacing the import.")
    parsed = parse_csv(file, model.fields)
    identity = uuid4()
    with connection(settings) as db:
        row = campaigns.get(db, owner, campaign, lock=True)
        campaigns.revision_matches(row, expected)
        if row["state"] != "Draft":
            raise HTTPException(409, "Campaign changed while parsing.")
        campaigns.clear_import(db, row)
        db.execute(
            "INSERT INTO imports(id,owner_id,campaign_id,campaign_revision,model_version,schema_id,counts,warnings,expires_at,created_at,quality) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (
                identity,
                owner,
                campaign,
                expected + 1,
                model.version,
                schema_id(model),
                Jsonb(parsed.counts),
                Jsonb(parsed.warnings),
                timestamp + timedelta(minutes=30),
                timestamp,
                Jsonb(parsed.quality),
            ),
        )
        with db.cursor() as cursor:
            for start in range(0, len(parsed.rows), 1000):
                cursor.executemany(
                    "INSERT INTO leads(id,owner_id,campaign_id,import_id,customer_id,features) VALUES (%s,%s,%s,%s,%s,%s)",
                    [
                        (uuid4(), owner, campaign, identity, customer, Jsonb(features))
                        for customer, features in parsed.rows[start : start + 1000]
                    ],
                )
            for start in range(0, len(parsed.errors), 1000):
                cursor.executemany(
                    "INSERT INTO import_errors(owner_id,campaign_id,import_id,record_number,column_name,code,hint) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    [
                        (owner, campaign, identity, *error)
                        for error in parsed.errors[start : start + 1000]
                    ],
                )
        result = db.execute(
            "UPDATE campaigns SET current_import_id=%s,revision=revision+1,updated_at=%s WHERE id=%s AND owner_id=%s RETURNING *",
            (identity, timestamp, campaign, owner),
        ).fetchone()
        campaigns.audit(db, owner, "upload_previewed", campaign, timestamp)
        assert result is not None
        output = campaigns.summary(result)
        output["import_preview"] = db.execute(
            "SELECT * FROM imports WHERE id=%s AND owner_id=%s AND campaign_id=%s",
            (identity, owner, campaign),
        ).fetchone()
        return output
