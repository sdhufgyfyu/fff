# AGENTS.md

## Cursor Cloud specific instructions

This is a Python CLI inventory management app (SQLAlchemy + SQLite). There is no web server, no frontend, and no external database.

### Running the app

```bash
python3 main.py item list        # list inventory
python3 main.py item add --name "Widget" --qty 10 --cat Tools
python3 main.py item view <id>
python3 main.py loan lend <id> --borrower "Name" --due_date YYYY-MM-DD
python3 main.py loan list_lent
python3 main.py loan overdue
python3 main.py loan return <record_id>
python3 main.py item consume <id> --quantity <n>
```

### Running tests

There is no formal test framework. The inline tests in `app/crud.py` serve as the test suite:

```bash
python3 -m app.crud
```

This runs CRUD + lending + consumable tests with assertions and cleans up after itself.

### Lint

No linter is configured in the repo.

### Key caveats

- The SQLite database file is `database/inventory.db`. The CRUD test suite deletes all data before running, so avoid running tests against a database with important data.
- `handle_list_items` in `main.py` has a known bug: the `return` on line 53 is inside the `with` block but always executes, so the item-printing code below it is unreachable. This is a pre-existing issue in the repo.
- The app must be run from the repository root (`/workspace`) so the relative SQLite path resolves correctly.
