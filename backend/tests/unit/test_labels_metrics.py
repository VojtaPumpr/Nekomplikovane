from cdc_harness.config import load_config
from cdc_harness.eval.metrics import classification_metrics, full_report, within_one
from cdc_harness.labels import load_labels, make_splits, normalize_grade
from cdc_harness.medication.atc import category_from_atc


def test_normalize_grade():
    for raw, exp in [("0", "none"), ("I", "I"), ("3a", "IIIa"), ("IIIA", "IIIa"), ("IVb", "IVb"), ("iv b", "IVb"), ("V", "V")]:
        assert normalize_grade(raw) == exp
    assert normalize_grade("VI") is None


def test_labels_loaded_and_split_stable():
    cfg = load_config()
    ls = load_labels(cfg, cfg.path)
    assert len(ls.labels) == 500 and not ls.problems
    assert ls.labels["SYN-0001"].grade == "I"
    assert ls.labels["SYN-0003"].grade == "none"
    counts = {}
    for lab in ls.labels.values():
        counts[lab.grade] = counts.get(lab.grade, 0) + 1
    assert counts == {"none": 288, "I": 75, "II": 55, "IIIa": 30, "IIIb": 25, "IVa": 15, "IVb": 10, "V": 2}
    splits = make_splits(ls.labels, 0.7, 42)
    assert splits == make_splits(ls.labels, 0.7, 42)  # deterministic
    # committed splits.csv equals the deterministic split
    assert {c: lab.split for c, lab in ls.labels.items()} == splits
    for grade in counts:
        sp = {splits[c] for c, lab in ls.labels.items() if lab.grade == grade}
        assert sp == {"train", "test"}  # rare classes in both splits


def test_metrics():
    gold = ["none", "I", "II", "II"]
    pred = ["none", "II", "II", "not_assigned"]
    m = classification_metrics(gold, pred)
    assert m["accuracy"] == 0.5
    assert m["per_class"]["II"]["precision"] == 0.5
    assert within_one(gold, pred) == 1.0
    rep = full_report([{"gold": g, "pred": p} for g, p in zip(gold, pred)])
    assert rep["coverage"] == 0.75 and rep["accuracy_on_covered"] == round(2 / 3, 4)


def test_atc_categories():
    assert category_from_atc("L01XA01") == "chemotherapy"
    assert category_from_atc("J01DB04") == "antibiotic"
    assert category_from_atc("B01AC06") == "antiplatelet"
    assert category_from_atc("B01AB05") == "anticoagulant"
    assert category_from_atc("B01AD01") == "thrombolytic"
    assert category_from_atc("N02BB02") == "analgesic"
    assert category_from_atc("A02BC02") == "other"
    assert category_from_atc(None) is None


def test_detection_and_distance():
    from cdc_harness.eval.metrics import detection_and_distance, error_type

    gold = ["none", "none", "I", "IIIa", "II", "IVa", "II"]
    pred = ["none", "II", "none", "IIIa", "I", "II", "not_assigned"]
    d = detection_and_distance(gold, pred)
    assert d["missed_complications"] == 1 and d["false_alarms"] == 1
    assert d["detection_sensitivity"] == round(3 / 4, 4) and d["detection_specificity"] == 0.5
    # distances on assigned cases (none<I<II<IIIa<IIIb<IVa): 0, +2, -1, 0, -1, -3  -> mean |d| = 7/6
    assert d["mean_abs_grade_error"] == round(7 / 6, 4)
    assert d["under_graded"] == 3 and d["over_graded"] == 1 and d["off_by_2_plus"] == 2
    assert [error_type(g, p) for g, p in zip(gold, pred)] == [
        "ok", "2_off_by_2_plus", "1_missed", "ok", "4_off_by_1", "2_off_by_2_plus", "0_not_assigned"]
    assert error_type("none", "I") == "3_false_alarm"
    rep = full_report([{"gold": g, "pred": p} for g, p in zip(gold, pred)])
    assert rep["missed_complications"] == 1


def test_error_sheet(tmp_path):
    from cdc_harness.eval.runner import write_error_sheet

    rows = [{"case_id": "A", "gold": "II", "pred": "none"}, {"case_id": "B", "gold": "I", "pred": "I"},
            {"case_id": "C", "gold": "I", "pred": "II"}]
    write_error_sheet(rows, tmp_path)
    lines = (tmp_path / "errors.csv").read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("# cause:") and lines[1].startswith("priority;case_id")
    assert lines[2].startswith("1_missed;A;") and lines[3].startswith("4_off_by_1;C;") and len(lines) == 4
