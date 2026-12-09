# Test matrix: JobTrail

Joey LoDuca · CSC 3320 term project (solo) · last full run Dec 7, 2026

## How the tests were run

- **Automated (rows A–T):** 137 pytest tests in this folder, run against the `jobtrail` database as the app's own limited MySQL login. All 137 passed on Dec 7. The full output is in [test_results.txt](test_results.txt). To run them again, use `.venv\Scripts\python -m pytest` (see the README's "Tests" section). Rows A–M cover all 137 tests: 31 + 79 + 16 + 4 + 7.
- **In the browser (rows U):** checked in Chrome on Dec 2–3 during my Claude Code sessions, step by step with a screenshot after each step, plus a 29-check click-through script. I found the filter bug (U3) myself while using the app. Screenshots are in [evidence/](evidence/).
- **Responsible student:** Joey LoDuca for every row (solo project).
- **My part:** I had Claude Code test the use cases by hand in the real app as well, which found 3 problems the automated checks missed (B5–B7). Two rules the tests check are my calls: Applied → Interview (P7) and ghosted after 3 months (D3).

## Do the tests catch mistakes?

Claude Code wrote most of the code and these tests, so three things check that the tests aren't just agreeing with the code:

- The Rule 2 test (P7) writes out the allowed moves from my proposal instead of reusing the code's own list.
- The dashboard test (D3) checks all 6 queries against answers worked out by hand.
- On Dec 2, five bugs were put into the API on purpose, in memory only: allowing Applied → Offer, a login token lasting 24 hours, query 1 miscounting replies, no login check, and showing everyone's applications. The tests caught all five.

## What the instructions ask to test, and where

| Kind of test | Rows |
|---|---|
| Successful workflows | A1, A4, P1, P2, P12, O1, O3, O4, D2, D4, U1, U2, U4, U11 |
| Invalid input | A3, A8, P4, P9, O7, U5 |
| Duplicates and conflicts | A2, P3, M1, M6, U4 |
| Constraint violations and delete rules | O9, M1–M6 |
| Unauthorized actions | A10, A11, P10, P11, O5, M7 |
| Incomplete operations | P6 |
| Edge cases | A5, A7, P5, P8, D1, O6, O8, M3 |
| AI-assisted behavior | P7, D3, and the five planted bugs above |
| Security | A1, A6, A9, A10, A11, O10, M7 |

## A. Accounts, login and security (`test_accounts.py`)

| ID | Requirement | Setup | Action | Expected result | Actual result | Status | Evidence | Correction | Responsible |
|---|---|---|---|---|---|---|---|---|---|
| A1 | Passwords are saved only as bcrypt hashes | A new email | Sign up with the name and email padded with spaces and in capitals | 201 with a login token and the trimmed, lowercase email, never the hash. MySQL holds a 60-character `$2b$12$` hash that matches the password, and the account can log in | As expected | Pass | `test_signing_up_saves_only_a_bcrypt_hash_of_the_password` | None needed | Joey |
| A2 | One account per email | A test account | Sign up again with the same email in capitals | 409 "There's already an account with that email. Log in instead." | As expected | Pass | `test_an_email_can_have_only_one_account` | None needed | Joey |
| A3 | Sign-up checks every field (8 cases) | A new email for each case | Sign up with a 7-character password, an 8-character one, a 72-byte one, a 73-byte one, an email with no @, a name of only spaces, a 101-character name, and no password | 422 and nothing saved for the bad ones. 201 for 8 characters and 72 bytes, and that password logs in | As expected | Pass | `test_sign_up_checks_each_field` (8 cases) | None needed | Joey |
| A4 | The demo logins work, and every stored password is a hash | Seed data | Log in as alex@example.com and sam@example.com with the demo password, then count accounts without a bcrypt hash | 200 for both, with no hash in the reply. 0 accounts without a bcrypt hash | As expected | Pass after fix | `test_the_demo_logins_work` | B2: `seed.sql` had `placeholder-hash` for both demo users. Replaced with bcrypt hashes | Joey |
| A5 | Login ignores capitals and spaces in the email | A test account | Log in with the email in capitals, with spaces around it | Logs in as the same user | As expected | Pass | `test_login_ignores_capitals_and_spaces_in_the_email` | None needed | Joey |
| A6 | Login doesn't reveal which emails have an account (safe errors) | A test account | Log in with a wrong password, then with an unknown email | Both 401 with the same message: "Wrong email or password." | As expected | Pass | `test_a_wrong_password_and_an_unknown_email_get_the_same_answer` | None needed | Joey |
| A7 | A password too long for bcrypt doesn't crash login | A test account | Log in with a 73-byte password | 401, not a 500 | As expected | Pass | `test_a_password_too_long_for_bcrypt_is_just_wrong_at_login` | None needed | Joey |
| A8 | Login needs a password | A test account | Log in with no password field | 422 | As expected | Pass | `test_logging_in_without_a_password_is_refused` | None needed | Joey |
| A9 | The login token holds your user id and lasts 8 hours | A test account | Decode its token with `TOKEN_SECRET` | `sub` is the account's user id, and it expires in 7.9–8 hours | As expected | Pass | `test_the_login_token_holds_your_user_id_and_lasts_8_hours` | None needed | Joey |
| A10 | Every data call needs a login (9 cases) | None | Call each of the 9 data endpoints with no token | 401 "Log in first." and no table's row count changes | As expected | Pass | `test_every_data_call_needs_a_login` (9 cases) | None needed | Joey |
| A11 | Forged and bad tokens are refused (6 cases) | A test account | Get `/api/applications` with a made-up token, one signed with another secret, an unsigned one (`alg: none`), one with no expiry, an expired one, and the real token with the user id inside changed to 1 | 401 for all six: "Your login expired. Log in again." for the expired one, "Log in first." for the rest | As expected | Pass | `test_a_bad_login_token_is_refused` (6 cases) | None needed | Joey |

## P. Applications: CRUD area 1, Rules 1, 2 and 4 (`test_applications.py`)

| ID | Requirement | Setup | Action | Expected result | Actual result | Status | Evidence | Correction | Responsible |
|---|---|---|---|---|---|---|---|---|---|
| P1 | Log an application at a new company: company, posting and application saved in one transaction | A test account | Log an application with a new posting | 201 at Applied with no reply date. Exactly 1 company, 1 posting and 1 application added | As expected | Pass | `test_log_an_application_with_a_new_company_and_posting` | None needed | Joey |
| P2 | Apply to a posting already in the list | A posting another account added | Apply to it, dated 3 days ago | 201 with that title and date, at Applied | As expected | Pass | `test_apply_to_a_posting_already_in_the_list` | None needed | Joey |
| P3 | Rule 1: one application per posting | An application to a posting | Apply to the same posting again | 409 "You already applied to this posting." | As expected | Pass | `test_you_cant_apply_to_the_same_posting_twice` | None needed | Joey |
| P4 | Bad input is refused (5 cases) | A posting | Log an application with both a posting_id and a new posting, with neither, with tomorrow's date, with the source "Indeed", and with the date "yesterday" | 422 each time, and nothing saved | As expected | Pass | `test_logging_an_application_with_bad_input_is_refused` (5 cases) | None needed | Joey |
| P5 | Applying to a posting that doesn't exist | A test account | Apply to posting 99999999 | 404 "Posting not found." | As expected | Pass | `test_applying_to_a_posting_that_doesnt_exist_is_404` | None needed | Joey |
| P6 | All or nothing: if one step fails, nothing is saved | None | Log an application at a new company for a user id that doesn't exist. Step 1 saves the company, then step 2 (the posting) breaks a foreign key | A MySQL error. The company from step 1 is rolled back, and no table changes | As expected | Pass | `test_if_one_step_fails_the_whole_transaction_is_undone` | None needed | Joey |
| P7 | Rule 2: only legal status moves (64 cases) | One application, set to each starting status directly in MySQL | Try all 64 from → to pairs | The 14 allowed moves: 200, and the first reply date becomes today (except Withdrawn). The other 50: 409 "Can't move from X to Y." and the status doesn't change | As expected | Pass | `test_every_status_change_follows_the_workflow` (64 cases) | Changed on Dec 2, my decision: Applied → Interview is now allowed, because some companies skip the screen | Joey |
| P8 | The first reply date isn't overwritten | An application at Screen whose reply came 3 days ago | Move it to Interview | `responded_on` stays 3 days ago (COALESCE) | As expected | Pass | `test_the_first_reply_date_stays_when_the_status_changes_again` | None needed | Joey |
| P9 | A status outside the 8 is refused | An application | Change its status to "Ghosted" | 422, before any SQL runs | As expected | Pass | `test_a_status_that_isnt_one_of_the_8_is_refused` | None needed | Joey |
| P10 | Rule 4: you only see your own applications | Two accounts with one application each | List applications as the first account | Only the first account's application | As expected | Pass | `test_you_only_see_your_own_applications` | None needed | Joey |
| P11 | Rule 4: you can't change or delete someone else's application | Another account's application | Change its status, then delete it | 404 "Application not found." for both (not 403, so you can't tell it exists), and its status is unchanged | As expected | Pass | `test_you_cant_change_or_delete_someone_elses_application` | None needed | Joey |
| P12 | Delete your own application | An application | Delete it, list applications, then delete it again | 204, an empty list, then 404 | As expected | Pass | `test_delete_your_application` | None needed | Joey |

## O. Postings: CRUD area 2 (`test_postings.py`)

| ID | Requirement | Setup | Action | Expected result | Actual result | Status | Evidence | Correction | Responsible |
|---|---|---|---|---|---|---|---|---|---|
| O1 | Add a posting at a new company | A test account | Add a posting with an empty link | 201. The empty link is saved as NULL, `mine` is true, `my_status` is null and `possible_repost` is false | As expected | Pass | `test_add_a_posting_with_a_new_company` | None needed | Joey |
| O2 | A company is found by name whatever the capitals and spaces, and keeps its industry (3NF) | A posting at a company with industry "Testing" | Add a posting at the same name in lowercase with spaces, with industry "Changed" | No second company row, and the industry stays "Testing" | As expected | Pass | `test_a_company_is_found_by_its_name_whatever_the_capitals_and_spaces` | None needed | Joey |
| O3 | The shared list shows what relates to you, including possible reposts | Another account adds a posting, I apply to it, then they add a newer one with the same company and title | List postings as each account | Both see every posting. `mine` and `my_status` are per user, and only I see the newer one as a possible repost. Values are true/false, not 1/0 | As expected | Pass | `test_the_posting_list_shows_what_relates_to_you` | None needed | Joey |
| O4 | Edit your own posting | A posting I added, with a link | Change the title, job type and location, leaving the link empty | 200 with the new values, and the link is now NULL | As expected | Pass | `test_edit_your_posting` | None needed | Joey |
| O5 | Only the person who added a posting can edit or delete it | A posting another account added | Edit it, then delete it | 403 "Only the person who added a posting can edit or delete it." and the title is unchanged | As expected | Pass | `test_only_the_person_who_added_a_posting_can_edit_or_delete_it` | None needed | Joey |
| O6 | Editing or deleting a posting that doesn't exist | A test account | Edit and delete posting 99999999 | 404 for both | As expected | Pass | `test_editing_or_deleting_a_posting_that_doesnt_exist_is_404` | None needed | Joey |
| O7 | Bad input is refused (7 cases) | A test account | Add a posting with an empty title, a title of only spaces, a 151-character title, an empty company, the job type "Part-time", the link "not a link", and a `javascript:` link | 422 each time, and nothing saved | As expected | Pass | `test_a_posting_with_bad_input_is_refused` (7 cases) | None needed | Joey |
| O8 | The longest title fits | A test account | Add a posting with a 150-character title | 201, with the whole title saved | As expected | Pass | `test_a_title_can_be_150_characters` | None needed | Joey |
| O9 | A posting someone applied to can't be deleted (ON DELETE RESTRICT) | My posting, which another account applied to | Delete it. Then delete their application and delete the posting again | 409 "Can't delete … someone applied to it." Once the application is gone: 204, and it's off the list | As expected | Pass after fix | `test_a_posting_someone_applied_to_cant_be_deleted` (regression test) | B1: this crashed with a 500. The API now catches MySQL errors 1217 and 1451 | Joey |
| O10 | Text that looks like SQL is saved as plain text (SQL injection) | A test account | Add the company `Robert'); DROP TABLE job_posting; --` with the title `x' OR '1'='1` | Both saved exactly as typed, and the posting exists | As expected | Pass | `test_text_that_looks_like_sql_is_saved_as_plain_text` | None needed | Joey |

## D. Dashboard queries (`test_dashboard.py`)

| ID | Requirement | Setup | Action | Expected result | Actual result | Status | Evidence | Correction | Responsible |
|---|---|---|---|---|---|---|---|---|---|
| D1 | A new account has an empty dashboard | A new account | List applications and get `/api/stats` | An empty list, and all 6 charts empty | As expected | Pass | `test_a_new_account_has_no_applications_and_6_empty_charts` | None needed | Joey |
| D2 | The API runs `queries.sql` for whoever is logged in | Demo users Alex and Sam | Get `/api/stats` as each, and run `queries.sql` straight in MySQL for each | The API's results match `queries.sql` for each user, and Alex's differ from Sam's | As expected | Pass | `test_the_api_runs_queries_sql_for_whoever_is_logged_in` | None needed | Joey |
| D3 | All 6 queries match answers worked out by hand | A new account with 10 made-up applications and one repost | Get `/api/stats` | Every chart matches the hand-worked answer, including 2 of 3 rounding to 67%, two companies tied at rank 2 followed by rank 4, and HAVING leaving out a company with 1 application | As expected | Pass | `test_each_chart_matches_a_history_worked_out_by_hand` | None needed | Joey |
| D4 | The dashboard follows every create, update and delete | A new account | Log an application, move it to Screen, add a repost, rename the repost, then delete the application | The right charts change after each step, and all are empty at the end | As expected | Pass | `test_the_dashboard_follows_each_change` | None needed | Joey |

## M. Rules MySQL enforces itself (`test_database.py`)

These send SQL straight to MySQL as the app's limited login, skipping the API.

| ID | Requirement | Setup | Action | Expected result | Actual result | Status | Evidence | Correction | Responsible |
|---|---|---|---|---|---|---|---|---|---|
| M1 | Rule 1 in MySQL: UNIQUE (user_id, posting_id) | An application | Insert a second application for the same user and posting | Error 1062 (duplicate) | As expected | Pass | `test_one_application_per_user_per_posting` | None needed | Joey |
| M2 | CHECK: the status is one of the 8 | An application | Set its status to 'Ghosted' | Error 3819 (CHECK failed) | As expected | Pass | `test_the_status_has_to_be_one_of_the_8` | None needed | Joey |
| M3 | Rule 3: no reply before the application | An application from 5 days ago | Set `responded_on` to the day before `applied_on`, then to the same day | Error 3819 for the day before. The same day is allowed | As expected | Pass | `test_no_reply_before_the_application` | None needed | Joey |
| M4 | ON DELETE RESTRICT on postings and companies | A company, posting and application | Delete the posting, then the company | Both refused (error 1217 or 1451) | As expected | Pass | `test_a_posting_or_company_in_use_cant_be_deleted` | None needed | Joey |
| M5 | ON DELETE CASCADE and SET NULL | An account with an application to a posting it added | Delete the account in MySQL | Its application is deleted, and the posting stays with `created_by` NULL | As expected | Pass | `test_deleting_an_account_deletes_its_applications_but_keeps_its_postings` | None needed | Joey |
| M6 | Emails and company names are unique whatever the capitals | A test account and company | Insert the email in capitals and the company in lowercase | Error 1062 for both | As expected | Pass | `test_emails_and_company_names_are_unique_whatever_the_capitals` | None needed | Joey |
| M7 | Least privilege: the app's login can only read and change rows | The app's MySQL login | Run SHOW GRANTS, then try CREATE TABLE | Only USAGE plus SELECT, INSERT, UPDATE and DELETE on `jobtrail`. CREATE TABLE refused with error 1142 | As expected | Pass | `test_the_apps_mysql_login_can_only_read_and_change_rows` | None needed | Joey |

## T. The test run itself (`conftest.py`)

| ID | Requirement | Setup | Action | Expected result | Actual result | Status | Evidence | Correction | Responsible |
|---|---|---|---|---|---|---|---|---|---|
| T1 | The tests leave the database as they found it | Any data | Run the whole suite | Every row the tests add (emails starting `zz.test.`, companies named `ZZ Test … (delete me)`) is deleted, and every table has the same row count as before | As expected | Pass | The `database_left_as_found` fixture; no error in `test_results.txt` | One Dec 2 run reported an error here because I was using the app during the run. Rerun with the app idle: passed. The README says not to use the app while the tests run | Joey |

## U. In the browser (Dec 2–3)

Setup for every row: the demo data from `database\setup.py`, with the API and website running, logged in as Alex unless the row says otherwise. Screenshot names refer to files in [evidence/](evidence/).

| ID | Requirement | Setup | Action | Expected result | Actual result | Status | Evidence | Correction | Responsible |
|---|---|---|---|---|---|---|---|---|---|
| U1 | Logging in and out in the app | Logged out | Open the app, log in with a wrong password, then as Alex; log out and open a page; log in as Sam | The login page first, an error for the wrong password, Alex's dashboard, back to login after logging out, and Sam sees only Sam's 3 applications | As expected | Pass | Click-through script (29 checks); `01-login-page.png`, `02-dashboard.png` | None needed | Joey |
| U2 | The Applications tabs and search | Alex's 17 demo applications | Click All, Open and Closed, and search inside each | 17, 15 and 2 applications, and search works within each tab | As expected | Pass | `03-applications-all.png`, `04-applications-closed.png` | None needed | Joey |
| U3 | The Postings filters | Logged in as Sam, Dec 2 data (20 postings) | Click Not applied yet, then add Internship; click All; click Full-time, then Not applied yet | 17, 9, 20 and 8 postings, with "All" lit only when no other filter is on | At first "All" stayed lit with "Not applied yet" on (`35-filter-on.png`). After the fix, as expected | Pass after fix | `40-all-unlit-not-applied.png` | B8 | Joey |
| U4 | Apply from the list, and Rule 1 in the page | A posting Alex hasn't applied to | Apply with the Apply button and with "Pick a posting"; press Back and save again | Both work, postings you applied to are greyed out, and saving again says "You already applied to this posting." | As expected | Pass | `16-apply-again-same-posting.png` | None needed | Joey |
| U5 | Bad input in the forms | The Log application, Postings and Sign-up forms | Save a future date, empty fields, bad links, a 151-character title and a short password | Each refused with a plain message you can see, and nothing saved | Refused and nothing saved, but the message could be out of view (`18-bad-future-date.png`), and some were in programmer wording (`23-signup-spaces-name.png`). After the fixes, as expected | Pass after fix | `27-fix1-future-date.png`, `33-fix3-signup.png`, `20-bad-javascript-link.png`, `21-bad-long-title.png` | B5, B7 | Joey |
| U6 | Status moves in the dropdown | Applications at each open stage | Withdraw, reject, accept and decline; try skipping a step, going backwards, and changing a final status | Legal moves save, and the rest are refused with a message you can see | On a row low in the list, a refused move just snapped back with no message in view (`25-refused-move-far-down.png`). After the fix, as expected | Pass after fix | `24-status-moves-done.png`, `29-fix1-refused-move-low-row.png` | B5 | Joey |
| U7 | Edit a posting, and cancel an edit | A posting Alex added, low in the list | Click its Edit pencil, change it and save; cancel another edit | The form comes into view with the cursor in Company, the change saves, and cancel saves nothing and resets the form | Edit seemed to do nothing, because the form was out of view (`10-posting-edit-open.png`). After the fix, as expected | Pass after fix | `30-fix2-edit-wide-window.png`, `32-fix2-edit-wide-with-message.png`, `12-posting-edit-cancelled.png` | B6 | Joey |
| U8 | The weekly chart shows the newest week | Alex's demo data in a 1280-pixel-wide window | Open the dashboard after logging a new application | The newest week is visible | The newest weeks were cut off on the right (`chart-before-13-weeks-1280.png`). After the fix, as expected | Pass after fix | `chart-after-13-weeks-1280.png` | B3 | Joey |
| U9 | One-step reset before a demo | Data changed by clicking around | Run `.venv\Scripts\python database\setup.py` | Alex is back to the demo data: 7 Applied, 3 Screen, 3 Interview, 2 Offer, 1 Rejected and 1 Withdrawn | As expected | Pass after fix | Dec 2 session (output not saved) | B4 | Joey |
| U10 | The README's run steps work as written | A terminal in the repo folder | Follow "Run the app" exactly | The API starts on port 8000, the website on 5173, and the page loads data | As expected after the fix | Pass after fix | Dec 2 session (output not saved) | B9 | Joey |
| U11 | Export applications as a PDF | The Applications page | Export the full list, a filtered list and a 45-row list; filter down to nothing | A PDF of what's on screen that names the filter; 45 rows split onto 2 pages with the headings repeated; the button is greyed out when nothing is listed | As expected (Dec 3) | Pass | `41-apps-export-button.png`, `45-apps-export-disabled.png` | None needed | Joey |

## Bugs found and fixed

| Bug | What was wrong | How it was found | Fix | Rows |
|---|---|---|---|---|
| B1 | Deleting a posting someone applied to crashed with a 500 | Building the postings CRUD (Dec 2): MySQL reports the blocked delete to the app's limited login as error 1217, and the API only caught 1451 | The API catches both codes and answers 409 with a clear message; a regression test guards it | O9 |
| B2 | The demo logins couldn't work: `seed.sql` had `placeholder-hash` as both passwords | Adding login (Dec 2) | Real bcrypt hashes of the demo password in `seed.sql` | A4 |
| B3 | The weekly chart hid the newest week at laptop width | Reviewing the demo data, then checking in the browser at 1280 and 1440 pixels (Dec 2) | The chart starts scrolled to the newest week | U8 |
| B4 | Old test clicks skewed the dashboard, with no one-step reset | Reviewing the demo data (Dec 2) | `setup.py` loads `demo_data.sql` too | U9 |
| B5 | Error messages could be out of view, so Save or a status change seemed to do nothing | Testing in the browser step by step (Dec 2) | Messages stay pinned to the top of the window | U5, U6 |
| B6 | Edit seemed to do nothing for postings low in the list | Testing in the browser step by step (Dec 2) | Clicking Edit scrolls to the form and puts the cursor in Company. A second fix stopped a message from covering the form | U7 |
| B7 | Some error messages were in programmer wording, like "name: String should have at least 1 character" | Testing in the browser step by step (Dec 2) | `frontend/src/api.js` turns them into plain sentences, like "Company can't be blank." | U5 |
| B8 | "All" stayed highlighted when "Not applied yet" was on | I found it while using the app (Dec 2) | "Not applied yet" turns "All" off | U3 |
| B9 | The README was missing `npm install` and the Node.js 22 requirement | Following the README to add run steps (Dec 2) | Both added | U10 |

Not a bug: on Dec 2 I decided to allow Applied → Interview (P7).

## Known limitations (found, not fixed)

- Logging out doesn't cancel the login token. It keeps working until it expires, 8 hours after login.
- There's no limit on wrong-password attempts.
- Sign-up says when an email already has an account (login doesn't).
- Deleting an application doesn't ask "Are you sure?"
- When a password is too long, the API's error reply repeats it back to your own browser (FastAPI's default).
