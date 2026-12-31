"""Split shifts are one day. A numeric monthly overtime limit is not applied."""

from datetime import date
from decimal import Decimal

import pytest

from app.calc.engine import calculate
from app.calc.models import CalcError, CalculationRequest, Shift


def _req(**kwargs) -> CalculationRequest:
    base = dict(pay_basis="monthly", rate=Decimal("2600"), normal_hours_per_day=Decimal("8"))
    base.update(kwargs)
    return CalculationRequest(**base)


def _shift(day: str, hours: str, kind: str = "normal", **kwargs) -> Shift:
    return Shift(date=date.fromisoformat(day), kind=kind, hours=Decimal(hours), **kwargs)


def _amounts(result, code: str, certainty: str) -> Decimal:
    return sum(
        (line.amount for line in result.lines if line.code == code and line.certainty == certainty),
        Decimal("0.00"),
    )


def _cap_notes(result):
    return [note for note in result.notes if "ea-hours-ot/ot-cap" in note.rule_ids]


def test_split_normal_day_matches_one_shift_and_is_not_zero():
    """6h + 4h on one date is a 10-hour day: 2 hours at 1.5, not two shifts inside 8."""
    split = calculate(_req(shifts=[
        _shift("2026-12-28", "6"),
        _shift("2026-12-28", "4"),
    ]))
    whole = calculate(_req(shifts=[_shift("2026-12-28", "10")]))
    assert split.sure == whole.sure == Decimal("37.50")
    assert _amounts(split, "normal-ot", "sure") == Decimal("37.50")
    assert any("dijumlahkan" in line.story_bm for line in split.lines)
    assert "ea-hours-ot/same-day" in split.lines[0].rule_ids


def test_split_rest_day_is_one_band_plus_excess_not_two_bands():
    """Two 5-hour rest attendances are a 10-hour rest day, not two full rest-day bands."""
    split = calculate(_req(shifts=[
        _shift("2026-12-28", "5", "rest"),
        _shift("2026-12-28", "5", "rest"),
    ]))
    whole = calculate(_req(shifts=[_shift("2026-12-28", "10", "rest")]))
    separate_if_wrong = Decimal("200.00")  # 1 ORP twice, and neither stint exceeds 8 hours
    assert split.sure == whole.sure == Decimal("150.00")
    assert split.sure != separate_if_wrong
    assert _amounts(split, "rest-pay", "sure") == Decimal("100.00")
    assert _amounts(split, "rest-ot", "sure") == Decimal("50.00")


def test_split_public_holiday_pays_the_two_day_premium_once():
    monthly = calculate(_req(shifts=[
        _shift("2026-12-28", "4", "public_holiday"),
        _shift("2026-12-28", "4", "public_holiday"),
    ]))
    assert _amounts(monthly, "ph-work-pay", "sure") == Decimal("200.00")
    assert _amounts(monthly, "ph-ot", "sure") == Decimal("0.00")
    assert monthly.sure == Decimal("200.00")

    daily = calculate(_req(
        pay_basis="daily",
        rate=Decimal("80"),
        monthly_wages=Decimal("2000"),
        shifts=[
            _shift("2026-12-28", "4", "public_holiday"),
            _shift("2026-12-28", "4", "public_holiday"),
        ],
    ))
    assert daily.sure == Decimal("240.00")  # 1 ORP holiday + 2 ORP for working, once


def test_split_day_feeds_the_weekly_cap_as_one_day():
    """Mon-Fri at 8h, then Saturday 6h + 4h. Sure OT is the 2h over 8. Review is the 3h over 45."""
    shifts = [_shift(f"2026-12-{day}", "8") for day in (28, 29, 30, 31)]
    shifts.append(_shift("2027-01-01", "8"))
    shifts.extend([_shift("2027-01-02", "6"), _shift("2027-01-02", "4")])
    result = calculate(_req(shifts=shifts))
    assert _amounts(result, "normal-ot", "sure") == Decimal("37.50")
    assert _amounts(result, "weekly-spill", "review") == Decimal("56.25")


def test_same_date_cannot_be_two_kinds_of_day():
    with pytest.raises(CalcError) as caught:
        calculate(_req(shifts=[
            _shift("2026-12-28", "4", "normal"),
            _shift("2026-12-28", "4", "rest"),
        ]))
    assert "2026-12-28" in caught.value.message_en


def test_twelve_hour_limit_uses_the_sum_of_the_day():
    result = calculate(_req(shifts=[_shift("2026-12-28", "7"), _shift("2026-12-28", "7")]))
    assert any("ea-hours-ot/twelve-hour" in note.rule_ids for note in result.notes)
    assert result.sure == Decimal("112.50")  # 6 hours over 8, at 1.5 x 12.50


def test_split_shift_span_is_noted_and_not_priced():
    result = calculate(_req(shifts=[
        _shift("2026-12-28", "4", start="08:00", end="12:00"),
        _shift("2026-12-28", "4", start="18:00", end="22:00"),
    ]))
    assert result.sure == Decimal("0.00")
    notes = [note for note in result.notes if "ea-hours-ot/spread-proviso" in note.rule_ids]
    assert len(notes) == 1
    assert "14" in notes[0].story_en
    assert "program measure" in notes[0].story_en
    assert "No ringgit is added" in notes[0].story_en


def test_ot_cap_does_not_add_january_to_february():
    january = [_shift(f"2026-01-0{day}", "23") for day in range(1, 5)]  # 15 OT x 4 = 60
    february = [_shift(f"2026-02-0{day}", "23") for day in range(1, 5)]
    result = calculate(_req(shifts=january + february))
    notes = _cap_notes(result)
    assert len(notes) == 1
    assert "104" not in notes[0].story_en
    assert "1980" not in notes[0].story_en
    assert "does not apply a number" in notes[0].story_en
    assert result.sure == Decimal("2250.00")  # 120 hours x 1.5 x 12.50; pay is not deleted


def test_ot_cap_already_hours_are_not_guessed_across_months():
    january = [_shift("2026-01-04", "23")]  # 15 OT
    february = [_shift("2026-02-04", "23")]
    result = calculate(_req(ot_hours_already_this_month=Decimal("100"), shifts=january + february))
    notes = _cap_notes(result)
    assert len(notes) == 1
    assert "104" not in notes[0].story_en
    assert "past 104" not in notes[0].story_en
    assert result.sure == Decimal("562.50")


def test_overtime_note_states_no_number_and_rest_days_do_not_change_it():
    shifts = [_shift(f"2026-03-{day:02d}", "24") for day in range(1, 7)]
    shifts.append(_shift("2026-03-07", "16"))  # 104 normal-day overtime hours, pay unchanged
    exact = calculate(_req(shifts=shifts))
    assert exact.sure == Decimal("1950.00")
    notes = _cap_notes(exact)
    assert len(notes) == 1
    assert "104" not in notes[0].story_en
    assert "complies" not in notes[0].story_en.lower()

    shifts[-1] = _shift("2026-03-07", "17")  # one more overtime hour
    over = calculate(_req(shifts=shifts))
    assert over.sure == Decimal("1968.75")
    over_notes = _cap_notes(over)
    assert len(over_notes) == 1
    assert over_notes[0].story_en == notes[0].story_en
    assert "past 104" not in over_notes[0].story_en

    base = calculate(_req(shifts=[_shift("2026-04-01", "23")]))
    with_rest = calculate(_req(shifts=[
        _shift("2026-04-01", "23"),
        _shift("2026-04-05", "20", "rest"),
    ]))
    assert _cap_notes(base)[0].story_en == _cap_notes(with_rest)[0].story_en
    assert with_rest.sure == base.sure + Decimal("400.00")


def test_single_month_already_hours_do_not_reduce_pay():
    shifts = [_shift(f"2026-05-0{day}", "23") for day in range(1, 5)]  # 60 overtime hours
    result = calculate(_req(ot_hours_already_this_month=Decimal("50"), shifts=shifts))
    notes = _cap_notes(result)
    assert len(notes) == 1
    assert "104" not in notes[0].story_en
    assert "1980" not in notes[0].story_en
    assert result.sure == Decimal("1125.00")


def test_worked_example_from_the_monthly_divisor():
    """RM3,900 / 26 / 8, then 2 hours at 1.5, is RM56.25."""
    result = calculate(CalculationRequest(
        pay_basis="monthly",
        rate=Decimal("3900"),
        normal_hours_per_day=Decimal("8"),
        shifts=[_shift("2026-12-28", "10")],
    ))
    assert result.sure == Decimal("56.25")
    assert result.hrp == Decimal("18.75")


def test_hours_past_nine_keep_their_caveat_when_midnight_changes_another_line():
    result = calculate(_req(
        normal_hours_per_day=Decimal("10"),
        shifts=[_shift("2026-12-28", "12", start="14:00", end="02:00")],
    ))
    ceiling = [line for line in result.lines if line.code == "above-nine"]
    assert len(ceiling) == 1
    assert ceiling[0].certainty == "sure"
    assert ceiling[0].amount == Decimal("18.75")
    assert "s.60A(1A)" in ceiling[0].story_bm
    assert result.sure == Decimal("18.75")
    assert _amounts(result, "day-boundary-review", "review") == Decimal("37.50")
    assert _amounts(result, "above-eight-review", "review") == Decimal("18.75")


def test_eight_hour_day_and_ten_hours_worked_stay_sure():
    result = calculate(_req(shifts=[_shift("2026-12-28", "10")]))
    assert result.sure == Decimal("37.50")
    assert result.review == Decimal("0.00")
    assert _amounts(result, "normal-ot", "sure") == Decimal("37.50")
    assert result.lines[0].hours == Decimal("2")
    assert not any("ea-hours-ot/day-boundary" in line.rule_ids for line in result.lines)
    assert not any("ea-hours-ot/day-boundary" in note.rule_ids for note in result.notes)


def test_midnight_crossing_keeps_only_the_shared_overtime_as_sure():
    """16:00-02:00 is 10 hours. One block is 2 overtime hours. A midnight split is 8 and 2, so no overtime."""
    result = calculate(_req(shifts=[
        _shift("2026-12-28", "10", start="16:00", end="02:00"),
    ]))
    assert result.sure == Decimal("0.00")
    assert result.review == Decimal("37.50")
    review = [line for line in result.lines if line.certainty == "review"]
    assert len(review) == 1
    assert review[0].amount == Decimal("37.50")
    assert "s.2(a)" in review[0].story_en and "s.2(b)" in review[0].story_en
    assert "s.2(a)" in review[0].story_bm and "s.2(b)" in review[0].story_bm
    assert "not a final payroll figure" in review[0].story_en
    assert "ea-hours-ot/day-boundary" in review[0].rule_ids
    assert not any(line.certainty == "sure" and line.amount > 0 for line in result.lines)


def test_midnight_split_keeps_sure_pay_when_both_readings_match():
    result = calculate(_req(shifts=[
        _shift("2026-12-28", "10", start="16:00", end="02:00"),
        _shift("2026-12-29", "8"),
    ]))
    assert result.sure == Decimal("37.50")
    assert result.review == Decimal("0.00")
    assert any("s.2(a)" in line.story_en and "s.2(b)" in line.story_en for line in result.lines)


def test_partial_midnight_overlap_splits_sure_and_review():
    """14:00-02:00 is 12 hours: one block has 4 overtime hours, the midnight split has 2."""
    result = calculate(_req(shifts=[
        _shift("2026-12-28", "12", start="14:00", end="02:00"),
    ]))
    assert result.sure == Decimal("37.50")
    assert result.review == Decimal("37.50")
    assert _amounts(result, "normal-ot", "sure") == Decimal("37.50")
    assert _amounts(result, "day-boundary-review", "review") == Decimal("37.50")


def test_midnight_clocks_that_do_not_match_hours_are_not_sure():
    result = calculate(_req(shifts=[
        _shift("2026-12-28", "9", start="16:00", end="02:00"),
    ]))
    assert result.sure == Decimal("0.00")
    assert result.review == Decimal("18.75")
    assert any("cannot be calculated" in line.story_en for line in result.lines)
    assert any("s.2(a)" in line.story_en and "s.2(b)" in line.story_en for line in result.lines)


def test_mismatch_without_overtime_adds_no_ringgit():
    result = calculate(_req(shifts=[
        _shift("2026-12-28", "5", start="22:00", end="06:00"),
    ]))
    assert result.sure == Decimal("0.00")
    assert result.review == Decimal("0.00")
    assert any("cannot be calculated" in note.story_en for note in result.notes)
    assert any("No ringgit is added" in note.story_en for note in result.notes)


def test_next_date_of_another_kind_blocks_the_split():
    result = calculate(_req(shifts=[
        _shift("2026-12-28", "10", start="16:00", end="02:00"),
        _shift("2026-12-29", "4", "rest"),
    ]))
    assert result.sure == Decimal("50.00")  # half the ordinary rate for 4 rest hours
    assert result.review == Decimal("37.50")
    assert any("cannot be calculated" in line.story_en for line in result.lines)


def test_overnight_rest_overtime_is_not_a_final_figure():
    result = calculate(_req(shifts=[
        _shift("2026-12-28", "10", "rest", start="16:00", end="02:00"),
    ]))
    assert _amounts(result, "rest-pay", "sure") == Decimal("100.00")
    assert _amounts(result, "rest-ot", "sure") == Decimal("0")
    assert _amounts(result, "day-boundary-review", "review") == Decimal("50.00")
    assert "not a final payroll figure" in result.lines[-1].story_en


def test_multi_pair_midnight_span_is_a_program_measure_and_not_priced():
    result = calculate(_req(shifts=[
        _shift("2026-12-28", "4", start="08:00", end="12:00"),
        _shift("2026-12-28", "4", start="22:00", end="02:00"),
    ]))
    assert result.sure == Decimal("0.00")
    assert result.review == Decimal("0.00")
    notes = [note for note in result.notes if "ea-hours-ot/spread-proviso" in note.rule_ids]
    assert len(notes) == 1
    assert "14" in notes[0].story_en
    assert "program measure" in notes[0].story_en
