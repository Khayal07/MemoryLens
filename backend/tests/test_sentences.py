from app.ai.sentences import shorten, split_sentences


def test_sentences():
    text = 'Nemo is lost.  His father asks, "Where is he?" Dr. Sherman\nknows! 20 years pass.'
    assert split_sentences(text) == [
        "Nemo is lost.", 'His father asks, "Where is he?"', "Dr. Sherman knows!", "20 years pass.",
    ]  # fmt: skip


def test_initials_do_not_end_a_sentence():
    assert split_sentences("By J. R. R. Tolkien. A classic.") == [
        "By J. R. R. Tolkien.", "A classic.",
    ]  # fmt: skip


def test_shorten_keeps_whole_sentences():
    assert shorten("One two. Three four. Five.", 21) == "One two. Three four."
    assert shorten("A single long sentence without an end", 15) == "A single long…"
    assert shorten("Short.", 100) == "Short."
