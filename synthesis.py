"""Synthesis step: turn raw per-competitor findings into one markdown brief.

A single plain LLM call (no tools). The output structure and tone live in
prompts.SYNTHESIS_PROMPT — edit that, not this file, to change the brief.
"""

from __future__ import annotations

import sys

from prompts import synthesis_prompt
from retrieval import Finding, format_findings


def run_synthesis(provider, findings: list[Finding]) -> str:
    print("[synthesis] writing brief ...", file=sys.stderr)
    brief = provider.synthesize(synthesis_prompt(format_findings(findings)))
    return brief.strip() + "\n"
