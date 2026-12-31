import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src"))

from leadrank_training.reporting import publish_p4  # noqa: E402

if __name__ == "__main__":
    publish_p4(ROOT)
    print("Published saved final aggregates, model card and versioned release receipt.")
