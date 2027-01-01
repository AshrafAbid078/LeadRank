from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import Field, StrictInt

from app.schemas.auth import Input

OutcomeCode = Literal["subscribed", "not_subscribed", "no_response", "call_failed", "not_contacted"]


class OutcomeRequest(Input):
    outcome: OutcomeCode
    occurred_on: date
    revision: StrictInt = Field(ge=0, le=2147483647)


class BulkOutcomeRequest(OutcomeRequest):
    attempt_id: UUID


class ProcessRequest(Input):
    start_record: StrictInt = Field(default=2, ge=2, le=50001)
