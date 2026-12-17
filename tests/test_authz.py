from shelterpulse.authz import can_assign, can_view_report

COORD = {"sub": "u1", "role": "coordinator", "team": ""}
FIELD3 = {"sub": "u2", "role": "field_team", "team": "team_3"}
MAN = {"report_id": "r1", "age_group": "adult", "gender": "male", "group_size": 1, "is_family": False}
WOMAN = {"report_id": "r2", "age_group": "adult", "gender": "female", "group_size": 1, "is_family": False}
FAMILY = {"report_id": "r3", "age_group": "adult", "gender": "female", "group_size": 3, "is_family": True}


def sh(purpose):
    return {"shelter_code": "010", "purpose": purpose}


def test_man_not_in_women_shelter():
    assert can_assign(COORD, MAN, sh("women"))[0] is False


def test_woman_in_women_shelter():
    assert can_assign(COORD, WOMAN, sh("women"))[0] is True


def test_general_ok():
    assert can_assign(COORD, MAN, sh("general"))[0] is True


def test_family_shelter_needs_family():
    assert can_assign(COORD, MAN, sh("family"))[0] is False
    assert can_assign(COORD, FAMILY, sh("family"))[0] is True


def test_adult_not_in_children_shelter():
    assert can_assign(COORD, WOMAN, sh("children"))[0] is False


def test_field_team_cannot_assign():
    assert can_assign(FIELD3, WOMAN, sh("general"))[0] is False


def test_field_team_sees_only_own_reports():
    assert can_view_report(FIELD3, {"report_id": "a", "assigned_team": "team_3"}) is True
    assert can_view_report(FIELD3, {"report_id": "b", "assigned_team": "team_1"}) is False
