import csv
import json
from io import StringIO
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from leadrank_model.schema import CATEGORICAL_DOMAINS, INTEGER_MINIMUMS

from .leakage import SET_A, SET_B, check_feature_sets
from .source import COLUMNS, ORDINAL, sha256
from .splits import DEVELOPMENT

DOMAINS = {**CATEGORICAL_DOMAINS, "y": ("yes", "no")}
INTEGER_MIN = {**INTEGER_MINIMUMS, "duration": 0, "campaign": 1}


def read_frozen_development(directory: Path, frozen_manifest: Path) -> dict[str, pd.DataFrame]:
    manifest = json.loads((directory / "split-manifest.json").read_bytes())
    frozen = json.loads(frozen_manifest.read_bytes())
    if manifest != frozen:
        raise ValueError("The development manifest differs from the frozen P1 manifest.")
    return read_development(directory, manifest)


def read_development(directory: Path, manifest: dict) -> dict[str, pd.DataFrame]:
    frames = {}
    next_ordinal = 1
    for name in DEVELOPMENT:
        partition = manifest["partitions"][name]
        payload = (directory / f"{name}.csv").read_bytes()
        if sha256(payload) != partition["sha256"]:
            raise ValueError(f"{name} content does not match the split manifest.")
        reader = csv.reader(StringIO(payload.decode("ascii")), delimiter=";", strict=True)
        if tuple(next(reader)) != (ORDINAL, *COLUMNS):
            raise ValueError(f"{name} has an unexpected header.")
        records = list(reader)
        count = partition["rows"]
        if (
            len(records) != count
            or any(len(row) != len(COLUMNS) + 1 for row in records)
            or partition["first_ordinal"] != next_ordinal
            or partition["last_ordinal"] != next_ordinal + count - 1
            or any(row[0] != str(index) for index, row in enumerate(records, next_ordinal))
        ):
            raise ValueError(f"{name} has invalid records or non-contiguous ordinals.")
        frames[name] = pd.DataFrame(records, columns=(ORDINAL, *COLUMNS)).astype({ORDINAL: int})
        if not frames[name]["y"].isin(["yes", "no"]).all():
            raise ValueError(f"{name} contains an invalid target.")
        next_ordinal += count
    if next_ordinal != manifest["partitions"]["final_test"]["first_ordinal"]:
        raise ValueError("Development overlaps the final test or leaves a gap.")
    return frames


def label_summary(frame: pd.DataFrame) -> dict:
    positives = int(frame["y"].eq("yes").sum())
    return {
        "first": int(frame[ORDINAL].iloc[0]),
        "last": int(frame[ORDINAL].iloc[-1]),
        "rows": len(frame),
        "positives": positives,
        "rate": positives / len(frame),
    }


def column_profile(name: str, frame: pd.DataFrame, training: pd.DataFrame) -> dict:
    values = frame[name]
    blank = values.str.strip().eq("")
    stats = {"blank": int(blank.sum()), "unknown": int(values.eq("unknown").sum())}
    if name in DOMAINS:
        domain = DOMAINS[name]
        seen_in_training = set(training[name])
        return {
            **stats,
            "invalid": int((~blank & ~values.isin(domain)).sum()),
            "unseen_in_training": int((values.isin(domain) & ~values.isin(seen_in_training)).sum()),
            "counts": {key: int(count) for key, count in values.value_counts().items()},
        }

    numeric = pd.to_numeric(values, errors="coerce")
    valid = np.isfinite(numeric)
    if name in INTEGER_MIN:
        valid &= numeric.ge(INTEGER_MIN[name]) & numeric.mod(1).eq(0)
    usable = numeric[valid]
    if name == "pdays":
        stats["sentinel_999"] = int(numeric.eq(999).sum())
        usable = usable[usable.ne(999)]
    return {
        **stats,
        "invalid": int((~blank & ~valid).sum()),
        "quantiles": (
            dict(
                zip(
                    ("min", "p25", "median", "p75", "max"),
                    map(float, usable.quantile([0, 0.25, 0.5, 0.75, 1]).tolist()),
                    strict=True,
                )
            )
            if len(usable)
            else None
        ),
    }


def duplicate_profile(frames: dict[str, pd.DataFrame], columns: tuple[str, ...]) -> dict:
    distinct = {
        name: set(frame[list(columns)].itertuples(index=False, name=None))
        for name, frame in frames.items()
    }
    all_patterns = set().union(*distinct.values())
    return {
        "excess_rows": sum(map(len, frames.values())) - len(all_patterns),
        "within": {name: len(frame) - len(distinct[name]) for name, frame in frames.items()},
        "shared_distinct_patterns": {
            f"{left}/{right}": len(distinct[left] & distinct[right])
            for left, right in combinations(DEVELOPMENT, 2)
        },
    }


def audit(frames: dict[str, pd.DataFrame]) -> dict:
    check_feature_sets()
    training = frames["training"]
    development = pd.concat(list(frames.values()), ignore_index=True)
    partitions = {name: label_summary(frame) for name, frame in frames.items()}
    folds = []
    for fraction in (40, 55, 70, 85):
        fit_end = len(training) * fraction // 100
        eval_end = len(training) * (fraction + 15) // 100
        folds.append(
            {
                "fit": label_summary(training.iloc[:fit_end]),
                "evaluation": label_summary(training.iloc[fit_end:eval_end]),
            }
        )

    previous = development["previous"].ne("0")
    has_elapsed_contact_days = development["pdays"].ne("999")
    has_prior_outcome = development["poutcome"].ne("nonexistent")
    return {
        "partitions": partitions,
        "development": label_summary(development),
        "blocks": [
            label_summary(development.iloc[start : start + 1000])
            for start in range(0, len(development), 1000)
        ],
        "folds": folds,
        "columns": {name: column_profile(name, development, training) for name in COLUMNS},
        "column_profiles_by_partition": {
            partition: {name: column_profile(name, frame, training) for name in COLUMNS}
            for partition, frame in frames.items()
        },
        "duplicates": {
            "full_row": duplicate_profile(frames, COLUMNS),
            "a_inputs": duplicate_profile(frames, SET_A),
            "b_inputs": duplicate_profile(frames, SET_B),
        },
        "history_flags": {
            "previous_gt_zero_with_999": int((previous & ~has_elapsed_contact_days).sum()),
            "previous_zero_with_elapsed_days": int((~previous & has_elapsed_contact_days).sum()),
            "previous_disagrees_with_outcome_presence": int((previous ^ has_prior_outcome).sum()),
        },
        "duration_zero_targets": {
            "yes": int((development["duration"].eq("0") & development["y"].eq("yes")).sum()),
            "no": int((development["duration"].eq("0") & development["y"].eq("no")).sum()),
        },
        "features": {"a": SET_A, "b": SET_B},
    }
