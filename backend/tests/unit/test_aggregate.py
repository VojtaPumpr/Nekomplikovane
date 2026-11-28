from cdc_harness.aggregate.aggregate import vote
from cdc_harness.extract.extractor import RunResult


def _run(n, cands):
    return RunResult(run=n, valid=True, candidates=cands)


def test_vote_single_and_split():
    v = vote([_run(1, ["II"]), _run(2, ["II"]), _run(3, ["IIIa", "IIIb"])])
    assert v.final_grade == "II"
    assert abs(v.agreement - 2 / 3) < 1e-9
    assert v.votes["IIIa"] == 0.5


def test_vote_tie_prefers_more_severe():
    v = vote([_run(1, ["none"]), _run(2, ["I"])])
    assert v.final_grade == "I" and v.agreement == 0.5


def test_anesthesia_from_text():
    from cdc_harness.extract.extractor import anesthesia_from_text

    # real lines from dev run v1 (model returned "unknown")
    assert anesthesia_from_text("Indikována angiografie, provedena embolizace coily v LA.") == "local"
    assert anesthesia_from_text("Po drenáži pod CT kontrolou v LA (pigtail 10F) evakuováno 300 ml hnisu") == "local"
    assert anesthesia_from_text("V CA revize rány: dehiscence fascie v délce 12 cm") == "general"
    assert anesthesia_from_text("relaparotomie v celkové anestezii") == "general"
    assert anesthesia_from_text("drenáž v analgosedaci") == "local"
    # no statement, ambiguous, or "ca" = circa -> unknown stays
    assert anesthesia_from_text("provedena CT navigovaná drenáž") is None
    assert anesthesia_from_text("kolekce v ca 4 cm") is None
    assert anesthesia_from_text("úvod v LA, konverze v CA") is None
