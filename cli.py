#!/usr/bin/env python3
import sys
import asyncio
import argparse
from pathlib import Path

from config import (
    APP_NAME, MODEL, MAX_TURNS, THINKING_BUDGET, BASE_DIR,
    ANTHROPIC_API_KEY, LLM_API_KEY, LLM_BASE_URL, LLM_MODEL,
)
from output import banner, info, error, dim, success, tool_call, warn
from backends.claude_cli import ClaudeCLIBackend
from backends.claude_sdk import ClaudeSDKBackend
from backends.anthropic import AnthropicBackend
from backends.openai_compat import OpenAICompatBackend
from prompts import render_prompt


MCP_SERVER = str(BASE_DIR / "mcp_server" / "server.py")


def get_backend(choice: str = "auto"):
    """Return a backend instance based on the user's choice.

    Args:
        choice: One of "auto", "claude-cli", "claude-sdk", "anthropic", or "openai".
            "auto" picks "anthropic" if ANTHROPIC_API_KEY is set, otherwise
            falls back to "claude-cli".

    Returns:
        BaseBackend: A ready-to-use backend instance.
    """
    if choice == "auto":
        choice = "anthropic" if ANTHROPIC_API_KEY else "claude-cli"

    if choice == "anthropic":
        if not ANTHROPIC_API_KEY:
            error("--backend anthropic requires ANTHROPIC_API_KEY in .env or env vars.")
            sys.exit(1)
        dim(f"Backend: anthropic-api │ Model: {MODEL}")
        return AnthropicBackend(
            model=MODEL,
            api_key=ANTHROPIC_API_KEY,
            max_turns=MAX_TURNS,
            thinking_budget=THINKING_BUDGET,
        )

    if choice == "claude-cli":
        dim(f"Backend: claude-cli │ Model: {MODEL}")
        return ClaudeCLIBackend(
            model=MODEL,
            max_turns=MAX_TURNS,
            thinking_budget=THINKING_BUDGET,
            mcp_server_path=MCP_SERVER,
        )

    if choice == "claude-sdk":
        dim(f"Backend: claude-sdk │ Model: {MODEL}")
        return ClaudeSDKBackend(
            model=MODEL,
            max_turns=MAX_TURNS,
            thinking_budget=THINKING_BUDGET,
            mcp_server_path=MCP_SERVER,
        )

    if choice == "openai":
        if not LLM_API_KEY:
            error("--backend openai requires LLM_API_KEY in .env (and optionally LLM_BASE_URL, LLM_MODEL).")
            sys.exit(1)
        dim(f"Backend: openai-compat │ Model: {LLM_MODEL} │ URL: {LLM_BASE_URL}")
        return OpenAICompatBackend(
            model=LLM_MODEL,
            api_key=LLM_API_KEY,
            base_url=LLM_BASE_URL,
            max_turns=MAX_TURNS,
        )

    error(f"Unknown backend: {choice}")
    sys.exit(1)


async def handle_stream(backend, prompt, system_prompt, cwd):
    """Stream messages from the backend and print them to the terminal.

    Args:
        backend: The LLM backend instance to use.
        prompt: The user prompt to send.
        system_prompt: System instructions for the LLM.
        cwd: Working directory for tool execution.

    Returns:
        str: The full assistant response text.
    """
    result_text = ""

    async for msg in backend.run_query(prompt, system_prompt, cwd):
        match msg["type"]:
            case "system":
                dim(f"Session: {msg['content']}")
            case "text":
                print(msg["content"], end="", flush=True)
                result_text += msg["content"]
            case "tool_use":
                tool_call(msg["name"], msg.get("preview", ""))
            case "error":
                error(msg["content"])
            case "result":
                cost = f"${msg['cost']:.4f}" if msg.get("cost") else ""
                turns = msg.get("turns", 0)
                tokens = msg.get("tokens", 0)
                print()
                dim(f"── {turns} turns │ {cost} │ {tokens} tokens ──")
                result_text = msg.get("content", "") or result_text
            case "unknown":
                warn(f"⚠ Skipped unknown event ({msg.get('subtype')}):\n  {msg.get('content', '')}")

    return result_text


# ─── Commands ───

def save_findings(result: str, slug: str, findings_arg: str | None) -> None:
    """Write a result string to a findings markdown file.

    Args:
        result: The assistant's final response text.
        slug: Short descriptor used in the filename (e.g. directory name, hostname).
        findings_arg: Value of --findings from the CLI (None if not provided).
    """
    if not result or not findings_arg:
        return
    from datetime import datetime
    findings_dir = Path(findings_arg).resolve()
    findings_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
    safe_slug = "".join(c if c.isalnum() or c in "-_." else "_" for c in slug) or "psec"
    report_path = findings_dir / f"{safe_slug}-{ts}.md"
    report_path.write_text(result, encoding="utf-8")
    success(f"Report saved: {report_path}")


async def cmd_ask(args):
    """Handle the 'psec ask' command.

    Args:
        args: Parsed CLI arguments containing the prompt and optional findings dir.
    """
    backend = get_backend(getattr(args, "backend", "auto"))
    result = await handle_stream(backend, args.prompt, render_prompt("ask"), str(Path.cwd()))
    save_findings(result, "ask", args.findings)


async def cmd_scan(args):
    """Handle the 'psec scan' command.

    Args:
        args: Parsed CLI arguments containing directory, url, and findings path.
    """
    target = str(Path(args.directory).resolve())
    if not Path(target).is_dir():
        error(f"Directory not found: {target}")
        sys.exit(1)

    info(f"Scanning:  {target}")
    if args.findings:
        info(f"Findings:  {Path(args.findings).resolve()}")
    info(f"Model:     {MODEL}")
    print()

    backend = get_backend(getattr(args, "backend", "auto"))
    user_prompt = (
        f"Perform a comprehensive security audit of the codebase at: {target}\n\n"
        "Start by understanding the project structure, then do BOTH static code analysis "
        "AND active testing. When you find URLs, API keys, endpoints, or services in the "
        "code — actually test them live. Don't just read code, prove vulnerabilities by testing them. "
        "Output your final report in the structured markdown format specified."
    )
    if args.url:
        user_prompt += (
            f"\n\nThe application is deployed at: {args.url}\n"
            "Also perform live testing against this URL: check security headers, "
            "CORS, authentication, exposed endpoints, input validation, etc."
        )
    result = await handle_stream(backend, user_prompt, render_prompt("scan"), target)
    save_findings(result, Path(target).name, args.findings)


async def cmd_recon(args):
    """Handle the 'psec recon' command.

    Args:
        args: Parsed CLI arguments containing the target URL and optional findings dir.
    """
    backend = get_backend(getattr(args, "backend", "auto"))
    user_prompt = (
        f"Perform a full security reconnaissance of: {args.url}\n\n"
        "Start with passive recon (WHOIS, DNS, tech detection), then active testing "
        "(port scan, security headers, directory brute-force, SSL analysis, input validation). "
        "Use every tool available. Show real output from every test. "
        "Output your final report in the structured markdown format specified."
    )
    info(f"Recon:  {args.url}")
    if args.findings:
        info(f"Findings:  {Path(args.findings).resolve()}")
    info(f"Model:  {MODEL}")
    print()
    result = await handle_stream(backend, user_prompt, render_prompt("recon"), str(Path.cwd()))

    # Derive a filename slug from the URL hostname
    from urllib.parse import urlparse
    slug = urlparse(args.url).hostname or "recon"
    save_findings(result, slug, args.findings)


async def cmd_repl(args):
    """Handle the interactive REPL mode (no subcommand)."""
    backend = get_backend(getattr(args, "backend", "auto"))

    while True:
        try:
            user_input = input(f"\033[36m{APP_NAME}>\033[0m ")
        except (KeyboardInterrupt, EOFError):
            print()
            dim("Goodbye.")
            break

        if not user_input.strip():
            continue
        if user_input.strip() in ("exit", "quit"):
            dim("Goodbye.")
            break

        await handle_stream(backend, user_input, render_prompt("ask"), str(Path.cwd()))
        print()


# ─── Argument Parser ───

def build_parser():
    """Build and return the CLI argument parser.

    Returns:
        argparse.ArgumentParser: The configured parser with all subcommands.
    """
    parser = argparse.ArgumentParser(prog=APP_NAME, description="Parrot Security — AI Security Agent")

    parser.add_argument(
        "--backend",
        choices=["auto", "claude-cli", "claude-sdk", "anthropic", "openai"],
        default="auto",
        help="Which LLM backend to use. 'auto' picks anthropic if ANTHROPIC_API_KEY is set, else claude-cli.",
    )

    sub = parser.add_subparsers(dest="command")

    # psec ask "prompt"
    ask_p = sub.add_parser("ask", help="Ask a security question")
    ask_p.add_argument("prompt", nargs="+", type=str)
    ask_p.add_argument("--findings", type=str, default=None, help="Directory to save the answer as a markdown file")

    # psec scan <dir> [--url <url>] [--findings <dir>]
    scan_p = sub.add_parser("scan", help="Scan a directory for vulnerabilities")
    scan_p.add_argument("directory", type=str)
    scan_p.add_argument("--url", type=str, default=None, help="Live URL to test alongside code")
    scan_p.add_argument("--findings", type=str, default=None, help="Directory to save report")

    # psec recon <url>
    recon_p = sub.add_parser("recon", help="Recon a live target URL")
    recon_p.add_argument("url", type=str)
    recon_p.add_argument("--findings", type=str, default=None, help="Directory to save the recon report")

    return parser


def main():
    """Parse CLI arguments and dispatch to the appropriate command handler."""
    parser = build_parser()
    args = parser.parse_args()

    banner()

    match args.command:
        case "ask":
            args.prompt = " ".join(args.prompt)
            asyncio.run(cmd_ask(args))
        case "scan":
            asyncio.run(cmd_scan(args))
        case "recon":
            asyncio.run(cmd_recon(args))
        case _:
            asyncio.run(cmd_repl(args))


if __name__ == "__main__":
    main()
