"""Calculate, then attach the corpus passage for every rule id. A missing id fails closed."""

from __future__ import annotations

from app.agent.handbook import build_handbook
from app.calc.engine import calculate
from app.calc.models import CalculationRequest, CalculationResult, Citation
from app.corpus import load_corpus


class MissingCitation(Exception):
    def __init__(self, rule_ids: list[str]) -> None:
        self.rule_ids = rule_ids
        super().__init__(", ".join(rule_ids))


def run(req: CalculationRequest) -> CalculationResult:
    corpus = load_corpus()
    result = calculate(req)
    used = _rule_ids(result)
    missing = [rule_id for rule_id in used if rule_id not in corpus]
    if missing:
        raise MissingCitation(missing)
    if req.include_handbook or result.status == "abstained":
        result.handbook = build_handbook(req, corpus)
        for chapter in result.handbook.chapters:
            for section in chapter.sections:
                if section.rule_id not in used:
                    used.append(section.rule_id)
    result.citations = [
        Citation(
            rule_id=rule_id,
            file=corpus[rule_id].file,
            statute=corpus[rule_id].statute,
            as_of=corpus[rule_id].as_of,
            source=corpus[rule_id].source,
            title_bm=corpus[rule_id].title_bm,
            title_en=corpus[rule_id].title_en,
            text_bm=corpus[rule_id].text_bm,
            text_en=corpus[rule_id].text_en,
        )
        for rule_id in used
    ]
    return result


def _rule_ids(result: CalculationResult) -> list[str]:
    found: list[str] = []
    for rule_id in (
        [result.abstain_rule, result.coverage_rule, *result.rates_rules]
        + [rule_id for line in result.lines for rule_id in line.rule_ids]
        + [rule_id for note in result.notes for rule_id in note.rule_ids]
        + [rule_id for row in result.contributions for rule_id in row.rule_ids]
    ):
        if rule_id and rule_id not in found:
            found.append(rule_id)
    return found
