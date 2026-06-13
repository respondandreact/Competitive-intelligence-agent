# Competitive Intelligence Agent

Takes a list of competitor names, uses a web-search-enabled LLM to find
**news / product / pricing changes from the last 24 hours** for each one,
then synthesizes the raw findings into a single markdown brief.

Works with either backend:

| Provider    | Default model       | Web search                         | Required env var    |
|-------------|---------------------|------------------------------------|---------------------|
| `anthropic` | `claude-opus-4-8`   | Anthropic server-side `web_search` | `ANTHROPIC_API_KEY` |
| `ollama`    | `gpt-oss:120b-cloud`| Ollama `web_search` / `web_fetch`  | `OLLAMA_API_KEY`    |

## Architecture

The pipeline has two deliberately separate stages:

```
competitors ──► retrieval.py ──► raw findings ──► synthesis.py ──► brief.md
                (per-competitor      (verbatim,       (one LLM call,
                 web searches)        unanalyzed)      no tools)
```

- **`prompts.py`** — both prompt templates. **This is the file to edit** to
  change what retrieval looks for or how the brief is written.
- **`providers.py`** — the two backends behind one tiny interface
  (`research()` = prompt + web search, `synthesize()` = plain completion).
- **`retrieval.py`** — runs one research pass per competitor (in parallel),
  collects raw findings, never analyzes.
- **`synthesis.py`** — single call that turns all raw findings into the brief.
- **`main.py`** — CLI glue.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

**Anthropic:** set `ANTHROPIC_API_KEY` (from [the Console](https://platform.claude.com)).

**Ollama:** set `OLLAMA_API_KEY` (free key from [ollama.com](https://ollama.com/settings/keys)) —
needed for the hosted web-search API and for `-cloud` models. Local models
work too (e.g. `--model qwen3:4b`), but web search still goes through the
hosted API.

## Usage

```bash
# Anthropic (default)
python main.py "OpenAI" "Mistral AI" "Cohere"

# Ollama cloud model
python main.py --provider ollama "OpenAI" "Mistral AI"

# Competitors from a file (one per line, # comments allowed)
python main.py --file competitors.txt --provider ollama --model qwen3:480b-cloud

# Custom output path and concurrency
python main.py "Stripe" "Adyen" --output today.md --parallel 2
```

The brief is written to `competitive_brief_<date>.md` (or `--output`) and
echoed to stdout. Progress logs go to stderr.

## Customizing

- **Change what gets researched** (time window, categories, search hints):
  edit `RETRIEVAL_PROMPT` in `prompts.py`.
- **Change the brief's structure/tone**: edit `SYNTHESIS_PROMPT` in
  `prompts.py`.
- **Cap search volume / cost**: `AnthropicProvider(max_searches=...)` and
  `OllamaProvider(max_tool_rounds=...)` in `providers.py`.
- **Add a provider**: implement `research(prompt)` and `synthesize(prompt)`,
  register it in `PROVIDERS` in `providers.py`.
