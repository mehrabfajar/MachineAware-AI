"""Parse the synthetic manual and create metadata-preserving chunks."""

from __future__ import annotations

import re
from pathlib import Path

from .models import ManualChunk, ManualSection


SECTION_RE = re.compile(r"^## (\d+)\.\s+(.+?)\s*$", re.MULTILINE)
ALARM_RE = re.compile(r"^### ([A-Z]+_[A-Z]\d{2})\s+—\s+(.+?)\s*$", re.MULTILINE)


def load_manual(path: Path) -> str:
    """Load a UTF-8 Markdown manual and reject missing or empty input."""
    if not path.exists():
        raise FileNotFoundError(f"Manual not found: {path}")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"Manual is empty: {path}")
    return text


def parse_sections(markdown: str) -> list[ManualSection]:
    """Split Markdown at numbered level-two headings."""
    matches = list(SECTION_RE.finditer(markdown))
    if not matches:
        raise ValueError("Manual contains no numbered sections")
    sections: list[ManualSection] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(markdown)
        body = markdown[match.end():end].strip()
        sections.append(ManualSection(match.group(1), match.group(2), body))
    return sections


def create_chunks(sections: list[ManualSection], max_chars: int = 1_400) -> list[ManualChunk]:
    """Create section chunks, preserving individual alarm blocks as atomic chunks."""
    chunks: list[ManualChunk] = []
    for section in sections:
        alarm_matches = list(ALARM_RE.finditer(section.text))
        if alarm_matches:
            intro = section.text[:alarm_matches[0].start()].strip()
            if intro:
                chunks.extend(_paragraph_chunks(section, intro, max_chars, "section"))
            for idx, alarm in enumerate(alarm_matches):
                end = alarm_matches[idx + 1].start() if idx + 1 < len(alarm_matches) else len(section.text)
                body = section.text[alarm.end():end].strip()
                text = f"{alarm.group(1)} — {alarm.group(2)}\n\n{body}"
                chunks.append(ManualChunk(
                    chunk_id=f"sec-{section.section_id}-alarm-{alarm.group(1).lower()}",
                    section_id=section.section_id,
                    section_title=section.title,
                    text=text,
                    alarm_code=alarm.group(1),
                    chunk_type="alarm",
                ))
        else:
            chunks.extend(_paragraph_chunks(section, section.text, max_chars, "section"))
    return chunks


def _paragraph_chunks(section: ManualSection, text: str, max_chars: int, chunk_type: str) -> list[ManualChunk]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    groups: list[str] = []
    current = ""
    for paragraph in paragraphs:
        candidate = f"{current}\n\n{paragraph}".strip()
        if current and len(candidate) > max_chars:
            groups.append(current)
            current = paragraph
        else:
            current = candidate
    if current:
        groups.append(current)
    return [ManualChunk(
        chunk_id=f"sec-{section.section_id}-chunk-{idx:02d}",
        section_id=section.section_id,
        section_title=section.title,
        text=group,
        chunk_type=chunk_type,
    ) for idx, group in enumerate(groups, 1)]


def ingest_manual(path: Path, max_chars: int = 1_400) -> list[ManualChunk]:
    return create_chunks(parse_sections(load_manual(path)), max_chars=max_chars)

