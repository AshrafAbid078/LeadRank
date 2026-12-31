from collections.abc import Iterable, Mapping
from math import isfinite, nan

from .schema import CATEGORICAL_DOMAINS, INTEGER_MINIMUMS, NO_RECORDED_INTERVAL, validate_fields

INTERVAL_FLAG = "pdays_never_contacted"


def transformed_fields(fields: tuple[str, ...]) -> tuple[str, ...]:
    validate_fields(fields)
    return (*fields, INTERVAL_FLAG) if "pdays" in fields else fields


def prepare_inputs(
    rows: Iterable[Mapping[str, object]], *, fields: tuple[str, ...]
) -> list[list[str | float]]:
    transformed_fields(fields)
    transformed = []
    for row in rows:
        values: list[str | float] = []
        interval_missing = False
        for field in fields:
            value = row.get(field)
            if field in CATEGORICAL_DOMAINS:
                category = value.strip().lower() if isinstance(value, str) else ""
                if category not in CATEGORICAL_DOMAINS[field]:
                    raise ValueError(f"{field} requires an allowed category.")
                values.append(category)
                continue

            if isinstance(value, bool) or not isinstance(value, (str, int, float)):
                raise ValueError(f"{field} requires a number.")
            try:
                number = float(value)
            except (ValueError, OverflowError) as exc:
                raise ValueError(f"{field} requires a number.") from exc
            if not isfinite(number):
                raise ValueError(f"{field} requires a finite value.")
            if field in INTEGER_MINIMUMS and (
                not number.is_integer() or number < INTEGER_MINIMUMS[field]
            ):
                raise ValueError(f"{field} is outside its integer domain.")
            if field == "pdays" and number == NO_RECORDED_INTERVAL:
                interval_missing = True
                number = nan
            values.append(number)
        if "pdays" in fields:
            values.append(float(interval_missing))
        transformed.append(values)
    return transformed
