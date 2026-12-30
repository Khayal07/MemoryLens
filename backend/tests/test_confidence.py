import pytest

from app.ai.confidence import score, total


def test_perfect_signals_give_100():
    assert total(score(1.0, 100.0, 10.0, 10.0)) == 100.0


def test_no_signal_gives_0():
    assert total(score(0.0, -100.0, 0.0, 10.0)) == 0.0
    assert total(score(0.0, -100.0, 0.0, 0.0)) == 0.0


@pytest.mark.parametrize("better", [(0.9, 0.0, 5.0), (0.2, 4.0, 5.0), (0.2, 0.0, 9.0)])
def test_every_signal_can_raise_the_result(better):
    assert total(score(*better, 10.0)) > total(score(0.2, 0.0, 5.0, 10.0))


def test_the_parts_shown_add_up_to_the_total():
    parts = score(0.73, 1.3, 4.0, 9.0)
    assert set(parts) == {"llm", "rerank", "retrieval"}
    assert total(parts) == pytest.approx(sum(parts.values()), abs=0.05)


def test_without_the_model_no_rating_is_made_up():
    parts = score(None, 100.0, 10.0, 10.0)
    assert set(parts) == {"rerank", "retrieval"}
    assert total(parts) == 100.0
    assert parts["rerank"] == 70.0
