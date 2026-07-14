"""Filesystem locations for the demo's static data and persistent memory."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
SNAPSHOT_DIR = REPO_ROOT / "data" / "snapshots"
AVAILABLE_TICKERS = ["COST", "NVDA"]
MEMORY_PATH = REPO_ROOT / "memory" / "AGENTS.md"


def snapshot_path(ticker: str, filename: str) -> Path:
    return SNAPSHOT_DIR / ticker.upper() / filename


def missing_ticker_message(ticker: str) -> str:
    available = ", ".join(AVAILABLE_TICKERS)
    return f"No snapshot for ticker '{ticker}'. Available tickers: {available}"
