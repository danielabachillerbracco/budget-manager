# Design rationale

## Separating validation, logic, storage and the menu

I split the program into layers, each in its own file: `cli.py` only talks to the user, `validation.py` checks every input where it enters the program (the menu and the CSV file), `models.py` defines a valid transaction, `services.py` does the calculations, and `storage.py` reads and writes the file. I chose this because each rule then lives in one place, and the calculations can be tested with a single `assert`, without typing into the menu or touching any file. For example, the balance test creates three transactions and checks the result directly. The trade-off is that the project has more files than a single script would need, and adding a new field (such as a note) means changing several files: the model, the validation, the CSV columns and the menu.


## Release 2: a separate pandas module (architectural choice)

For Release 2 I added one new module, `analysis.py`, instead of building the reports with the Release 1 `Transaction` and `Budget` classes. pandas works on whole columns at once, so one line checks every amount or groups every row by currency and month, and the result is already a table that can be printed or exported. The Release 1 classes still handle `add`, `list`, `report` and the menu, so nothing that worked before had to change.

To keep the rules in one place, `analysis.py` imports `VALID_KINDS` and `VALID_CATEGORIES` from `models.py` instead of repeating them. In `cli.py`, the `analyse`, `filter` and `export` commands are handled before the saved budget is loaded: they work on the file given in the command, and loading `data/transactions.csv` would only print Release 1 warnings that have nothing to do with that file.

The trade-off is that there are now two ways of checking a transaction: the Release 1 functions for one row typed by the user, and the pandas masks for a whole file. If a rule changes (for example, a new category), it is updated once in `models.py`, but a new *kind* of check must be written in both places.

## Release 2: duplicate ids and cleaning (cleaning decision)

When two rows share an id, **both** are reported as invalid and neither is used. The program cannot know which of the two is correct, and keeping only the first one would silently drop data and could change the totals without the user noticing. Reporting both, with their line numbers, lets the user decide and fix the file.

The cleaning is deliberately small and the same for every row:

- spaces around every value are removed (`" 2026-09-08"` → `2026-09-08`);
- `kind` and `category` are lower-cased (`Food` → `food`);
- `currency` is upper-cased (`eur` → `EUR`).

These changes don't alter what the value means, they only remove differences in how it was typed. Anything else that is wrong is reported, never guessed: `-5`, `2026-13-01`, `abc`, `inf` and `EURO` make the row invalid. The cleaning is done on a copy of the data, so the original file and the original table are never changed.
