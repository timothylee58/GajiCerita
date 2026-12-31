"""Synthetic checks for the five follow-up findings. No files or network."""

from datetime import date
from decimal import Decimal

from app.calc.engine import calculate
from app.calc.models import CalculationRequest, Shift
from app.corpus import load_corpus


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


def test_rest_day_band_that_changes_across_midnight_is_not_all_sure():
    """20:00-02:00 is 6 hours. One block is the full rest band. Hours before midnight are the half band."""
    result = calculate(_req(shifts=[_shift("2026-03-08", "6", "rest", start="20:00", end="02:00")]))
    assert _amounts(result, "rest-pay", "sure") == Decimal("50.00")
    assert result.sure == Decimal("50.00")
    assert result.review == Decimal("50.00")
    review = [line for line in result.lines if line.certainty == "review"]
    assert len(review) == 1
    assert "s.2(a)" in review[0].story_en and "s.2(b)" in review[0].story_en
    assert "not a final payroll figure" in review[0].story_en
    assert "second band" in review[0].story_en
    assert sum(1 for line in result.lines if line.code == "rest-pay") == 1


def test_weekly_spill_across_the_week_boundary_states_both_readings():
    """Mon-Fri 8h plus Saturday 5h fill 45. Sunday 22:00-06:00 is 8h, and 6 of those hours fall on Monday."""
    shifts = [_shift(f"2026-03-{day:02d}", "8") for day in range(9, 14)]
    shifts.append(_shift("2026-03-14", "5"))
    shifts.append(_shift("2026-03-15", "8", start="22:00", end="06:00"))
    result = calculate(_req(shifts=shifts))
    assert result.sure == Decimal("0.00")
    spills = [line for line in result.lines if line.code == "weekly-spill"]
    assert len(spills) == 2
    assert sum(line.amount for line in spills) == Decimal("150.00")
    assert {line.amount for line in spills} == {Decimal("37.50"), Decimal("112.50")}
    text = " ".join(line.story_en for line in spills)
    assert "s.2(a)" in text and "s.2(b)" in text
    assert "not a final payroll figure" in text
    assert all(line.certainty == "review" for line in spills)


def test_weekly_spill_uses_the_same_divisor_as_the_other_lines_on_that_day():
    shifts = [_shift(f"2026-03-{day:02d}", "10") for day in range(9, 15)]
    result = calculate(_req(normal_hours_per_day=Decimal("10"), shifts=shifts))
    spill = [line for line in result.lines if line.code == "weekly-spill"]
    assert len(spill) == 1
    assert spill[0].certainty == "review"
    assert spill[0].amount == Decimal("56.25")
    assert spill[0].amount != Decimal("45.00")
    assert "divided by 8" in spill[0].story_en
    assert _amounts(result, "above-nine", "sure") == Decimal("112.50")


def test_excluded_twelve_hour_note_matches_the_cited_passages():
    result = calculate(_req(rate=Decimal("5500"), shifts=[_shift("2026-03-09", "14")]))
    notes = [note for note in result.notes if "ea-hours-ot/twelve-hour" in note.rule_ids]
    assert len(notes) == 1
    assert "ea-coverage/schedule-above-4000" in notes[0].rule_ids
    assert "No premium under the Act is calculated" in notes[0].story_en
    assert "still calculated" not in notes[0].story_en
    passage = load_corpus()["ea-hours-ot/twelve-hour"].text_en
    assert "the pay above is still calculated" not in passage
    assert "calculates no premium" in passage
    assert "s.60A(7)" in passage
    assert result.sure == Decimal("0.00")


def test_equal_clocks_are_not_a_twenty_four_hour_span():
    quiet = calculate(_req(shifts=[_shift("2026-03-09", "8", start="08:00", end="08:00")]))
    assert quiet.sure == Decimal("0.00")
    assert quiet.review == Decimal("0.00")
    assert any("not read as 24 hours" in note.story_en for note in quiet.notes)
    assert not any("span is 24" in note.story_en for note in quiet.notes)

    worked = calculate(_req(shifts=[_shift("2026-03-09", "10", start="08:00", end="08:00")]))
    assert worked.sure == Decimal("37.50")
    assert worked.review == Decimal("0.00")
    assert not any("cannot be calculated" in line.story_en for line in worked.lines)
    assert not any("span is 24" in note.story_en for note in worked.notes)


def test_several_equal_pairs_do_not_become_a_full_day_span():
    from app.calc.engine import _circular_span, _clock_minutes

    eight = _clock_minutes("08:00")
    eighteen = _clock_minutes("18:00")
    noon = _clock_minutes("12:00")
    twenty = _clock_minutes("20:00")
    assert _circular_span([(eight, eight), (eight, eight)]) == Decimal(0)
    assert _circular_span([(eight, eight), (eighteen, eighteen)]) == Decimal(0)

    same = calculate(_req(shifts=[
        _shift("2026-03-09", "4", start="08:00", end="08:00"),
        _shift("2026-03-09", "4", start="18:00", end="18:00"),
    ]))
    assert same.sure == Decimal("0.00")
    assert same.review == Decimal("0.00")
    assert any("not read as 24 hours" in note.story_en for note in same.notes)
    assert not any("span is 24" in note.story_en for note in same.notes)
    assert not any("past 10" in note.story_en for note in same.notes)

    mixed = calculate(_req(shifts=[
        _shift("2026-03-09", "4", start="08:00", end="12:00"),
        _shift("2026-03-09", "4", start="18:00", end="22:00"),
        _shift("2026-03-09", "0", start="12:00", end="12:00"),
    ]))
    assert mixed.sure == Decimal("0.00")
    assert mixed.review == Decimal("0.00")
    spread = [note for note in mixed.notes if "past 10" in note.story_en]
    assert len(spread) == 1
    assert "14" in spread[0].story_en
    assert "program measure" in spread[0].story_en
    assert "span is 24" not in spread[0].story_en
    assert any("not read as 24 hours" in note.story_en for note in mixed.notes)
    assert _circular_span([(eight, noon), (eighteen, twenty), (noon, noon)]) == Decimal(12)
