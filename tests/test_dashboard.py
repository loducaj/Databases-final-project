"""The dashboard: GET /api/stats runs the 6 queries in database/queries.sql for whoever is logged in.

The main test gives a new account a made-up history and checks every chart against answers worked out
by hand, so it checks the SQL itself, not only that the API sends something back."""
from collections import Counter
from datetime import date, timedelta

from fastapi.encoders import jsonable_encoder

from db import get_connection
from helpers import (DEMO_PASSWORD, add_posting, get_stats, log_application, log_in, move, new_company,
                     posting_of)
from sqltools import sql_blocks

CHARTS = ["responseRate", "daysToReply", "ghosted", "reposts", "weekly", "companyRank"]  # queries 1-6, in order


def run_queries_sql(user_id):
    """The 6 queries in database/queries.sql run for one user, the way database/run_queries.py runs them."""
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SET @user_id = %s", (user_id,))
        results = []
        for title, _, sql in sql_blocks("queries.sql"):
            if title:  # the 6 numbered queries (the file's USE and SET lines have no title)
                cur.execute(sql)
                results.append(cur.fetchall())
        return results
    finally:
        conn.close()


def test_a_new_account_has_no_applications_and_6_empty_charts(client, user):
    assert client.get("/api/applications", headers=user.headers).json() == []
    assert get_stats(client, user) == {chart: [] for chart in CHARTS}


def test_the_api_runs_queries_sql_for_whoever_is_logged_in(client):
    """For both demo users, GET /api/stats must equal queries.sql run for that user (the same SQL
    that made docs/query_results.md)."""
    stats_of = {}
    for email in ("alex@example.com", "sam@example.com"):
        account = log_in(client, email, DEMO_PASSWORD)
        stats = get_stats(client, account)
        assert list(stats) == CHARTS
        # jsonable_encoder turns MySQL's DECIMAL numbers into JSON numbers, the way the API does.
        assert list(stats.values()) == jsonable_encoder(run_queries_sql(account.user_id))
        stats_of[email] = stats
    assert stats_of["alex@example.com"] != stats_of["sam@example.com"]  # each sees only their own


def test_each_chart_matches_a_history_worked_out_by_hand(client, user):
    """A new account logs the 10 applications below, then all 6 charts are checked. A status change
    is the first reply, and it happens today, so "30 days" = applied 30 days ago, replied today.

         company  posting         job type    source        applied       status now  first reply
      1  North    Data Intern     Internship  Company site  30 days ago   Rejected    30 days
      2  North    QA Intern       Internship  Referral      14 days ago   Screen      14 days
      3  North    Web Intern      Internship  LinkedIn       2 days ago   Applied      -
      4  South    Analyst         Full-time   Handshake    120 days ago   Applied      -  (ghosted)
      5  South    Engineer        Full-time   Referral       9 days ago   Interview    9 days
      6  West     Designer        Full-time   LinkedIn     100 days ago   Withdrawn    -  (not a reply)
      7  West     Developer       Full-time   LinkedIn       4 days ago   Offer        4 days
      8  East     Support Intern  Internship  Referral       1 day ago    Applied      -
      9  East     Sales Intern    Internship  Handshake      today        Applied      -
     10  Solo     Tutor           Internship  Company site   7 days ago   Screen       7 days

    Then a second "Data Intern" posting is added at North: a possible repost of #1's."""
    north, south, west, east, solo = (new_company(word) for word in ("North", "South", "West", "East", "Solo"))
    history = [  # company, posting, job type, source, applied how many days ago, status moves since
        (north, "Data Intern", "Internship", "Company site", 30, ["Rejected"]),
        (north, "QA Intern", "Internship", "Referral", 14, ["Screen"]),
        (north, "Web Intern", "Internship", "LinkedIn", 2, []),
        (south, "Analyst", "Full-time", "Handshake", 120, []),
        (south, "Engineer", "Full-time", "Referral", 9, ["Screen", "Interview"]),
        (west, "Designer", "Full-time", "LinkedIn", 100, ["Withdrawn"]),
        (west, "Developer", "Full-time", "LinkedIn", 4, ["Screen", "Interview", "Offer"]),
        (east, "Support Intern", "Internship", "Referral", 1, []),
        (east, "Sales Intern", "Internship", "Handshake", 0, []),
        (solo, "Tutor", "Internship", "Company site", 7, ["Screen"]),
    ]
    applications, applied_dates = [], []
    for company, title, job_type, source, days, moves in history:
        application = log_application(client, user, company, title, job_type, source, days_ago=days)
        move(client, user, application["application_id"], *moves)
        applications.append(application)
        applied_dates.append(date.today() - timedelta(days=days))
    repost = add_posting(client, user, north, "Data Intern")

    stats = get_stats(client, user)

    # 1. Response rate by source, highest first. Company site: #1 and #10 replied. Referral: #2 and #5
    #    of 3 (66.7% rounds to 67). LinkedIn: only #7 of 3 (#6 was withdrawn). Handshake: neither of 2.
    assert stats["responseRate"] == [
        {"source": "Company site", "applications": 2, "replies": 2, "reply_rate_pct": 100},
        {"source": "Referral", "applications": 3, "replies": 2, "reply_rate_pct": 67},
        {"source": "LinkedIn", "applications": 3, "replies": 1, "reply_rate_pct": 33},
        {"source": "Handshake", "applications": 2, "replies": 0, "reply_rate_pct": 0},
    ]
    # 2. Average days to a reply by job type: Internship (30 + 14 + 7) / 3 = 17.0, Full-time (9 + 4) / 2 = 6.5.
    #    The query has no ORDER BY, so the rows are sorted here before comparing.
    assert sorted(stats["daysToReply"], key=lambda row: row["job_type"]) == [
        {"job_type": "Full-time", "avg_days_to_reply": 6.5},
        {"job_type": "Internship", "avg_days_to_reply": 17.0},
    ]
    # 3. Ghosted: only #4 is still Applied 3+ months later (#6 is old too, but withdrawn).
    assert stats["ghosted"] == [{"company": south, "ghosted": 1}]
    # 4. Possible reposts: the newer "Data Intern" posting at North, same company and title as #1's.
    assert stats["reposts"] == [
        {"company": north, "title": "Data Intern", "applied_to": posting_of(applications[0]),
         "repost": repost["posting_id"]},
    ]
    # 5. Applications per week (YEARWEEK mode 1 = ISO weeks, Monday to Sunday) with a running total.
    #    Python's own calendar works out the weeks here, as a check on MySQL's.
    per_week = Counter()
    for applied in applied_dates:
        year, week, _ = applied.isocalendar()
        per_week[year * 100 + week] += 1
    running_total, expected_weeks = 0, []
    for year_week in sorted(per_week):
        running_total += per_week[year_week]
        expected_weeks.append({"year_week": year_week, "applications": per_week[year_week], "running_total": running_total})
    assert stats["weekly"] == expected_weeks
    assert running_total == 10
    # 6. Companies with 2+ applications, ranked by reply rate: North 2 of 3, then South and West tied at
    #    1 of 2 (both rank 2, so there's no rank 3), then East 0 of 2 at rank 4. Solo has only 1
    #    application, so HAVING leaves it out. Tied rows can come back in either order, so they're sorted.
    assert sorted(stats["companyRank"], key=lambda row: (row["company_rank"], row["company"])) == [
        {"company": north, "applications": 3, "replies": 2, "reply_rate_pct": 67, "company_rank": 1},
        {"company": south, "applications": 2, "replies": 1, "reply_rate_pct": 50, "company_rank": 2},
        {"company": west, "applications": 2, "replies": 1, "reply_rate_pct": 50, "company_rank": 2},
        {"company": east, "applications": 2, "replies": 0, "reply_rate_pct": 0, "company_rank": 4},
    ]


def test_the_dashboard_follows_each_change(client, user):
    """Create, update and delete each change exactly the charts they should."""
    company = new_company()
    application = log_application(client, user, company, "Data Intern", source="LinkedIn", days_ago=10)
    stats = get_stats(client, user)
    assert stats["responseRate"] == [{"source": "LinkedIn", "applications": 1, "replies": 0, "reply_rate_pct": 0}]
    assert [week["running_total"] for week in stats["weekly"]] == [1]
    assert stats["daysToReply"] == stats["reposts"] == []

    # Moving it to Screen is a reply today, 10 days after applying.
    move(client, user, application["application_id"], "Screen")
    stats = get_stats(client, user)
    assert stats["responseRate"] == [{"source": "LinkedIn", "applications": 1, "replies": 1, "reply_rate_pct": 100}]
    assert stats["daysToReply"] == [{"job_type": "Internship", "avg_days_to_reply": 10.0}]

    # A posting with the same company and title is a possible repost...
    repost = add_posting(client, user, company, "Data Intern")
    assert get_stats(client, user)["reposts"] == [
        {"company": company, "title": "Data Intern", "applied_to": posting_of(application), "repost": repost["posting_id"]},
    ]
    # ...until its title is changed.
    r = client.put(f"/api/postings/{repost['posting_id']}", headers=user.headers,
                   json={"company": company, "title": "Data Intern II", "job_type": "Internship"})
    assert r.status_code == 200, r.text
    assert get_stats(client, user)["reposts"] == []

    # With the application deleted, every chart is empty again.
    assert client.delete(f"/api/applications/{application['application_id']}", headers=user.headers).status_code == 204
    assert get_stats(client, user) == {chart: [] for chart in CHARTS}
