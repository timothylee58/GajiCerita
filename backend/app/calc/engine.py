"""Deterministic EA 1955 overtime and holiday-pay arithmetic.

Money is rounded to the sen on each line, half up. The Act does not
prescribe that rounding; the line stories say when it changes the figure.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from app.calc.models import (
    CalculationRequest,
    CalculationResult,
    CalcError,
    Contribution,
    Line,
    Note,
)

DISCLAIMER_BM = (
    "Prototaip. Bukan nasihat undang-undang dan bukan kiraan rasmi JTKSM. "
    "Angka mengikut korpus GajiCerita. Sahkan dengan Jabatan Tenaga Kerja sebelum membayar atau menolak tuntutan."
)
DISCLAIMER_EN = (
    "Prototype. Not legal advice and not an official JTKSM calculation. "
    "Figures follow the GajiCerita corpus. Check with the Labour Department before paying or refusing a claim."
)

THRESHOLD = Decimal("4000")
WEEKLY_CAP = Decimal("45")
MINIMUM_WAGE = Decimal("1700")
EPF_SPLIT = Decimal("5000")
SPECIFIED = {"manual", "vehicle", "supervise_manual", "vessel"}
SEN = Decimal("0.01")


@dataclass
class DayWork:
    date: date
    kind: str
    hours: Decimal
    half_working_day: bool
    first_index: int
    attendances: int
    clocks: list[tuple[str | None, str | None]] = field(default_factory=list)


def _collect_days(req: CalculationRequest) -> list[DayWork]:
    """s.60A(3)(b) measures a day, not a punch pair. Same date and kind are one day."""
    by_date: dict[date, dict[str, DayWork]] = {}
    for index, shift in enumerate(req.shifts):
        kinds = by_date.setdefault(shift.date, {})
        existing = kinds.get(shift.kind)
        if existing is None:
            kinds[shift.kind] = DayWork(
                date=shift.date,
                kind=shift.kind,
                hours=shift.hours,
                half_working_day=shift.half_working_day,
                first_index=index,
                attendances=1,
                clocks=[(shift.start, shift.end)],
            )
        else:
            existing.hours += shift.hours
            existing.attendances += 1
            existing.half_working_day = existing.half_working_day or shift.half_working_day
            existing.clocks.append((shift.start, shift.end))
    conflicts = [day for day, kinds in by_date.items() if len(kinds) > 1]
    if conflicts:
        shown = ", ".join(day.isoformat() for day in sorted(conflicts))
        raise CalcError(
            f"Tarikh {shown} ditanda sebagai lebih daripada satu jenis hari. "
            "Produk ini tidak meneka hari itu hari biasa, hari rehat, atau cuti umum.",
            f"Date {shown} is marked as more than one kind of day. "
            "This product will not guess whether it is a normal day, a rest day, or a public holiday.",
        )
    days = [next(iter(kinds.values())) for kinds in by_date.values()]
    days.sort(key=lambda day: (day.date, day.first_index))
    return days


def q2(value: Decimal) -> Decimal:
    return value.quantize(SEN, rounding=ROUND_HALF_UP)


def rm(value: Decimal) -> str:
    rounded = q2(value)
    sign = "-" if rounded < 0 else ""
    return f"RM{sign}{abs(rounded):,.2f}"


def calculate(req: CalculationRequest) -> CalculationResult:
    base = dict(disclaimer_bm=DISCLAIMER_BM, disclaimer_en=DISCLAIMER_EN)
    if req.territory != "peninsular":
        return CalculationResult(
            status="abstained",
            abstain_rule="ea-coverage/scope-territory",
            abstain_bm=(
                "Akta Kerja 1955 tidak terpakai di Sabah atau Sarawak. "
                "Ordinan buruh di sana lain. Tiada angka dikeluarkan."
            ),
            abstain_en=(
                "The Employment Act 1955 does not apply in Sabah or Sarawak. "
                "The labour ordinance there is a different statute. No figure is produced."
            ),
            **base,
        )
    if req.role == "domestic":
        return CalculationResult(
            status="abstained",
            abstain_rule="ea-coverage/domestic",
            abstain_bm=(
                "Bagi pekerja domestik, seksyen 60, 60A, 60D dan 60I tidak terpakai. "
                "Produk ini tidak mengada-adakan kadar kerja lebih masa atau cuti umum."
            ),
            abstain_en=(
                "For a domestic employee, sections 60, 60A, 60D and 60I do not apply. "
                "This product does not invent overtime or public-holiday rates."
            ),
            **base,
        )

    monthly = _monthly_wages(req)
    _check_preceding(req)
    orp, hrp, rate_rules, rates_bm, rates_en = _rates(req)

    excluded = monthly > THRESHOLD and req.role == "general"
    mode = "excluded" if excluded and not req.contract_follows_statute else (
        "contract" if excluded else "statutory"
    )
    certainty = "contract" if mode == "contract" else "sure"

    lines: list[Line] = []
    notes: list[Note] = []
    days = _collect_days(req)
    proviso = _proviso_weeks(req, days)
    _hours_notes(req, days, notes, mode)

    if mode == "excluded":
        lines.append(_excluded_line(req, monthly))
        _excluded_week_note(days, req.week_starts, req.normal_hours_per_day, notes)
        for day in days:
            if day.kind == "public_holiday" and day.half_working_day:
                notes.append(Note(
                    rule_ids=["ea-rest-holiday/ph-half-day", "ea-coverage/schedule-above-4000"],
                    story_bm=(
                        f"{_when(day.date)} ditanda sebagai cuti pada hari kerja separuh. "
                        "s.60D(4) juga dimatikan oleh perenggan 1A, jadi Akta tidak menaikkan hari separuh itu kepada sehari penuh."
                    ),
                    story_en=(
                        f"{_when(day.date)} is marked as a holiday on a half working day. "
                        "s.60D(4) is also switched off by paragraph 1A, so the Act does not gross that half day up to a full day."
                    ),
                ))
    else:
        worked = _shifts(req, days, orp, hrp, certainty, proviso)
        _apply_day_boundary(req, days, worked, notes, orp, hrp, certainty, proviso)
        lines.extend(_tag_same_day(worked, days))
        _ot_cap_note(req, days, notes)

    if monthly < MINIMUM_WAGE:
        notes.append(Note(
            rule_ids=["payroll-epf-socso/minimum-wage"],
            story_bm=(
                f"Gaji bulan {rm(monthly)} kurang daripada RM1,700.00 dalam nota gaji setakat 2026. "
                "Jika ini pekerja sepenuh masa, semak Perintah Gaji Minimum. Kadar hari dan jam perintah itu tidak disimpan di sini."
            ),
            story_en=(
                f"Monthly wages of {rm(monthly)} are below the RM1,700.00 in the 2026 payroll note. "
                "If this is a full-time employee, check the Minimum Wages Order. That order's daily and hourly rates are not stored here."
            ),
        ))

    if mode != "excluded" and not lines:
        lines.append(Line(
                shift_index=None,
                date=None,
                code="no-premium",
                certainty="info",
                amount=Decimal("0.00"),
                rule_ids=["ea-hours-ot/ot-definition"],
                story_bm="Tiada tambahan. Jam yang diisi tidak melebihi waktu biasa, dan tiada hari rehat atau cuti umum yang perlu dibayar.",
                story_en="No extra pay. The hours entered do not pass the normal hours, and there is no rest day or public holiday to pay.",
            ))

    if mode == "contract":
        rates_bm += " Kadar ini dipakai kerana kontrak meniru formula Akta, bukan kerana Akta mewajibkan premium."
        rates_en += " This rate is used because the contract copies the Act's formula, not because the Act requires the premium."
    contributions = _contributions(monthly, req.citizenship, req.age_band)
    sure, review, contract = _totals(lines)
    coverage_rule, coverage_bm, coverage_en = _coverage(monthly, req, mode)

    return CalculationResult(
        status="calculated",
        coverage_rule=coverage_rule,
        coverage_bm=coverage_bm,
        coverage_en=coverage_en,
        rates_status="statutory" if mode == "statutory" else "reference",
        orp=orp,
        hrp=hrp,
        rates_bm=rates_bm,
        rates_en=rates_en,
        rates_rules=rate_rules,
        lines=lines,
        notes=notes,
        sure=sure,
        review=review,
        contract=contract,
        contributions=contributions,
        **base,
    )


def _monthly_wages(req: CalculationRequest) -> Decimal:
    if req.pay_basis == "monthly":
        if req.monthly_wages is not None and req.monthly_wages != req.rate:
            raise CalcError(
                "Untuk gaji bulan, kadar gaji dan angka gaji bulan tidak sama. "
                "Satu angka sahaja digunakan untuk kadar biasa dan untuk ambang RM4,000. Kosongkan gaji bulan, atau hantar angka yang sama.",
                "For monthly pay, the pay rate and the monthly-wages figure are not the same. "
                "One figure is used both for the ordinary rate and for the RM4,000 line. Omit monthly wages, or send the same figure.",
            )
        return req.rate
    if req.monthly_wages is not None:
        return req.monthly_wages
    raise CalcError(
        "Gaji bulan diperlukan untuk ambang RM4,000. Kadar hari, jam, atau minggu sahaja tidak mencukupi.",
        "Monthly wages are required for the RM4,000 line. A daily, hourly, or weekly rate alone is not enough.",
    )


def _check_preceding(req: CalculationRequest) -> None:
    pair = (req.preceding_wages is None, req.preceding_days is None)
    if pair[0] != pair[1]:
        raise CalcError(
            "Isi kedua-dua gaji tempoh sebelumnya dan bilangan hari bekerja, atau kosongkan kedua-duanya.",
            "Enter both the preceding period's wages and the days worked, or leave both empty.",
        )
    if req.preceding_wages is not None and req.pay_basis not in {"daily", "hourly"}:
        raise CalcError(
            "Purata tempoh sebelumnya dalam s.60I(1C) dipakai untuk gaji hari atau jam, bukan gaji bulan atau minggu.",
            "The preceding-period average in s.60I(1C) is for daily or hourly pay, not monthly or weekly pay.",
        )


def _rates(req: CalculationRequest) -> tuple[Decimal, Decimal, list[str], str, str]:
    hours = req.normal_hours_per_day
    if req.pay_basis in {"daily", "hourly"} and req.preceding_wages is not None:
        assert req.preceding_days is not None
        orp = req.preceding_wages / req.preceding_days
        hrp = orp / hours
        rules = ["ea-hours-ot/orp-daily-hourly", "ea-hours-ot/hrp"]
        bm = (
            f"Pendapatan berubah, jadi s.60I(1C) dipakai. {rm(req.preceding_wages)} dibahagi "
            f"{_hours(req.preceding_days)} hari bekerja. Kadar biasa sehari {_show(orp)}. "
            f"Kadar sejam {_show(hrp)} ({_show(orp)} dibahagi {_hours(hours)} jam)."
        )
        en = (
            f"Earnings vary, so s.60I(1C) is used. {rm(req.preceding_wages)} divided by "
            f"{_hours(req.preceding_days)} days worked. Ordinary rate {_show(orp)}. "
            f"Hourly rate {_show(hrp)} ({_show(orp)} divided by {_hours(hours)} hours)."
        )
        return orp, hrp, rules, bm, en

    if req.pay_basis == "monthly":
        orp = req.rate / Decimal(26)
        rules = ["ea-hours-ot/orp-monthly", "ea-hours-ot/hrp", "ea-hours-ot/orp-floor"]
        bm = (
            f"Gaji bulan {rm(req.rate)} dibahagi 26 di bawah s.60I(1A). Kadar biasa sehari {_show(orp)}. "
            f"Ini lantai. Formula lain dibenarkan hanya jika ia membayar tidak kurang. "
            f"Kadar sejam {_show(orp / hours)} ({_show(orp)} dibahagi {_hours(hours)} jam waktu biasa)."
        )
        en = (
            f"Monthly wages of {rm(req.rate)} divided by 26 under s.60I(1A). Ordinary rate {_show(orp)}. "
            f"That is the floor. Another formula is allowed only if it pays no less. "
            f"Hourly rate {_show(orp / hours)} ({_show(orp)} divided by {_hours(hours)} normal hours)."
        )
    elif req.pay_basis == "weekly":
        orp = req.rate / Decimal(6)
        rules = ["ea-hours-ot/orp-weekly", "ea-hours-ot/hrp", "ea-hours-ot/orp-floor"]
        bm = (
            f"Gaji minggu {rm(req.rate)} dibahagi 6 di bawah s.60I(1B). Kadar biasa sehari {_show(orp)}. "
            f"Kadar sejam {_show(orp / hours)}."
        )
        en = (
            f"Weekly wages of {rm(req.rate)} divided by 6 under s.60I(1B). Ordinary rate {_show(orp)}. "
            f"Hourly rate {_show(orp / hours)}."
        )
    elif req.pay_basis == "daily":
        orp = req.rate
        rules = ["ea-hours-ot/orp-daily-hourly", "ea-hours-ot/hrp"]
        bm = (
            f"Kadar harian rata {rm(req.rate)} diambil sebagai kadar biasa sehari. "
            f"Kadar sejam {_show(orp / hours)}. Jika pendapatan berubah, isi gaji dan hari tempoh sebelumnya."
        )
        en = (
            f"The flat daily rate of {rm(req.rate)} is taken as the ordinary rate. "
            f"Hourly rate {_show(orp / hours)}. If earnings vary, enter the preceding period's wages and days."
        )
    else:
        orp = req.rate * hours
        hrp = req.rate
        rules = ["ea-hours-ot/orp-daily-hourly", "ea-hours-ot/hrp"]
        bm = (
            f"Kadar jam rata {rm(req.rate)}. Kadar biasa sehari {_show(orp)} "
            f"({rm(req.rate)} darab {_hours(hours)} jam). Kadar sejam kekal {rm(req.rate)}."
        )
        en = (
            f"Flat hourly rate {rm(req.rate)}. Ordinary rate {_show(orp)} "
            f"({rm(req.rate)} times {_hours(hours)} hours). The hourly rate stays {rm(req.rate)}."
        )
        return orp, hrp, rules, bm, en

    return orp, orp / hours, rules, bm, en


def _hours_notes(
    req: CalculationRequest,
    days: list[DayWork],
    notes: list[Note],
    mode: str,
) -> None:
    if req.normal_hours_per_day > 8 and mode == "excluded":
        notes.append(Note(
            rule_ids=["ea-hours-ot/above-eight", "ea-coverage/schedule-above-4000"],
            story_bm=(
                f"Waktu biasa yang diisi ialah {_hours(req.normal_hours_per_day)} jam, melebihi 8 jam sehari. "
                "Had dalam s.60A(1) tidak tersenarai dalam perenggan 1A, jadi had itu mungkin masih terpakai. "
                "Tiada premium di bawah Akta dikira."
            ),
            story_en=(
                f"The normal hours entered are {_hours(req.normal_hours_per_day)}, over 8 in a day. "
                "The limit in s.60A(1) is not in the paragraph 1A list, so it may still apply. "
                "No premium under the Act is calculated."
            ),
        ))
    elif req.normal_hours_per_day > 8:
        weeks = {_week_start(day.date, req.week_starts) for day in days if day.kind == "normal"}
        if weeks:
            notes.append(Note(
                rule_ids=["ea-hours-ot/above-eight"],
                story_bm=(
                    "Proviso (iii) s.60A(1) ialah perjanjian tentang minggu itu. "
                    "Jam yang diisi bukan perjanjian itu, dan permintaan ini tidak ada perjanjian untuk dibaca. "
                    "Jam di antara 8 dan 9 tidak dimasukkan ke jumlah statutori. "
                    "Jam melebihi 9 tidak boleh menjadi waktu biasa di bawah proviso itu. "
                    "Kebenaran Ketua Pengarah di bawah s.60A(1A) tidak ada dalam permintaan ini dan tidak digunakan."
                ),
                story_en=(
                    "Proviso (iii) to s.60A(1) is an agreement about the week. "
                    "The hours entered are not that agreement, and this request has no agreement to read. "
                    "Hours between 8 and 9 are not in the statutory total. "
                    "Hours above 9 cannot be normal hours under that proviso. "
                    "Director General permission under s.60A(1A) is not in this request and is not applied."
                ),
            ))
    for day in days:
        if day.hours > 12:
            summed = ""
            summed_en = ""
            if day.attendances > 1:
                summed = f" Jumlah {day.attendances} kehadiran pada tarikh ini."
                summed_en = f" That is the sum of {day.attendances} attendances on this date."
            notes.append(Note(
                rule_ids=(
                    ["ea-hours-ot/twelve-hour", "ea-coverage/schedule-above-4000", "ea-hours-ot/same-day"]
                    if day.attendances > 1 and mode == "excluded"
                    else ["ea-hours-ot/twelve-hour", "ea-coverage/schedule-above-4000"]
                    if mode == "excluded"
                    else ["ea-hours-ot/twelve-hour", "ea-hours-ot/same-day"]
                    if day.attendances > 1
                    else ["ea-hours-ot/twelve-hour"]
                ),
                story_bm=(
                    f"{_when(day.date)}: {_hours(day.hours)} jam melebihi had 12 jam sehari dalam s.60A(7), "
                    f"kecuali keadaan kecemasan yang disenaraikan.{summed} "
                    + (
                        "Tiada bayaran premium di bawah Akta dikira untuk jam ini."
                        if mode == "excluded"
                        else "Bayaran di bawah tetap dikira."
                    )
                ),
                story_en=(
                    f"{_when(day.date)}: {_hours(day.hours)} hours pass the 12-hour limit in s.60A(7), "
                    f"unless a listed emergency applies.{summed_en} "
                    + (
                        "No premium under the Act is calculated for these hours."
                        if mode == "excluded"
                        else "The pay below is still calculated."
                    )
                ),
            ))
        if _has_equal_clocks(day):
            notes.append(Note(
                rule_ids=["ea-hours-ot/spread-proviso", "ea-hours-ot/day-boundary"],
                story_bm=(
                    f"{_when(day.date)}: jam masuk dan keluar yang sama tidak dibaca sebagai 24 jam. "
                    "Tiada span dikira daripadanya, dan jam itu tidak dipakai untuk pembahagian tengah malam. "
                    "Ini bukan dapatan bahawa span berada dalam atau melebihi 10 jam."
                ),
                story_en=(
                    f"{_when(day.date)}: equal clock times are not read as 24 hours. "
                    "No span is calculated from them, and they are not used as a midnight split. "
                    "This is not a finding that the spread is within or beyond 10 hours."
                ),
            ))
        span = _day_span(day)
        if span is not None and span > 10:
            notes.append(Note(
                rule_ids=["ea-hours-ot/spread-proviso"],
                story_bm=(
                    f"{_when(day.date)}: span waktu ialah {_hours(span)} jam, lebih daripada 10. "
                    "Proviso s.60A(3)(b) boleh menganggap masa selepas jam ke-10 sebagai kerja lebih masa jika ada kerja selepas span itu. "
                    "Tiada ringgit ditambah, kerana rehat di hujung span tidak diketahui."
                    + (
                        " Span ini ialah ukuran program, bukan dapatan span statutori."
                        if _span_is_program_measure(day) else ""
                    )
                ),
                story_en=(
                    f"{_when(day.date)}: the clock span is {_hours(span)} hours, past 10. "
                    "The proviso to s.60A(3)(b) can deem time after the tenth hour to be overtime if work was done after that span. "
                    "No ringgit is added, because a break at the end of the span is unknown."
                    + (
                        " This span is a program measure, not a finding of the statutory spread."
                        if _span_is_program_measure(day) else ""
                    )
                ),
            ))


def _shifts(
    req: CalculationRequest,
    days: list[DayWork],
    orp: Decimal,
    hrp: Decimal,
    certainty: str,
    proviso: set[date],
) -> list[Line]:
    lines: list[Line] = []
    used: dict[date, Decimal] = defaultdict(lambda: Decimal(0))
    for day in days:
        if day.kind == "normal":
            allowed = _week_start(day.date, req.week_starts) in proviso
            lines.extend(_normal(req, day, day.first_index, orp, hrp, certainty, used, allowed))
        elif day.kind == "rest" and day.hours <= 0:
            lines.append(Line(
                shift_index=day.first_index,
                date=day.date,
                code="rest-unworked",
                certainty="info",
                amount=Decimal("0.00"),
                rule_ids=["ea-rest-holiday/rest-unworked"],
                story_bm=(
                    f"{_when(day.date)}: hari rehat tidak dikerjakan. "
                    "s.60(3) hanya membayar jika ada kerja pada hari rehat. Tambahan RM0.00."
                ),
                story_en=(
                    f"{_when(day.date)}: the rest day was not worked. "
                    "s.60(3) pays only if there is work on the rest day. Extra pay is RM0.00."
                ),
            ))
        elif day.kind == "rest":
            lines.extend(_rest(req, day, day.first_index, orp, hrp, certainty))
        elif day.kind == "public_holiday":
            lines.extend(_holiday(req, day, day.first_index, orp, hrp, certainty))
    return lines


def _normal(
    req: CalculationRequest,
    shift: DayWork,
    index: int,
    orp: Decimal,
    hrp: Decimal,
    certainty: str,
    used: dict[date, Decimal],
    proviso_ok: bool,
) -> list[Line]:
    lines: list[Line] = []
    agreed = req.normal_hours_per_day
    worked = shift.hours
    eight = Decimal(8)
    nine = Decimal(9)
    above_agreed = Decimal(0)
    above_nine = Decimal(0)
    review_hours = Decimal(0)
    if agreed <= eight:
        normal_cap = agreed
        above_agreed = _positive(worked - agreed)
        premium_hrp = hrp
    elif proviso_ok:
        lawful = min(agreed, nine)
        normal_cap = lawful
        above_agreed = _positive(worked - agreed)
        above_nine = _positive(min(worked, agreed) - lawful)
        premium_hrp = hrp
    else:
        normal_cap = eight
        review_hours = _positive(min(worked, agreed, nine) - eight)
        above_agreed = _positive(worked - agreed)
        above_nine = _positive(min(worked, agreed) - nine)
        # s.60I divides by the normal day. Until a day above 8 is shown to be lawful, that day is 8 hours.
        premium_hrp = orp / eight
    portion = min(worked, normal_cap)
    key = _week_start(shift.date, req.week_starts)
    room = WEEKLY_CAP - used[key]
    if room < 0:
        room = Decimal(0)
    counted = min(portion, room)
    spill = portion - counted
    used[key] += counted
    if above_agreed > 0:
        raw = above_agreed * Decimal("1.5") * premium_hrp
        lines.append(Line(
            shift_index=index,
            date=shift.date,
            code="normal-ot",
            certainty=certainty,  # type: ignore[arg-type]
            amount=q2(raw),
            hours=above_agreed,
            rule_ids=["ea-hours-ot/ot-rate", "ea-hours-ot/ot-definition"],
            story_bm=_ot_story("bm", shift, above_agreed, premium_hrp, raw, "1.5", "s.60A(3)(a)", certainty),
            story_en=_ot_story("en", shift, above_agreed, premium_hrp, raw, "1.5", "s.60A(3)(a)", certainty),
        ))
    if above_nine > 0:
        raw = above_nine * Decimal("1.5") * premium_hrp
        lines.append(Line(
            shift_index=index,
            date=shift.date,
            code="above-nine",
            certainty=certainty,  # type: ignore[arg-type]
            amount=q2(raw),
            hours=above_nine,
            rule_ids=["ea-hours-ot/above-eight", "ea-hours-ot/ot-rate"],
            story_bm=(
                f"{_when(shift.date)}: {_hours(above_nine)} jam melebihi 9 jam walaupun kontrak menamakannya waktu biasa. "
                "Proviso (iii) s.60A(1) tidak membenarkan waktu biasa melebihi 9 jam sehari, dan s.60A(3)(c) tidak membenarkan waktu biasa melebihi had itu. "
                f"{_hours(above_nine)} × 1.5 × {_show(premium_hrp)} = {rm(q2(raw))}."
                f"{_round_clause('bm', raw)} "
                + (
                    "Kadar sejam ini ialah kadar biasa dibahagi 8, kerana waktu biasa melebihi 8 jam belum disahkan. "
                    if premium_hrp != hrp else ""
                )
                + "Ini menganggap tiada kebenaran Ketua Pengarah di bawah s.60A(1A). Jika kebenaran itu ada, atau jika proviso (iii) terbukti, angka ini mungkin tidak terhutang atau lebih rendah."
                + _contract_tail("bm", certainty)
            ),
            story_en=(
                f"{_when(shift.date)}: {_hours(above_nine)} hours are past 9 even though the contract calls them normal hours. "
                "Proviso (iii) to s.60A(1) does not allow normal hours past 9 in a day, and s.60A(3)(c) does not allow agreed normal hours past that limit. "
                f"{_hours(above_nine)} × 1.5 × {_show(premium_hrp)} = {rm(q2(raw))}."
                f"{_round_clause('en', raw)} "
                + (
                    "The hourly rate here is the ordinary rate divided by 8, because a normal day above 8 hours is not yet established. "
                    if premium_hrp != hrp else ""
                )
                + "This assumes there is no Director General permission under s.60A(1A). If that permission exists, or if proviso (iii) is shown, this amount may not be owed, or may be lower."
                + _contract_tail("en", certainty)
            ),
        ))
    if review_hours > 0:
        raw = review_hours * Decimal("1.5") * premium_hrp
        contract_review = certainty == "contract"
        lines.append(Line(
            shift_index=index,
            date=shift.date,
            code="above-eight-review",
            certainty="review",
            amount=q2(raw),
            hours=review_hours,
            rule_ids=["ea-hours-ot/above-eight", "ea-coverage/schedule-above-4000"] if contract_review else ["ea-hours-ot/above-eight"],
            story_bm=(
                f"{_when(shift.date)}: {_hours(review_hours)} jam berada di antara 8 jam dan had 9 jam. "
                "Proviso (iii) s.60A(1) membenarkan hari melebihi 8 jam hanya jika minggu itu ada hari di bawah 8 jam dan tidak melebihi 45 jam. "
                "Jam yang diisi bukan perjanjian itu, jadi angka ini tidak dimasukkan ke jumlah statutori. "
                f"Jika dibayar pada 1.5 kali kadar biasa dibahagi 8, anggarannya {rm(q2(raw))}.{_round_clause('bm', raw)} "
                "Kebenaran s.60A(1A) tidak kelihatan dan tidak digunakan."
                + (
                    " Akta tidak mewajibkan premium ini kerana perenggan 1A, dan angka ini juga tidak dimasukkan ke jumlah kontrak."
                    if contract_review else ""
                )
            ),
            story_en=(
                f"{_when(shift.date)}: {_hours(review_hours)} hours sit between 8 and the 9-hour limit. "
                "Proviso (iii) to s.60A(1) allows a day over 8 hours only where the week has a day under 8 and does not pass 45. "
                "The hours entered are not that agreement, so this figure is not in the statutory total. "
                f"If paid at 1.5 times the ordinary rate divided by 8, the estimate is {rm(q2(raw))}.{_round_clause('en', raw)} "
                "s.60A(1A) permission is not visible and is not applied."
                + (
                    " The Act does not require this premium because of paragraph 1A, and this figure is not in the contract total either."
                    if contract_review else ""
                )
            ),
        ))
    if spill > 0:
        raw = spill * Decimal("1.5") * premium_hrp
        contract_review = certainty == "contract"
        story_bm = _spill_story("bm", shift, spill, raw, req.week_starts, contract_review)
        story_en = _spill_story("en", shift, spill, raw, req.week_starts, contract_review)
        if premium_hrp != hrp:
            story_bm += (
                " Kadar sejam dalam anggaran ini ialah kadar biasa dibahagi 8, "
                "kerana waktu biasa melebihi 8 jam belum disahkan."
            )
            story_en += (
                " The hourly rate in this estimate is the ordinary rate divided by 8, "
                "because a normal day above 8 hours is not yet established."
            )
        lines.append(Line(
            shift_index=index,
            date=shift.date,
            code="weekly-spill",
            certainty="review",
            amount=q2(raw),
            hours=spill,
            rule_ids=(
                ["ea-hours-ot/weekly-spill-review", "ea-hours-ot/limits", "ea-coverage/schedule-above-4000"]
                if contract_review
                else ["ea-hours-ot/weekly-spill-review", "ea-hours-ot/limits", "ea-coverage/less-favourable"]
            ),
            story_bm=story_bm,
            story_en=story_en,
        ))
    return lines


def _spill_story(lang: str, shift: DayWork, spill: Decimal, raw: Decimal, week_starts: str, contract_review: bool) -> str:
    amount = rm(q2(raw))
    if lang == "bm":
        if contract_review:
            return (
                f"{_when(shift.date)}: {_hours(spill)} jam jatuh selepas 45 jam seminggu, dalam waktu yang kontrak panggil waktu biasa. "
                f"Jika formula Akta ditiru, anggaran 1.5 kali ialah {amount}.{_round_clause('bm', raw)} "
                "Ini bukan jumlah statutori, kerana perenggan 1A mematikan premium itu, dan ia tidak dimasukkan ke jumlah kontrak. "
                "Akta juga tidak menyatakan hari mana yang menjadi kerja lebih masa."
            )
        day = "Isnin" if week_starts == "monday" else "Ahad"
        return (
            f"{_when(shift.date)}: {_hours(spill)} jam pada hari biasa ini jatuh selepas 45 jam seminggu, "
            f"walaupun ia masih dalam waktu biasa harian. Akta tidak menyatakan hari mana yang menjadi kerja lebih masa. "
            f"Jika lebihan ini dibayar pada 1.5 kali, anggarannya {amount}.{_round_clause('bm', raw)} "
            f"Angka ini dalam lajur semakan, bukan dalam jumlah yang pasti. Minggu bermula pada hari {day}."
        )
    if contract_review:
        return (
            f"{_when(shift.date)}: {_hours(spill)} hours fall after 45 in the week, inside hours the contract calls normal. "
            f"If the Act's formula is copied, the 1.5 times estimate is {amount}.{_round_clause('en', raw)} "
            "This is not a statutory total, because paragraph 1A switches that premium off, and it is not included in the contract total. "
            "The Act also does not say which day becomes overtime."
        )
    day = "Monday" if week_starts == "monday" else "Sunday"
    return (
        f"{_when(shift.date)}: {_hours(spill)} hours on this normal day fall after 45 hours in the week, "
        f"even though they are still inside the daily normal hours. The Act does not say which day becomes overtime. "
        f"If this excess were paid at 1.5 times, the estimate is {amount}.{_round_clause('en', raw)} "
        f"This figure is in the review column, not in the certain total. The week starts on {day}."
    )


def _positive(value: Decimal) -> Decimal:
    return value if value > 0 else Decimal(0)


def _round_clause(lang: str, raw: Decimal) -> str:
    if q2(raw) == raw:
        return ""
    exact = format(raw, "f")
    if "." in exact:
        exact = exact.rstrip("0").rstrip(".")
    if len(exact) > 18:
        exact = format(raw.quantize(Decimal("0.0000001"), rounding=ROUND_HALF_UP), "f").rstrip("0").rstrip(".")
    if lang == "bm":
        return f" Sebelum dibundarkan ke sen, hasil tepat ialah RM{exact}."
    return f" Before rounding to the sen, the exact figure is RM{exact}."


def _cited(rule_ids: list[str], day: DayWork) -> list[str]:
    if day.half_working_day and "ea-rest-holiday/ph-half-day" not in rule_ids:
        return [*rule_ids, "ea-rest-holiday/ph-half-day"]
    return list(rule_ids)


def _proviso_weeks(req: CalculationRequest, days: list[DayWork]) -> set[date]:
    """Proviso (iii) is an agreement that some days are under eight hours.

    Hours worked are not that agreement, and the request has no agreement field.
    No week is treated as inside the proviso. The arguments stay so a later
    agreement field can use the same call.
    """
    del req, days
    return set()


def _rest(
    req: CalculationRequest,
    shift: DayWork,
    index: int,
    orp: Decimal,
    hrp: Decimal,
    certainty: str,
) -> list[Line]:
    lines: list[Line] = []
    normal = req.normal_hours_per_day
    half = normal / 2
    monthly_like = req.pay_basis in {"monthly", "weekly"}
    if shift.hours <= half:
        raw = (orp / 2) if monthly_like else orp
        rule = "ea-rest-holiday/rest-monthly-half" if monthly_like else "ea-rest-holiday/rest-daily-half"
        band_bm = "setengah kadar biasa sehari" if monthly_like else "satu hari gaji pada kadar biasa, bukan setengah hari"
        band_en = "half the ordinary rate" if monthly_like else "one day's wages at the ordinary rate, not half a day"
    else:
        raw = orp if monthly_like else orp * 2
        rule = "ea-rest-holiday/rest-monthly-full" if monthly_like else "ea-rest-holiday/rest-daily-full"
        band_bm = "satu hari gaji pada kadar biasa" if monthly_like else "dua hari gaji pada kadar biasa"
        band_en = "one day's wages at the ordinary rate" if monthly_like else "two days' wages at the ordinary rate"
    portion = "hingga waktu biasa" if shift.hours > normal else "untuk tempoh ini"
    portion_en = "for the hours up to the normal day" if shift.hours > normal else "for this period"
    lines.append(Line(
        shift_index=index,
        date=shift.date,
        code="rest-pay",
        certainty=certainty,  # type: ignore[arg-type]
        amount=q2(raw),
        hours=min(shift.hours, normal),
        rule_ids=[rule],
        story_bm=(
            f"{_when(shift.date)}, hari rehat. Kerja {_hours(shift.hours)} jam, waktu biasa {_hours(normal)} jam, "
            f"separuh ialah {_hours(half)} jam. {band_bm.capitalize()} {portion}. {rm(q2(raw))}."
            + _round_clause("bm", raw)
            + _contract_tail("bm", certainty)
        ),
        story_en=(
            f"{_when(shift.date)}, a rest day. Worked {_hours(shift.hours)} hours, normal day {_hours(normal)} hours, "
            f"half is {_hours(half)} hours. {band_en.capitalize()} {portion_en}. {rm(q2(raw))}."
            + _round_clause("en", raw)
            + _contract_tail("en", certainty)
        ),
    ))
    if shift.hours > normal:
        excess = shift.hours - normal
        raw_ot = excess * 2 * hrp
        lines.append(Line(
            shift_index=index,
            date=shift.date,
            code="rest-ot",
            certainty=certainty,  # type: ignore[arg-type]
            amount=q2(raw_ot),
            hours=excess,
            rule_ids=["ea-rest-holiday/rest-ot"],
            story_bm=_ot_story("bm", shift, excess, hrp, raw_ot, "2", "s.60(3)(c)", certainty),
            story_en=_ot_story("en", shift, excess, hrp, raw_ot, "2", "s.60(3)(c)", certainty),
        ))
    return lines


def _holiday(
    req: CalculationRequest,
    shift: DayWork,
    index: int,
    orp: Decimal,
    hrp: Decimal,
    certainty: str,
) -> list[Line]:
    lines: list[Line] = []
    half_note_bm = ""
    half_note_en = ""
    if shift.half_working_day:
        half_note_bm = " Cuti ini jatuh pada hari kerja separuh. s.60D(4) membayar kadar sehari penuh, bukan setengah."
        half_note_en = " This holiday falls on a half working day. s.60D(4) pays a full day's rate, not half."

    if shift.hours == 0 and req.pay_basis == "monthly":
        lines.append(Line(
            shift_index=index,
            date=shift.date,
            code="ph-deemed",
            certainty="info",
            amount=Decimal("0.00"),
            rule_ids=_cited(["ea-rest-holiday/ph-monthly-deemed"], shift),
            story_bm=(
                f"{_when(shift.date)}: cuti umum tidak dikerjakan. Gaji bulan yang dibayar penuh sudah termasuk bayaran cuti ini di bawah s.60D(2A). "
                f"Tambahan RM0.00.{half_note_bm}"
            ),
            story_en=(
                f"{_when(shift.date)}: public holiday not worked. Monthly wages paid in full already include this holiday pay under s.60D(2A). "
                f"Extra RM0.00.{half_note_en}"
            ),
        ))
        return lines

    if shift.hours == 0 and req.pay_basis == "weekly":
        lines.append(Line(
            shift_index=index,
            date=shift.date,
            code="ph-holiday-pay",
            certainty="review",
            amount=q2(orp),
            rule_ids=_cited(["ea-rest-holiday/ph-entitlement", "ea-rest-holiday/ph-monthly-deemed"], shift),
            story_bm=(
                f"{_when(shift.date)}: cuti umum tidak dikerjakan. Hak cuti ialah satu kadar biasa sehari, {rm(q2(orp))}."
                f"{_round_clause('bm', orp)} "
                "s.60D(2A) hanya menganggap gaji bulan sudah termasuk cuti. Untuk gaji minggu, semak sama ada upah minggu itu sudah membayar hari ini. "
                f"Angka ini dalam lajur semakan.{half_note_bm}"
            ),
            story_en=(
                f"{_when(shift.date)}: public holiday not worked. The holiday entitlement is one ordinary rate, {rm(q2(orp))}. "
                "s.60D(2A) deems only monthly wages to include the holiday. For weekly wages, check whether this week's pay already covers the day. "
                f"This figure is in the review column.{half_note_en}"
            ),
        ))
        return lines

    if shift.hours == 0:
        lines.append(Line(
            shift_index=index,
            date=shift.date,
            code="ph-holiday-pay",
            certainty=certainty,  # type: ignore[arg-type]
            amount=q2(orp),
            rule_ids=_cited(["ea-rest-holiday/ph-entitlement"], shift),
            story_bm=(
                f"{_when(shift.date)}: cuti umum tidak dikerjakan. Tiada gaji bulan yang boleh dianggap sudah membayarnya. "
                f"Bayaran cuti satu kadar biasa sehari, {rm(q2(orp))}.{half_note_bm}"
                + _contract_tail("bm", certainty)
            ),
            story_en=(
                f"{_when(shift.date)}: public holiday not worked. There is no monthly salary that can be deemed to have paid it. "
                f"Holiday pay is one ordinary rate, {rm(q2(orp))}.{half_note_en}"
                + _contract_tail("en", certainty)
            ),
        ))
        return lines

    if req.pay_basis in {"daily", "hourly"}:
        rules = _cited(["ea-rest-holiday/ph-entitlement"], shift)
        lines.append(Line(
            shift_index=index,
            date=shift.date,
            code="ph-holiday-pay",
            certainty=certainty,  # type: ignore[arg-type]
            amount=q2(orp),
            rule_ids=rules,
            story_bm=(
                f"{_when(shift.date)}: bayaran cuti satu kadar biasa sehari, {rm(q2(orp))}, kerana tiada gaji bulan yang sudah memasukkannya."
                f"{half_note_bm}" + _contract_tail("bm", certainty)
            ),
            story_en=(
                f"{_when(shift.date)}: holiday pay of one ordinary rate, {rm(q2(orp))}, because no monthly salary already includes it."
                f"{half_note_en}" + _contract_tail("en", certainty)
            ),
        ))
    elif req.pay_basis == "weekly":
        lines.append(Line(
            shift_index=index,
            date=shift.date,
            code="ph-holiday-pay",
            certainty="review",
            amount=q2(orp),
            rule_ids=_cited(["ea-rest-holiday/ph-entitlement", "ea-rest-holiday/ph-monthly-deemed"], shift),
            story_bm=(
                f"{_when(shift.date)}: hak bayaran cuti ialah {rm(q2(orp))}. s.60D(2A) tidak meliputi gaji minggu. "
                "Semak sama ada upah minggu itu sudah membayar hari ini sebelum menambah angka ini."
                f"{half_note_bm}{_round_clause('bm', orp)}"
            ),
            story_en=(
                f"{_when(shift.date)}: the holiday-pay entitlement is {rm(q2(orp))}. s.60D(2A) does not cover weekly wages. "
                "Check whether this week's pay already covers the day before adding this figure."
                f"{half_note_en}{_round_clause('en', orp)}"
            ),
        ))

    work = orp * 2
    deemed = ""
    deemed_en = ""
    rules = ["ea-rest-holiday/ph-work"]
    if req.pay_basis == "monthly":
        rules.append("ea-rest-holiday/ph-monthly-deemed")
        deemed = (
            " Jangan tambah hari ketiga. s.60D(2A) menganggap gaji bulan sudah membayar cuti itu. "
            "Nilai hari itu jadi tiga hari, tetapi hanya dua hari keluar sebagai tambahan."
        )
        deemed_en = (
            " Do not add a third day. s.60D(2A) treats the monthly wages as already having paid the holiday. "
            "The day is worth three days in all, but only two days leave the account as extra."
        )
    if shift.half_working_day:
        rules.append("ea-rest-holiday/ph-half-day")
    lines.append(Line(
        shift_index=index,
        date=shift.date,
        code="ph-work-pay",
        certainty=certainty,  # type: ignore[arg-type]
        amount=q2(work),
        hours=min(shift.hours, req.normal_hours_per_day),
        rule_ids=rules,
        story_bm=(
            f"{_when(shift.date)}, bekerja pada cuti berbayar selama {_hours(shift.hours)} jam. "
            f"s.60D(3)(a)(i) membayar dua hari gaji sebagai tambahan, {rm(q2(work))}, walaupun jam kurang daripada waktu biasa."
            f"{deemed}{half_note_bm}{_round_clause('bm', work)}" + _contract_tail("bm", certainty)
        ),
        story_en=(
            f"{_when(shift.date)}, worked on a paid holiday for {_hours(shift.hours)} hours. "
            f"s.60D(3)(a)(i) pays two days' wages as extra, {rm(q2(work))}, even if the hours are under the normal day."
            f"{deemed_en}{half_note_en}{_round_clause('en', work)}" + _contract_tail("en", certainty)
        ),
    ))
    if shift.hours > req.normal_hours_per_day:
        excess = shift.hours - req.normal_hours_per_day
        raw = excess * 3 * hrp
        lines.append(Line(
            shift_index=index,
            date=shift.date,
            code="ph-ot",
            certainty=certainty,  # type: ignore[arg-type]
            amount=q2(raw),
            hours=excess,
            rule_ids=["ea-rest-holiday/ph-ot"],
            story_bm=_ot_story("bm", shift, excess, hrp, raw, "3", "s.60D(3)(aa)", certainty),
            story_en=_ot_story("en", shift, excess, hrp, raw, "3", "s.60D(3)(aa)", certainty),
        ))
    return lines


def _excluded_line(req: CalculationRequest, monthly: Decimal) -> Line:
    worked = sum((shift.hours for shift in req.shifts), Decimal(0))
    return Line(
        shift_index=None,
        date=None,
        code="premium-excluded",
        certainty="info",
        amount=Decimal("0.00"),
        hours=worked,
        rule_ids=["ea-coverage/schedule-above-4000", "ea-coverage/wages-definition"],
        story_bm=(
            f"Gaji bulan {rm(monthly)} melebihi RM4,000.00. Perenggan 1A Jadual Pertama mematikan "
            "subseksyen 60(3), 60A(3), 60D(3) dan 60D(4) untuk pekerja ini. "
            f"{_hours(worked)} jam direkodkan. Tambahan statutori RM0.00. "
            "Jika kontrak menjanjikan kadar yang sama dengan Akta, tandakan pilihan itu. Jika tidak, jangan salin kadar dari blog."
        ),
        story_en=(
            f"Monthly wages of {rm(monthly)} exceed RM4,000.00. Paragraph 1A of the First Schedule switches off "
            "subsections 60(3), 60A(3), 60D(3) and 60D(4) for this employee. "
            f"{_hours(worked)} hours were recorded. Statutory extra pay is RM0.00. "
            "If the contract promises the same rates as the Act, tick that option. If it does not, do not copy a rate from a blog."
        ),
    )


def _excluded_week_note(
    days: list[DayWork],
    week_starts: str,
    normal_hours: Decimal,
    notes: list[Note],
) -> None:
    used: dict[date, Decimal] = defaultdict(lambda: Decimal(0))
    spilled = False
    for day in days:
        if day.kind != "normal":
            continue
        portion = min(day.hours, normal_hours)
        key = _week_start(day.date, week_starts)
        room = WEEKLY_CAP - used[key]
        if room < 0:
            room = Decimal(0)
        counted = min(portion, room)
        if portion - counted > 0:
            spilled = True
        used[key] += counted
    if spilled:
        notes.append(Note(
            rule_ids=["ea-hours-ot/limits", "ea-coverage/schedule-above-4000"],
            story_bm=(
                "Ada minggu yang melebihi 45 jam pada hari biasa. Had waktu dalam s.60A(1) tidak tersenarai dalam perenggan 1A, "
                "jadi had itu mungkin masih terpakai, walaupun kadar 1.5 kali tidak terpakai. Lebihan itu tidak ditukar kepada ringgit."
            ),
            story_en=(
                "A week goes past 45 hours on normal days. The hours limit in s.60A(1) is not in the paragraph 1A list, "
                "so the limit may still apply, even though the 1.5 times rate does not. That excess is not turned into ringgit."
            ),
        ))


def _normal_overtime_hours(req: CalculationRequest, days: list[DayWork]) -> Decimal:
    """Hours above the agreed day, on normal days only.

    Rest days and public holidays stay out. That is the separation in the
    proviso to s.60A(4). Nothing here compares the sum with a number.
    """
    total = Decimal(0)
    for day in days:
        if day.kind != "normal":
            continue
        excess = day.hours - req.normal_hours_per_day
        if excess > 0:
            total += excess
    return total


def _ot_cap_note(req: CalculationRequest, days: list[DayWork], notes: list[Note]) -> None:
    normal_ot = _normal_overtime_hours(req, days)
    already = req.ot_hours_already_this_month
    if normal_ot <= 0 and already <= 0:
        return
    notes.append(Note(
        rule_ids=["ea-hours-ot/ot-cap"],
        story_bm=(
            "s.60A(4) membenarkan Menteri menetapkan had kerja lebih masa. "
            "Cetakan semula Akta 265 setakat 1 Ogos 2023 tidak menyatakan nombor bagi had itu, "
            "jadi program ini tidak memakai sebarang nombor. "
            "Nota ini tidak menafikan had yang mungkin tertulis dalam peraturan yang program ini tidak pakai. "
            "Ketiadaan amaran bukan dapatan pematuhan. "
            "Bayaran di atas tidak dikurangkan oleh nota ini."
        ),
        story_en=(
            "s.60A(4) lets the Minister prescribe an overtime limit. "
            "The Act 265 reprint as at 1 August 2023 states no number for that limit, "
            "so this program does not apply a number. "
            "This note does not deny a limit that may be written in a regulation this program has not applied. "
            "The absence of a warning is not a compliance finding. "
            "The pay above is not reduced by this note."
        ),
    ))


NORMAL_OT_CODES = frozenset({"normal-ot", "above-nine"})
CLOCK_OT_CODES = frozenset({"normal-ot", "above-nine", "rest-ot", "ph-ot"})
BAND_PAY_CODES = frozenset({"rest-pay", "rest-ot", "ph-work-pay", "ph-ot", "ph-holiday-pay"})
_MISMATCH_TAIL = (
    " Jam masuk dan keluar melintasi tengah malam tetapi tidak sepadan dengan jam yang diisi, "
    "jadi pembahagian s.2(a) dan s.2(b) tidak dikira. Angka ini bukan jumlah gaji muktamad.",
    " The clocks cross midnight but do not match the hours entered, "
    "so the s.2(a) and s.2(b) split cannot be calculated. This figure is not a final payroll amount.",
)
_BLOCKED_TAIL = (
    " Tarikh berikutnya ialah jenis hari yang lain, jadi pembahagian s.2(a) dan s.2(b) tidak dikira. "
    "Angka ini bukan jumlah gaji muktamad.",
    " The next date is another kind of day, so the s.2(a) and s.2(b) split cannot be calculated. "
    "This figure is not a final payroll amount.",
)


def _span_is_program_measure(day: DayWork) -> bool:
    """A multi-pair span, or a span that crosses midnight, is not treated as the statutory spread."""
    if day.attendances > 1:
        return True
    return _clocks_cross_midnight(day)


def _clocks_cross_midnight(day: DayWork) -> bool:
    for start, end in day.clocks:
        if not start or not end:
            continue
        if _clock_minutes(end) < _clock_minutes(start):
            return True
    return False


def _midnight_pairs(day: DayWork) -> str | list[tuple[int, int]]:
    parsed: list[tuple[int, int]] = []
    blank = 0
    for start, end in day.clocks:
        if not start and not end:
            blank += 1
            continue
        if not start or not end:
            return "bad"
        parsed.append((_clock_minutes(start), _clock_minutes(end)))
    if not parsed:
        return "absent"
    crosses = any(end < start for start, end in parsed)
    if blank or len(parsed) != day.attendances:
        return "bad" if crosses else "absent"
    if not crosses:
        return "absent"
    clock_hours = sum((_pair_hours(start, end) for start, end in parsed), Decimal(0))
    if clock_hours != day.hours:
        return "bad"
    return parsed


def _split_pair(start: int, end: int) -> tuple[Decimal, Decimal]:
    if end == start:
        return Decimal(0), Decimal(0)
    if end > start:
        return _pair_hours(start, end), Decimal(0)
    before = Decimal(24 * 60 - start) / Decimal(60)
    after = Decimal(end) / Decimal(60)
    return before, after


def _hours_after_midnight(pairs: list[tuple[int, int]]) -> Decimal:
    return sum((_split_pair(start, end)[1] for start, end in pairs), Decimal(0))


def _boundary_note(story_bm: str, story_en: str) -> Note:
    return Note(rule_ids=["ea-hours-ot/day-boundary"], story_bm=story_bm, story_en=story_en)


def _demote_ot(lines: list[Line], day: date, codes: frozenset[str] | set[str], tail: tuple[str, str]) -> int:
    moved = 0
    for index, line in enumerate(lines):
        if line.date != day or line.code not in codes or line.certainty not in {"sure", "contract"}:
            continue
        lines[index] = line.model_copy(update={
            "certainty": "review",
            "rule_ids": list(dict.fromkeys([*line.rule_ids, "ea-hours-ot/day-boundary"])),
            "story_bm": line.story_bm + tail[0],
            "story_en": line.story_en + tail[1],
        })
        moved += 1
    return moved


def _has_equal_clocks(day: DayWork) -> bool:
    for start, end in day.clocks:
        if start and end and _clock_minutes(start) == _clock_minutes(end):
            return True
    return False


def _pay_lines_for_hours(
    req: CalculationRequest,
    day: DayWork,
    hours: Decimal,
    orp: Decimal,
    hrp: Decimal,
    certainty: str,
) -> list[Line]:
    clone = replace(day, hours=hours)
    if day.kind == "rest":
        if hours <= 0:
            return []
        return _rest(req, clone, day.first_index, orp, hrp, certainty)
    return _holiday(req, clone, day.first_index, orp, hrp, certainty)


def _sure_money(lines: list[Line], day: date, codes: frozenset[str] | set[str]) -> dict[str, Decimal]:
    money: dict[str, Decimal] = defaultdict(lambda: Decimal(0))
    for line in lines:
        if line.date == day and line.code in codes and line.certainty in {"sure", "contract"}:
            money[line.code] += line.amount
    return money


def _reconcile_typed_band(
    req: CalculationRequest,
    day: DayWork,
    pairs: list[tuple[int, int]],
    lines: list[Line],
    orp: Decimal,
    hrp: Decimal,
    certainty: str,
) -> None:
    """Compare the typed-date band with the hours before midnight only.

    The next date is not given a second rest-day or holiday band. That is a
    program limit, not a decision about what kind of day it is.
    """
    before = sum((_split_pair(start, end)[0] for start, end in pairs), Decimal(0))
    alt = _pay_lines_for_hours(req, day, before, orp, hrp, certainty)
    money_b = _sure_money(lines, day.date, BAND_PAY_CODES)
    money_a = _sure_money(alt, day.date, BAND_PAY_CODES)
    changing = {code for code in (set(money_a) | set(money_b)) if money_a[code] != money_b[code]}
    if not changing:
        return
    pooled: dict[str, list[str]] = {code: ["ea-hours-ot/day-boundary"] for code in changing}
    for line in [*lines, *alt]:
        if line.code in changing:
            pooled[line.code].extend(line.rule_ids)
    lines[:] = [
        line for line in lines
        if not (line.date == day.date and line.code in changing and line.certainty in {"sure", "contract"})
    ]
    labels = {
        "rest-pay": ("bayaran hari rehat", "rest-day pay"),
        "rest-ot": ("kerja lebih masa hari rehat", "rest-day overtime"),
        "ph-work-pay": ("bayaran kerja cuti", "holiday work pay"),
        "ph-ot": ("kerja lebih masa cuti", "holiday overtime"),
        "ph-holiday-pay": ("bayaran cuti", "holiday pay"),
    }
    for code in sorted(changing):
        agreed = min(money_a[code], money_b[code])
        difference = abs(money_a[code] - money_b[code])
        label_bm, label_en = labels[code]
        rules = list(dict.fromkeys(pooled[code]))
        if agreed > 0:
            lines.append(Line(
                shift_index=day.first_index,
                date=day.date,
                code=code,
                certainty=certainty,  # type: ignore[arg-type]
                amount=agreed,
                rule_ids=rules,
                story_bm=(
                    f"{_when(day.date)}: bacaan s.2(b) mengekalkan satu blok pada tarikh yang ditaip dan memberi {rm(money_b[code])} "
                    f"bagi {label_bm}. Bacaan s.2(a), mengira jam sebelum tengah malam pada tarikh itu sahaja, memberi {rm(money_a[code])}. "
                    f"{rm(agreed)} ada pada kedua-dua bacaan, jadi angka itu dikekalkan. "
                    "Tarikh berikutnya tidak diberi band hari rehat atau cuti yang kedua, kerana jenis hari itu tidak ditetapkan. "
                    "Ini bukan dapatan bahawa salah satu perenggan s.2 terpakai."
                ),
                story_en=(
                    f"{_when(day.date)}: the s.2(b) reading keeps one block on the typed date and gives {rm(money_b[code])} "
                    f"of {label_en}. The s.2(a) reading, counting only the hours before midnight on that date, gives {rm(money_a[code])}. "
                    f"{rm(agreed)} is in both readings, so it is kept. "
                    "The next date is not given a second rest-day or holiday band, because its kind is not established. "
                    "This is not a finding that either paragraph of s.2 applies."
                ),
            ))
        if difference > 0:
            lines.append(Line(
                shift_index=day.first_index,
                date=day.date,
                code="day-boundary-review",
                certainty="review",
                amount=difference,
                rule_ids=rules,
                story_bm=(
                    f"{_when(day.date)}: bacaan s.2(b) memberi {rm(money_b[code])} bagi {label_bm}, "
                    f"dan bacaan s.2(a) bagi jam sebelum tengah malam memberi {rm(money_a[code])}. "
                    f"Beza {rm(difference)} ada dalam baris semakan ini, bukan jumlah gaji muktamad. "
                    "Tarikh berikutnya tidak diberi band kedua."
                ),
                story_en=(
                    f"{_when(day.date)}: the s.2(b) reading gives {rm(money_b[code])} of {label_en}, "
                    f"and the s.2(a) reading for the hours before midnight gives {rm(money_a[code])}. "
                    f"The difference {rm(difference)} is in this review line, not a final payroll figure. "
                    "The next date is not given a second band."
                ),
            ))


def _review_money(lines: list[Line], affected: set[date], code: str) -> Decimal:
    total = Decimal(0)
    for line in lines:
        if line.date in affected and line.code == code and line.certainty == "review":
            total += line.amount
    return total


def _reconcile_spill(
    lines: list[Line],
    lines_a: list[Line],
    affected: set[date],
    certainty: str,
    splitting: set[date],
    days: list[DayWork],
) -> None:
    money_b = _review_money(lines, affected, "weekly-spill")
    money_a = _review_money(lines_a, affected, "weekly-spill")
    if money_a == money_b:
        return
    lines[:] = [
        line for line in lines
        if not (line.date in affected and line.code == "weekly-spill" and line.certainty == "review")
    ]
    anchor = min(splitting)
    anchor_index = next(day.first_index for day in days if day.date == anchor)
    shown = ", ".join(day.isoformat() for day in sorted(splitting))
    agreed = min(money_a, money_b)
    difference = abs(money_a - money_b)
    rules = ["ea-hours-ot/weekly-spill-review", "ea-hours-ot/limits", "ea-hours-ot/day-boundary"]
    rules.append("ea-coverage/schedule-above-4000" if certainty == "contract" else "ea-coverage/less-favourable")
    if agreed > 0:
        lines.append(Line(
            shift_index=anchor_index,
            date=anchor,
            code="weekly-spill",
            certainty="review",
            amount=agreed,
            rule_ids=rules,
            story_bm=(
                f"{shown}: bacaan s.2(a) dan bacaan s.2(b) kedua-duanya memasukkan anggaran lebihan minggu {rm(agreed)}. "
                "Angka ini kekal dalam semakan. Ia bukan jumlah gaji muktamad, dan program ini tidak memutuskan hari mana yang menjadi kerja lebih masa."
            ),
            story_en=(
                f"{shown}: the s.2(a) reading and the s.2(b) reading both include this weekly-spill estimate of {rm(agreed)}. "
                "It stays in review. It is not a final payroll figure, and this program does not decide which day becomes overtime."
            ),
        ))
    if difference > 0:
        lines.append(Line(
            shift_index=anchor_index,
            date=anchor,
            code="weekly-spill",
            certainty="review",
            amount=difference,
            rule_ids=rules,
            story_bm=(
                f"{shown}: bacaan s.2(b) memberi {rm(money_b)} bagi anggaran lebihan 45 jam, dan bacaan s.2(a) memberi {rm(money_a)}. "
                f"Beza {rm(difference)} kekal dalam semakan, bukan jumlah gaji muktamad. "
                "Program ini tidak memutuskan bacaan hari yang mana terpakai."
            ),
            story_en=(
                f"{shown}: the s.2(b) reading gives {rm(money_b)} for the weekly-spill estimate, and the s.2(a) reading gives {rm(money_a)}. "
                f"The difference {rm(difference)} stays in review, not a final payroll figure. "
                "This program does not decide which day reading applies."
            ),
        ))


def _apply_day_boundary(
    req: CalculationRequest,
    days: list[DayWork],
    lines: list[Line],
    notes: list[Note],
    orp: Decimal,
    hrp: Decimal,
    certainty: str,
    proviso: set[date],
) -> None:
    splitting_days: list[DayWork] = []
    for day in days:
        status = _midnight_pairs(day)
        if status == "absent":
            continue
        if status == "bad":
            if _demote_ot(lines, day.date, CLOCK_OT_CODES | BAND_PAY_CODES, _MISMATCH_TAIL) == 0:
                notes.append(_boundary_note(
                    f"{_when(day.date)}: jam masuk dan keluar melintasi tengah malam tetapi tidak sepadan dengan jam yang diisi. "
                    "Pembahagian s.2(a) dan s.2(b) tidak dikira. Tiada ringgit ditambah.",
                    f"{_when(day.date)}: the clocks cross midnight but do not match the hours entered. "
                    "The s.2(a) and s.2(b) split cannot be calculated. No ringgit is added.",
                ))
            continue
        if _hours_after_midnight(status) <= 0:
            continue
        if day.kind != "normal":
            _reconcile_typed_band(req, day, status, lines, orp, hrp, certainty)
            continue
        splitting_days.append(day)
    if not splitting_days:
        return

    splitting = {day.date for day in splitting_days}
    blocked: list[DayWork] = []
    rebuilt: list[DayWork] | None = None
    by_date = {day.date: day for day in days}
    while splitting:
        rebuilt = _rebuild_split_days(days, splitting)
        if rebuilt is not None:
            break
        removed = False
        for day in splitting_days:
            if day.date not in splitting:
                continue
            pairs = _midnight_pairs(day)
            if not isinstance(pairs, list):
                continue
            nxt = day.date + timedelta(days=1)
            other = by_date.get(nxt)
            if other is not None and other.kind != "normal":
                splitting.remove(day.date)
                blocked.append(day)
                removed = True
        if not removed:
            blocked.extend(day for day in splitting_days if day.date in splitting)
            splitting.clear()
            rebuilt = None
            break

    for day in blocked:
        if _demote_ot(lines, day.date, NORMAL_OT_CODES, _BLOCKED_TAIL) == 0:
            notes.append(_boundary_note(
                f"{_when(day.date)}: tarikh berikutnya ialah jenis hari yang lain, "
                "jadi pembahagian s.2(a) dan s.2(b) tidak dikira. Tiada ringgit ditambah.",
                f"{_when(day.date)}: the next date is another kind of day, "
                "so the s.2(a) and s.2(b) split cannot be calculated. No ringgit is added.",
            ))
    if not splitting or rebuilt is None:
        return

    lines_a = _shifts(req, rebuilt, orp, hrp, certainty, proviso)
    affected: set[date] = set()
    for day_date in splitting:
        affected.add(day_date)
        affected.add(day_date + timedelta(days=1))
    _reconcile_boundary(lines, lines_a, affected, certainty, splitting, days)


def _rebuild_split_days(days: list[DayWork], splitting: set[date]) -> list[DayWork] | None:
    buckets: dict[date, list[tuple[str, Decimal, bool, int]]] = defaultdict(list)
    for day in days:
        if day.date not in splitting:
            buckets[day.date].append((day.kind, day.hours, day.half_working_day, day.first_index))
            continue
        pairs = _midnight_pairs(day)
        if not isinstance(pairs, list):
            return None
        before = Decimal(0)
        after = Decimal(0)
        for start, end in pairs:
            part_before, part_after = _split_pair(start, end)
            before += part_before
            after += part_after
        if before > 0:
            buckets[day.date].append(("normal", before, day.half_working_day, day.first_index))
        if after > 0:
            buckets[day.date + timedelta(days=1)].append(("normal", after, False, day.first_index))
    rebuilt: list[DayWork] = []
    for day_date in sorted(buckets):
        items = buckets[day_date]
        kind = items[0][0]
        if any(item[0] != kind for item in items):
            return None
        rebuilt.append(DayWork(
            date=day_date,
            kind=kind,
            hours=sum((item[1] for item in items), Decimal(0)),
            half_working_day=any(item[2] for item in items),
            first_index=min(item[3] for item in items),
            attendances=1,
            clocks=[],
        ))
    return rebuilt


def _sum_boundary_ot(lines: list[Line], affected: set[date]) -> tuple[dict[str, Decimal], dict[str, Decimal]]:
    money: dict[str, Decimal] = defaultdict(lambda: Decimal(0))
    hours: dict[str, Decimal] = defaultdict(lambda: Decimal(0))
    for line in lines:
        if line.date in affected and line.code in NORMAL_OT_CODES and line.certainty in {"sure", "contract"}:
            money[line.code] += line.amount
            hours[line.code] += line.hours or Decimal(0)
    return money, hours


def _reconcile_boundary(
    lines: list[Line],
    lines_a: list[Line],
    affected: set[date],
    certainty: str,
    splitting: set[date],
    days: list[DayWork],
) -> None:
    money_b, hours_b = _sum_boundary_ot(lines, affected)
    money_a, hours_a = _sum_boundary_ot(lines_a, affected)
    codes = set(money_a) | set(money_b)
    changing = {code for code in codes if money_a[code] != money_b[code]}
    if changing:
        lines[:] = [
            line for line in lines
            if not (
                line.date in affected
                and line.code in changing
                and line.certainty in {"sure", "contract"}
            )
        ]
    anchor = min(splitting)
    anchor_index = next(day.first_index for day in days if day.date == anchor)
    shown = ", ".join(day.isoformat() for day in sorted(splitting))
    for code in sorted(changing):
        agreed = min(money_a[code], money_b[code])
        difference = abs(money_a[code] - money_b[code])
        label_bm = "kerja lebih masa hari biasa" if code == "normal-ot" else "jam yang kontrak namakan waktu biasa selepas 9 jam"
        label_en = "normal-day overtime" if code == "normal-ot" else "overtime on hours the contract called normal past 9"
        rules = ["ea-hours-ot/day-boundary", "ea-hours-ot/ot-definition", "ea-hours-ot/ot-rate"]
        if code == "above-nine":
            rules.append("ea-hours-ot/above-eight")
        if agreed > 0:
            story_bm = (
                f"{shown}: bacaan s.2(a) memberi {rm(money_a[code])} bagi {label_bm}, "
                f"dan bacaan s.2(b) memberi {rm(money_b[code])}. "
                f"{rm(agreed)} ada pada kedua-dua bacaan, jadi angka itu dikekalkan. "
                "Ini bukan dapatan bahawa salah satu perenggan s.2 terpakai, dan bukan peruntukan jam kepada satu tarikh."
            )
            story_en = (
                f"{shown}: the s.2(a) reading gives {rm(money_a[code])} of {label_en}, "
                f"and the s.2(b) reading gives {rm(money_b[code])}. "
                f"{rm(agreed)} is in both readings, so it is kept. "
                "This is not a finding that either paragraph of s.2 applies, and it is not an allocation of the hours to one date."
            )
            if code == "above-nine":
                story_bm += " Ini menganggap tiada kebenaran Ketua Pengarah di bawah s.60A(1A)."
                story_en += " This assumes there is no Director General permission under s.60A(1A)."
            if certainty == "contract":
                story_bm += _contract_tail("bm", certainty)
                story_en += _contract_tail("en", certainty)
            lines.append(Line(
                shift_index=anchor_index,
                date=anchor,
                code=code,
                certainty=certainty,  # type: ignore[arg-type]
                amount=agreed,
                hours=min(hours_a[code], hours_b[code]),
                rule_ids=rules,
                story_bm=story_bm,
                story_en=story_en,
            ))
        if difference > 0:
            lines.append(Line(
                shift_index=anchor_index,
                date=anchor,
                code="day-boundary-review",
                certainty="review",
                amount=difference,
                hours=abs(hours_a[code] - hours_b[code]),
                rule_ids=rules,
                story_bm=(
                    f"{shown}: dua bacaan hari, bukan keputusan bahawa salah satu perenggan terpakai. "
                    f"Bacaan s.2(a) membahagi jam pada tengah malam dan memberi {rm(money_a[code])} bagi {label_bm}. "
                    f"Bacaan s.2(b) mengekalkan satu blok pada tarikh yang ditaip dan memberi {rm(money_b[code])}. "
                    f"Beza {rm(difference)} ada dalam baris semakan ini, bukan jumlah gaji muktamad."
                    + (
                        " Ini menganggap tiada kebenaran Ketua Pengarah di bawah s.60A(1A)."
                        if code == "above-nine" else ""
                    )
                ),
                story_en=(
                    f"{shown}: two readings of the day, not a decision that either paragraph applies. "
                    f"The s.2(a) reading splits the clocks at midnight and gives {rm(money_a[code])} of {label_en}. "
                    f"The s.2(b) reading keeps one block on the typed date and gives {rm(money_b[code])}. "
                    f"The difference {rm(difference)} is in this review line, not a final payroll figure."
                    + (
                        " This assumes there is no Director General permission under s.60A(1A)."
                        if code == "above-nine" else ""
                    )
                ),
            ))
    _annotate_agreed_boundary(lines, affected)
    _reconcile_spill(lines, lines_a, affected, certainty, splitting, days)


def _annotate_agreed_boundary(lines: list[Line], affected: set[date]) -> None:
    tail_bm = (
        " Bacaan s.2(a) dan bacaan s.2(b) kedua-duanya memasukkan jumlah kerja lebih masa ini. "
        "Ini bukan dapatan bahawa salah satu perenggan s.2 terpakai."
    )
    tail_en = (
        " The s.2(a) reading and the s.2(b) reading both include this overtime amount. "
        "This is not a finding that either paragraph of s.2 applies."
    )
    for index, line in enumerate(lines):
        if line.date not in affected or line.code not in NORMAL_OT_CODES or line.certainty not in {"sure", "contract"}:
            continue
        if "ea-hours-ot/day-boundary" in line.rule_ids:
            continue
        lines[index] = line.model_copy(update={
            "rule_ids": [*line.rule_ids, "ea-hours-ot/day-boundary"],
            "story_bm": line.story_bm + tail_bm,
            "story_en": line.story_en + tail_en,
        })


def _contributions(monthly: Decimal, citizenship: str, age_band: str) -> list[Contribution]:
    rows: list[Contribution] = []
    if age_band == "sixty_plus":
        rows.append(Contribution(
            code="epf",
            employee=None,
            employer=None,
            abstained=True,
            rule_ids=["payroll-epf-socso/epf-age-abstain"],
            story_bm="Pekerja berumur 60 tahun atau lebih. Kadar Jadual Ketiga untuk umur ini tidak disimpan. Tiada angka KWSP.",
            story_en="The employee is 60 or older. The Third Schedule rate for that age is not stored. No EPF figure.",
        ))
    elif citizenship == "foreign":
        ee = q2(monthly * Decimal("0.02"))
        er = q2(monthly * Decimal("0.02"))
        rows.append(Contribution(
            code="epf",
            employee=ee,
            employer=er,
            abstained=False,
            rule_ids=["payroll-epf-socso/epf-foreign"],
            story_bm=(
                f"Pekerja asing. Nota 20 Jun 2026: 2 peratus pekerja ({rm(ee)}) dan 2 peratus majikan ({rm(er)}) "
                f"daripada {rm(monthly)}. Sebelum pembundaran borang KWSP. Bukan sebahagian jumlah kerja lebih masa."
            ),
            story_en=(
                f"Foreign worker. The 20 June 2026 note: 2 percent employee ({rm(ee)}) and 2 percent employer ({rm(er)}) "
                f"of {rm(monthly)}. Before the KWSP form's rounding. Not part of the overtime total."
            ),
        ))
    else:
        employer_rate = Decimal("0.13") if monthly <= EPF_SPLIT else Decimal("0.12")
        ee = q2(monthly * Decimal("0.11"))
        er = q2(monthly * employer_rate)
        band = "13 peratus" if employer_rate == Decimal("0.13") else "12 peratus"
        band_en = "13 percent" if employer_rate == Decimal("0.13") else "12 percent"
        rows.append(Contribution(
            code="epf",
            employee=ee,
            employer=er,
            abstained=False,
            rule_ids=["payroll-epf-socso/epf-under-60"],
            story_bm=(
                f"KWSP di bawah 60 tahun. Pekerja 11 peratus, {rm(ee)}. Majikan {band} kerana gaji bulan {rm(monthly)}, {rm(er)}. "
                "Ambang 13 peratus ialah RM5,000 atau kurang. Sebelum pembundaran borang KWSP. Bukan sebahagian jumlah kerja lebih masa."
            ),
            story_en=(
                f"EPF under 60. Employee 11 percent, {rm(ee)}. Employer {band_en} because monthly wages are {rm(monthly)}, {rm(er)}. "
                "The 13 percent band is RM5,000 or less. Before the KWSP form's rounding. Not part of the overtime total."
            ),
        ))
    rows.append(Contribution(
        code="socso-eis",
        employee=None,
        employer=None,
        abstained=True,
        rule_ids=["payroll-epf-socso/socso-ceiling", "payroll-epf-socso/eis", "payroll-epf-socso/no-lindung"],
        story_bm=(
            "Siling SOCSO dan EIS ialah RM6,000 sebulan. Jumlah rasmi ikut jadual jalur, dan jadual itu tidak disimpan di sini. "
            "Tiada ringgit. Laporan LINDUNG 24 Jam pada 0.75 peratus tidak ada dalam nota 20 Jun 2026, jadi ia tidak dikira."
        ),
        story_en=(
            "The SOCSO and EIS ceiling is RM6,000 a month. The official sum follows a band table, and that table is not stored here. "
            "No ringgit. The reported LINDUNG 24 Jam rate of 0.75 percent is not in the 20 June 2026 note, so it is not calculated."
        ),
    ))
    rows.append(Contribution(
        code="pcb",
        employee=None,
        employer=None,
        abstained=True,
        rule_ids=["payroll-epf-socso/pcb-abstain"],
        story_bm="PCB tidak dikira. Ia bergantung pada jadual LHDN tahun semasa dan status diri.",
        story_en="PCB is not calculated. It depends on the current-year LHDN table and personal status.",
    ))
    return rows


def _coverage(monthly: Decimal, req: CalculationRequest, mode: str) -> tuple[str, str, str]:
    if req.role in SPECIFIED and monthly > THRESHOLD:
        return (
            "ea-coverage/schedule-paragraph-2",
            (
                f"Gaji bulan {rm(monthly)} melebihi RM4,000.00, tetapi jenis kerja ini berada dalam perenggan 2 Jadual Pertama. "
                "Perenggan 1A hanya mengatasi perenggan 1. Kadar statutori masih dikira. "
                "Ini bacaan teks perintah, bukan keputusan mahkamah dalam korpus. Jika sifat kerja itu kabur, tanya Jabatan Tenaga Kerja."
            ),
            (
                f"Monthly wages of {rm(monthly)} exceed RM4,000.00, but this kind of work sits in paragraph 2 of the First Schedule. "
                "Paragraph 1A overrides paragraph 1 only. Statutory rates are still calculated. "
                "This is a reading of the Order, not a court decision in the corpus. If the work is borderline, ask the Labour Department."
            ),
        )
    if mode == "contract":
        return (
            "ea-coverage/schedule-above-4000",
            (
                f"Gaji bulan {rm(monthly)} melebihi RM4,000.00 dan jenis kerja ialah pekerja am. Akta tidak mewajibkan kadar premium. "
                "Angka di bawah ialah kontrak yang meniru formula Akta, bukan hutang statutori."
            ),
            (
                f"Monthly wages of {rm(monthly)} exceed RM4,000.00 and the role is general. The Act does not require the premium rates. "
                "The figures below are a contract copying the Act's formula, not a statutory debt."
            ),
        )
    if mode == "excluded":
        return (
            "ea-coverage/schedule-above-4000",
            f"Gaji bulan {rm(monthly)} melebihi RM4,000.00. Pekerja am. Kadar premium statutori tidak terpakai.",
            f"Monthly wages of {rm(monthly)} exceed RM4,000.00. General role. Statutory premium rates do not apply.",
        )
    return (
        "ea-coverage/schedule-above-4000",
        (
            f"Gaji bulan {rm(monthly)} tidak melebihi RM4,000.00, atau tepat pada ambang. "
            "Perenggan 1A belum terpakai. Kadar kerja lebih masa, hari rehat, dan cuti umum dikira."
        ),
        (
            f"Monthly wages of {rm(monthly)} do not exceed RM4,000.00, or sit on the line. "
            "Paragraph 1A is not engaged. Overtime, rest-day, and public-holiday rates are calculated."
        ),
    )


def _totals(lines: list[Line]) -> tuple[Decimal, Decimal, Decimal]:
    sure = review = contract = Decimal("0.00")
    for line in lines:
        if line.certainty == "sure":
            sure += line.amount
        elif line.certainty == "review":
            review += line.amount
        elif line.certainty == "contract":
            contract += line.amount
    return sure, review, contract


def _ot_story(
    lang: str,
    shift: DayWork,
    excess: Decimal,
    hrp: Decimal,
    raw: Decimal,
    multiplier: str,
    section: str,
    certainty: str,
) -> str:
    amount = q2(raw)
    rounding = _round_clause(lang, raw)
    if lang == "bm":
        return (
            f"{_when(shift.date)}: {_hours(excess)} jam melebihi waktu biasa. "
            f"{_hours(excess)} × {multiplier} × {_show(hrp)} = {rm(amount)} di bawah {section}.{rounding}"
            + _contract_tail("bm", certainty)
        )
    return (
        f"{_when(shift.date)}: {_hours(excess)} hours over the normal day. "
        f"{_hours(excess)} × {multiplier} × {_show(hrp)} = {rm(amount)} under {section}.{rounding}"
        + _contract_tail("en", certainty)
    )


def _contract_tail(lang: str, certainty: str) -> str:
    if certainty != "contract":
        return ""
    if lang == "bm":
        return " Kontrak meniru formula ini. Akta sendiri tidak mewajibkannya kerana perenggan 1A."
    return " The contract copies this formula. The Act itself does not require it, because of paragraph 1A."


def _tag_same_day(lines: list[Line], days: list[DayWork]) -> list[Line]:
    counts = {day.date: day.attendances for day in days}
    tagged: list[Line] = []
    for line in lines:
        attendances = counts.get(line.date, 1) if line.date is not None else 1
        if attendances <= 1:
            tagged.append(line)
            continue
        tagged.append(line.model_copy(update={
            "story_bm": f"{attendances} kehadiran pada tarikh ini dijumlahkan dahulu. " + line.story_bm,
            "story_en": f"{attendances} attendances on this date were added first. " + line.story_en,
            "rule_ids": list(dict.fromkeys([*line.rule_ids, "ea-hours-ot/same-day"])),
        }))
    return tagged


def _day_span(day: DayWork) -> Decimal | None:
    parsed: list[tuple[int, int]] = []
    for start, end in day.clocks:
        if not start and not end:
            continue
        if not start or not end:
            raise CalcError(
                "Masa masuk dan keluar hendaklah diisi berpasangan, dalam bentuk JJ:MM.",
                "Clock-in and clock-out must be entered as a pair, in HH:MM.",
            )
        parsed.append((_clock_minutes(start), _clock_minutes(end)))
    if not parsed:
        return None
    if len(parsed) != day.attendances or day.attendances == 1:
        return max(_pair_hours(start, end) for start, end in parsed)
    return _circular_span(parsed)


def _circular_span(intervals: list[tuple[int, int]]) -> Decimal:
    """Spread from the first start to the last stop, taking the long gap as time off."""
    day = 24 * 60
    busy: list[tuple[int, int]] = []
    for start, end in intervals:
        if end == start:
            continue
        if end < start:
            end += day
        if end - start >= day:
            return Decimal(end - start) / Decimal(60)
        start_mod = start % day
        end_mod = end % day
        if end_mod <= start_mod:
            busy.append((start_mod, day))
            if end_mod:
                busy.append((0, end_mod))
        else:
            busy.append((start_mod, end_mod))
    if not busy:
        return Decimal(0)
    busy.sort()
    merged: list[tuple[int, int]] = []
    for start, end in busy:
        if not merged or start > merged[-1][1]:
            merged.append((start, end))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    longest_gap = 0
    for index, (_, end) in enumerate(merged):
        nxt = merged[(index + 1) % len(merged)][0]
        gap = (day - end) + merged[0][0] if index == len(merged) - 1 else nxt - end
        longest_gap = max(longest_gap, gap)
    return Decimal(day - longest_gap) / Decimal(60)


def _clock_minutes(value: str) -> int:
    try:
        parsed = datetime.strptime(value, "%H:%M")
    except ValueError as exc:
        raise CalcError(
            "Masa masuk dan keluar hendaklah dalam bentuk JJ:MM, contoh 08:30.",
            "Clock-in and clock-out must be HH:MM, for example 08:30.",
        ) from exc
    return parsed.hour * 60 + parsed.minute


def _pair_hours(start: int, end: int) -> Decimal:
    minutes = end - start
    if minutes < 0:
        minutes += 24 * 60
    return Decimal(minutes) / Decimal(60)


def _week_start(day: date, which: str) -> date:
    if which == "monday":
        return day - timedelta(days=day.weekday())
    return day - timedelta(days=(day.weekday() + 1) % 7)


def _when(day: date) -> str:
    return day.isoformat()


def _hours(value: Decimal) -> str:
    normalized = value.normalize()
    text = format(normalized, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def _show(value: Decimal) -> str:
    """Rate shown to 4 decimal places when it is not a whole sen."""
    rounded = value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    if rounded == q2(value):
        return rm(value)
    return f"RM{rounded:,.4f}"
