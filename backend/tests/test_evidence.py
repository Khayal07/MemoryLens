import pytest

from app.ai.evidence import split_memory


@pytest.mark.parametrize(
    ("memory", "parts"),
    [
        (
            "a little clownfish gets taken by a diver, his nervous dad crosses the ocean",
            ["a little clownfish gets taken by a diver", "his nervous dad crosses the ocean"],
        ),
        (
            "an orphan girl becomes a chess champion while addicted to pills",
            ["an orphan girl becomes a chess champion", "while addicted to pills"],
        ),
        (
            "a man wakes up as an insect and his family hides him",
            ["a man wakes up as an insect", "and his family hides him"],
        ),
        ("gəmi buzlağa çırpılır və hamı batır", ["gəmi buzlağa çırpılır", "və hamı batır"]),
        ("a ship that sinks", ["a ship that sinks"]),
        ("...", ["..."]),
    ],
)
def test_a_memory_is_split_where_a_new_thought_starts(memory, parts):
    assert split_memory(memory) == parts


def test_fragments_join_their_neighbour():
    assert split_memory("red hair, a bow, fights robot dinosaurs in the wild") == [
        "red hair, a bow", "fights robot dinosaurs in the wild",
    ]  # fmt: skip


def test_never_more_than_four_parts():
    memory = ", ".join(f"this is memory number {n}" for n in range(9))
    assert len(split_memory(memory)) == 4
