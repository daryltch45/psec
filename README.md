# psec — Parrot Security

AI-powered security audit CLI. Combines static code analysis with live target testing, driven by Claude.

## Features

- **Pluggable backends**:
  - `claude-cli` *(default)* — spawns the local `claude` CLI subprocess. No API key, uses your Claude Code subscription.
  - `claude-sdk` — same target, via the official `claude-code-sdk` Python package (kept for reference; the CLI subprocess is more reliable).
  - `anthropic` — direct Anthropic API with your own `sk-ant-...` key, full agent loop implemented in Python.
- **15 built-in security tools** — web requests, search, scraping (incl. anti-bot via Scrapling), command execution, Python eval, on-the-fly tool installation, disposable email (mail.tm), CAPTCHA solving (2Captcha), persistent memory.
- **Modes**: code audit, live recon, one-shot Q&A, interactive REPL.

## Install

Clone the repo, then pick your install method:

**With [uv](https://github.com/astral-sh/uv)** (recommended — fast, single command):
```bash
git clone <repo> psec && cd psec
uv sync
cp .env.example .env  # edit if you want to use the Anthropic API
```

**With pip**:
```bash
git clone <repo> psec && cd psec
python3 -m venv .venv && source .venv/bin/activate
pip install .
cp .env.example .env
```

Either way, `psec` becomes an installed command on your PATH (when the venv is active).

## Usage

```bash
# Audit a codebase (static + active testing)
psec scan ./my-app

# Add live testing against the deployed URL
psec scan ./my-app --url https://my-app.com

# Recon a live target (no source code)
psec recon https://example.com

# One-shot security question
psec ask "explain CVE-2024-3094"

# Interactive REPL
psec

# Choose a specific backend
psec --backend anthropic scan ./my-app
psec --backend claude-cli ask "what is CSRF"
psec --backend claude-sdk recon https://example.com
```

## Configuration

Edit `.env`:

```env
# Optional — set to use the Anthropic API directly instead of Claude Code
ANTHROPIC_API_KEY=sk-ant-...

MODEL=claude-opus-4-7
MAX_TURNS=200
THINKING_BUDGET=32000

# Optional — for the solve_captcha tool
CAPTCHA_API_KEY=
```

## Project Layout

```
psec/
├── cli.py              CLI entry point
├── config.py           env vars + defaults
├── backends/           swappable LLM engines
│   ├── claude_cli.py     spawns `claude --print` subprocess (default)
│   ├── claude_sdk.py     uses the official claude-code-sdk package
│   └── anthropic.py      direct Anthropic API + agent loop
├── tools/              one Tool class per file (registered in __init__.py)
├── prompts/            .md prompt templates with $tool_list placeholder
└── mcp_server/         MCP server exposing tools to the CLI backend
```

## Adding a Tool

1. Create `tools/my_tool.py` with a class inheriting from `Tool`
2. Add it to `ALL_TOOLS` in `tools/__init__.py`
3. Both backends and the prompt list pick it up automatically

## Future Work

- **OpenAI backend** — direct support for OpenAI models (GPT-4o, o1, o3) via the official `openai` Python SDK. Same agent loop, same Tool registry, just a different engine.
- **OpenAI-compatible APIs** — generic backend for any OpenAI-compatible endpoint (Ollama, LM Studio, OpenRouter, Groq, Together AI, vLLM, etc.) so you can plug in self-hosted or third-party models.
- **Provider-agnostic config** — pick model + provider via a single `--model gpt-4o --provider openai` style flag.

## Disclaimer

For authorized security testing only. You are responsible for ensuring you have permission to test any target.
