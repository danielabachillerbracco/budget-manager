"""pandas analysis of a transactions CSV (Release 2)."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

from budget_manager.models import VALID_CATEGORIES, VALID_KINDS

REQUIRED_COLUMNS = ["id", "date", "kind", "category", "amount", "currency"]


def load_transactions(path: Path) -> pd.DataFrame:
    """Read the CSV as text and check if can be analysed.
    
    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the CSV file does not contain the required columns.
        ValueError: If the CSV file is empty.
        ValueError: If the CSV file has a header but no data rows."""
    if not path.exists():
        raise FileNotFoundError(f"file not found: {path}")
    try:
        df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")        
    except pd.errors.EmptyDataError:
        raise ValueError(f"the file is empty: {path}")
    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        raise ValueError(f"missing columns: {', '.join(missing_columns)}")
    if df.empty:
        raise ValueError(f"the file has a header but no rows: {path}")
    return df