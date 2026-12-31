# GajiCerita

A working sheet for Employment Act 1955 overtime, rest-day pay, and public-holiday pay. Every figure cites a passage in `knowledge/`. If the Act does not supply a rate, the sheet does not invent one.

This is a prototype. It is not legal advice and not a JTKSM calculation.

## What it will and will not do

Peninsular Malaysia and Labuan only. Sabah and Sarawak stop at the ordinance boundary. Domestic employees stop where P.U. (A) 262 says Part XII pay sections do not apply.

Two attendances on the same date are added before the day's rate is chosen. Section 60A(3)(b) measures overtime against the normal hours per day, and section 60D(3) pays the public-holiday premium once for that day. A date marked as two kinds of day is rejected.

Section 60A(4) lets the Minister prescribe an overtime limit. The 1 August 2023 reprint states no number, so this sheet does not apply one and does not say that a number outside the reprint is wrong. A missing warning is not a compliance finding. Pay is not reduced for that reason. Hours on two calendar months are not added together.

Where clocks cross midnight, overtime, a rest-day or holiday band, and the weekly-spill estimate stay in the statutory total only for the amount both day-readings share. The difference stays in review. The next date is not given a second rest-day or holiday band when its kind was not entered. Equal clock times are not read as a 24-hour span. Where the agreed day is over 8 hours and proviso (iii) is not shown, review estimates on that day use the ordinary rate divided by 8. For a general employee above RM4,000, the 12-hour note does not add a premium.

Paragraph 1A of the First Schedule (P.U. (A) 262/2022) switches off the premium subsections above RM4,000 for a general employee. RM4,000.00 itself is still inside. Paragraph 2 roles stay on the statutory rates on a reading of the words "notwithstanding paragraph 1". That reading is not a stored court decision.

EPF percentages are shown apart from the overtime total, from the payroll note dated 2026-06-20. SOCSO, EIS, and PCB have no ringgit figure here, because the band tables and the LHDN table are not in the corpus. A reported LINDUNG 24 Jam rate is not calculated.

The handbook copies those same passages and leaves blanks for the employer. RM29 and RM79 are the proposed prices. Nothing on the page takes payment.

## Run

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/uvicorn app.main:app --port 8000
```

```bash
cd frontend
npm install
npm run dev
```

The page calls `/api/calculate`, which Next proxies to port 8000.

## Corpus dates

Employment Act passages were checked on 31 December 2026 against the 1 August 2023 consolidation and the text of P.U. (A) 262. Payroll figures are restated from PatuhiKu's payroll note of 20 June 2026 and were not re-audited against a KWSP or PERKESO PDF on 31 December 2026.
