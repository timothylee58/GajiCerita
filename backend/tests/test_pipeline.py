from datetime import date
from decimal import Decimal

from app.agent.pipeline import run
from app.calc.models import CalculationRequest, Shift


def test_split_day_cites_the_same_day_passage_and_handbook_copies_it():
    result = run(CalculationRequest(
        pay_basis="monthly",
        rate=Decimal("2600"),
        normal_hours_per_day=Decimal("8"),
        include_handbook=True,
        company_name="Kedai Runcit Aman",
        shifts=[
            Shift(date=date(2026, 12, 28), kind="normal", hours=Decimal("6")),
            Shift(date=date(2026, 12, 28), kind="normal", hours=Decimal("4")),
        ],
    ))
    cited = {item.rule_id: item for item in result.citations}
    assert "ea-hours-ot/same-day" in cited
    assert "per day" in cited["ea-hours-ot/same-day"].text_en
    assert result.handbook is not None
    flat = " ".join(section.text_en for chapter in result.handbook.chapters for section in chapter.sections)
    assert "Two attendances on the same date are added first" in flat
    assert result.handbook.blanks_en[0].startswith("Employer name")
    assert "Kedai Runcit Aman" in result.handbook.title_en


def test_two_months_do_not_share_one_cap_after_the_pipeline():
    shifts = []
    for day in range(1, 5):
        shifts.append(Shift(date=date(2026, 1, day), kind="normal", hours=Decimal("23")))
        shifts.append(Shift(date=date(2026, 2, day), kind="normal", hours=Decimal("23")))
    result = run(CalculationRequest(
        pay_basis="monthly",
        rate=Decimal("2600"),
        normal_hours_per_day=Decimal("8"),
        shifts=shifts,
    ))
    assert result.sure == Decimal("2250.00")
    cap = [note for note in result.notes if "ea-hours-ot/ot-cap" in note.rule_ids]
    assert len(cap) == 1
    assert "104" not in cap[0].story_en
    cited = {item.rule_id: item for item in result.citations}
    assert "104" not in cited["ea-hours-ot/ot-cap"].text_en
    assert "1980" not in cited["ea-hours-ot/ot-cap"].text_en
    assert "does not apply a number" in cited["ea-hours-ot/ot-cap"].text_en


def test_midnight_boundary_cites_the_passage():
    result = run(CalculationRequest(
        pay_basis="monthly",
        rate=Decimal("2600"),
        normal_hours_per_day=Decimal("8"),
        shifts=[Shift(
            date=date(2026, 12, 28),
            kind="normal",
            hours=Decimal("10"),
            start="16:00",
            end="02:00",
        )],
    ))
    assert result.sure == Decimal("0.00")
    assert result.review == Decimal("37.50")
    cited = {item.rule_id: item for item in result.citations}
    assert "not a final payroll figure" in cited["ea-hours-ot/day-boundary"].text_en
    assert "s.2(a)" in cited["ea-hours-ot/day-boundary"].text_en
    assert "s.2(b)" in cited["ea-hours-ot/day-boundary"].text_en
