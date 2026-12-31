from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

Territory = Literal["peninsular", "sabah", "sarawak"]
PayBasis = Literal["monthly", "weekly", "daily", "hourly"]
Role = Literal["general", "manual", "vehicle", "supervise_manual", "vessel", "domestic"]
DayKind = Literal["normal", "rest", "public_holiday"]
WeekStart = Literal["monday", "sunday"]
Citizenship = Literal["malaysian", "pr", "foreign"]
AgeBand = Literal["under_60", "sixty_plus"]
Certainty = Literal["sure", "review", "contract", "info"]
Status = Literal["calculated", "abstained"]


class Shift(BaseModel):
    date: date
    kind: DayKind
    hours: Decimal = Field(ge=0, le=24)
    half_working_day: bool = False
    start: str | None = None
    end: str | None = None


class CalculationRequest(BaseModel):
    territory: Territory = "peninsular"
    pay_basis: PayBasis
    rate: Decimal = Field(gt=0)
    monthly_wages: Decimal | None = Field(default=None, gt=0)
    normal_hours_per_day: Decimal = Field(gt=0, le=14)
    role: Role = "general"
    contract_follows_statute: bool = False
    week_starts: WeekStart = "monday"
    ot_hours_already_this_month: Decimal = Field(default=Decimal("0"), ge=0)
    preceding_wages: Decimal | None = Field(default=None, ge=0)
    preceding_days: Decimal | None = Field(default=None, gt=0)
    citizenship: Citizenship = "malaysian"
    age_band: AgeBand = "under_60"
    company_name: str = Field(default="", max_length=120)
    include_handbook: bool = False
    shifts: list[Shift] = Field(default_factory=list, max_length=31)


class Line(BaseModel):
    shift_index: int | None
    date: date | None
    code: str
    certainty: Certainty
    amount: Decimal
    hours: Decimal | None = None
    rule_ids: list[str]
    story_bm: str
    story_en: str


class Note(BaseModel):
    rule_ids: list[str]
    story_bm: str
    story_en: str


class Contribution(BaseModel):
    code: str
    employee: Decimal | None
    employer: Decimal | None
    abstained: bool
    rule_ids: list[str]
    story_bm: str
    story_en: str


class Citation(BaseModel):
    rule_id: str
    file: str
    statute: str
    as_of: str
    source: str
    title_bm: str
    title_en: str
    text_bm: str
    text_en: str


class HandbookSection(BaseModel):
    rule_id: str
    title_bm: str
    title_en: str
    text_bm: str
    text_en: str
    as_of: str
    statute: str


class HandbookChapter(BaseModel):
    heading_bm: str
    heading_en: str
    sections: list[HandbookSection]


class Handbook(BaseModel):
    title_bm: str
    title_en: str
    intro_bm: str
    intro_en: str
    blanks_bm: list[str]
    blanks_en: list[str]
    chapters: list[HandbookChapter]


class CalculationResult(BaseModel):
    status: Status
    abstain_rule: str | None = None
    abstain_bm: str | None = None
    abstain_en: str | None = None
    coverage_rule: str | None = None
    coverage_bm: str | None = None
    coverage_en: str | None = None
    rates_status: Literal["statutory", "reference", "none"] = "none"
    orp: Decimal | None = None
    hrp: Decimal | None = None
    rates_bm: str | None = None
    rates_en: str | None = None
    rates_rules: list[str] = Field(default_factory=list)
    lines: list[Line] = Field(default_factory=list)
    notes: list[Note] = Field(default_factory=list)
    sure: Decimal = Decimal("0.00")
    review: Decimal = Decimal("0.00")
    contract: Decimal = Decimal("0.00")
    contributions: list[Contribution] = Field(default_factory=list)
    handbook: Handbook | None = None
    citations: list[Citation] = Field(default_factory=list)
    disclaimer_bm: str
    disclaimer_en: str


class CalcError(Exception):
    def __init__(self, message_bm: str, message_en: str) -> None:
        self.message_bm = message_bm
        self.message_en = message_en
        super().__init__(message_en)
