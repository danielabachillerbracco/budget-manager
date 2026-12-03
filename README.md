# Personal Budget Manager
A small money diary used in the terminal.

- **Release 1:** add, list and report your own transactions, with an interactive menu or one command at a time.
- **Release 2:** analyse any transactions CSV with pandas: check every row, report invalid rows with a reason, build reports per currency (overview, monthly summary, expense ranking with category %), filter rows and export the reports as CSV.

## Setup
Requirements: Python 3.12+ and [uv](https://docs.astral.sh/uv/).
```bash
cd budget-manager
uv sync
```
`uv sync` also installs pandas and numpy, used by Release 2.

## Run

Interactive menu (Release 1 features):
```bash
uv run budget-manager
```

Or one command at a time (each `add` is saved immediately):
```bash
uv run budget-manager add 2026-09-03 expense food 18.50
uv run budget-manager list
uv run budget-manager report
uv run budget-manager --help
```

Run it from inside the `budget-manager` folder: transactions are saved to `data/transactions.csv`.
In the menu, changes are only written to disk with option 4; quitting with unsaved changes asks whether to save first.

The Release 2 analysis features are available as commands only (see "Release 2: analysis with pandas" below).


## Example: adding a transaction
```text
$ uv run budget-manager

1) Add  2) List  3) Report  4) Save  q) Quit
Choose an option: 1
Date (YYYY-MM-DD): 2026-09-03
Kind (expense/income): expense
Category: food
Amount: 18.50
Added Transaction(T1, 2026-09-03, expense, food, 18.5, EUR)

Choose an option: 3
Income: 0.00
Expenses: 18.50
Balance: -18.50
  food: 18.50

Choose an option: 4
Saved.

Choose an option: q
```

If an input is invalid, the program explains why and goes back to the menu:

```text
Date (YYYY-MM-DD): 04/09/2026
error: date must be in ISO format, got 04/09/2026
```

## How the code is organised
Each file has one responsibility:

| File | Responsibility |
| --- | --- |
| `cli.py` | User interface: an interactive menu and the `add` / `list` / `report` / `analyse` / `filter` / `export` subcommands (argparse). No calculations, no file access. |
| `validation.py` | Turns raw text into clean values (amount, date, kind, category) or raises a clear `ValueError`. Also checks CSV rows. |
| `models.py` | `Transaction` (refuses invalid data when created) and `Budget` (holds transactions, refuses duplicate IDs). Also defines the allowed kinds and categories. |
| `services.py` | Business logic: balance, totals, totals per category, filters, sorting. Pure functions, no input or output. |
| `storage.py` | Saves to and loads from the CSV file. |
| `analysis.py` | Release 2: loads a CSV with pandas, splits valid and invalid rows, builds the reports per currency, filters and exports. |
| `tests/test_budget.py` | Automatic tests for the Release 1 rules. |
| `tests/test_analysis.py` | Automatic tests for the Release 2 analysis. |

## File contract

| | |
| --- | --- |
| Path | `data/transactions.csv` |
| Format | CSV with a header row |
| Encoding | UTF-8 |
| Columns | `id, date, kind, category, amount, currency` |
| Error policy | Invalid rows are skipped and reported with their row number (e.g. `Row 3: amount must be >0, got -5.0`); valid rows still load. |

Saving writes to a temporary file first and then replaces the real file, so a crash during saving can't leave a half-written file.

## Sample data

`data/sample_transactions.csv` contains valid rows and rows that break each rule on purpose. To try it:

```bash
cp data/sample_transactions.csv data/transactions.csv
uv run budget-manager
```
Note: this replaces `data/transactions.csv`; don't run it if you have real data you want to keep.


| Row | Problem | Expected |
| --- | --- | --- |
| 2–4, 10 | valid (row 10 has spaces and a capital) | loaded |
| 5 | negative amount | `warning: Row 5: amount must be >0, got -10.0`|
| 6 | date not in ISO format | `warning: Row 6: date must be in ISO format, got 04/09/2026`|
| 7 | unknown category | `warning: Row 7: category must be one of: ['food', 'medicines', 'rent', 'salary', 'transport'], got pizza` |
| 8 | missing amount | `warning: Row 8: missing amount`|
| 9 | duplicate id | `warning: Row 9: duplicate T3` |
| 11 | currency not 3 letters | `warning: Row 11: currency must be a 3 letter code, got EURO` |

## Release 2: analysis with pandas

The analysis commands work on any transactions CSV with the six columns above. They never change the file they read.

```bash
uv run budget-manager analyse data/sample_valid.csv
uv run budget-manager filter data/sample_valid.csv --month 2026-10 --category food
uv run budget-manager export data/sample_valid.csv
uv run budget-manager export data/sample_valid.csv --out my_reports
```

| Command | What it does |
| --- | --- |
| `analyse FILE` | Prints the overview, the monthly summary and the expense ranking with category %. |
| `filter FILE [--month YYYY-MM] [--category NAME]` | Prints the valid rows of one month, one category, or both. |
| `export FILE [--out FOLDER]` | Writes `monthly_summary.csv` and `expenses_ranking.csv` into `reports/` (or into `FOLDER`). |

Invalid rows are always listed first (on stderr) with their line number and reason, and are not used in any report. If no row is valid, the command stops with an error.
A file that can't be read as a table (for example a row with an extra comma, like `1,000.00`) stops with a clear error instead of being analysed.

### Rules

- **Currencies are never mixed.** Every total is computed per currency; EUR and USD are never added together.
- **Category % = that category's expenses ÷ the total expenses of the same currency × 100**, rounded to one decimal. If a currency has no expenses, its % is `N/A` (shown as a `(none)` row).
- **Balance = income − expenses.**
- **Months** are year-months (`2026-09`) taken from each row's date.
- **Invalid rows** are reported with their line number (the header is line 1) and every reason they failed. They are never corrected or deleted in the file.
- **Duplicate ids:** if two rows share an id, both are invalid.
- **Cleaning:** spaces around values are removed, `kind` and `category` are lower-cased and `currency` is upper-cased. Nothing else is changed.
- **Export never overwrites the input file:** if an output path is the input file, the export stops before writing anything.

### Sample data for Release 2

| File | Content |
| --- | --- |
| `data/sample_valid.csv` | 24 valid rows: September and October 2026, EUR and USD, income and all five categories. |
| `data/sample_invalid.csv` | 10 rows, all invalid: duplicate id, impossible date, negative amount, unknown category, unknown kind, text amount, `inf`, `EURO`, missing id. |

### Example output

```text
$ uv run budget-manager analyse data/sample_valid.csv
currency  transactions  income  expenses  balance
     EUR            18  3200.0   1787.65  1412.35
     USD             6   600.0     82.00   518.00
currency   month  income  expenses  balance
     EUR 2026-09  1700.0    877.90   822.10
     EUR 2026-10  1500.0    909.75   590.25
     USD 2026-09   300.0     35.00   265.00
     USD 2026-10   300.0     47.00   253.00
currency  category  total_expenses share_pct
     EUR      rent         1400.00      78.3
     EUR      food          298.25      16.7
     EUR transport           65.00       3.6
     EUR medicines           24.40       1.4
     USD      food           60.00      73.2
     USD medicines           12.00      14.6
     USD transport           10.00      12.2
```

```text
$ uv run budget-manager filter data/sample_valid.csv --month 2026-10 --category food
 id       date    kind category  amount currency
T12 2026-10-04 expense     food   61.75      EUR
T14 2026-10-10 expense     food   27.40      EUR
T16 2026-10-18 expense     food   33.10      EUR
T18 2026-10-28 expense     food   40.00      EUR
T22 2026-10-09 expense     food   35.00      USD
```

```text
$ uv run budget-manager analyse data/sample_invalid.csv
10 invalid rows (not used):
 row id                                                           reason
   2 T1                                                     duplicate id
   3 T2                                          date must be YYYY-MM-DD
   4 T3                    amount must be a finite number greater than 0
   5 T4 category must be one of food, medicines, rent, salary, transport
   6 T1                                                     duplicate id
   7 T6                              kind must be one of expense, income
   8 T7                    amount must be a finite number greater than 0
   9 T8                    amount must be a finite number greater than 0
  10 T9                                 currency must be a 3-letter code
  11                                                          missing id
error: no valid rows to analyse
```

```text
$ uv run budget-manager export data/sample_valid.csv
wrote reports/monthly_summary.csv
wrote reports/expenses_ranking.csv
```

### Exported reports

The exported reports for `data/sample_valid.csv` are committed in `reports/`:

| File | Columns |
| --- | --- |
| `reports/monthly_summary.csv` | `currency, month, income, expenses, balance` |
| `reports/expenses_ranking.csv` | `currency, category, total_expenses, share_pct` |

### Interpretation of the sample results

- Rent is by far the largest EUR expense: 1400.00 of 1787.65, i.e. **78.3%** of all EUR expenses.
- The EUR balance fell from **822.10** in September to **590.25** in October (−231.85): September had 200.00 of extra income, and October's expenses were 31.85 higher.
- **Limitation:** the sample covers only two invented months, so these numbers show how the reports work; they are not real spending trends.

## Tests
```bash
uv run pytest -v
```
Output:
```text
collected 11 items

tests/test_analysis.py::test_overview_per_currency PASSED [  9%]
tests/test_analysis.py::test_filter_by_month_and_category PASSED [ 18%]
tests/test_analysis.py::test_share_is_na_when_a_currency_has_no_expenses PASSED [ 27%]
tests/test_analysis.py::test_invalid_rows_are_reported PASSED [ 36%]
tests/test_analysis.py::test_export_then_read_back PASSED [ 45%]
tests/test_analysis.py::test_missing_file_has_a_clear_message PASSED [ 54%]
tests/test_budget.py::test_balance_of_one_income_two_expenses PASSED [ 63%]
tests/test_budget.py::test_zero_amount_is_rejected PASSED [ 72%]
tests/test_budget.py::test_broken_row_is_reported_and_good_rows_load PASSED [ 81%]
tests/test_budget.py::test_non_finite_amounts_are_rejected PASSED [ 90%]
tests/test_budget.py::test_save_then_load_gives_same_transactions PASSED [100%]

============================== 11 passed ==============================
```

The six Release 2 tests check:

| Test | Kind | What it checks |
| --- | --- | --- |
| `test_overview_per_currency` | normal summary | counts, income, expenses and balance per currency (including a negative balance) |
| `test_filter_by_month_and_category` | filter | month and category together keep only the matching row |
| `test_share_is_na_when_a_currency_has_no_expenses` | boundary | a currency with no expenses gets `N/A` instead of a division by zero |
| `test_invalid_rows_are_reported` | invalid data | duplicate ids, a bad date and a `nan` amount are reported with line and reason |
| `test_export_then_read_back` | export / read-back | the exported monthly summary has the right columns and values when read back |
| `test_missing_file_has_a_clear_message` | error | a missing file gives `file not found` |

## Known limitations
- One wrong answer while adding cancels that transaction; the user starts again from the menu (no retries).
- Categories are a fixed list: rent, food, transport, salary, medicines.
- Dates must be written as `YYYY-MM-DD`.
- Release 1 stores amounts in one currency (EUR by default). Release 2 reports several currencies separately, but there is no currency conversion, so totals across currencies are not possible.
- Transactions can't be edited or deleted yet.
- The program must be run from the `budget-manager` folder (the data path is relative).
- The analysis features are commands only; they are not in the interactive menu.
- The sample data is invented and covers only two months.

## Submitted version
Commit ID: `a5def49` (tag `practice-2`)
