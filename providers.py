"""LLM provider backends.

Each provider exposes the same two-method interface:

    research(prompt)   -> str   # answer a prompt WITH web search enabled
    synthesize(prompt) -> str   # plain completion, no tools

so retrieval.py and synthesis.py don't care which backend is in use.

- AnthropicProvider: Claude via the Anthropic API, using the server-side
  web_search tool (searches run on Anthropic's infrastructure).
- OllamaProvider: a local/cloud Ollama model (e.g. gpt-oss:120b-cloud) with
  Ollama's web_search / web_fetch tools executed client-side in a tool loop.
"""

from __future__ import annotations


class AnthropicProvider:
    """Claude with the Anthropic server-side web_search tool.

    Requires ANTHROPIC_API_KEY in the environment.
    """

    DEFAULT_MODEL = "claude-opus-4-8"

    def __init__(self, model: str | None = None, max_searches: int = 8,
                 max_continuations: int = 5):
        import anthropic  # lazy import so ollama-only users don't need it

        self.client = anthropic.Anthropic()
        self.model = model or self.DEFAULT_MODEL
        self.max_searches = max_searches
        self.max_continuations = max_continuations

    def research(self, prompt: str) -> str:
        tools = [{
            "type": "web_search_20260209",
            "name": "web_search",
            "max_uses": self.max_searches,
        }]
        messages = [{"role": "user", "content": prompt}]

        response = None
        for _ in range(self.max_continuations + 1):
            response = self.client.messages.create(
                model=self.model,
                max_tokens=16000,
                thinking={"type": "adaptive"},
                tools=tools,
                messages=messages,
            )
            # Server-side tool loop hit its iteration limit — re-send the
            # assistant turn and the server resumes where it left off.
            if response.stop_reason == "pause_turn":
                messages = [
                    {"role": "user", "content": prompt},
                    {"role": "assistant", "content": response.content},
                ]
                continue
            break

        return self._extract_text(response)

    def synthesize(self, prompt: str) -> str:
        # Streaming: the brief can be long, and streaming avoids HTTP timeouts.
        with self.client.messages.stream(
            model=self.model,
            max_tokens=64000,
            thinking={"type": "adaptive"},
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            message = stream.get_final_message()
        return self._extract_text(message)

    @staticmethod
    def _extract_text(message) -> str:
        parts, cited_urls = [], []
        for block in message.content:
            if block.type == "text":
                parts.append(block.text)
                for citation in getattr(block, "citations", None) or []:
                    url = getattr(citation, "url", None)
                    if url and url not in cited_urls:
                        cited_urls.append(url)
        text = "\n".join(parts)
        if cited_urls:
            text += "\n\nCited sources:\n" + "\n".join(f"- {u}" for u in cited_urls)
        return text


class OllamaProvider:
    """An Ollama model (local or cloud) with Ollama's web search tools.

    Uses the standard Ollama tool-calling loop: the model requests
    web_search / web_fetch calls, we execute them via Ollama's hosted search
    API and feed the results back until the model produces a final answer.

    Requires OLLAMA_API_KEY (free key from ollama.com) for the hosted
    web_search API and for cloud models like gpt-oss:120b-cloud.
    """

    DEFAULT_MODEL = "gpt-oss:120b-cloud"

    # Truncate tool results so big pages don't blow out the context window.
    MAX_TOOL_RESULT_CHARS = 8000

    def __init__(self, model: str | None = None, max_tool_rounds: int = 12,
                 think: bool = True):
        import ollama  # lazy import so anthropic-only users don't need it

        self._ollama = ollama
        self.model = model or self.DEFAULT_MODEL
        self.max_tool_rounds = max_tool_rounds
        self.think = think

    def research(self, prompt: str) -> str:
        ollama = self._ollama
        available_tools = {
            "web_search": ollama.web_search,
            "web_fetch": ollama.web_fetch,
        }
        messages = [{"role": "user", "content": prompt}]

        last_content = ""
        for _ in range(self.max_tool_rounds):
            response = ollama.chat(
                model=self.model,
                messages=messages,
                tools=[ollama.web_search, ollama.web_fetch],
                think=self.think,
            )
            messages.append(response.message)
            last_content = response.message.content or last_content

            tool_calls = response.message.tool_calls or []
            if not tool_calls:
                return response.message.content or ""

            for call in tool_calls:
                fn = available_tools.get(call.function.name)
                if fn is None:
                    result = f"Unknown tool: {call.function.name}"
                else:
                    try:
                        result = str(fn(**call.function.arguments))
                    except Exception as exc:  # surface tool errors to the model
                        result = f"Tool error: {exc}"
                messages.append({
                    "role": "tool",
                    "content": result[: self.MAX_TOOL_RESULT_CHARS],
                    "tool_name": call.function.name,
                })

        return last_content  # ran out of rounds; return best effort

    def synthesize(self, prompt: str) -> str:
        response = self._ollama.chat(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            think=self.think,
        )
        return response.message.content or ""


PROVIDERS = {
    "anthropic": AnthropicProvider,
    "ollama": OllamaProvider,
}


def make_provider(name: str, model: str | None = None):
    try:
        cls = PROVIDERS[name]
    except KeyError:
        raise ValueError(
            f"Unknown provider {name!r}; choose from {sorted(PROVIDERS)}"
        ) from None
    return cls(model=model)
