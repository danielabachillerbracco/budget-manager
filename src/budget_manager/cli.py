import sys

from budget_manager.models import Budget, Transaction
from budget_manager.services import sorted_by_date, summary, total_by_category
from budget_manager.storage import DEFAULT_FILE, load, save
from budget_manager.validation import parse_amount, parse_category, parse_date, parse_kind


def add_transaction(budget: Budget) -> bool:
    """Ask the user for a new transaction and add it to the budget.

    Returns:
        True if a transaction was added, False otherwise.
    """
    used_ids = {t.id for t in budget.all()}
    number = len(used_ids) + 1
    while f"T{number}" in used_ids:
        number += 1
    new_id = f"T{number}"
    try:
        date = parse_date(input("Date (YYYY-MM-DD): "))
        kind = parse_kind(input("Kind (expense/income): "))
        category = parse_category(input("Category: "))
        amount = parse_amount(input("Amount: "))
        transaction = Transaction(new_id, date, kind, category, amount)
        budget.add(transaction)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return False
    print(f"Added {transaction}")
    return True


def show_report(budget: Budget) -> None:
    """Print income, expenses, balance and expenses per category."""
    totals = summary(budget.all())
    print(f"Income: {totals['income']:.2f}")
    print(f"Expenses: {totals['expenses']:.2f}")
    print(f"Balance: {totals['balance']:.2f}")
    for category, total in total_by_category(budget.all()).items():
        print(f"  {category}: {total:.2f}")


def main() -> int:
    """Run the interactive menu."""
    transactions, errors = load(DEFAULT_FILE)
    for message in errors:
        print(f"warning: {message}", file=sys.stderr)
    budget = Budget()
    for transaction in transactions:
        budget.add(transaction)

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


if __name__ == "__main__":
    sys.exit(main())