from shelterpulse.scoring import score, exposure

COLD = {"min_app_temp_6h": 5.0, "wind": 18.0, "fog": False}
MILD = {"min_app_temp_6h": 14.0, "wind": 2.0, "fog": False}


def test_elderly_open_scores_higher_than_adult_enclosed():
    elderly = {"age_group": "elderly", "gender": "male", "group_size": 1, "cover_type": "open"}
    adult = {"age_group": "adult", "gender": "male", "group_size": 1, "cover_type": "enclosed"}
    assert score(elderly, COLD, 30)["score"] > score(adult, COLD, 30)["score"]


def test_colder_is_more_urgent():
    r = {"age_group": "adult", "gender": "male", "group_size": 1, "cover_type": "open"}
    assert score(r, COLD, 10)["score"] > score(r, MILD, 10)["score"]


def test_critical_pinned():
    r = {"age_group": "adult", "injured_or_unwell": True, "cover_type": "open"}
    out = score(r, {"min_app_temp_6h": 3.0}, 0)
    assert out["critical"] and out["score"] == 100.0


def test_exposure_bounds():
    assert exposure(20) == 0.0 and exposure(0) == 1.0
