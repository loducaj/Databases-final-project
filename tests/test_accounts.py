"""Accounts and login tokens: sign-up, login, and the token every other API call needs.

Signing up saves only a bcrypt hash of the password. Logging in checks the password against it and
gives a login token: a JWT holding your user id and an expiry 8 hours away, signed with TOKEN_SECRET."""
import base64
import json
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
import pytest

import main
from helpers import DEMO_PASSWORD, TEST_PASSWORD, db_value, log_in, new_company, new_email, table_counts


# ---- Signing up ----

def test_signing_up_saves_only_a_bcrypt_hash_of_the_password(client):
    email = new_email()
    r = client.post("/api/signup", json={"name": "  Zed Test ", "email": f"  {email.upper()} ",
                                         "password": TEST_PASSWORD})
    assert r.status_code == 201, r.text
    # The answer is a login token and who you are: the name trimmed, the email trimmed and in lowercase.
    body = r.json()
    assert set(body) == {"token", "user"}
    assert body["user"]["name"] == "Zed Test"
    assert body["user"]["email"] == email
    assert "$2b$" not in r.text  # never the password hash
    # MySQL has a bcrypt hash (cost 12, 60 characters) that matches the password, not the password itself.
    stored = db_value("SELECT password_hash FROM app_user WHERE email = %s", (email,))
    assert stored.startswith("$2b$12$") and len(stored) == 60
    assert TEST_PASSWORD not in stored
    assert bcrypt.checkpw(TEST_PASSWORD.encode(), stored.encode())
    # And the new account can log in.
    assert log_in(client, email, TEST_PASSWORD).user_id == body["user"]["user_id"]


def test_an_email_can_have_only_one_account(client, user):
    """uq_app_user_email, and MySQL compares the emails without case."""
    r = client.post("/api/signup", json={"name": "Someone Else", "email": user.email.upper(),
                                         "password": "another-pass-1"})
    assert r.status_code == 409
    assert r.json() == {"detail": "There's already an account with that email. Log in instead."}


@pytest.mark.parametrize("change, expected", [
    pytest.param({"password": "seven77"}, 422, id="7-character password"),
    pytest.param({"password": "eight888"}, 201, id="8-character password (the shortest allowed)"),
    pytest.param({"password": "é" * 36}, 201, id="72-byte password (é is 2 bytes; the most bcrypt uses)"),
    pytest.param({"password": "é" * 36 + "x"}, 422, id="73-byte password (refused, not cut short)"),
    pytest.param({"email": "zz.test.no-at-sign.example.com"}, 422, id="email with no @"),
    pytest.param({"name": "   "}, 422, id="name of only spaces"),
    pytest.param({"name": "N" * 101}, 422, id="101-character name"),
    pytest.param({"password": None}, 422, id="no password"),
])
def test_sign_up_checks_each_field(client, change, expected):
    form = {"name": "Test User", "email": new_email(), "password": TEST_PASSWORD, **change}
    r = client.post("/api/signup", json=form)
    assert r.status_code == expected, r.text
    saved = db_value("SELECT COUNT(*) FROM app_user WHERE email = %s", (form["email"],))
    assert saved == (1 if expected == 201 else 0)
    if expected == 201:
        log_in(client, form["email"], form["password"])  # and that password logs in


# ---- Logging in ----

def test_the_demo_logins_work(client):
    """README setup step 4 says both demo users' password is jobtrail-demo; seed.sql has only its bcrypt hash."""
    for email, name in [("alex@example.com", "Alex Demo"), ("sam@example.com", "Sam Demo")]:
        r = client.post("/api/login", json={"email": email, "password": DEMO_PASSWORD})
        assert r.status_code == 200, r.text
        assert r.json()["user"]["name"] == name
        assert "$2b$" not in r.text
    # No account has a password that isn't a bcrypt hash (seed.sql used to say 'placeholder-hash').
    assert db_value("SELECT COUNT(*) FROM app_user WHERE password_hash NOT LIKE '$2b$%'") == 0


def test_login_ignores_capitals_and_spaces_in_the_email(client, user):
    assert log_in(client, f"  {user.email.upper()} ", TEST_PASSWORD).user_id == user.user_id


def test_a_wrong_password_and_an_unknown_email_get_the_same_answer(client, user):
    """So the login form doesn't tell anyone which emails have an account."""
    wrong_password = client.post("/api/login", json={"email": user.email, "password": "wrong-password"})
    unknown_email = client.post("/api/login", json={"email": new_email(), "password": TEST_PASSWORD})
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json() == {"detail": "Wrong email or password."}


def test_a_password_too_long_for_bcrypt_is_just_wrong_at_login(client, user):
    """bcrypt raises an error for more than 72 bytes; the API must answer 401, not crash with a 500."""
    r = client.post("/api/login", json={"email": user.email, "password": "x" * 73})
    assert r.status_code == 401


def test_logging_in_without_a_password_is_refused(client, user):
    assert client.post("/api/login", json={"email": user.email}).status_code == 422


def test_the_login_token_holds_your_user_id_and_lasts_8_hours(user):
    claims = jwt.decode(user.token, main.TOKEN_SECRET, algorithms=["HS256"])
    assert claims["sub"] == str(user.user_id)
    hours_left = (claims["exp"] - time.time()) / 3600
    assert 7.9 < hours_left <= 8


# ---- The login token every other call needs ----

# Every call except sign-up and login. The ids don't exist, so even if the login check were
# missing, none of these could change real data.
DATA_CALLS = [
    ("GET", "/api/applications", None),
    ("POST", "/api/applications", {"posting_id": 99999999, "applied_on": "2026-01-05", "applied_via": "Referral"}),
    ("PATCH", "/api/applications/99999999/status", {"status": "Withdrawn"}),
    ("DELETE", "/api/applications/99999999", None),
    ("GET", "/api/postings", None),
    ("POST", "/api/postings", {"company": new_company("No Login"), "title": "Test Intern", "job_type": "Internship"}),
    ("PUT", "/api/postings/99999999", {"company": new_company("No Login"), "title": "Test Intern", "job_type": "Internship"}),
    ("DELETE", "/api/postings/99999999", None),
    ("GET", "/api/stats", None),
]


@pytest.mark.parametrize("method, path, body", DATA_CALLS, ids=[f"{method} {path}" for method, path, _ in DATA_CALLS])
def test_every_data_call_needs_a_login(client, method, path, body):
    before = table_counts()
    r = client.request(method, path, json=body)  # no Authorization header
    assert r.status_code == 401
    assert r.json() == {"detail": "Log in first."}
    assert table_counts() == before  # nothing was saved


def b64(data):
    """One part of a JWT: JSON in base64url, without the = padding."""
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


@pytest.mark.parametrize("kind", ["made up", "signed with another secret", "unsigned (alg none)",
                                  "without an expiry", "expired", "with the user id inside changed"])
def test_a_bad_login_token_is_refused(client, user, kind):
    you = str(user.user_id)
    in_an_hour = datetime.now(timezone.utc) + timedelta(hours=1)
    an_hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
    header, payload, signature = user.token.split(".")
    claims = jwt.decode(user.token, options={"verify_signature": False})
    tokens = {
        "made up": "not-a-token",
        "signed with another secret": jwt.encode({"sub": you, "exp": in_an_hour}, "x" * 64, algorithm="HS256"),
        "unsigned (alg none)": f"{b64({'alg': 'none', 'typ': 'JWT'})}.{b64({'sub': you, 'exp': int(in_an_hour.timestamp())})}.",
        "without an expiry": jwt.encode({"sub": you}, main.TOKEN_SECRET, algorithm="HS256"),
        "expired": jwt.encode({"sub": you, "exp": an_hour_ago}, main.TOKEN_SECRET, algorithm="HS256"),
        # The real token with the user id inside changed to 1 (Alex), keeping its signature.
        "with the user id inside changed": ".".join([header, b64({**claims, "sub": "1"}), signature]),
    }
    r = client.get("/api/applications", headers={"Authorization": f"Bearer {tokens[kind]}"})
    assert r.status_code == 401
    expected = "Your login expired. Log in again." if kind == "expired" else "Log in first."
    assert r.json() == {"detail": expected}
