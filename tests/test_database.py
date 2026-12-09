"""MySQL enforces the rules itself, even for SQL that doesn't go through the API.

These tests send SQL straight to MySQL as the app's own limited login (the one the API uses) and check
that MySQL refuses what the schema says it should. mysql_error() rolls each statement back."""
from helpers import add_posting, db_rows, db_run, db_value, log_application, mysql_error, new_company, posting_of

# MySQL's error numbers
DUPLICATE = 1062              # a UNIQUE constraint
CHECK_FAILED = 3819           # a CHECK constraint
STILL_IN_USE = (1217, 1451)   # ON DELETE RESTRICT (the app's login gets 1217; 1451 is the same with details)
NOT_ALLOWED = 1142            # the login doesn't have that privilege


def test_one_application_per_user_per_posting(client, user):
    """Rule 1: uq_application_user_posting."""
    application = log_application(client, user, new_company())
    second = mysql_error("INSERT INTO application (user_id, posting_id, applied_on, applied_via)"
                         " VALUES (%s, %s, CURDATE(), 'Referral')", (user.user_id, posting_of(application)))
    assert second == DUPLICATE


def test_the_status_has_to_be_one_of_the_8(client, user):
    """chk_application_status."""
    application_id = log_application(client, user, new_company())["application_id"]
    assert mysql_error("UPDATE application SET status = 'Ghosted' WHERE application_id = %s",
                       (application_id,)) == CHECK_FAILED


def test_no_reply_before_the_application(client, user):
    """Rule 3: chk_application_reply_date. A reply on the day you applied is fine."""
    application_id = log_application(client, user, new_company(), days_ago=5)["application_id"]
    assert mysql_error("UPDATE application SET responded_on = applied_on - INTERVAL 1 DAY WHERE application_id = %s",
                       (application_id,)) == CHECK_FAILED
    assert mysql_error("UPDATE application SET responded_on = applied_on WHERE application_id = %s",
                       (application_id,)) is None


def test_a_posting_or_company_in_use_cant_be_deleted(client, user):
    """ON DELETE RESTRICT on fk_application_posting and fk_posting_company."""
    company = new_company()
    application = log_application(client, user, company)
    assert mysql_error("DELETE FROM job_posting WHERE posting_id = %s", (posting_of(application),)) in STILL_IN_USE
    assert mysql_error("DELETE FROM company WHERE name = %s", (company,)) in STILL_IN_USE


def test_deleting_an_account_deletes_its_applications_but_keeps_its_postings(client, user):
    """fk_application_user is ON DELETE CASCADE. fk_posting_creator is ON DELETE SET NULL: other people
    may have applied to the posting, so it stays in the shared list with no creator."""
    application = log_application(client, user, new_company())
    posting_id = posting_of(application)
    db_run("DELETE FROM app_user WHERE user_id = %s", (user.user_id,))
    assert db_value("SELECT COUNT(*) FROM application WHERE application_id = %s", (application["application_id"],)) == 0
    assert db_value("SELECT COUNT(*) FROM job_posting WHERE posting_id = %s", (posting_id,)) == 1
    assert db_value("SELECT created_by FROM job_posting WHERE posting_id = %s", (posting_id,)) is None


def test_emails_and_company_names_are_unique_whatever_the_capitals(client, user):
    """uq_app_user_email and uq_company_name. MySQL compares text without case."""
    company = new_company()
    add_posting(client, user, company)
    assert mysql_error("INSERT INTO app_user (email, password_hash, name) VALUES (%s, 'x', 'Copy')",
                       (user.email.upper(),)) == DUPLICATE
    assert mysql_error("INSERT INTO company (name) VALUES (%s)", (company.lower(),)) == DUPLICATE


def test_the_apps_mysql_login_can_only_read_and_change_rows():
    """Least privilege: the API's MySQL login (APP_DB_USER in .env) can SELECT, INSERT, UPDATE and
    DELETE rows in jobtrail, and nothing else. It can't create, change or drop tables."""
    grants = [row[0] for row in db_rows("SHOW GRANTS")]
    assert len(grants) == 2
    assert grants[0].startswith("GRANT USAGE ON *.* TO")  # USAGE = no privileges
    assert grants[1].startswith("GRANT SELECT, INSERT, UPDATE, DELETE ON `jobtrail`.* TO")
    error = mysql_error("CREATE TABLE zz_test_privilege_check (id INT)")
    if error is None:  # it shouldn't have worked, but don't leave the table behind
        db_run("DROP TABLE zz_test_privilege_check")
    assert error == NOT_ALLOWED
