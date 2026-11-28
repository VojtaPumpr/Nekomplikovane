from app.services.clinical import latest_epikriza, parse_plan, parse_room, parse_room_number, parse_ward

TEXT = (
    "EPIKRÍZA: D+0\n"
    "Pobyt: JIP. Plán: analgezie, RHB.\n"
    "EPIKRÍZA: D+5\n"
    "Pobyt: standardní oddělení, pokoj 12. Plán: mobilizace, RHB."
)


def test_parse_room_uses_last_pobyt():
    assert parse_room(TEXT) == "standardní oddělení, pokoj 12"
    assert parse_room("bez pobytu") is None


def test_parse_plan_uses_last_plan_without_trailing_period():
    assert parse_plan(TEXT) == "mobilizace, RHB"
    assert parse_plan("bez plánu") is None


def test_parse_ward_and_room_number():
    assert parse_ward("JIP") == "JIP"
    assert parse_ward("ARO, pokoj 3") == "ARO"
    assert parse_ward("ORIM") == "ORIM"
    assert parse_ward("standardní oddělení, pokoj 12") == "standardní oddělení"
    assert parse_ward("něco jiného") == "něco jiného"
    assert parse_room_number("JIP, pokoj 12") == "12"
    assert parse_room_number("standardní oddělení") is None
    assert parse_room_number("ARO 3A") == "3A"


def test_latest_epikriza_is_newest_day(syn1_case):
    doc = latest_epikriza(syn1_case)
    assert doc is not None
    assert doc.doc_type == "INP.Epikriza"
    assert doc.day == 10
    assert parse_room(doc.content) == "standardní oddělení"
    assert parse_plan(doc.content) == "nadále sledování, RHB"
