# JobTrail

A job-application tracker for students applying to a lot of jobs at once: one place to log
postings and applications, track each application's status, and see what's working.
CSC 3320 term project (solo), Joey LoDuca.

**Stack:** MySQL 8.0, Python 3.12 with FastAPI (back end), React with Vite (front end).

## Project structure

| Folder | Contents |
|---|---|
| `database/` | `schema.sql` (tables and constraints), `seed.sql` and `demo_data.sql` (sample data), `queries.sql` (dashboard queries), and the scripts that build the database and produce the evidence files |
| `backend/` | `main.py` (the API), `db.py` (connects to MySQL with the settings in `.env`), `check_connection.py`, `make_token_secret.py` |
| `frontend/` | React app (built with Vite). Every call to the API goes through `src/api.js` |
| `tests/` | pytest tests for the API, the business rules, the dashboard queries and the database constraints, plus the test matrix and its evidence (see [Tests](#tests)) |
| `docs/` | The ERD and the data-flow diagram (each a PNG with its HTML source), database design notes, query results, CRUD evidence |
| `docs/ai_evidence/` | AI-use summary, with example prompts from my chats (`ai_use_summary.md`) |

## How it works

![Data flow: the React app sends JSON and a login token to the FastAPI back end, which checks the token and the input, runs SQL with parameters in one transaction, and answers with JSON](docs/data_flow.png)

The React app never talks to MySQL. It calls the API, which checks your login token and the input, then runs the SQL in one transaction as the app's limited MySQL login. The ERD, keys, normalization, business rules and indexes are in [docs/database_design.md](docs/database_design.md).

## Setup (Windows)

You need MySQL Server 8.0 (running), Python 3.12 and Node.js 22 (for the React app).

1. Clone the repo and open a terminal in its folder.
2. Create a virtual environment and install the Python packages, then the React app's packages:
   ```
   py -3.12 -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   cd frontend
   npm install
   cd ..
   ```
3. Copy `.env.example` to `.env` and fill in both passwords. `.env` is in `.gitignore`, so it is never committed.
   - `MYSQL_ADMIN_PASSWORD`: your MySQL admin (root) password. Only `setup.py` uses it.
   - `APP_DB_PASSWORD`: any new password. `setup.py` creates the app's limited MySQL user with it.

   Then add a random `TOKEN_SECRET`, which the API signs login tokens with (the script never prints it):
   ```
   .venv\Scripts\python backend\make_token_secret.py
   ```
4. Build the database. This **drops and recreates** `jobtrail`, loads the sample data (`seed.sql`) and the demo data (`demo_data.sql`), 20 applications in all, and creates the app user:
   ```
   .venv\Scripts\python database\setup.py
   ```
   The sample data has two demo logins: `alex@example.com` and `sam@example.com`, both with the password `jobtrail-demo`. Run it again whenever you want the data back the way it started, for example before a demo.
5. Check that the app's login works:
   ```
   .venv\Scripts\python backend\check_connection.py
   ```
   It prints `Connected as jobtrail_app@localhost`, that user's privileges (SELECT, INSERT, UPDATE and DELETE on `jobtrail` only), and each table's row count.
6. Optional: regenerate the evidence files in `docs/`. The hand-worked answers in `queries.sql` are for the sample data alone, so rebuild without the demo data first, and run step 4 again when you're done:
   ```
   .venv\Scripts\python database\setup.py --seed-only
   .venv\Scripts\python database\run_queries.py
   .venv\Scripts\python database\crud_demo.py
   ```

Without Python, you can run `database/schema.sql`, `database/seed.sql` and then `database/demo_data.sql` in MySQL Workbench as the admin user. That builds the tables and data but not the app user.

## Run the app

After the setup, the app is two programs that you start in two terminals and leave running: the API and the React app. MySQL has to be running too. It usually starts with Windows; if not, start the MySQL service (`MySQL80` by default) in Windows Services.

1. Start the API from the repo folder:
   ```
   .venv\Scripts\python -m uvicorn main:app --app-dir backend
   ```
   It's ready when it prints `Uvicorn running on http://127.0.0.1:8000`. The React app expects the API on port 8000, uvicorn's default.
   The API contract is FastAPI's built-in page at http://127.0.0.1:8000/docs, which lists every endpoint and what each one expects.
2. In a second terminal, start the React app from the `frontend` folder:
   ```
   cd frontend
   npm run dev
   ```
   It's ready when it prints a `Local: http://localhost:5173/` line.
3. Open http://localhost:5173 and log in with a demo login from setup step 4, or create an account.

To stop, press Ctrl+C in both terminals. To put the data back the way it started (for example before a demo), run setup step 4 again.

## Tests

The tests need the database from setup step 4, but not a running API: they call it with FastAPI's TestClient, inside the test process. From the repo folder:
```
.venv\Scripts\python -m pytest
```
They take a couple of minutes (bcrypt is slow on purpose) and end with `137 passed`. The tests sign up their own accounts (emails starting `zz.test.`) and add their own companies (`ZZ Test … (delete me)`), and delete all of it at the end. The run fails if any table's row count changed, so don't use the app while they run.

| File | What it checks |
|---|---|
| `tests/test_accounts.py` | Sign-up, login, the bcrypt password hashes, and the login token every other call needs |
| `tests/test_applications.py` | Logging, changing and deleting applications: Rules 1, 2 and 4, and the all-or-nothing transaction |
| `tests/test_postings.py` | Adding, editing and deleting postings: only the person who added one can change it, and ON DELETE RESTRICT |
| `tests/test_dashboard.py` | The 6 dashboard queries, against answers worked out by hand |
| `tests/test_database.py` | The constraints in MySQL itself, and the app login's limited privileges |

[`tests/test_matrix.md`](tests/test_matrix.md) is the test matrix: every test's requirement, setup, action, expected and actual result, and evidence, plus the bugs found and fixed. [`tests/test_results.txt`](tests/test_results.txt) is the output of the last full run, and [`tests/evidence/`](tests/evidence/) has screenshots from testing in the browser.

## Security

- Credentials live only in `.env`, never in the code or the repo.
- The app connects as `jobtrail_app`, which can only SELECT, INSERT, UPDATE and DELETE rows in `jobtrail`.
- Every query takes user input as `%s` parameters, never as SQL built from strings.
- Passwords are saved only as bcrypt hashes (salted, cost 12), never as the password itself.
- Logging in gives a token (a JWT signed with `TOKEN_SECRET`, valid for 8 hours). Every API call except sign-up and login needs it, and only shows or changes that user's own data.
