# output.py
from config import MODEL, APP_NAME

# ANSI color codes
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"
CYAN = "\033[36m"
GRAY = "\033[90m"


def banner():
    print(f"""
{GREEN}{BOLD}
  ██████╗ ███████╗███████╗ ██████╗
  ██╔══██╗██╔════╝██╔════╝██╔════╝
  ██████╔╝███████╗█████╗  ██║
  ██╔═══╝ ╚════██║██╔══╝  ██║
  ██║     ███████║███████╗╚██████╗
  ╚═╝     ╚══════╝╚══════╝ ╚═════╝{RESET}
  {DIM}Parrot Security — AI Security Agent{RESET}
  {DIM}Model: {MODEL} │ Mode: max │ Thinking: extended{RESET}
  {YELLOW}⚠ Autonomous mode: the agent can run shell commands, install tools, and read/write files without confirmation.{RESET}
  {YELLOW}  Only run psec against targets you own or are authorized to test.{RESET}
""")


def info(msg):
    print(f"{CYAN}{msg}{RESET}")


def success(msg):
    print(f"{GREEN}{BOLD}{msg}{RESET}")


def warn(msg):
    print(f"{YELLOW}{msg}{RESET}")


def error(msg):
    print(f"{RED}{msg}{RESET}", flush=True)


def dim(msg):
    print(f"{DIM}{msg}{RESET}")


def tool_call(name, preview=""):
    short = preview[:100] if preview else ""
    print(f"\n{CYAN}⚡ {name}{RESET} {DIM}{short}{RESET}")