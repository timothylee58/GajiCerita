# Product

## Platform

web

## Stack

Assumed, not confirmed with the user: a Next.js interface and a FastAPI calculation service. The brief asked for the same shape as PatuhiKu (versioned knowledge, a small deterministic pipeline, cited answers). The stack was not asked in a form; change it if you want a different one.

## Users

SME HR in Peninsular Malaysia and Labuan, often the owner's spouse doing HR part-time, plus manufacturing supervisors and retail outlet managers. They are deciding what to pay for overtime, a rest day, or a public holiday this week.

## Product Purpose

Show the extra pay the Employment Act 1955 requires for a shift, with the arithmetic and the section it comes from, in Bahasa Malaysia and English. Refuse a figure when the Act does not supply one.

## Positioning

A calculation copilot, not a payroll system and not a law firm. AJobThing and Kakitangan run HR workflows. This only answers the pay question they usually Google.

## Operating Context

Desk or shop counter, often on a laptop between other jobs. The person has a wage, a date, and hours worked. They do not have the statute open. Wrong blog rates are the failure this replaces.

## Capabilities and Constraints

In this prototype:

- Overtime, rest-day, and public-holiday pay under Act 265 for Peninsular Malaysia and Labuan.
- Coverage test at RM4,000 using paragraph 1A of the First Schedule (P.U. (A) 262/2022), with paragraph 2 roles (manual labour, vehicle operation, supervising manual labour, vessel) still on statutory rates. That paragraph 2 reading follows the words "notwithstanding paragraph 1". It is not a court ruling stored in the corpus.
- Domestic employees, Sabah, and Sarawak: no pay figure. Different rules, and this corpus does not contain them.
- EPF percentages for the cases stated in the payroll note. No SOCSO or EIS ringgit, because those are band tables this corpus does not store. No PCB. No LINDUNG 24 Jam figure.
- Handbook text is assembled from the same corpus. There is no payment. RM29 and RM79 are the proposed prices, not a checkout.
- Not legal advice. Not a JTKSM ruling.

## Brand Commitments

None confirmed. The interface is a working sheet: the sum is the product. No marketing hero was requested.

## Evidence on Hand

- P.U. (A) 262/2022, read as text from the federal gazette PDF.
- Employment Act sections 60, 60A, 60D, and 60I as republished from the Attorney General's Chambers consolidation of 1 August 2023 (LawPlayer sync 23 September 2026). The /26 and /6 divisors are the enacted formulas; the consolidation page used for 60I dropped the divisor glyphs in extraction, and the monthly divisor was cross-checked against a worked example that uses RM3,900 / 26.
- Payroll ceilings and EPF splits restated from PatuhiKu `knowledge/payroll.md`, as_of 2026-06-20. Not re-audited against a KWSP PDF on 31 December 2026.

## Product Principles

- The number and the section are produced together. A line with no corpus id does not ship.
- Statutory minimum and "please check" are different totals.
- A contract may pay more. The Act's formula is a floor where it applies, and it does not apply above RM4,000 for a general role.
- Round money to the sen at each line. Say so. The Act does not prescribe sen rounding.

## Accessibility & Inclusion

Bahasa Malaysia is the default. English is a full second copy of the same result, not a summary. The working must be readable at a glance on a laptop and stacked on a phone. Form labels are visible. The result is announced to assistive tech.
