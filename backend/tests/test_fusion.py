"""Unit tests for Reciprocal Rank Fusion — pure, no DB or models."""

from app.ai.fusion import reciprocal_rank_fusion


def test_item_in_both_lists_outranks_item_in_one() -> None:
    vector = [1, 2, 3]
    keyword = [2, 4, 5]
    fused = dict(reciprocal_rank_fusion([vector, keyword], [1.0, 1.0]))
    # 2 appears in both lists → must beat 1 (top of only one list).
    assert fused[2] > fused[1]


def test_preserves_order_within_single_list() -> None:
    fused = reciprocal_rank_fusion([[10, 20, 30]], [1.0])
    ids = [item_id for item_id, _ in fused]
    assert ids == [10, 20, 30]


def test_empty_input_returns_empty() -> None:
    assert reciprocal_rank_fusion([], []) == []
    assert reciprocal_rank_fusion([[], []], [1.0, 1.0]) == []


def test_higher_rank_means_higher_score() -> None:
    fused = dict(reciprocal_rank_fusion([[1, 2]], [1.0], k=60))
    assert fused[1] > fused[2]


def test_k_softens_top_positions() -> None:
    top_small_k = dict(reciprocal_rank_fusion([[1, 2]], [1.0], k=1))
    top_large_k = dict(reciprocal_rank_fusion([[1, 2]], [1.0], k=1000))
    gap_small = top_small_k[1] - top_small_k[2]
    gap_large = top_large_k[1] - top_large_k[2]
    assert gap_small > gap_large


def test_result_sorted_descending() -> None:
    fused = reciprocal_rank_fusion([[1, 2, 3], [3, 2, 1]], [1.0, 1.0])
    scores = [s for _, s in fused]
    assert scores == sorted(scores, reverse=True)


def test_weights_scale_each_list_contribution() -> None:
    # Same id at the same rank in both lists; only weights differ.
    base = dict(reciprocal_rank_fusion([[1], [2]], [1.0, 1.0]))
    weighted = dict(reciprocal_rank_fusion([[1], [2]], weights=[2.0, 1.0]))
    assert weighted[1] == base[1] * 2.0
    assert weighted[2] == base[2]


def test_heavier_list_wins_tie() -> None:
    # 1 leads the heavy (vector) list, 2 leads the light (keyword) list.
    fused = dict(reciprocal_rank_fusion([[1], [2]], weights=[1.5, 0.5]))
    assert fused[1] > fused[2]


def test_weights_length_mismatch_raises() -> None:
    try:
        reciprocal_rank_fusion([[1], [2]], weights=[1.0])
    except ValueError:
        return
    raise AssertionError("expected ValueError on weights/lists length mismatch")
