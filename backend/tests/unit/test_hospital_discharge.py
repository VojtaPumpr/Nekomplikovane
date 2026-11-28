"""Discharge = end of the whole hospitalization, not of the operating ward's segment."""

from datetime import date

from cdc_harness.case import hospital_discharge
from cdc_harness.timeutil import RelTime


def test_discharge_summary_wins_over_header():
    header = RelTime(6, 12 * 60)  # transfer to ICU closed the first segment
    segments = [RelTime(6, 9 * 60), RelTime(15, 11 * 60), RelTime(22, 11 * 60)]
    texts = ["Pacientka hospitalizována od: D-2  do: D+22 na chirurgické klinice."]
    assert hospital_discharge(header, segments, texts, None) == RelTime(22, 11 * 60)


def test_demo_texts_with_calendar_dates():
    texts = ["hospitalizován od: 30. 3. 2024  do: 23. 4. 2024"]
    assert hospital_discharge(RelTime(6), [], texts, date(2024, 4, 1)).day == 22


def test_previous_stay_in_history_is_ignored_and_segments_are_fallback():
    texts = ["OA: hospitalizován od: D-200 do: D-190 pro cholecystitidu"]  # does not contain the operation
    assert hospital_discharge(RelTime(0), [RelTime(0), RelTime(14, 600)], texts, None) == RelTime(14, 600)


def test_header_when_nothing_else_and_never_earlier_than_header():
    assert hospital_discharge(RelTime(9), [], [], None) == RelTime(9)
    assert hospital_discharge(RelTime(9), [RelTime(3)], [], None) == RelTime(9)
    assert hospital_discharge(None, [], [], None) is None
