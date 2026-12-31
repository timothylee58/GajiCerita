"""Load the versioned markdown corpus. A rule id is `<file id>/<heading>`."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE = ROOT / "knowledge"

_CACHE: dict[str, "Passage"] | None = None


@dataclass(frozen=True)
class Passage:
    rule_id: str
    file: str
    statute: str
    as_of: str
    source: str
    title_bm: str
    title_en: str
    text_bm: str
    text_en: str


def load_corpus() -> dict[str, Passage]:
    global _CACHE
    if _CACHE is None:
        _CACHE = _read_all()
    return _CACHE


def _read_all() -> dict[str, Passage]:
    found: dict[str, Passage] = {}
    for path in sorted(KNOWLEDGE.glob("*.md")):
        meta, body = _split_front_matter(path.read_text(encoding="utf-8"), path.name)
        file_id = meta["id"]
        for heading, chunk in _sections(body):
            title_bm, title_en, text_bm, text_en = _fields(heading, chunk)
            rule_id = f"{file_id}/{heading}"
            if rule_id in found:
                raise ValueError(f"duplicate rule id {rule_id}")
            found[rule_id] = Passage(
                rule_id=rule_id,
                file=path.name,
                statute=meta["statute"],
                as_of=meta["as_of"],
                source=meta.get("source", ""),
                title_bm=title_bm,
                title_en=title_en,
                text_bm=text_bm,
                text_en=text_en,
            )
    if not found:
        raise FileNotFoundError(f"no knowledge files in {KNOWLEDGE}")
    return found


def _split_front_matter(text: str, name: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---\n"):
        raise ValueError(f"{name} has no front matter")
    _, fm, body = text.split("---", 2)
    meta: dict[str, str] = {}
    for line in fm.strip().splitlines():
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip()
    for required in ("id", "statute", "as_of"):
        if required not in meta:
            raise ValueError(f"{name} missing {required}")
    return meta, body


def _sections(body: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    heading: str | None = None
    buf: list[str] = []
    for line in body.splitlines():
        if line.startswith("## "):
            if heading is not None:
                sections.append((heading, "\n".join(buf)))
            heading = line[3:].strip()
            buf = []
        elif heading is not None:
            buf.append(line)
    if heading is not None:
        sections.append((heading, "\n".join(buf)))
    return sections


def _fields(heading: str, chunk: str) -> tuple[str, str, str, str]:
    title_bm = heading
    title_en = heading
    mode: str | None = None
    bm: list[str] = []
    en: list[str] = []
    for raw in chunk.splitlines():
        line = raw.strip()
        if line.startswith("title_bm:"):
            title_bm = line.split(":", 1)[1].strip()
            continue
        if line.startswith("title_en:"):
            title_en = line.split(":", 1)[1].strip()
            continue
        if line == "BM:":
            mode = "bm"
            continue
        if line == "EN:":
            mode = "en"
            continue
        if mode == "bm":
            bm.append(raw)
        elif mode == "en":
            en.append(raw)
    text_bm = "\n".join(bm).strip()
    text_en = "\n".join(en).strip()
    if not text_bm or not text_en:
        raise ValueError(f"{heading} needs both BM and EN text")
    return title_bm, title_en, text_bm, text_en
