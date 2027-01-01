from datetime import date, datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException
from psycopg import Connection

from app.config import Settings
from app.domain.lifecycle import end_date, local_day
from app.services import calling, campaigns, idempotency

Row = dict[str, Any]


def list_header(db: Connection[Row], owner: UUID, campaign: UUID, day: date) -> Row | None:
    return db.execute(
        """SELECT d.*,count(a.id)::int AS total,count(a.id) FILTER(WHERE a.status='pending')::int AS pending
           FROM daily_lists d LEFT JOIN attempts a ON (a.list_id,a.campaign_id,a.owner_id)=(d.id,d.campaign_id,d.owner_id)
           WHERE d.campaign_id=%s AND d.owner_id=%s AND d.local_date=%s GROUP BY d.id""",
        (campaign, owner, day),
    ).fetchone()


def generate(
    settings: Settings, owner: UUID, campaign: UUID, clock: calling.Clock, key: str
) -> tuple[Row, bool]:
    created = False

    def action(db: Connection[Row], row: Row, timestamp: datetime) -> Row:
        nonlocal created
        operation = str(campaign) + ":generate"
        prior = idempotency.lookup(db, owner, operation, key, {}, timestamp)
        if prior is not None:
            return prior
        today = local_day(row, timestamp)
        existing = list_header(db, owner, campaign, today)
        if existing:
            return {
                "list": existing,
                "campaign": campaigns.summary(row),
                "reason": "existing_list",
                "next_due": None,
            }
        if row["state"] != "Active":
            raise HTTPException(409, "Daily lists require an Active campaign.")
        if today < row["start_date"] or today >= end_date(row):
            raise HTTPException(409, "Today is outside the campaign calling window.")
        remaining = row["budget_minor"] - row["reserved_minor"] - row["spent_minor"]
        capacity = min(row["daily_capacity"], remaining // row["cost_per_call_minor"], 50000)
        candidates = (
            db.execute(
                """SELECT p.lead_id,p.rank,s.used_attempts,
                     CASE WHEN s.used_attempts>0 THEN s.last_occurred_on+least(%s,3660000) END AS due_on
               FROM predictions p JOIN lead_call_state s ON (s.lead_id,s.campaign_id,s.owner_id)=(p.lead_id,p.campaign_id,p.owner_id)
               WHERE p.campaign_id=%s AND p.owner_id=%s AND s.outstanding_attempt_id IS NULL AND NOT s.terminal
                 AND s.used_attempts<%s AND (s.used_attempts=0 OR
                     (s.last_outcome IN ('no_response','call_failed') AND s.last_occurred_on+least(%s,3660000)<=%s))
               ORDER BY (s.used_attempts>0) DESC,due_on NULLS LAST,p.rank LIMIT %s""",
                (
                    row["retry_interval_days"],
                    campaign,
                    owner,
                    row["max_attempts"],
                    row["retry_interval_days"],
                    today,
                    capacity,
                ),
            ).fetchall()
            if capacity
            else []
        )
        if not candidates:
            return {
                "list": None,
                "campaign": campaigns.summary(row),
                "reason": "funds_reserved" if capacity == 0 else "no_due_leads",
                "next_due": calling.next_work(db, row, timestamp),
            }
        identity = uuid4()
        db.execute(
            "INSERT INTO daily_lists(id,owner_id,campaign_id,local_date,capacity_snapshot,cost_snapshot_minor,created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (
                identity,
                owner,
                campaign,
                today,
                row["daily_capacity"],
                row["cost_per_call_minor"],
                timestamp,
            ),
        )
        cost = row["cost_per_call_minor"]
        with db.cursor() as cursor:
            attempt_rows = []
            states = []
            entries = []
            for slot, lead in enumerate(candidates, 1):
                attempt = uuid4()
                attempt_rows.append(
                    (
                        attempt,
                        owner,
                        campaign,
                        identity,
                        lead["lead_id"],
                        today,
                        slot,
                        lead["used_attempts"] + 1,
                        timestamp,
                        timestamp,
                    )
                )
                states.append((attempt, attempt, lead["lead_id"], campaign, owner))
                entries.append((owner, campaign, attempt, cost, timestamp))
            cursor.executemany(
                "INSERT INTO attempts(id,owner_id,campaign_id,list_id,lead_id,listed_on,slot,attempt_sequence,created_at,updated_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                attempt_rows,
            )
            cursor.executemany(
                "UPDATE lead_call_state SET latest_attempt_id=%s,outstanding_attempt_id=%s WHERE lead_id=%s AND campaign_id=%s AND owner_id=%s",
                states,
            )
            cursor.executemany(
                "INSERT INTO budget_entries(owner_id,campaign_id,attempt_id,revision,kind,reserved_delta_minor,spent_delta_minor,created_at) VALUES (%s,%s,%s,0,'reservation',%s,0,%s)",
                entries,
            )
        updated = db.execute(
            "UPDATE campaigns SET reserved_minor=reserved_minor+%s,revision=revision+1,updated_at=%s WHERE id=%s AND owner_id=%s RETURNING *",
            (cost * len(candidates), timestamp, campaign, owner),
        ).fetchone()
        assert updated is not None
        campaigns.audit(db, owner, "daily_list_generated", campaign, timestamp)
        result = calling.wire(
            {
                "list": list_header(db, owner, campaign, today),
                "campaign": campaigns.summary(updated),
                "reason": "generated",
                "next_due": None,
            }
        )
        idempotency.save(db, owner, operation, key, {}, result, timestamp)
        created = True
        return result

    return calling.run(settings, owner, campaign, clock, action), created


def read(
    settings: Settings,
    owner: UUID,
    campaign: UUID,
    day: date,
    clock: calling.Clock,
    cursor: str | None,
    limit: int,
) -> Row:
    def action(db: Connection[Row], row: Row, timestamp: datetime) -> Row:
        binding = {"owner": str(owner), "campaign": str(campaign), "day": day.isoformat()}
        position = campaigns.decode_cursor(cursor, binding)
        after = 0
        if position:
            if len(position) != 1 or type(position[0]) is not int or not 0 <= position[0] <= 50000:
                raise HTTPException(400, "Page cursor is invalid.")
            after = position[0]
        listed = list_header(db, owner, campaign, day)
        rows = db.execute(
            """SELECT a.*,l.customer_id,p.rank,p.raw_score,p.probability,p.model_version,
                      s.used_attempts,s.terminal,s.history_warning
               FROM attempts a JOIN leads l ON (l.id,l.campaign_id,l.owner_id)=(a.lead_id,a.campaign_id,a.owner_id)
               JOIN predictions p ON p.lead_id=l.id JOIN lead_call_state s ON s.lead_id=l.id
               WHERE a.campaign_id=%s AND a.owner_id=%s AND a.listed_on=%s AND a.slot>%s
               ORDER BY a.slot LIMIT %s""",
            (campaign, owner, day, after, limit + 1),
        ).fetchall()
        items = rows[:limit]
        return {
            "campaign": campaigns.summary(row),
            "list": listed,
            "items": items,
            "server_date": local_day(row, timestamp),
            "next_due": calling.next_work(db, row, timestamp)
            if row["state"] in {"Active", "Paused"}
            else None,
            "reason": None if listed else "not_generated",
            "next_cursor": campaigns.encode_cursor(binding, [items[-1]["slot"]])
            if len(rows) > limit
            else None,
        }

    return calling.run(settings, owner, campaign, clock, action)
