import json
import sys
from pathlib import Path

import numpy as np

from leadrank_model.bundle import load_model
from leadrank_model.pipeline import LinearModel
from leadrank_model.ranking import ranking_order

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src"))

from leadrank_training.baselines import records  # noqa: E402
from leadrank_training.packaging import export_linear, load_frozen, validate_export, write_export  # noqa: E402
from leadrank_training.quality import read_frozen_development  # noqa: E402
from leadrank_training.source import sha256  # noqa: E402
from leadrank_training.tracking import write_json  # noqa: E402


def main() -> None:
    output = ROOT / "artifacts/models/leadrank-v1"
    frames = read_frozen_development(
        ROOT / "data/processed", ROOT / "ml/configs/split-manifest.json"
    )
    frozen, freeze = load_frozen(ROOT / "artifacts/experiments/p3-models")
    fields = frozen["fitted"].candidate.fields
    training = frames["training"]
    rng = np.random.default_rng(1729)
    indices = np.sort(rng.choice(len(training), size=256, replace=False))
    background = records(training.iloc[indices], fields)
    spec = export_linear(frozen, freeze, background)
    model = LinearModel(spec)
    parity = {name: validate_export(frozen, model, frame) for name, frame in frames.items()}
    for frame in frames.values():
        raw, _ = frozen["fitted"].score(frame)
        exported, _ = model.score(records(frame, fields))
        ids = [f"{value:012}" for value in frame["row_ordinal"]]
        if ranking_order(raw.tolist(), ids) != ranking_order(exported, ids):
            raise RuntimeError("Export changed exact rank order.")
    write_export(output, spec)
    digest = sha256((output / "model.json").read_bytes())
    loaded = load_model(
        output / "model.json", expected_sha256=digest, expected_version=spec["version"]
    )
    sample = records(frames["validation"].iloc[:512], fields)
    explanations = [loaded.explain(row, version=loaded.version) for row in sample]
    global_shap = {
        "method": "exact interventional SHAP for grouped additive linear terms",
        "units": "raw_log_odds",
        "rows": len(sample),
        "background_rows": len(background),
        "background_partition": "training",
        "seed": 1729,
        "background_ordinals_sha256": sha256(
            json.dumps(training.iloc[indices]["row_ordinal"].tolist()).encode()
        ),
        "mean_absolute_shap": {
            field: float(np.mean([abs(e["contributions"][field]) for e in explanations]))
            for field in fields
        },
    }
    write_json(output / "global-shap.json", global_shap)
    reference = {
        "version": loaded.version,
        "training_rows": len(training),
        "validation_rows": len(frames["validation"]),
        "features": {},
    }
    for field in fields:
        if field in ("pdays", "previous"):
            values = np.asarray(training[field], dtype=float)
            if field == "pdays":
                values = values[values != 999]
            reference["features"][field] = {
                "quantile_edges": np.unique(np.quantile(values, np.linspace(0, 1, 11))).tolist()
            }
        else:
            reference["features"][field] = {
                "counts": {str(k): int(v) for k, v in training[field].value_counts().items()}
            }
    raw = frozen["fitted"].score(frames["validation"])[0]
    reference["validation_raw_score_edges"] = np.unique(
        np.quantile(raw, np.linspace(0, 1, 11))
    ).tolist()
    write_json(output / "references.json", reference)
    write_json(
        output / "rehearsal.json",
        {
            "parity": parity,
            "exact_ranks": True,
            "explanations_checked": len(explanations),
            "artifact_sha256": digest,
            "artifact_bytes": (output / "model.json").stat().st_size,
        },
    )
    write_json(
        output / "manifest.json",
        {
            "version": loaded.version,
            "format": spec["format"],
            "model_sha256": digest,
            "p3_artifact_sha256": freeze["artifact_sha256"],
            "fields": list(fields),
            "files": {
                path.name: sha256(path.read_bytes())
                for path in output.glob("*.json")
                if path.name != "manifest.json"
            },
            "runtime": "Python 3.12 and leadrank-model 0.1.0",
        },
    )
    print("Development parity, exact ranks, 512 SHAP reconstructions and portable bundle verified.")


if __name__ == "__main__":
    main()
