"""pandas analysis of a transactions CSV (Release 2)."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

from budget_manager.models import VALID_CATEGORIES, VALID_KINDS

REQUIRED_COLUMNS = ["id", "date", "kind", "category", "amount", "currency"]


def load_transactions(path: Path) -> pd.DataFrame:
    """Read the CSV as text and check it can be analysed.
    
    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the CSV file does not contain the required columns.
        ValueError: If the CSV file is empty.
        ValueError: If the CSV file has a header but no data rows."""
    if not path.is_file():
        raise FileNotFoundError(f"file not found: {path}")
    try:
        df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")    
    except pd.errors.EmptyDataError:
        raise ValueError(f"the file is empty: {path}")
    except pd.errors.ParserError as e:
        raise ValueError(f"a row has more values than the header (check for an extra comma): {str(e).strip()}")
    if not isinstance(df.index, pd.RangeIndex):
        raise ValueError("a row has more values than the header (check for an extra comma)")
    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        raise ValueError(f"missing columns: {', '.join(missing_columns)}")
    if df.empty:
        raise ValueError(f"the file has a header but no rows: {path}")
    return df


def split_valid_invalid(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (valid rows with proper types, invalid rows with a reason).
    
    The original table is never changed, we work on a copy.
    """
    df = raw.copy()
    df["row"] = df.index + 2 # Add a row number for reporting
    df["reason"] = ""
    
    def flag(mask: pd.Series, message: str) -> None:
        df.loc[mask, "reason"] = df.loc[mask, "reason"] + message + "; "
        
    ids = df["id"].str.strip()
    flag(ids == "", "missing id")
    
    date_text = df["date"].str.strip()
    dates = pd.to_datetime(date_text, format="%Y-%m-%d", errors="coerce")
    flag(dates.isna() | ~date_text.str.fullmatch(r"\d{4}-\d{2}-\d{2}"), "date must be YYYY-MM-DD")
    
    kinds = df["kind"].str.strip().str.lower()
    flag(~kinds.isin(VALID_KINDS), f"kind must be one of {', '.join(sorted(VALID_KINDS))}")
        
    categories = df["category"].str.strip().str.lower()
    flag(~categories.isin(VALID_CATEGORIES), f"category must be one of {', '.join(sorted(VALID_CATEGORIES))}")
        
    amounts = pd.to_numeric(df["amount"].str.strip(), errors="coerce")
    bad_amount = amounts.isna() | ~np.isfinite(amounts) | (amounts <= 0)
    flag(bad_amount, "amount must be a finite number greater than 0")
    
    currencies = df["currency"].str.strip().str.upper()
    flag(~currencies.str.fullmatch(r"[A-Z]{3}"), "currency must be a 3-letter code")
    
    duplicated = ids.duplicated(keep=False) & (ids != "")
    flag(duplicated, "duplicate id")
    
    is_invalid = df["reason"] != ""
    invalid = df.loc[is_invalid, ["row"] + REQUIRED_COLUMNS + ["reason"]].copy()
    invalid["reason"] = invalid["reason"].str.removesuffix("; ")
    
    valid = pd.DataFrame({
        "id": ids, "date": dates, "kind": kinds, "category": categories, "amount": amounts, "currency": currencies
    }).loc[~is_invalid].reset_index(drop=True)
    return valid, invalid.reset_index(drop=True)


def overview(valid: pd.DataFrame) -> pd.DataFrame:
    """One row per currency: number of transactions, income, expenses, balance."""
    totals = valid.pivot_table(index="currency", columns="kind", values="amount", aggfunc="sum", fill_value=0)
    totals = totals.reindex(columns=["income", "expense"], fill_value=0)
    result = pd.DataFrame({
        "transactions": valid.groupby("currency").size(),
        "income": totals["income"],
        "expenses": totals["expense"],
    })
    result["balance"] = result["income"] - result["expenses"]
    return result.round(2).reset_index()


def monthly_summary(valid: pd.DataFrame) -> pd.DataFrame:
    """One row per currency and year-month: currency, month, income, expenses, balance."""
    data = valid.assign(month=valid["date"].dt.to_period("M").astype(str))
    table = data.pivot_table(index=["currency", "month"], columns ="kind", values="amount", aggfunc="sum", fill_value=0)
    table = table.reindex(columns=["income", "expense"], fill_value=0)
    table = table.rename(columns={"expense": "expenses"})
    table["balance"] = table["income"] - table["expenses"]
    table.columns.name = None
    return table.round(2).reset_index()


def expenses_ranking(valid: pd.DataFrame) -> pd.DataFrame:
    """Total expenses per category, highest first, separately for each currency."""
    expenses = valid.loc[valid["kind"] == "expense"]
    ranking = (expenses.groupby(["currency", "category"], as_index=False).agg(total_expenses=("amount", "sum")))
    ranking["total_expenses"] = ranking["total_expenses"].round(2)
    return ranking.sort_values(["currency", "total_expenses"], ascending=[True, False], ignore_index=True)


def category_share(valid: pd.DataFrame) -> pd.DataFrame:
    """Add each category's share of its currency's total expenses (N/A if that total is 0)."""
    ranking = expenses_ranking(valid)
    no_expenses = sorted(set(valid["currency"]) - set(ranking["currency"]))
    if no_expenses:
        empty_rows = pd.DataFrame({"currency": no_expenses, "category": "(none)", "total_expenses": 0.0})
        ranking = pd.concat([ranking, empty_rows], ignore_index=True)
    denominator = ranking.groupby("currency")["total_expenses"].transform("sum")
    share = (100 * ranking["total_expenses"] / denominator).round(1).astype(str)    
    ranking["share_pct"] =share.where(denominator > 0, "N/A")    
    return ranking


def filter_transactions(valid: pd.DataFrame, month: str | None = None, category: str | None = None) -> pd.DataFrame:
    """Keep only the rows of one year-month and/or one category."""
    if month is not None and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise ValueError(f"month must be YYYY-MM, got {month}")
    mask = pd.Series(True, index=valid.index)
    if month is not None:
        mask &= valid["date"].dt.to_period("M").astype(str) == month
    if category is not None:
        mask &= valid["category"] == category.strip().lower()
    return valid.loc[mask].reset_index(drop=True)


def export_reports(valid: pd.DataFrame, out_dir: Path, source: Path) -> list[Path]:
    """Write the monthly summary and the expenses ranking as CSV. Never overwrite the input."""
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = {
        out_dir / "monthly_summary.csv": monthly_summary(valid),
        out_dir / "expenses_ranking.csv": category_share(valid),
    }
    for path in targets:
        if path.resolve() == source.resolve():
            raise ValueError(f"refusing to overwrite the input file: {source}")
    for path, table in targets.items():
        table.to_csv(path, index=False, encoding="utf-8")
    return list(targets)

