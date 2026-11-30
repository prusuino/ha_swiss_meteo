"""The table of other names: each stands for one place, and none hides a
name of the list."""
from __future__ import annotations

from custom_components.swiss_meteo.place_names import EXONYMS, named_otherwise, plain_query, spellings


def test_forms_a_name_is_compared_in() -> None:
    assert spellings("Zürich") == ("zurich", "zuerich")
    assert spellings("Genève") == ("geneve",)
    assert spellings("St-Imier") == spellings("Saint-Imier") == spellings("Sankt Imier") == ("st imier",)
    assert spellings("Sta. Maria Val Müstair") == ("sta maria val mustair", "sta maria val muestair")
    assert spellings("Biel/Bienne") == ("biel bienne",)
    assert plain_query("  SAN   Gallo ") == "st gallo"
    assert plain_query("Weißenstein") == "weissenstein"


def test_named_otherwise() -> None:
    assert named_otherwise("genf") == {"geneve"}
    assert named_otherwise("gin") == {"geneve"}
    assert named_otherwise("ge") == set()  # too short to mean a place
    assert named_otherwise("st gall") == {"st gallen"}
    assert named_otherwise("atlantis") == set()


def test_the_table_is_unambiguous() -> None:
    names = {spellings(name)[0] for name in EXONYMS}
    seen: dict[str, str] = {}
    for name, others in EXONYMS.items():
        assert others, name
        for other in others:
            plain = plain_query(other)
            assert plain not in names, f"{other} is itself a name of the list"
            assert seen.setdefault(plain, name) == name, f"{other} stands for {seen[plain]} and {name}"
