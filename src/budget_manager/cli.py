import argparse
import sys
from pathlib import Path

from budget_manager.models import Budget, Transaction
from budget_manager.services import sorted_by_date, summary, total_by_category
from budget_manager.storage import DEFAULT_FILE, load, save
from budget_manager.validation import parse_amount, parse_category, parse_date, parse_kind
from budget_manager.analysis import (category_share, export_reports, filter_transactions, load_transactions, monthly_summary, overview, split_valid_invalid)


def next_id(budget: Budget) -> str:
    """Return the first free id of the form T1, T2, T3..."""
    used_ids = {t.id for t in budget.all()}
    number = len(used_ids) + 1
    while f"T{number}" in used_ids:
        number += 1
    return f"T{number}"


def add_transaction(budget: Budget) -> bool:
    """Ask the user for a new transaction and add it to the budget.

    Returns:
        True if a transaction was added, False otherwise.
    """
    try:
        date = parse_date(input("Date (YYYY-MM-DD): "))
        kind = parse_kind(input("Kind (expense/income): "))
        category = parse_category(input("Category: "))
        amount = parse_amount(input("Amount: "))
        transaction = Transaction(next_id(budget), date, kind, category, amount)
        budget.add(transaction)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return False
    print(f"Added {transaction}")
    return True


def show_list(budget: Budget) -> None:
    """Print all transactions, sorted by date."""
    for transaction in sorted_by_date(budget.all()):
        print(transaction)


def show_report(budget: Budget) -> None:
    """Print income, expenses, balance and expenses per category."""
    totals = summary(budget.all())
    print(f"Income: {totals['income']:.2f}")
    print(f"Expenses: {totals['expenses']:.2f}")
    print(f"Balance: {totals['balance']:.2f}")
    for category, total in total_by_category(budget.all()).items():
        print(f"  {category}: {total:.2f}")


def run_menu(budget: Budget) -> int:
    """Run the interactive menu until the user quits."""
    unsaved = False
    while True:
        print("\n1) Add  2) List  3) Report  4) Save  q) Quit")
        choice = input("Choose an option: ").strip()
        if choice == "1":
            if add_transaction(budget):
                unsaved = True
                print("Remember to save (option 4) before quitting.")
        elif choice == "2":
            show_list(budget)
        elif choice == "3":
            show_report(budget)
        elif choice == "4":
            save(budget.all(), DEFAULT_FILE)
            unsaved = False
            print("Saved.")
        elif choice == "q":
            if unsaved:
                answer = input("You have unsaved changes. Save before quitting? (y/n): ")
                if answer.strip().lower() == "y":
                    save(budget.all(), DEFAULT_FILE)
                    print("Saved.")
                else:
                    print("Changes discarded.")
            break
        else:
            print("Unknown option, try again.", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Describe the command-line subcommands."""
    parser = argparse.ArgumentParser(
        prog="budget-manager",
        description="Personal budget manager. Run without a command to open the menu.",
    )
    subcommands = parser.add_subparsers(dest="command")

    add = subcommands.add_parser("add", help="add a transaction and save it")
    add.add_argument("date", help="date as YYYY-MM-DD")
    add.add_argument("kind", help="expense or income")
    add.add_argument("category", help="for example food or rent")
    add.add_argument("amount", help="a number greater than 0")

    subcommands.add_parser("list", help="list all transactions")
    subcommands.add_parser("report", help="show income, expenses and balance")
    
    analyse = subcommands.add_parser("analyse", help="check a file and print all reports")
    analyse.add_argument("file", type=Path)
    filt = subcommands.add_parser("filter", help="show valid rows for a month and/or category")
    filt.add_argument("file", type=Path)
    filt.add_argument("--month", help="YYYY-MM")
    filt.add_argument("--category")
    export = subcommands.add_parser("export", help="write reports as CSV files")
    export.add_argument("file", type=Path)
    export.add_argument("--out", type=Path, default=Path("reports"))
    return parser


def run_add(budget: Budget, args: argparse.Namespace) -> int:
    """Validate the arguments, add the transaction and save immediately."""
    try:
        date = parse_date(args.date)
        kind = parse_kind(args.kind)
        category = parse_category(args.category)
        amount = parse_amount(args.amount)
        transaction = Transaction(next_id(budget), date, kind, category, amount)
        budget.add(transaction)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    save(budget.all(), DEFAULT_FILE)
    print(f"Added and saved {transaction}")
    return 0


def run_analysis(args: argparse.Namespace) -> int:
    try:
        valid, invalid = split_valid_invalid(load_transactions(args.file))
        if not invalid.empty:
            print(f"{len(invalid)} invalid rows (not used):", file=sys.stderr)
            print(invalid[["row", "id", "reason"]].to_string(index=False), file=sys.stderr)
        if valid.empty:
            print("error: no valid rows to analyse", file=sys.stderr)
            return 1
        if args.command == "analyse":
            print(overview(valid).to_string(index=False))
            print(monthly_summary(valid).to_string(index=False))
            print(category_share(valid).to_string(index=False))
        elif args.command == "filter":
            result = filter_transactions(valid, args.month, args.category)
            if result.empty:
                print("no valid transactions match this filter")
            else:
                print(result.to_string(index=False))
        elif args.command == "export":
            for path in export_reports(valid, args.out, args.file):
                print(f"wrote {path}")
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    """Run a subcommand, or the interactive menu if none is given."""
    args = build_parser().parse_args()
    if args.command in ("analyse", "filter", "export"):
        return run_analysis(args)
    transactions, errors = load(DEFAULT_FILE)
    for message in errors:
        print(f"warning: {message}", file=sys.stderr)
    budget = Budget()
    for transaction in transactions:
        budget.add(transaction)

    if args.command == "add":
        return run_add(budget, args)
    elif args.command == "list":
        show_list(budget)
        return 0
    elif args.command == "report":
        show_report(budget)
        return 0
    else:
        return run_menu(budget)


if __name__ == "__main__":
    sys.exit(main())