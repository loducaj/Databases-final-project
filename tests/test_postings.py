"""Postings, the second CRUD area. Postings are shared: everyone sees all of them, but only the person
who added one can edit or delete it, and nobody can delete one that someone applied to."""
import pytest

from helpers import add_posting, apply_to, db_value, new_company, table_counts


def test_add_a_posting_with_a_new_company(client, user):
    company = new_company()
    r = client.post("/api/postings", headers=user.headers, json={
        "company": company, "industry": "Testing", "title": "QA Intern",
        "job_type": "Internship", "location": "Remote", "url": ""})
    assert r.status_code == 201, r.text
    posting = r.json()
    assert posting == {
        "posting_id": posting["posting_id"], "company": company, "industry": "Testing", "title": "QA Intern",
        "job_type": "Internship", "location": "Remote",
        "url": None,               # an empty field is saved as NULL
        "mine": True,              # you added it, so you can edit or delete it
        "my_status": None,         # you haven't applied to it
        "possible_repost": False,
    }


def test_a_company_is_found_by_its_name_whatever_the_capitals_and_spaces(client, user):
    """No second copy of the company. Industry describes the company (3NF), so a new posting
    can't change it."""
    company = new_company()
    add_posting(client, user, company, industry="Testing")
    companies_before = table_counts()["company"]
    second = add_posting(client, user, f"  {company.lower()} ", "Other Intern", industry="Changed")
    assert (second["company"], second["industry"]) == (company, "Testing")
    assert table_counts()["company"] == companies_before


def test_the_posting_list_shows_what_relates_to_you(client, user, other_user):
    """Everyone gets every posting, but mine, my_status and possible_repost are about you."""
    company = new_company()
    first = add_posting(client, other_user, company, "Data Intern")["posting_id"]
    apply_to(client, user, first)
    repost = add_posting(client, other_user, company, "Data Intern")["posting_id"]  # same company and title, newer

    mine = {p["posting_id"]: p for p in client.get("/api/postings", headers=user.headers).json()}
    theirs = {p["posting_id"]: p for p in client.get("/api/postings", headers=other_user.headers).json()}
    assert len(mine) == len(theirs) == db_value("SELECT COUNT(*) FROM job_posting")
    # I applied to the first one, so the newer one could be a repost of it.
    assert (mine[first]["mine"], mine[first]["my_status"], mine[first]["possible_repost"]) == (False, "Applied", False)
    assert (mine[repost]["my_status"], mine[repost]["possible_repost"]) == (None, True)
    # The other account added both and applied to neither.
    assert (theirs[first]["mine"], theirs[first]["my_status"], theirs[repost]["possible_repost"]) == (True, None, False)
    # Real true/false, not MySQL's 1/0.
    assert all(isinstance(p["mine"], bool) and isinstance(p["possible_repost"], bool) for p in mine.values())


def test_edit_your_posting(client, user):
    posting = add_posting(client, user, new_company(), "QA Intern", url="https://example.com/job")
    r = client.put(f"/api/postings/{posting['posting_id']}", headers=user.headers, json={
        "company": posting["company"], "title": "QA Intern II", "job_type": "Full-time", "location": "Milwaukee, WI"})
    assert r.status_code == 200, r.text
    edited = r.json()
    # The form sends every field, so the link it left empty is now NULL.
    assert (edited["title"], edited["job_type"], edited["location"], edited["url"]) == \
        ("QA Intern II", "Full-time", "Milwaukee, WI", None)


def test_only_the_person_who_added_a_posting_can_edit_or_delete_it(client, user, other_user):
    posting = add_posting(client, other_user, new_company(), "QA Intern")
    url = f"/api/postings/{posting['posting_id']}"
    edited = client.put(url, headers=user.headers,
                        json={"company": posting["company"], "title": "Changed", "job_type": "Internship"})
    deleted = client.delete(url, headers=user.headers)
    assert edited.status_code == deleted.status_code == 403
    assert edited.json() == {"detail": "Only the person who added a posting can edit or delete it."}
    assert db_value("SELECT title FROM job_posting WHERE posting_id = %s", (posting["posting_id"],)) == "QA Intern"


def test_editing_or_deleting_a_posting_that_doesnt_exist_is_404(client, user):
    edited = client.put("/api/postings/99999999", headers=user.headers,
                        json={"company": new_company(), "title": "X", "job_type": "Internship"})
    deleted = client.delete("/api/postings/99999999", headers=user.headers)
    assert edited.status_code == deleted.status_code == 404


@pytest.mark.parametrize("change", [
    pytest.param({"title": ""}, id="empty title"),
    pytest.param({"title": "   "}, id="title of only spaces"),
    pytest.param({"title": "T" * 151}, id="151-character title"),
    pytest.param({"company": ""}, id="empty company"),
    pytest.param({"job_type": "Part-time"}, id="a job type the form doesn't offer"),
    pytest.param({"url": "not a link"}, id="a link that isn't a link"),
    pytest.param({"url": "javascript:alert(1)"}, id="a javascript: link (it would run when clicked)"),
])
def test_a_posting_with_bad_input_is_refused(client, user, change):
    before = table_counts()
    r = client.post("/api/postings", headers=user.headers,
                    json={"company": new_company(), "title": "QA Intern", "job_type": "Internship", **change})
    assert r.status_code == 422, r.text
    assert table_counts() == before  # nothing was saved


def test_a_title_can_be_150_characters(client, user):
    """The longest that fits the VARCHAR(150) column (151 is refused above)."""
    assert add_posting(client, user, new_company(), "T" * 150)["title"] == "T" * 150


def test_a_posting_someone_applied_to_cant_be_deleted(client, user, other_user):
    """ON DELETE RESTRICT keeps an application from losing its posting. Regression test: this used to
    crash with a 500, because MySQL reports the error to the app's login as 1217, not 1451."""
    posting = add_posting(client, user, new_company(), "QA Intern")
    application = apply_to(client, other_user, posting["posting_id"])
    url = f"/api/postings/{posting['posting_id']}"
    refused = client.delete(url, headers=user.headers)
    assert refused.status_code == 409
    assert refused.json() == {"detail": f"Can't delete QA Intern at {posting['company']}: someone applied to it."}
    # Once that application is deleted, the posting can go.
    assert client.delete(f"/api/applications/{application['application_id']}", headers=other_user.headers).status_code == 204
    assert client.delete(url, headers=user.headers).status_code == 204
    listed = [p["posting_id"] for p in client.get("/api/postings", headers=user.headers).json()]
    assert posting["posting_id"] not in listed


def test_text_that_looks_like_sql_is_saved_as_plain_text(client, user):
    """SQL injection: every query takes input as %s parameters, so this is only an odd name."""
    company = new_company("Robert'); DROP TABLE job_posting; --")
    posting = add_posting(client, user, company, "x' OR '1'='1")
    assert (posting["company"], posting["title"]) == (company, "x' OR '1'='1")
    assert db_value("SELECT COUNT(*) FROM job_posting WHERE posting_id = %s", (posting["posting_id"],)) == 1
