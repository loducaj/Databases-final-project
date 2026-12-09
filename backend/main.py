"""JobTrail API. Run it from the repo root:
    .venv\\Scripts\\python -m uvicorn main:app --app-dir backend --reload
Then try every call at http://localhost:8000/docs (log in there, then paste the token into Authorize).

Signing up or logging in gives you a login token. Every other call needs it, in an
"Authorization: Bearer <token>" header, and acts as the user it belongs to (401 without one):
    POST   /api/signup                      create an account; the password is saved only as a bcrypt hash
    POST   /api/login                       log in with your email and password
    GET    /api/applications                your applications
    POST   /api/applications                log one (a new company + posting + application in one transaction)
    PATCH  /api/applications/{id}/status    change its status (Rule 2)
    DELETE /api/applications/{id}           delete one of yours
    GET    /api/postings                    the shared job list
    POST   /api/postings                    add a posting
    PUT    /api/postings/{id}               edit a posting you added
    DELETE /api/postings/{id}               delete a posting you added (refused if anyone applied to it)
    GET    /api/stats                       the 6 dashboard queries in database/queries.sql, run for you
"""
import os
import sys
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal

import bcrypt
import jwt
import mysql.connector
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from mysql.connector import errorcode
from pydantic import AfterValidator, BaseModel, StringConstraints

from db import get_connection  # importing db also loads .env

# Login tokens are signed with TOKEN_SECRET from .env (backend/make_token_secret.py adds a random one).
# Anyone who knew it could make a token for any user, so it's never in the code or the repo, and the
# API won't start without a long one rather than fall back to a weak default.
TOKEN_SECRET = os.environ.get("TOKEN_SECRET", "")
if len(TOKEN_SECRET) < 32:
    raise RuntimeError("TOKEN_SECRET is missing or too short in .env. Run: .venv\\Scripts\\python backend\\make_token_secret.py")
TOKEN_HOURS = 8  # how long a login lasts

# database/ has queries.sql and sqltools.py, the helper that splits that file into its queries.
sys.path.append(str(Path(__file__).resolve().parent.parent / "database"))
from sqltools import sql_blocks  # noqa: E402

app = FastAPI(title="JobTrail API")

# ---- Allowed input. Anything else gets a 422 from FastAPI before any SQL runs. ----

# The 8 statuses from the schema's CHECK constraint.
Status = Literal["Applied", "Screen", "Interview", "Offer", "Accepted", "Declined", "Rejected", "Withdrawn"]
# The choices the pages offer. MySQL has no CHECK for these two, so the API enforces them.
JobType = Literal["Internship", "Full-time"]
Source = Literal["Handshake", "LinkedIn", "Company site", "Referral"]

# Text is trimmed and can't be longer than its VARCHAR column. min_length=1 makes it required.
CompanyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Industry = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Location = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
# Empty, or a link that starts with http:// or https://
Url = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^(https?://\S+)?$")]

# Accounts. An email is saved trimmed and in lowercase, and has to look like name@site.domain.
Email = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=255,
                                         pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
PersonName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


def fits_bcrypt(password: str) -> str:
    # bcrypt only uses the first 72 bytes of a password, so a longer one is refused instead of cut short.
    if len(password.encode()) > 72:
        raise ValueError("can be at most 72 bytes")
    return password


Password = Annotated[str, StringConstraints(min_length=8), AfterValidator(fits_bcrypt)]


class StatusChange(BaseModel):
    status: Status


class PostingFields(BaseModel):
    """A posting as the forms send it. An empty optional field is saved as NULL."""
    company: CompanyName
    industry: Industry = ""
    title: Title
    job_type: JobType
    location: Location = ""
    url: Url = ""


class NewApplication(BaseModel):
    """Send posting_id to apply to a posting already in the list, or posting to add a new one."""
    posting_id: int | None = None
    posting: PostingFields | None = None
    applied_on: date
    applied_via: Source


class SignUpForm(BaseModel):
    name: PersonName
    email: Email
    password: Password


class LoginForm(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True)]
    password: str


# Rule 2: the moves allowed from each status (proposal workflow 3).
# Rejected and Withdrawn are allowed from any open stage; the 4 statuses not listed here are final.
# Changed from the proposal: Applied can also go straight to Interview, because some companies skip the screen.
LEGAL_MOVES = {
    "Applied": {"Screen", "Interview", "Rejected", "Withdrawn"},
    "Screen": {"Interview", "Rejected", "Withdrawn"},
    "Interview": {"Offer", "Rejected", "Withdrawn"},
    "Offer": {"Accepted", "Declined", "Rejected", "Withdrawn"},
}

# One row per application, with its company and posting.
# Rule 4: every query filters by the user's id, so you only ever see your own applications.
APPLICATION_SELECT = """
    SELECT a.application_id, c.name AS company, p.title, a.applied_on,
           a.applied_via, a.status, a.responded_on
    FROM application a
    JOIN job_posting p ON p.posting_id = a.posting_id
    JOIN company c ON c.company_id = p.company_id
    WHERE a.user_id = %s
"""

# One row per posting. Postings are shared, so this doesn't filter by user; the user id only
# fills in the 3 columns about you:
#   mine            = you added it, so you can edit or delete it
#   my_status       = your application's status (NULL if you haven't applied)
#   possible_repost = you applied to an older posting with the same company and title (query 4's self-join)
POSTING_SELECT = """
    SELECT p.posting_id, c.name AS company, c.industry, p.title, p.job_type, p.location, p.url,
           p.created_by = %(user_id)s AS mine,
           a.status AS my_status,
           EXISTS (
               SELECT 1
               FROM application my_app
               JOIN job_posting older ON older.posting_id = my_app.posting_id
               WHERE my_app.user_id = %(user_id)s
                 AND older.company_id = p.company_id
                 AND older.title = p.title
                 AND older.posting_id < p.posting_id
           ) AS possible_repost
    FROM job_posting p
    JOIN company c ON c.company_id = p.company_id
    LEFT JOIN application a ON a.posting_id = p.posting_id AND a.user_id = %(user_id)s
"""

# The dashboard's 6 queries, read from database/queries.sql: the same SQL that run_queries.py ran
# for docs/query_results.md. The keys are the names the Dashboard page uses, in the file's order (1-6).
# strict=True stops the API from starting if queries.sql doesn't have exactly 6 numbered queries.
DASHBOARD_QUERIES = dict(zip(
    ["responseRate", "daysToReply", "ghosted", "reposts", "weekly", "companyRank"],
    [statement for title, _, statement in sql_blocks("queries.sql") if title],
    strict=True,
))


# ---- Passwords and login tokens ----

def hash_password(password):
    """bcrypt adds a random salt and is slow on purpose (cost 12), so a stolen hash is hard to crack
    and two people with the same password still get different hashes."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def password_matches(password, password_hash):
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:  # a password over 72 bytes, or a stored value that isn't a bcrypt hash
        return False


def login_response(user_id, name, email):
    """What sign-up and login send back: a login token and who you are (never the password hash).
    The token is a JWT holding {"sub": your user id, "exp": when it expires}, signed with TOKEN_SECRET,
    so changing the user id or the expiry inside it breaks the signature."""
    expires = datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)
    token = jwt.encode({"sub": str(user_id), "exp": expires}, TOKEN_SECRET, algorithm="HS256")
    return {"token": token, "user": {"user_id": user_id, "name": name, "email": email}}


# Reads the "Authorization: Bearer <token>" header (and adds the Authorize button to /docs).
bearer = HTTPBearer(auto_error=False)


def current_user_id(login: HTTPAuthorizationCredentials | None = Depends(bearer)) -> int:
    """Every call except sign-up and login depends on this. It checks the token's signature and
    expiry and returns the user id inside it. No token, or a bad one, stops the call with a 401."""
    if login is None:
        raise HTTPException(status_code=401, detail="Log in first.", headers={"WWW-Authenticate": "Bearer"})
    try:
        # Only HS256 (how the API signs) is accepted, and a token without an expiry or a user id is refused.
        claims = jwt.decode(login.credentials, TOKEN_SECRET, algorithms=["HS256"], options={"require": ["exp", "sub"]})
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Your login expired. Log in again.",
                            headers={"WWW-Authenticate": "Bearer"})
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Log in first.", headers={"WWW-Authenticate": "Bearer"})
    return int(claims["sub"])


@contextmanager
def transaction():
    """Gives a cursor whose work is one transaction: committed if the with-block finishes,
    rolled back if anything in it fails, so a request never saves half of its changes."""
    conn = get_connection()
    try:
        yield conn.cursor(dictionary=True)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def company_id_for(cur, name, industry):
    """Finds the company by name (MySQL compares the names without case), or adds it.
    Industry describes the company, not the posting (3NF), so it's only saved for a new company."""
    cur.execute("SELECT company_id FROM company WHERE name = %s", (name,))
    row = cur.fetchone()
    if row:
        return row["company_id"]
    cur.execute("INSERT INTO company (name, industry) VALUES (%s, %s)", (name, industry or None))
    return cur.lastrowid


def insert_posting(cur, fields, user_id):
    company_id = company_id_for(cur, fields.company, fields.industry)
    cur.execute(
        "INSERT INTO job_posting (company_id, title, job_type, location, url, created_by)"
        " VALUES (%s, %s, %s, %s, %s, %s)",
        (company_id, fields.title, fields.job_type, fields.location or None, fields.url or None, user_id),
    )
    return cur.lastrowid


def read_posting(cur, posting_id, user_id):
    cur.execute(POSTING_SELECT + " WHERE p.posting_id = %(posting_id)s", {"user_id": user_id, "posting_id": posting_id})
    return posting_json(cur.fetchone())


def posting_json(row):
    # MySQL returns true/false as 1/0 (or NULL); the pages expect real true/false.
    row["mine"] = bool(row["mine"])
    row["possible_repost"] = bool(row["possible_repost"])
    return row


def posting_you_added(cur, posting_id, user_id):
    """Locks the posting until the commit. 404 if it doesn't exist, 403 if someone else added it."""
    cur.execute(
        "SELECT p.created_by, p.title, c.name AS company FROM job_posting p"
        " JOIN company c ON c.company_id = p.company_id WHERE p.posting_id = %s FOR UPDATE",
        (posting_id,),
    )
    row = cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Posting not found.")
    if row["created_by"] != user_id:
        raise HTTPException(status_code=403, detail="Only the person who added a posting can edit or delete it.")
    return row


# ---- Accounts: the only calls that work without a login token ----

@app.post("/api/signup", status_code=201)
def sign_up(form: SignUpForm):
    password_hash = hash_password(form.password)  # only the hash is saved, never the password itself
    with transaction() as cur:
        try:
            cur.execute("INSERT INTO app_user (email, password_hash, name) VALUES (%s, %s, %s)",
                        (form.email, password_hash, form.name))
        except mysql.connector.IntegrityError as err:
            # uq_app_user_email allows one account per email (MySQL compares emails without case).
            if err.errno == errorcode.ER_DUP_ENTRY:
                raise HTTPException(status_code=409, detail="There's already an account with that email. Log in instead.")
            raise
        user_id = cur.lastrowid
    return login_response(user_id, form.name, form.email)


@app.post("/api/login")
def log_in(form: LoginForm):
    with transaction() as cur:
        cur.execute("SELECT user_id, name, email, password_hash FROM app_user WHERE email = %s", (form.email,))
        user = cur.fetchone()
    # The same answer for an unknown email and a wrong password, so the form doesn't say which was wrong.
    if user is None or not password_matches(form.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Wrong email or password.")
    return login_response(user["user_id"], user["name"], user["email"])


# ---- Applications: private, so every query filters by your user id (Rule 4) ----

@app.get("/api/applications")
def list_applications(user_id: int = Depends(current_user_id)):
    with transaction() as cur:
        cur.execute(APPLICATION_SELECT + " ORDER BY a.applied_on DESC, a.application_id DESC", (user_id,))
        return cur.fetchall()


@app.post("/api/applications", status_code=201)
def log_application(new: NewApplication, user_id: int = Depends(current_user_id)):
    if (new.posting_id is None) == (new.posting is None):
        raise HTTPException(status_code=422, detail="Send either posting_id or a new posting, not both.")
    if new.applied_on > date.today():
        raise HTTPException(status_code=422, detail="The applied-on date can't be in the future.")

    # One transaction: the company (if it's new), the posting (if it's new) and the application
    # are saved together. If any step fails, all of them are rolled back.
    with transaction() as cur:
        if new.posting is not None:
            posting_id = insert_posting(cur, new.posting, user_id)
        else:
            posting_id = new.posting_id
            cur.execute("SELECT 1 FROM job_posting WHERE posting_id = %s", (posting_id,))
            if cur.fetchone() is None:
                raise HTTPException(status_code=404, detail="Posting not found.")
        try:
            cur.execute(
                "INSERT INTO application (user_id, posting_id, applied_on, applied_via) VALUES (%s, %s, %s, %s)",
                (user_id, posting_id, new.applied_on, new.applied_via),
            )
        except mysql.connector.IntegrityError as err:
            # Rule 1 is the UNIQUE (user_id, posting_id) constraint, so MySQL refuses a second application.
            if err.errno == errorcode.ER_DUP_ENTRY:
                raise HTTPException(status_code=409, detail="You already applied to this posting.")
            raise
        application_id = cur.lastrowid
        cur.execute(APPLICATION_SELECT + " AND a.application_id = %s", (user_id, application_id))
        return cur.fetchone()


@app.patch("/api/applications/{application_id}/status")
def change_status(application_id: int, change: StatusChange, user_id: int = Depends(current_user_id)):
    with transaction() as cur:
        # FOR UPDATE locks the row until the commit, so nothing can change it between the check and the save.
        cur.execute(
            "SELECT status FROM application WHERE application_id = %s AND user_id = %s FOR UPDATE",
            (application_id, user_id),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Application not found.")

        current = row["status"]
        if change.status not in LEGAL_MOVES.get(current, set()):
            raise HTTPException(status_code=409, detail=f"Can't move from {current} to {change.status}.")

        # The first reply date is saved automatically. Withdrawing is my move, not a reply,
        # and COALESCE keeps a reply date that's already set.
        if change.status == "Withdrawn":
            sql = "UPDATE application SET status = %s WHERE application_id = %s AND user_id = %s"
        else:
            sql = (
                "UPDATE application SET status = %s, responded_on = COALESCE(responded_on, CURDATE())"
                " WHERE application_id = %s AND user_id = %s"
            )
        cur.execute(sql, (change.status, application_id, user_id))

        cur.execute(APPLICATION_SELECT + " AND a.application_id = %s", (user_id, application_id))
        return cur.fetchone()


@app.delete("/api/applications/{application_id}", status_code=204)
def delete_application(application_id: int, user_id: int = Depends(current_user_id)):
    with transaction() as cur:
        # The WHERE also checks the user, so someone else's application counts as not found.
        cur.execute("DELETE FROM application WHERE application_id = %s AND user_id = %s", (application_id, user_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Application not found.")


# ---- Postings: shared, so everyone sees them, but only the person who added one can change it ----

@app.get("/api/postings")
def list_postings(user_id: int = Depends(current_user_id)):
    with transaction() as cur:
        cur.execute(POSTING_SELECT + " ORDER BY p.posting_id", {"user_id": user_id})
        return [posting_json(row) for row in cur.fetchall()]


@app.post("/api/postings", status_code=201)
def add_posting(fields: PostingFields, user_id: int = Depends(current_user_id)):
    # A new company and its posting are saved together, in one transaction.
    with transaction() as cur:
        posting_id = insert_posting(cur, fields, user_id)
        return read_posting(cur, posting_id, user_id)


@app.put("/api/postings/{posting_id}")
def edit_posting(posting_id: int, fields: PostingFields, user_id: int = Depends(current_user_id)):
    with transaction() as cur:
        posting_you_added(cur, posting_id, user_id)
        company_id = company_id_for(cur, fields.company, fields.industry)
        cur.execute(
            "UPDATE job_posting SET company_id = %s, title = %s, job_type = %s, location = %s, url = %s"
            " WHERE posting_id = %s",
            (company_id, fields.title, fields.job_type, fields.location or None, fields.url or None, posting_id),
        )
        return read_posting(cur, posting_id, user_id)


@app.delete("/api/postings/{posting_id}", status_code=204)
def delete_posting(posting_id: int, user_id: int = Depends(current_user_id)):
    with transaction() as cur:
        posting = posting_you_added(cur, posting_id, user_id)
        try:
            cur.execute("DELETE FROM job_posting WHERE posting_id = %s", (posting_id,))
        except mysql.connector.IntegrityError as err:
            # fk_application_posting is ON DELETE RESTRICT, so MySQL won't delete a posting someone applied to.
            # For the app's login MySQL reports it as error 1217 (as in docs/crud_demo_output.md);
            # 1451 is the same error with the details included.
            if err.errno in (errorcode.ER_ROW_IS_REFERENCED, errorcode.ER_ROW_IS_REFERENCED_2):
                raise HTTPException(
                    status_code=409,
                    detail=f"Can't delete {posting['title']} at {posting['company']}: someone applied to it.",
                )
            raise


# ---- Dashboard ----

@app.get("/api/stats")
def dashboard_stats(user_id: int = Depends(current_user_id)):
    with transaction() as cur:
        # Like database/run_queries.py: set the queries' @user_id variable to you (as a parameter),
        # then run each query exactly as written. The variable only exists on this request's connection.
        cur.execute("SET @user_id = %s", (user_id,))
        stats = {}
        for name, sql in DASHBOARD_QUERIES.items():
            cur.execute(sql)
            stats[name] = cur.fetchall()
        return stats
