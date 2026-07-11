import json

from tools import (
    compute_ratios,
    publish_memo,
    read_financials,
    read_filing,
    read_news,
)


def test_read_filing_returns_snapshot_for_known_ticker():
    result = read_filing("COST")
    assert "Costco" in result


def test_read_filing_returns_error_for_unknown_ticker():
    result = read_filing("ZZZZ")
    assert "No snapshot for ticker 'ZZZZ'" in result
    assert "COST" in result
    assert "NVDA" in result


def test_read_news_returns_snapshot_for_known_ticker():
    result = read_news("NVDA")
    assert "AI" in result


def test_read_news_returns_error_for_unknown_ticker():
    result = read_news("ZZZZ")
    assert "No snapshot for ticker 'ZZZZ'" in result


def test_read_financials_returns_valid_json_for_known_ticker():
    result = read_financials("COST")
    data = json.loads(result)
    assert data["revenue_usd_millions"] == 254453


def test_read_financials_returns_error_for_unknown_ticker():
    result = read_financials("ZZZZ")
    assert "No snapshot for ticker 'ZZZZ'" in result


def test_compute_ratios_computes_expected_values():
    financials = json.dumps(
        {
            "revenue_usd_millions": 110,
            "prior_year_revenue_usd_millions": 100,
            "net_income_usd_millions": 11,
            "total_debt_usd_millions": 20,
            "total_equity_usd_millions": 40,
        }
    )

    result = json.loads(compute_ratios(financials))

    assert result["revenue_growth_pct"] == 10.0
    assert result["net_margin_pct"] == 10.0
    assert result["debt_to_equity"] == 0.5


def test_publish_memo_writes_file_and_returns_confirmation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    result = publish_memo("cost", "# Memo\n\nDemo output for illustration only — not investment advice.")

    memo_path = tmp_path / "memo" / "COST.md"
    assert memo_path.exists()
    assert "Demo output for illustration only" in memo_path.read_text()
    assert "COST.md" in result
