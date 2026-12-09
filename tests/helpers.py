"""Helpers the tests share: calling the API as a test account, and running SQL straight in MySQL.

Every row the tests add is marked as test data, so the cleanup can find it and real data is never
touched: test accounts have emails like zz.test.1a2b3c4d@example.com, and test companies have names
like 'ZZ Test North 1a2b3c4d (delete me)'. The random part keeps each test's rows apart."""
from dataclasses import dataclass
from datetime import date, timedelta
from uuid import uuid4

import mysql.connector

from db import get_connection

# What the cleanup deletes (SQL LIKE patterns: % matches anything).
TEST_EMAILS = "zz.test.%"
TEST_COMPANIES = "ZZ Test % (delete me)"

TEST_PASSWORD = "test-pass-123"
DEMO_PASSWORD = "jobtrail-demo"  # the seed data's two demo logins (README setup step 4)


@dataclass
class Account:
    """A logged-in account. Send its headers with a request to act as it."""
    user_id: int
    email: str
    token: str

    @property
    def headers(self):
        return {"Authorization": f"Bearer {self.token}"}


def new_email():
    return f"zz.test.{uuid4().hex[:8]}@example.com"


def new_company(word="Co"):
    return f"ZZ Test {word} {uuid4().hex[:8]} (delete me)"


def ago(days):
    """The date `days` days before today, as the API writes dates (a negative number is in the future)."""
    return (date.today() - timedelta(days=days)).isoformat()


# ---- Calling the API ----

def sign_up(client, name="Test User"):
    email = new_email()
    r = client.post("/api/signup", json={"name": name, "email": email, "password": TEST_PASSWORD})
    assert r.status_code == 201, r.text
    return Account(r.json()["user"]["user_id"], email, r.json()["token"])


def log_in(client, email, password):
    r = client.post("/api/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return Account(r.json()["user"]["user_id"], r.json()["user"]["email"], r.json()["token"])


def add_posting(client, account, company, title="Test Intern", job_type="Internship", **more):
    """Adds a posting, like the Postings page. `more` can be industry, location or url."""
    r = client.post("/api/postings", headers=account.headers,
                    json={"company": company, "title": title, "job_type": job_type, **more})
    assert r.status_code == 201, r.text
    return r.json()


def apply_to(client, account, posting_id, days_ago=0, source="Referral"):
    """Logs an application to a posting that's already in the list."""
    r = client.post("/api/applications", headers=account.headers,
                    json={"posting_id": posting_id, "applied_on": ago(days_ago), "applied_via": source})
    assert r.status_code == 201, r.text
    return r.json()


def log_application(client, account, company, title="Test Intern", job_type="Internship",
                    source="Referral", days_ago=0):
    """Logs an application to a new posting (and the company, if it's new), like the Log application page."""
    r = client.post("/api/applications", headers=account.headers, json={
        "posting": {"company": company, "title": title, "job_type": job_type},
        "applied_on": ago(days_ago), "applied_via": source})
    assert r.status_code == 201, r.text
    return r.json()


def move(client, account, application_id, *statuses):
    """Changes an application's status one step at a time; every step has to be allowed.
    Returns the application as the last step left it."""
    application = None
    for status in statuses:
        r = client.patch(f"/api/applications/{application_id}/status", json={"status": status},
                         headers=account.headers)
        assert r.status_code == 200, r.text
        application = r.json()
    return application


def get_stats(client, account):
    r = client.get("/api/stats", headers=account.headers)
    assert r.status_code == 200, r.text
    return r.json()


# ---- SQL straight in MySQL, as the app's own limited login (the same one the API uses) ----

def db_rows(sql, params=()):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        conn.close()


def db_value(sql, params=()):
    """The first value of the first row (None if there are no rows)."""
    rows = db_rows(sql, params)
    return rows[0][0] if rows else None


def db_run(sql, params=()):
    """Runs one statement and saves (commits) it."""
    conn = get_connection()
    try:
        conn.cursor().execute(sql, params)
        conn.commit()
    finally:
        conn.close()


def mysql_error(sql, params=()):
    """Runs one statement and returns the error number MySQL refused it with, or None if it ran.
    Either way it's rolled back, so nothing is saved."""
    conn = get_connection()
    try:
        conn.cursor().execute(sql, params)
        return None
    except mysql.connector.Error as err:
        return err.errno
    finally:
        conn.rollback()
        conn.close()


def posting_of(application):
    """The posting_id of an application (the API's application rows don't include it)."""
    return db_value("SELECT posting_id FROM application WHERE application_id = %s", (application["application_id"],))


def table_counts():
    # Table names can't be %s parameters, but these four are fixed, never user input.
    return {table: db_value(f"SELECT COUNT(*) FROM {table}")
            for table in ("app_user", "company", "job_posting", "application")}


def remove_test_rows():
    """Deletes every test account, test company and test posting, and their applications."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        # A test account's applications go with it (ON DELETE CASCADE).
        cur.execute("DELETE FROM app_user WHERE email LIKE %s", (TEST_EMAILS,))
        # Test companies: first any application to their postings, then the postings, then the companies.
        cur.execute("DELETE a FROM application a JOIN job_posting p ON p.posting_id = a.posting_id"
                    " JOIN company c ON c.company_id = p.company_id WHERE c.name LIKE %s", (TEST_COMPANIES,))
        cur.execute("DELETE p FROM job_posting p JOIN company c ON c.company_id = p.company_id"
                    " WHERE c.name LIKE %s", (TEST_COMPANIES,))
        cur.execute("DELETE FROM company WHERE name LIKE %s", (TEST_COMPANIES,))
        conn.commit()
    finally:
        conn.close()
