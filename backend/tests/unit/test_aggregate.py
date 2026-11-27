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
