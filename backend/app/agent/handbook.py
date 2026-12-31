"""Assemble a handbook from corpus passages. It does not rewrite the law."""

from __future__ import annotations

from app.calc.models import CalculationRequest, Handbook, HandbookChapter, HandbookSection
from app.corpus import Passage

CHAPTERS: list[tuple[str, str, list[str]]] = [
    ("Siapa yang dilindungi", "Who is covered", [
        "ea-coverage/scope-territory",
        "ea-coverage/schedule-all",
        "ea-coverage/schedule-above-4000",
        "ea-coverage/schedule-paragraph-2",
        "ea-coverage/wages-definition",
        "ea-coverage/less-favourable",
        "payroll-epf-socso/minimum-wage",
    ]),
    ("Waktu kerja dan kerja lebih masa", "Hours and overtime", [
        "ea-hours-ot/normal-hours",
        "ea-hours-ot/limits",
        "ea-hours-ot/above-eight",
        "ea-hours-ot/same-day",
        "ea-hours-ot/day-boundary",
        "ea-hours-ot/ot-definition",
        "ea-hours-ot/ot-rate",
        "ea-hours-ot/orp-monthly",
        "ea-hours-ot/orp-weekly",
        "ea-hours-ot/orp-daily-hourly",
        "ea-hours-ot/hrp",
        "ea-hours-ot/orp-floor",
        "ea-hours-ot/weekly-spill-review",
        "ea-hours-ot/spread-proviso",
        "ea-hours-ot/twelve-hour",
        "ea-hours-ot/ot-cap",
        "ea-hours-ot/cap-not-applied-above-4000",
    ]),
    ("Hari rehat dan cuti umum", "Rest days and public holidays", [
        "ea-rest-holiday/rest-unworked",
        "ea-rest-holiday/rest-monthly-half",
        "ea-rest-holiday/rest-monthly-full",
        "ea-rest-holiday/rest-daily-half",
        "ea-rest-holiday/rest-daily-full",
        "ea-rest-holiday/rest-ot",
        "ea-rest-holiday/ph-entitlement",
        "ea-rest-holiday/ph-substitution",
        "ea-rest-holiday/ph-monthly-deemed",
        "ea-rest-holiday/ph-work",
        "ea-rest-holiday/ph-ot",
        "ea-rest-holiday/ph-half-day",
        "ea-rest-holiday/ph-absence",
    ]),
    ("Cuti, notis, dan tempat kerja", "Leave, notice, and the workplace", [
        "ea-leave-notice/annual",
        "ea-leave-notice/sick",
        "ea-leave-notice/maternity",
        "ea-leave-notice/paternity",
        "ea-leave-notice/notice",
        "ea-leave-notice/wage-deadline",
        "ea-leave-notice/flexible",
        "ea-leave-notice/harassment-notice",
        "ea-leave-notice/termination-benefits-pointer",
    ]),
    ("Caruman yang tidak dikira di sini", "Contributions this book does not calculate", [
        "payroll-epf-socso/epf-under-60",
        "payroll-epf-socso/epf-foreign",
        "payroll-epf-socso/epf-age-abstain",
        "payroll-epf-socso/socso-ceiling",
        "payroll-epf-socso/eis",
        "payroll-epf-socso/no-lindung",
        "payroll-epf-socso/pcb-abstain",
    ]),
]

BLANKS_BM = [
    "Nama majikan: ____________________",
    "Hari rehat yang ditetapkan: ____________________",
    "Waktu biasa sehari, dan jumlah seminggu (tidak lebih 45 jam): ____________________",
    "Enam cuti umum pilihan, selain lima cuti wajib: ____________________",
    "Tempat kerja utama: ____________________",
    "Orang yang menerima permohonan kerja fleksibel: ____________________",
]
BLANKS_EN = [
    "Employer name: ____________________",
    "The designated rest day: ____________________",
    "Normal hours per day, and the weekly total (not more than 45): ____________________",
    "The six chosen public holidays, besides the five compulsory ones: ____________________",
    "The main place of work: ____________________",
    "Who receives a flexible-working application: ____________________",
]


def build_handbook(req: CalculationRequest, corpus: dict[str, Passage]) -> Handbook:
    if req.territory != "peninsular":
        return _short(
            corpus,
            ["ea-coverage/scope-territory"],
            "Buku panduan ini tidak ditulis",
            "This handbook is not written",
            "Akta Kerja 1955 tidak terpakai di Sabah atau Sarawak. Buku panduan di bawah ordinan sana tidak dijana.",
            "The Employment Act 1955 does not apply in Sabah or Sarawak. A handbook under those ordinances is not generated.",
            blanks=False,
        )
    if req.role == "domestic":
        return _short(
            corpus,
            ["ea-coverage/domestic", "ea-coverage/scope-territory"],
            "Pekerja domestik",
            "Domestic employee",
            "Seksyen waktu kerja dan cuti umum yang tersenarai tidak terpakai. Buku panduan pekerja am tidak dijana.",
            "The listed hours and public-holiday sections do not apply. A general employee's handbook is not generated.",
            blanks=False,
        )
    name = req.company_name.strip()
    title_bm = f"Buku panduan {name}" if name else "Buku panduan pekerja"
    title_en = f"{name} handbook" if name else "Employee handbook"
    return Handbook(
        title_bm=title_bm,
        title_en=title_en,
        intro_bm=(
            "Ayat di bawah disalin daripada korpus GajiCerita, dengan tarikh semakan pada setiap ayat. "
            "Ruang kosong diisi oleh majikan. Ini bukan nasihat undang-undang."
        ),
        intro_en=(
            "The paragraphs below are copied from the GajiCerita corpus, each with its review date. "
            "The blanks are filled by the employer. This is not legal advice."
        ),
        blanks_bm=BLANKS_BM,
        blanks_en=BLANKS_EN,
        chapters=[_chapter(heading_bm, heading_en, ids, corpus) for heading_bm, heading_en, ids in CHAPTERS],
    )


def _short(
    corpus: dict[str, Passage],
    ids: list[str],
    title_bm: str,
    title_en: str,
    intro_bm: str,
    intro_en: str,
    blanks: bool,
) -> Handbook:
    return Handbook(
        title_bm=title_bm,
        title_en=title_en,
        intro_bm=intro_bm,
        intro_en=intro_en,
        blanks_bm=BLANKS_BM if blanks else [],
        blanks_en=BLANKS_EN if blanks else [],
        chapters=[_chapter(title_bm, title_en, ids, corpus)],
    )


def _chapter(heading_bm: str, heading_en: str, ids: list[str], corpus: dict[str, Passage]) -> HandbookChapter:
    return HandbookChapter(
        heading_bm=heading_bm,
        heading_en=heading_en,
        sections=[_section(corpus[rule_id]) for rule_id in ids],
    )


def _section(passage: Passage) -> HandbookSection:
    return HandbookSection(
        rule_id=passage.rule_id,
        title_bm=passage.title_bm,
        title_en=passage.title_en,
        text_bm=passage.text_bm,
        text_en=passage.text_en,
        as_of=passage.as_of,
        statute=passage.statute,
    )
