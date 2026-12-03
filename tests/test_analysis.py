from pathlib import Path

import pandas as pd
import pytest

from budget_manager.analysis import (export_reports, filter_transactions, load_transactions, monthly_summary, overview, category_share, split_valid_invalid)

HEADER = "id,date,kind,category,amount,currency\n"

def make_valid(tmp_path: Path, rows: str) -> pd.DataFrame:
    path = tmp_path / "transactions.csv"
    path.write_text(HEADER + rows, encoding="utf-8")
    valid, invalid = split_valid_invalid(load_transactions(path))
    assert invalid.empty
    return valid

# 1. Normal summary
def test_overview_per_currency(tmp_path):
    valid = make_valid(tmp_path,
        "T1, 2026-09-01, income, salary, 1000.00, EUR\n"
        "T2, 2026-09-02, expense, rent, 700.00, EUR\n"
        "T3, 2026-09-03, expense, food, 50.00, USD\n")
    result = overview(valid)
    assert result["currency"].tolist() == ["EUR", "USD"]
    assert result["transactions"].tolist() == [2, 1]
    assert result["income"].tolist() == [1000.0, 0.0]
    assert result["expenses"].tolist() == [700.0, 50.0]
    assert result["balance"].tolist() == [300.0, -50.0] 
    

# 2. Filter
def test_filter_by_month_and_category(tmp_path):
    valid = make_valid(tmp_path,
        "T1, 2026-09-01, expense, food, 10.00, EUR\n"
        "T2, 2026-10-01, expense, food, 20.00, EUR\n"
        "T3, 2026-10-02, expense, rent, 700.00, EUR\n")
    result = filter_transactions(valid, month="2026-10", category="food")
    assert result["id"].tolist() == ["T2"]


# 3. Boundary: a currency with no expenses should still appear in the category share report with "N/A, not a division by zero.
def test_share_is_na_when_a_currency_has_no_expenses(tmp_path):
    valid = make_valid(tmp_path,
        "T1, 2026-09-01, expense, rent, 30.00, EUR\n"
        "T2, 2026-09-02, expense, food, 10.00, EUR\n"
        "T3, 2026-09-03, income, salary, 300.00, USD\n")
    result = category_share(valid)
    assert result["share_pct"].tolist() == ["75.0", "25.0", "N/A"]


# 4. Invalid data: each bad row is reported with its reason
def test_invalid_rows_are_reported(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text(HEADER +
        "T1,2026-09-01,expense,food,10.00,EUR\n"
        "T1,2026-09-02,expense,food,20.00,EUR\n"
        "T3,2026-13-01,expense,food,5.00,EUR\n"
        "T4,2026-09-04,expense,food,nan,EUR\n", encoding="utf-8")
    valid, invalid = split_valid_invalid(load_transactions(path))
    assert valid.empty
    assert invalid["row"].tolist() == [2, 3, 4, 5]
    assert invalid["reason"].tolist() == [
        "duplicate id", "duplicate id",
        "date must be YYYY-MM-DD", "amount must be a finite number greater than 0"]


# 5. Export and read back
def test_export_then_read_back(tmp_path):
    valid = make_valid(tmp_path,
        "T1,2026-09-01,income,salary,100.00,EUR\n"
        "T2,2026-10-01,expense,food,40.00,EUR\n")
    paths = export_reports(valid, tmp_path / "reports", tmp_path / "transactions.csv")
    monthly = pd.read_csv(paths[0])
    assert monthly.columns.tolist() == ["currency", "month", "income", "expenses", "balance"]
    assert monthly["month"].tolist() == ["2026-09", "2026-10"]
    assert monthly["balance"].tolist() == [100.0, -40.0]


def test_missing_file_has_a_clear_message(tmp_path):
    with pytest.raises(FileNotFoundError, match="file not found"):
        load_transactions(tmp_path / "nope.csv")
    
