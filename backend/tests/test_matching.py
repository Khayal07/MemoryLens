import pytest

from app.ai.matching import is_correct_guess, same_title, slug


def test_slug_folds_case_punctuation_and_accents():
    assert slug("Mr. Robot") == "mr-robot"
    assert slug("  V for Vendetta!! ") == "v-for-vendetta"
    assert slug("Amélie") == slug("amelie")


def test_slug_keeps_other_scripts_and_symbol_titles_apart():
    assert slug("Преступление и наказание") != slug("Братья Карамазовы")
    assert slug("Kəpənək") == "kəpənək"
    assert slug("!!!") == "!!!"


def test_slug_fits_the_column():
    assert len(slug("x" * 400)) == 120


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Mr. Robot", "mr robot"),
        ("The Matrix", "Matrix"),
        ("Dune", "Dune: Part Two"),
        ("Dune (2021)", "Dune"),
        ("Pokémon", "Pokemon"),
    ],
)
def test_same_title(a, b):
    assert same_title(a, b) and same_title(b, a)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Portal", "Portal 2"),
        ("Hello", "Hello from the Other Side"),
        ("It", "It Follows"),
        ("Alien", "Aliens"),
        ("The", "The Matrix"),
    ],
)
def test_different_titles(a, b):
    assert not same_title(a, b) and not same_title(b, a)


@pytest.mark.parametrize(
    ("guess", "title"),
    [
        ("blair witch", "The Blair Witch Project"),
        ("the blair witch project!", "The Blair Witch Project"),
        ("lord of the rings", "The Lord of the Rings: The Fellowship of the Ring"),
        ("amelie", "Amélie"),
    ],
)
def test_guesses_that_count(guess, title):
    assert is_correct_guess(guess, title)


@pytest.mark.parametrize(
    ("guess", "title"),
    [
        ("a", "A Beautiful Mind"),
        ("the", "The Ring"),
        ("king", "The Lion King"),
        ("The Ring", "The Blair Witch Project"),
        ("the lion king movie with many other words", "The Lion King"),
        ("!!!", "The Lion King"),
    ],
)
def test_guesses_that_do_not_count(guess, title):
    assert not is_correct_guess(guess, title)
