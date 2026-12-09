"""Applications, the first CRUD area: log one, change its status, delete it.

Covers Rule 1 (one application per posting), Rule 2 (the status workflow), Rule 4 (you only see and
change your own applications), and saving a new company + posting + application in one transaction."""
from datetime import date

import mysql.connector
import pytest

import main
from helpers import (add_posting, ago, apply_to, db_run, db_value, log_application, move, new_company,
                     sign_up, table_counts)


# ---- Logging an application ----

def test_log_an_application_with_a_new_company_and_posting(client, user):
    """The Log application page's "new posting" choice saves 3 rows, all in one transaction."""
    company = new_company()
    before = table_counts()
    r = client.post("/api/applications", headers=user.headers, json={
        "applied_on": ago(0), "applied_via": "Handshake",
        "posting": {"company": company, "industry": "Testing", "title": "Data Intern",
                    "job_type": "Internship", "location": "Remote", "url": ""}})
    assert r.status_code == 201, r.text
    application = r.json()
    assert application["company"] == company
    assert application["title"] == "Data Intern"
    assert (application["applied_on"], application["applied_via"]) == (ago(0), "Handshake")
    assert (application["status"], application["responded_on"]) == ("Applied", None)  # every application starts here
    after = table_counts()
    added = {table: after[table] - before[table] for table in after}
    assert added == {"app_user": 0, "company": 1, "job_posting": 1, "application": 1}


def test_apply_to_a_posting_already_in_the_list(client, user, other_user):
    posting = add_posting(client, other_user, new_company(), "QA Intern")
    application = apply_to(client, user, posting["posting_id"], days_ago=3)
    assert (application["title"], application["applied_on"], application["status"]) == ("QA Intern", ago(3), "Applied")


def test_you_cant_apply_to_the_same_posting_twice(client, user):
    """Rule 1: MySQL's UNIQUE (user_id, posting_id) refuses the second one, and the API says why."""
    posting = add_posting(client, user, new_company())
    apply_to(client, user, posting["posting_id"])
    again = client.post("/api/applications", headers=user.headers,
                        json={"posting_id": posting["posting_id"], "applied_on": ago(0), "applied_via": "LinkedIn"})
    assert again.status_code == 409
    assert again.json() == {"detail": "You already applied to this posting."}


@pytest.mark.parametrize("change", [
    pytest.param({"posting": {"company": "ZZ Test Both (delete me)", "title": "X", "job_type": "Internship"}},
                 id="both a posting_id and a new posting"),
    pytest.param({"posting_id": None}, id="neither a posting_id nor a new posting"),
    pytest.param({"applied_on": ago(-1)}, id="tomorrow's date"),
    pytest.param({"applied_via": "Indeed"}, id="a source the form doesn't offer"),
    pytest.param({"applied_on": "yesterday"}, id="a date that isn't a date"),
])
def test_logging_an_application_with_bad_input_is_refused(client, user, change):
    posting = add_posting(client, user, new_company())
    before = table_counts()
    body = {"posting_id": posting["posting_id"], "applied_on": ago(0), "applied_via": "Referral", **change}
    r = client.post("/api/applications", json=body, headers=user.headers)
    assert r.status_code == 422, r.text
    assert table_counts() == before  # nothing was saved


def test_applying_to_a_posting_that_doesnt_exist_is_404(client, user):
    r = client.post("/api/applications", headers=user.headers,
                    json={"posting_id": 99999999, "applied_on": ago(0), "applied_via": "Referral"})
    assert r.status_code == 404
    assert r.json() == {"detail": "Posting not found."}


def test_if_one_step_fails_the_whole_transaction_is_undone():
    """All or nothing. This calls the API's function directly with a user id that doesn't exist:
    step 1 saves the new company, then step 2 (the posting, whose created_by has to be a real user)
    breaks a foreign key. The rollback must undo step 1 too, so the company isn't saved either."""
    company = new_company("Rollback")
    before = table_counts()
    new = main.NewApplication(applied_on=date.today(), applied_via="Referral",
                              posting=main.PostingFields(company=company, title="Ghost Job", job_type="Internship"))
    with pytest.raises(mysql.connector.IntegrityError):
        main.log_application(new, user_id=99999999)
    assert db_value("SELECT COUNT(*) FROM company WHERE name = %s", (company,)) == 0
    assert table_counts() == before


# ---- Changing the status (Rule 2) ----

STATUSES = ["Applied", "Screen", "Interview", "Offer", "Accepted", "Declined", "Rejected", "Withdrawn"]

# Rule 2, written out again from the proposal's workflow 3, so the API is checked against the plan and
# not against its own LEGAL_MOVES: forward one stage at a time, and Rejected or Withdrawn from any open stage.
# One change from the proposal: Applied can also skip straight to Interview (some companies skip the screen).
ALLOWED = {("Applied", "Screen"), ("Applied", "Interview"), ("Screen", "Interview"), ("Interview", "Offer"),
           ("Offer", "Accepted"), ("Offer", "Declined")}
ALLOWED |= {(stage, end) for stage in ("Applied", "Screen", "Interview", "Offer") for end in ("Rejected", "Withdrawn")}

ALL_PAIRS = [(old, new) for old in STATUSES for new in STATUSES]


@pytest.fixture(scope="module")
def one_application(client):
    """One account with one application, shared by the 64 status checks below."""
    account = sign_up(client)
    return account, log_application(client, account, new_company("Workflow"))["application_id"]


@pytest.mark.parametrize("old, new", ALL_PAIRS, ids=[f"{old}->{new}" for old, new in ALL_PAIRS])
def test_every_status_change_follows_the_workflow(client, one_application, old, new):
    """All 64 from -> to pairs: the 14 allowed moves work, and the other 50 get a 409."""
    account, application_id = one_application
    # Put the application in the starting status straight in MySQL (skipping Rule 2 on purpose).
    db_run("UPDATE application SET status = %s, responded_on = NULL WHERE application_id = %s", (old, application_id))
    r = client.patch(f"/api/applications/{application_id}/status", json={"status": new}, headers=account.headers)
    if (old, new) in ALLOWED:
        assert r.status_code == 200, r.text
        assert r.json()["status"] == new
        # Any move except Withdrawn (which is my move, not a reply) sets the first-reply date.
        assert r.json()["responded_on"] == (None if new == "Withdrawn" else ago(0))
    else:
        assert r.status_code == 409
        assert r.json() == {"detail": f"Can't move from {old} to {new}."}
        assert db_value("SELECT status FROM application WHERE application_id = %s", (application_id,)) == old


def test_the_first_reply_date_stays_when_the_status_changes_again(client, user):
    application_id = log_application(client, user, new_company(), days_ago=10)["application_id"]
    move(client, user, application_id, "Screen")
    # Say the first reply really came 3 days ago...
    db_run("UPDATE application SET responded_on = CURDATE() - INTERVAL 3 DAY WHERE application_id = %s",
           (application_id,))
    # ...then the next move keeps that date (COALESCE) instead of changing it to today.
    assert move(client, user, application_id, "Interview")["responded_on"] == ago(3)


def test_a_status_that_isnt_one_of_the_8_is_refused(client, user):
    application_id = log_application(client, user, new_company())["application_id"]
    r = client.patch(f"/api/applications/{application_id}/status", json={"status": "Ghosted"}, headers=user.headers)
    assert r.status_code == 422


# ---- Only your own applications (Rule 4) ----

def test_you_only_see_your_own_applications(client, user, other_user):
    mine = log_application(client, user, new_company())
    log_application(client, other_user, new_company())
    rows = client.get("/api/applications", headers=user.headers).json()
    assert [row["application_id"] for row in rows] == [mine["application_id"]]


def test_you_cant_change_or_delete_someone_elses_application(client, user, other_user):
    """A 404, not a 403, so you can't even tell that the application exists."""
    theirs = log_application(client, other_user, new_company())["application_id"]
    changed = client.patch(f"/api/applications/{theirs}/status", json={"status": "Withdrawn"}, headers=user.headers)
    deleted = client.delete(f"/api/applications/{theirs}", headers=user.headers)
    assert changed.status_code == deleted.status_code == 404
    assert changed.json() == deleted.json() == {"detail": "Application not found."}
    assert db_value("SELECT status FROM application WHERE application_id = %s", (theirs,)) == "Applied"


# ---- Deleting ----

def test_delete_your_application(client, user):
    application_id = log_application(client, user, new_company())["application_id"]
    assert client.delete(f"/api/applications/{application_id}", headers=user.headers).status_code == 204
    assert client.get("/api/applications", headers=user.headers).json() == []
    # Deleting it again: it's already gone.
    assert client.delete(f"/api/applications/{application_id}", headers=user.headers).status_code == 404
