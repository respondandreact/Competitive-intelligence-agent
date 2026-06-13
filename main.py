#!/usr/bin/env python3
"""Competitive intelligence agent.

Takes a list of competitor names, researches each via web search (last 24
hours of news / product / pricing changes), then synthesizes the raw
findings into a single markdown brief.

Examples:
    # Anthropic API (server-side web_search tool) — needs ANTHROPIC_API_KEY
    python main.py "OpenAI" "Mistral" "Cohere"

    # Ollama cloud model with Ollama web search — needs OLLAMA_API_KEY
    python main.py --provider ollama "OpenAI" "Mistral"

    # Competitors from a file (one per line), custom model and output path
    python main.py --file competitors.txt --provider ollama \
        --model qwen3:480b-cloud --output today.md
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from providers import PROVIDERS, make_provider
from retrieval import run_retrieval
from synthesis import run_synthesis


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("competitors", nargs="*",
                        help="Competitor names to research")
    parser.add_argument("--file", type=Path,
                        help="File with competitor names, one per line")
    parser.add_argument("--provider", choices=sorted(PROVIDERS), default="anthropic",
                        help="LLM backend (default: anthropic)")
    parser.add_argument("--model",
                        help="Model override (defaults: claude-opus-4-8 / gpt-oss:120b-cloud)")
    parser.add_argument("--output", type=Path,
                        help="Output path (default: competitive_brief_<date>.md)")
    parser.add_argument("--parallel", type=int, default=3,
                        help="Concurrent retrieval requests (default: 3)")
    return parser.parse_args()


def load_competitors(args: argparse.Namespace) -> list[str]:
    names = list(args.competitors)
    if args.file:
        names += [line.strip() for line in args.file.read_text().splitlines()
                  if line.strip() and not line.lstrip().startswith("#")]
    # de-duplicate, preserving order
    seen: set[str] = set()
    unique = [n for n in names if not (n.lower() in seen or seen.add(n.lower()))]
    if not unique:
        sys.exit("error: no competitors given (pass names or --file)")
    return unique


def main() -> None:
    args = parse_args()
    competitors = load_competitors(args)
    provider = make_provider(args.provider, model=args.model)

    print(f"[main] provider={args.provider} model={provider.model} "
          f"competitors={competitors}", file=sys.stderr)

    findings = run_retrieval(provider, competitors, parallel=args.parallel)

    failed = [f.competitor for f in findings if f.error]
    if len(failed) == len(findings):
        sys.exit("error: retrieval failed for every competitor — nothing to synthesize")
    if failed:
        print(f"[main] warning: retrieval failed for {failed}; "
              f"the brief will note the gap", file=sys.stderr)

    brief = run_synthesis(provider, findings)

    output = args.output or Path(f"competitive_brief_{date.today().isoformat()}.md")
    output.write_text(brief)
    print(f"[main] brief written to {output}", file=sys.stderr)
    print(brief)


if __name__ == "__main__":
    main()
