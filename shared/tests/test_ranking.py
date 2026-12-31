import pytest

from leadrank_model.ranking import ranking_order


def test_raw_score_ranking_breaks_exact_ties_by_bytewise_id() -> None:
    assert ranking_order([0.9, 0.9, 0.4, 0.9], ["a", "Z", "0", "A"]) == [3, 1, 0, 2]


def test_rejects_duplicate_ids_and_nonfinite_scores() -> None:
    with pytest.raises(ValueError, match="distinct"):
        ranking_order([0.2, 0.8], ["a", "a"])
    with pytest.raises(ValueError, match="finite"):
        ranking_order([float("inf")], ["a"])
