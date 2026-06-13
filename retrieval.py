"""Retrieval step: one web-search-enabled research pass per competitor.

This stage produces *raw* findings only — no analysis. The synthesis step
(synthesis.py) turns these into the final brief.
"""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from prompts import retrieval_prompt


@dataclass
class Finding:
    competitor: str
    raw_text: str
    error: str | None = None


def run_retrieval(provider, competitors: list[str], parallel: int = 3) -> list[Finding]:
    """Research each competitor; returns findings in the input order."""

    def research_one(name: str) -> Finding:
        print(f"[retrieval] researching {name} ...", file=sys.stderr)
        try:
            text = provider.research(retrieval_prompt(name))
            print(f"[retrieval] done: {name}", file=sys.stderr)
            return Finding(competitor=name, raw_text=text)
        except Exception as exc:
            print(f"[retrieval] FAILED: {name}: {exc}", file=sys.stderr)
            return Finding(competitor=name, raw_text="", error=str(exc))

    workers = max(1, min(parallel, len(competitors)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(research_one, competitors))


def format_findings(findings: list[Finding]) -> str:
    """Render raw findings as the text block fed to the synthesis prompt."""
    sections = []
    for f in findings:
        body = f"RETRIEVAL FAILED: {f.error}" if f.error else f.raw_text.strip()
        sections.append(f"=== Competitor: {f.competitor} ===\n{body}")
    return "\n\n".join(sections)
