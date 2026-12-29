# FinTrackr: Personal finances and budgeting app

Users provide csvs of transactions (e.g. downloaded credit card statements from your bank), and, optionally, balances for accounts.

FinTrackr will then classify each transaction (expense or income) by category (groceries, eating out, etc) and whether the expense is recurring, and on what frequency. Initially classification will be manual, but v2 will use an ML model (classical and/or local LLM).

Security: the database and model training and inference run locally.

## Example usage

Currently the only interface is running scripts in a terminal. 

Dates are always assumed to be in format `%m/%d/%Y`, as in `10/3/2026`.

If your transcation csvs have headers, specify in the config file how the posted date, amount, and transaction description are represented in the header, under the `input_files` section. Multiple possibilities are allowed
(e.g., "Post Date" and "Date" can both be listed as options under `date_header`.) See below for details.

### Add accounts

Balances and transactions are logged for particular accounts (e.g., "primary credit card", "primary savings").

To add an account, in the terminal, run:
```
python ./src/fintrackr/add_account.py <account_name> <username> [<server IP>]
```

where:
- `<account_name>` is the name of the account to add (case-insensitive - you can't have two accounts of the same name but different case)
- `<username>` to connect to the db (see below for how to set up)
- optional: `<server IP>`, if the db to connect to is not on the machine you're running the command on

You'll be prompted for the password associated with `<username>`.

### Log transactions in the db

To log a list of transactions (amounts on dates, with text description provided by bank) into the db from a csv:

in the terminal, run

``` 
python ./src/fintrackr/load_transactions.py <account_name> <filepath> <username> [<server IP>]
```

where:
- `<account_name>` is the name of an account in the db which had these transactions. 

- `<filepath>` is the full path to a csv with columns representing date, transactions amounts, and description.
Since this csv is determined by the bank, we tolerate multiple formats (see below).

- `<username>` to connect to the db

- optional: `<server IP>`, if the db to connect to is not on the machine you're running the command on

You'll be prompted for the password associated with `<username>`.

If your bank's csv has a header, specify the headers for columns represented posted date, amount, and description
in the config. If you have data from multiple banks with different formats, you can provide a list of options for each
column.

If your bank's csv has no header, Fintrackr will try to infer the correct columns based on types. In this case, there
shouldn't be multiple columns of dates with no header explaining them, or multiple text columns. The exception is '*' - 
some banks have columns whose values are '*', which we ignore.

Examples of supported transaction csv formats:

With a header: config here should include `posted_date: ['DATE']`, `amount: ['AMOUNT']`, `description: ['DESCRIPTION']`:
```
DATE,DESCRIPTION,AMOUNT,CHECK#,STATUS
07/19/2026,Chevron,-50.00,,Posted
```

Another header example: config would include `posted_date: ['Post Date']`, `amount: ['Amount']`, `description: ['Description']`:
```
Transaction Date,Post Date,Description,Category,Type,Amount,Memo
03/10/2026,03/12/2026,Local Coffee Bar,Food & Drink,Sale,-3.50,
```

No header (config section irrelevant):
```
09/10/2025,-26.57,*,,Safeway
08/21/2025,-100.00,*,128,CHECK # 128
```

Duplicates (ie identical (`posted_date`, `amount`, `description`) in one row as another row) are allowed for an account (e.g., two bus fares on the same day).
The db will add identical rows if the new file has more than are alrady in the db. This means you can download overlapping data from your bank to ensure
you get all of it, without worrying about whether you've double-counted anything. Rows in an input file that are already in the db will be skipped and logged.

However, the same input file (identified via filepath or file contents) cannot be re-uploaded to the same account (zero rows added and no metadata row entered).

Transactions are signed, meaning if you have a debited transaction
in one account that matches a credited transaction on the same OR another account (e.g. a credit card paid out of a checking account, or a refund), these are considered
different transactions.

### Log balances in the db

To log a list of account balances (amounts on dates) into the db from a csv:

in the terminal, run

``` 
python ./src/fintrackr/load_balances.py <account_name> <filepath> <username> [<server IP>]
```

where:
- `<account_name>` is the name of an account in the db which had these balances. 

- `<filepath>` is the full path to a csv with columns representing date and amount. 

- `<username>` to connect to the db

- optional: `<server IP>`, if the db to connect to is not on the machine you're running the command on

You'll be prompted for the password associated with `<username>`.

Since these are user-generated (not from a bank), we insist they have a header with columns `balance_date` 
and `amount` (case insensitive). We also don't allow duplicates - if there are any duplicate entries with existing ones
in the database (or duplicates in the file itself), the whole load is blocked.
Balances are considered for end of day - so one row per date allowed (anything
more is considerd a duplicate.)

### Plot account balances

In the terminal, run

``` 
python ./src/fintrackr/plot_accnt_balances.py <account_name> <start_date> <end_date> <username> [<server IP>]
```

where:
- `<account_name>` is the name of an account in the db for which transactions (and, optionally, balances)

- Account balances will be plotted between `<start_date>` and `<end_date>`. Balances logged in the db will be plotted,
as well as balances calculated as a result of all logged transactions on that account, between the specified dates.

- `<username>` to connect to the db

- optional: `<server IP>`, if the db to connect to is not on the machine you're running the command on

You'll be prompted for the password associated with `<username>`.

### Categorize transactions

Transactions can be associated with a category (e.g., `groceries`, `house upkeep`). Categories are associated with a particular categorization scheme, which is associated with the user who creates it. Each transaction can be assigned to only one category per categorization scheme; but can be assigned to two categories from different schemes. (So two users can have different categories for the same transaction, or the same user can have two categorization schemes.) Categories are cross-account (transactions from multiple accounts can have the same category.)

Add a new categorization scheme:
```
python ./src/fintrackr/add_categorization.py <categorization_name> <username> [<server IP>]
```
where:
- `<categorization_name>` is the name of the categorization scheme to add. If it already exists, the script will abort without adding anything.

- `<username>` to connect to the db

- optional: `<server IP>`, if the db to connect to is not on the machine you're running the command on

You'll be prompted for the password associated with `<username>`.

Add a category to an existing scheme:
```
python ./src/fintrackr/add_category.py --cat-scheme-name=<categorization_name> --category-name=<category_name> --user=<username> [--freq=<frequency>] [--other=<other>] [--host=<server IP>]
```

where:

- `<cat-scheme-name>` is the name of the categorization scheme that this category belongs to. The categorization must already exist in the db.

- `<category-name>`: name for this category (e.g. "food")

- `<username>` to connect to the db

- optional: `<frequency>`: frequency of transactions in this category. Must be of type `recurrance` defined at the top of the schema file (`{monthly, annual, irregular}`. A default value of `irregular` will be assigned if no value is passed.)

- optional: `<other>`: any other label you want to assign to this category, so categories can be grouped for downstream analysis. E.g., "discretionary" (vs essential) expenses.

- optional: `<server IP>`, if the db to connect to is not on the machine you're running the command on

You'll be prompted for the password associated with `<username>`.

Categorize transactions: Can be done manually, via classical ML model or via small local LLM.
```
python ./src/fintrackr/categorize.py --cat-scheme-name=<categorization_name> --user=<username> [--model=<model>] [--save-path=<path to save csv of unlabeled>] [--save-path=<path to csv of manual labels>] [--host=<server IP>]
```

where:
- `cat-scheme-name` is name of the categorization scheme to add categories under
- `user` to connect to the db
- `model`: optional, how to categorize (manual, ML, LLM). Ignored if `results` is also passed
- `save-path`: optional, path to save a csv for manual categorization. Will not overwrite if file exists already. Only used if `model` is 'manual' and `results-path` is not passed.
- `results-path`: optional, path to a csv of manual categorizations
- optional: `<server IP>`, if the db to connect to is not on the machine you're running the command on

You'll be prompted for the password associated with `<username>`.

### Display a report of average monthly expenses over a date range

In the terminal, run

``` 
python ./src/fintrackr/display_budget.py --user=<username> --categorization=<categorization scheme name> --start-date=<start_date> [--end-date=<end_date>] [<server IP>]
```

where:
- `<username>` to connect to the db

- `<categorization scheme name>`: Which categorization scheme to use to group expenses into categories that are then displayed as monthly averages

- Monthly averages will be plotted between `<start_date>` and `<end_date>` (if provided), or today's date. 

- optional: `<server IP>`, if the db to connect to is not on the machine you're running the command on

You'll be prompted for the password associated with `<username>`.


## Getting started

Configure db name, admin name, input file headers, etc in `src/fintrackr/config.yml`.

### Set up database

On the machine that will host the database: Install PostgreSQL. If you install with Homebrew on a Mac, the default connection is `trust`, which we don't want. Open the file: `/opt/homebrew/var/postgresql@17/pg_hba.conf`, and replace the 6 lines that end in "trust" with:
```
local   all   all                  peer
host    all   all   127.0.0.1/32   scram-sha-256
host    all   all   ::1/128        scram-sha-256
```
Save the file and restart Postgres (`brew services restart postgresql@17`).

Run (on the machine hosting the db):

```
python ./src/fintrackr/init_db.py
```
You will be prompted to create (and confirm) an admin password (for the admin account named in the config file).

A bunch of `CREATE` statements should print. This creates the Fintrackr database with owner name `fintrackr_admin` and the login password for `fintrackr_admin` that you specify. `fintrackr_admin` can create the database and create users. Admin name and db name are specified in the `config.yml` file.

Add new users with: (again, run on the machine with the db)

```
python ./src/fintrackr/add_user.py <new user name>
```
You will be prompted to create (and confirm) the new user password, and for the password for the admin account named in the config file.

Users are associated with data they add to the database. They can modify all tables but can't create users/roles; therefore the db owner's password must be entered so the admin can create the new user.

### Running FinTrackr

If you're on a machine that connects to a server hosting the db (but doesn't host the db itself), you don't need to install PostgreSQL. To use `psql` directly, optionally install just the command-line tools:
- Mac: `brew install libpq`, then add its tools to your PATH: `echo 'export PATH="/opt/homebrew/opt/libpq/bin:$PATH"' >> ~/.zshrc` (Apple Silicon; run `brew info libpq` for the path on Intel Macs)
- Linux: `sudo apt install postgresql-client`
- Windows: run the PostgreSQL installer and choose only "Command Line Tools", then add its `bin` folder to your PATH


## Dev

![Schema diagram](img/schema.png)

*Schema diagram made at [QuickDataBaseDiagrams.com](https://app.quickdatabasediagrams.com), using a manual run of SQL_to_EDL.py from DBCommons (so inconsistency with actual db schema is possible!)*

This package uses `uv` for package and virtual environment management, based on the very helpful tutorials at [Sebastia Agramunt Puig's blog](https://agramunt.me/posts/python-virtual-environments-with-uv/).

Create the environment with `uv venv .venv` and then run `uv sync`, which installs the exact versions in `uv.lock`, including the `dev` dependency group (tools only needed for development, like `pytest`).

`uv sync` doesn't upgrade packages on its own. To upgrade, run `uv lock --upgrade-package <package>` (or `uv lock --upgrade` for everything), then `uv sync`, run the tests, and commit the updated `uv.lock`.

Activate with `source .venv/bin/activate`.

Add dependencies with `uv add <package1> <package2>` (or `uv add --dev <package>` for development-only tools). If you get an error that looks like:

```
No solution found when resolving dependencies:
  ╰─▶ Because there are no versions of unittest and your project depends on unittest, we can conclude that your project's requirements are
      unsatisfiable.
```
you already have the package (e.g. it's a package that comes with all python installs). I love `uv` but its error messages can be quite unhelpful.

The DBCommons dependency isn't published to PyPI, so `pyproject.toml` installs it from GitHub, and `uv.lock` pins it to a specific commit. To update to the latest commit on GitHub, run `uv lock --upgrade-package dbcommons`, then `uv sync`.

Tests use `unittest` and are run with `pytest`. (For quick debugging: Add `-s` or `--capture=no` to print print statements to console.)

To regenerate the schema diagram, run `SQL_to_EDL.py` (as a script) or `convert_to_EDL` from `SQL_to_EDL.py` in DBCommons. A file `schema_EDL.txt` will appear in `src/fintrackr`.

## TODO 
- Add multiple user tests to see who can see, who can edit what. One user shouldn't be able to add categories under someone else's scheme, but should be able to view and categorize transactions uploaded by a different user.
- switch to dbcommons version of config_params_for_tests (generalize, pass "fin" prefix or something)
- see recent Claude review: reduce redunancy/rewriting of dbcommons, including how often I open the config file (make that a dbcommons util)
- Log a warning if an uploaded transaction file has no overlap with transactions already in db?
- Clean up class setup in DataLoader, Categorizer - should they both be subclassed from a generalized class? 
- Clean up tests: as in test_db_integrations, set up common stuff in test_fin_db. Otherwise if I change the schema it'll be a nightmare to change all the tests
- In tests: Use Decimal literals rather than string conversion of floats (may not be cross-platform stable)
- Automatically infer transactions to ignore (e.g. credit card payments from checking account, if have both lists of transactions and can compare)?
- Infer, or at least check, recurring charges and their frequencies
- Have a "MANUAL" category that requires manual intervention - e.g. Amazon transactions can't be categorized just from credit card data.
- Nice-to-have tests from Claude: FinTrackr has no test of the dataclass parsers yet. A new tests/test_fin_dataclasses.py would be the natural place, and it doesn't need a database. Write a two-row CSV with abc as the second row's amount, then check for a ValueError that names line 3. The S4 test belongs in the same file: check that a parsed row equals Transaction(date(...), ...) and that type(t.posted_date) is date.