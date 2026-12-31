"""Regression tests for the second review pass."""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.calc.engine import calculate
from app.calc.models import CalcError, CalculationRequest, Shift
from app.main import app

client = TestClient(app)


def _monthly(rate: str = "2600", **kwargs) -> CalculationRequest:
    base = dict(pay_basis="monthly", rate=Decimal(rate), normal_hours_per_day=Decimal("8"))
    base.update(kwargs)
    return CalculationRequest(**base)


def _shift(day: str, hours: str, kind: str = "normal", **kwargs) -> Shift:
    return Shift(date=date.fromisoformat(day), kind=kind, hours=Decimal(hours), **kwargs)


def test_monthly_rate_and_monthly_wages_must_agree():
    with pytest.raises(CalcError) as caught:
        calculate(_monthly("2000", monthly_wages=Decimal("5000"), shifts=[_shift("2026-12-28", "10")]))
    assert "not the same" in caught.value.message_en

    agreed = calculate(_monthly("2600", monthly_wages=Decimal("2600"), shifts=[_shift("2026-12-28", "10")]))
    plain = calculate(_monthly(shifts=[_shift("2026-12-28", "10")]))
    assert agreed.sure == plain.sure == Decimal("37.50")
    assert agreed.coverage_bm == plain.coverage_bm


def test_conflicting_monthly_figures_and_validation_errors_stay_visible():
    conflict = client.post("/api/calculate", json={
        "pay_basis": "monthly",
        "rate": "2000",
        "monthly_wages": "5000",
        "normal_hours_per_day": "8",
        "shifts": [{"date": "2026-12-28", "kind": "normal", "hours": "10"}],
    })
    assert conflict.status_code == 422
    assert isinstance(conflict.json()["detail"], dict)
    assert "not the same" in conflict.json()["detail"]["en"]

    invalid = client.post("/api/calculate", json={
        "pay_basis": "monthly",
        "rate": "-1",
        "normal_hours_per_day": "8",
        "shifts": [],
    })
    body = invalid.json()
    assert invalid.status_code == 422
    assert isinstance(body["detail"], dict)
    assert isinstance(body["detail"]["en"], str)
    assert "not valid" in body["detail"]["en"]
    assert body["detail"]["bm"]


def test_contract_week_spill_is_not_labelled_statutory():
    shifts = [_shift(f"2026-12-{day}", "8") for day in (28, 29, 30, 31)]
    shifts += [_shift("2027-01-01", "8"), _shift("2027-01-02", "8")]
    result = calculate(_monthly("5500", contract_follows_statute=True, shifts=shifts))
    spill = [line for line in result.lines if line.code == "weekly-spill"]
    assert len(spill) == 1
    assert spill[0].certainty == "review"
    assert result.contract == Decimal("0.00")
    assert result.sure == Decimal("0.00")
    assert result.rates_status == "reference"
    assert "perenggan 1A" in spill[0].story_bm
    assert "bukan jumlah statutori" in spill[0].story_bm
    assert "ea-coverage/less-favourable" not in spill[0].rule_ids


def test_overnight_split_shift_span_is_five_and_a_half_hours():
    from app.calc.engine import DayWork, _day_span
    day = DayWork(
        date=date(2026, 12, 28),
        kind="normal",
        hours=Decimal("5"),
        half_working_day=False,
        first_index=0,
        attendances=2,
        clocks=[("22:00", "02:00"), ("02:30", "03:30")],
    )
    assert _day_span(day) == Decimal("5.5")
    result = calculate(_monthly(shifts=[
        _shift("2026-12-28", "4", start="22:00", end="02:00"),
        _shift("2026-12-28", "1", start="02:30", end="03:30"),
    ]))
    assert not any("ea-hours-ot/spread-proviso" in note.rule_ids for note in result.notes)
    assert result.sure == Decimal("0.00")


def test_excluded_twelve_hour_note_does_not_say_pay_is_calculated():
    result = calculate(_monthly("5500", shifts=[_shift("2026-12-28", "14")]))
    notes = [note for note in result.notes if "ea-hours-ot/twelve-hour" in note.rule_ids]
    assert len(notes) == 1
    assert "tetap dikira" not in notes[0].story_bm
    assert "still calculated" not in notes[0].story_en
    assert "Tiada bayaran premium" in notes[0].story_bm
    assert result.sure == Decimal("0.00")


def test_unworked_rest_day_is_not_described_as_no_rest_day():
    result = calculate(_monthly(shifts=[_shift("2026-12-28", "0", "rest")]))
    assert result.lines[0].code == "rest-unworked"
    assert "tidak dikerjakan" in result.lines[0].story_bm
    assert "tiada hari rehat" not in result.lines[0].story_bm
    assert result.sure == Decimal("0.00")


def test_rounding_is_disclosed_when_the_sen_changes_the_figure():
    result = calculate(_monthly("2200", shifts=[_shift("2026-12-28", "3", "rest")]))
    assert result.sure == Decimal("42.31")
    assert "dibundarkan" in result.lines[0].story_bm
    assert "RM42.307692" in result.lines[0].story_bm


def test_half_working_day_cites_section_60d4():
    result = calculate(_monthly(shifts=[
        Shift(date=date(2026, 12, 28), kind="public_holiday", hours=Decimal("0"), half_working_day=True),
    ]))
    assert "ea-rest-holiday/ph-half-day" in result.lines[0].rule_ids
    assert "s.60D(4)" in result.lines[0].story_bm


def test_hours_between_eight_and_nine_stay_in_review_until_the_week_shows_the_proviso():
    alone = calculate(_monthly(normal_hours_per_day=Decimal("9"), shifts=[_shift("2026-12-28", "9")]))
    assert alone.sure == Decimal("0.00")
    assert alone.review == Decimal("18.75")
    assert alone.lines[0].code == "above-eight-review"
    assert "tidak dimasukkan ke jumlah statutori" in alone.lines[0].story_bm

    shown = calculate(_monthly(normal_hours_per_day=Decimal("9"), shifts=[
        _shift("2026-12-28", "9"),
        _shift("2026-12-29", "6"),
    ]))
    assert shown.sure == Decimal("0.00")
    assert shown.review == Decimal("18.75")
    assert shown.lines[0].code == "above-eight-review"
    assert not any("up to 9 are accepted" in note.story_en for note in shown.notes)
    assert not any("up to 9 are accepted" in line.story_en for line in shown.lines)
    assert any("are not that agreement" in note.story_en for note in shown.notes)


def test_hours_past_nine_are_overtime_and_the_permission_gap_is_stated():
    result = calculate(_monthly(normal_hours_per_day=Decimal("10"), shifts=[_shift("2026-12-28", "10")]))
    ceiling = [line for line in result.lines if line.code == "above-nine"]
    review = [line for line in result.lines if line.code == "above-eight-review"]
    assert len(ceiling) == 1 and len(review) == 1
    assert ceiling[0].certainty == "sure"
    assert ceiling[0].amount == Decimal("18.75")
    assert review[0].amount == Decimal("18.75")
    assert "s.60A(1A)" in ceiling[0].story_bm
    assert "mungkin tidak terhutang" in ceiling[0].story_bm
