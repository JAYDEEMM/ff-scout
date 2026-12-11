from ffscout.diff import changes

f_a = {"yahoo_id": "1", "color": "red", "factor": "weather", "reason": "wind", "evidence": []}
f_b = {"yahoo_id": "1", "color": "red", "factor": "injury", "reason": "Q", "evidence": []}


def test_changes_new_and_gone():
    assert changes([f_a], [f_b]) == [{"yahoo_id": "1", "kind": "new", "flag": f_b}, {"yahoo_id": "1", "kind": "gone", "flag": f_a}]


def test_changes_same_flag_new_wording_is_not_a_change():
    assert changes([f_a], [{**f_a, "reason": "gusty"}]) == []


def test_changes_first_run():
    assert changes([], [f_a]) == []
