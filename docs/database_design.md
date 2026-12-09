# Database design

The final design of the `jobtrail` database (MySQL 8.0): 4 tables, built by [`database/schema.sql`](../database/schema.sql). How a request reaches it is in the [data-flow diagram](data_flow.png).

## ERD

![ERD of the 4 tables: app_user, company, job_posting and application, with their keys and relationships](erd.png)

`erd.png` is [`erd.html`](erd.html) rendered in headless Chrome. It matches `schema.sql` column for column.

How to read it:

- **company to job_posting:** a company has zero or many postings, and each posting belongs to exactly one company (`company_id` is NOT NULL).
- **app_user to job_posting:** a user adds zero or many postings. Each posting was added by zero or one user, because `created_by` becomes NULL if that user is deleted.
- **app_user to job_posting, many-to-many, through application:** a user applies to many postings, and a posting gets applications from many users. Each application row is one user and one posting, and UNIQUE (user_id, posting_id) allows only one per pair (Rule 1).

## Tables and keys

| Table | Primary key | Other keys | One row per |
|---|---|---|---|
| app_user | user_id | email (UNIQUE) | account |
| company | company_id | name (UNIQUE) | company |
| job_posting | posting_id | company_id → company, created_by → app_user | posting, shared by all users |
| application | application_id | (user_id, posting_id) UNIQUE; user_id → app_user, posting_id → job_posting | user per posting: the many-to-many between users and postings |

## Normalization rationale

- **1NF:** every column holds one value. An application has one current status, and no table has lists or repeated groups of columns.
- **2NF:** application's natural key is the pair (user_id, posting_id). Its other columns (applied_on, applied_via, status, responded_on) describe that one application, so they depend on the whole pair, not on just the user or just the posting. The other tables have one-column keys, so they can't have partial dependencies.
- **3NF:** no column depends on another non-key column. Company details live in company, not job_posting. Storing them in job_posting would repeat them for every posting and create the transitive dependency posting → company → industry.
- **Calculated, not stored:** response rates, days to a reply and ghosted counts come from queries, so they can't go out of date.
- **Trade-off:** status is a column, so the database keeps only the current status and the first reply date, not every change. A status_event history table is a stretch goal.

## Business rules

| Rule | Enforced by | When it's broken | Tests |
|---|---|---|---|
| 1. One application per user per posting | MySQL: `uq_application_user_posting` | MySQL error 1062, which the API answers with 409 "You already applied to this posting." | P3, M1, U4 |
| 2. Only legal status moves | The API: `LEGAL_MOVES` in `backend/main.py` | 409 "Can't move from X to Y.", and the status doesn't change | P7 (all 64 from → to pairs), U6 |
| 3. No reply before the application | MySQL: `chk_application_reply_date` | MySQL error 3819 | M3 |
| 4. You only see and change your own applications | The API: every query on applications has `WHERE user_id = %s`, with the user id from your login token | 404 "Application not found.", so you can't tell that someone else's exists | P10, P11 |

Postings are shared, so everyone sees all of them, but only the person who added a posting can edit or delete it (403, test O5).

**Why Rule 2 is in the API, not in MySQL:** a CHECK constraint only sees the row being saved, so it can't compare the old status with the new one. The first draft ERD had MySQL enforce it: each `status_event` row pointed to an allowed move in a `status_transition` table. Cutting those tables (see [Changes since the first draft](#changes-since-the-first-draft)) moved the rule to the API. The trade-off is that SQL run straight in MySQL, not through the API, can skip Rule 2. Test P7 does that on purpose to set up each starting status. A BEFORE UPDATE trigger comparing `OLD.status` with `NEW.status` would close that gap.

## Constraints and delete rules

| Constraint | Enforces |
|---|---|
| uq_application_user_posting | Rule 1: one application per user per posting |
| chk_application_status | status is one of the 8 workflow values |
| chk_application_reply_date | Rule 3: responded_on can't be before applied_on (NULL = no reply yet, which passes) |
| fk_application_user, ON DELETE CASCADE | deleting a user deletes their applications |
| fk_posting_creator, ON DELETE SET NULL | a deleted user's postings stay, with created_by set to NULL |
| fk_posting_company and fk_application_posting, ON DELETE RESTRICT | a company with postings, or a posting someone applied to, can't be deleted |
| NOT NULL | email, password_hash, name, company name, title, company_id, user_id, posting_id, applied_on, applied_via, status |

Rules 2 and 4 are enforced in the API (see [Business rules](#business-rules)).

## Transactions

`transaction()` in `backend/main.py` gives each request one connection. It commits if every step works and rolls back if any step fails.

- **Logging an application at a new company:** the company (if it's new), the posting and the application are saved together. Test P6 makes the posting fail after the company was saved, and checks that the company was rolled back too.
- **Changing a status:** `SELECT … FOR UPDATE` locks the application until the commit, so nothing can change it between the Rule 2 check and the UPDATE.
- **Editing or deleting a posting:** the posting is locked the same way while the API checks who added it.

## Indexes

MySQL indexes every primary key and UNIQUE constraint on its own. It also adds an index for a foreign key unless an existing index already starts with that column.

| Index | Columns | Why |
|---|---|---|
| uq_application_user_posting | user_id, posting_id | Rule 1. Because user_id comes first, it also serves every "my applications" lookup and the user_id foreign key. |
| idx_application_user_applied | user_id, applied_on | Queries 3 (ghosted) and 5 (per week) find one user's applications by date. |
| idx_posting_company_title | company_id, title | Query 4 (reposts) matches postings on company and title. It also covers the company_id foreign key. |
| uq_app_user_email, uq_company_name | email; name | Stop duplicates, and find a user at login or a company by name when adding a posting. |
| fk_application_posting, fk_posting_creator (added by MySQL) | posting_id; created_by | Foreign-key checks, and joins from a posting to its applications. |

## Changes since the first draft

- **8 tables cut to 4 (Nov 3).** The first draft ERD (Oct 29) also had `interview`, `status_event`, `application_status` and `status_transition`, plus columns like salary ranges and a generated `title_key`. I cut it to 4 tables so I could explain and defend all of it. Status became a column with a CHECK instead of a lookup table, Rule 2 moved to the API (above), and status history and interviews became stretch goals.
- **Applied → Interview allowed (Dec 2).** The proposal's workflow went Applied → Screen → Interview. Some companies skip the screen, so Rule 2 now allows Applied → Interview too. The schema didn't change: it was one line in `LEGAL_MOVES`, plus the tests' copy of the rule.
