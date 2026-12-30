from app.ai.outside import creator_in, year_in


def test_creator_is_found_among_years_and_roles():
    assert creator_in("OneRepublic, 2013") == "OneRepublic"
    assert creator_in("2013, OneRepublic") == "OneRepublic"
    assert creator_in("1925 / Franz Kafka / author") == "Franz Kafka"
    assert creator_in("1977 / Queen / band / song") == "Queen"


def test_no_creator():
    assert creator_in("") is None
    assert creator_in("2013") is None
    assert creator_in("1925 / author") is None


def test_year():
    assert year_in("1957 / Lumet") == "1957"
    assert year_in("Lumet") is None
