# AI-Use Summary: JobTrail

Joey LoDuca · CSC 3320 term project (solo) · December 2026

Dr. Ukegbu told me a summary of how I used AI was fine, so this file is my AI evidence. It replaces the detailed log, `ai_use_log.md`, which is still in the Git history. Instead of separate annotated conversations, each example below shows my prompt, what the AI did and what I decided: accepted, revised or rejected. How I checked its work has its own section near the end. The prompts below are copied from my Claude Code chat history, with the spelling fixed and the wording left alone. Claude Code helped me find them and draft this summary on Dec 7.

## Tool and how I used it

I used **Claude Code** for the project, from choosing the topic to the final checks before the presentation.

- **Planning:** choosing the topic, writing proposal ideas, and cutting the scope to something I could defend.
- **Building:** the schema from my ideas, the FastAPI back end, the React front end, and the tests.
- **Understanding:** asking it to explain code and SQL before I kept them.
- **Checking:** comparing the project with the assignment, and testing the app.

I made the calls on scope, business rules and design. I checked its work with tests, by using the app, and with query answers worked out by hand and had AI help me out if I got stuck.

## Example prompts

### Choosing the project and its scope

| My prompt | What the AI did | What I decided |
|---|---|---|
| "Which project ideas would provide the most manageable implementation while still satisfying all the project requirements?" (Oct 29) | Ranked three ideas that meet the solo minimums: a dining-hall ratings app (easiest to build), a job-application tracker (easiest to defend) and a coffee-shop ordering app. Its first suggestion, earlier in the chat, had been a meal-prep planner. | **Accepted** the job tracker. I've sent over 200 applications this fall, so I know the problem well. Passed on the meal-prep planner. |
| "Can we evaluate whether all eight tables are necessary to meet the project's functional and database requirements?", then "Could we simplify the database design to the minimum of four tables while maintaining the core functionality? I want to keep the project scope manageable enough that I can fully understand, implement, and explain every component." (Nov 3) | First recommended keeping all 8 tables. Then redid the design with 4: status became one column with a CHECK constraint, the allowed status moves moved into the back end, and status history and interview tracking became stretch goals. | **Revised**, the biggest change in the project: a design I can explain beat a bigger one. **Checked:** I asked "Can we verify the minimum database requirements for the term proposal, particularly the required number of tables, before finalizing the design?" and confirmed 4 tables is exactly the solo minimum. |

### Database design

| My prompt | What the AI did | What I decided |
|---|---|---|
| "Is it necessary to have separate tables for skills and programming languages, considering they represent only one component of the information displayed for each job posting? Would incorporating this information directly into the existing design be a simpler approach?" (Oct 29) | Its first design had 10 tables, including `skill` and a `posting_skill` link table. | **Rejected.** Both tables were dropped. `application` is still the many-to-many the project needs. |
| "I don't think the 21-day threshold is a realistic assumption for determining whether an application has been ghosted. Could we revise this timeframe to three months to better reflect the potential response times of employers?" (Oct 29) | Had assumed an application counts as ghosted after 21 days with no status change. | **Revised** to 3 months. Query 3 uses `INTERVAL 3 MONTH`. |

### Repo and security

| My prompt | What the AI did | What I decided |
|---|---|---|
| "Can you help me locate the existing project repository in my VS Code workspace and verify its current structure? I want to make sure we're working with the repository I previously created rather than assuming it hasn't been set up yet." (Nov 18) | It had just told me the repo, schema and queries "don't exist yet", because it had only looked on GitHub and in my proposal folder. | **Rejected** that claim, since I'd built the repo on Nov 5. It found the repo at `C:\jobtrail`, said it had been wrong, and checked that `.env` had never been committed before pushing to GitHub. Then I told it "ok don't commit anymore", so I control the repo's history. |
| "Is using a .env file, along with adding it to .gitignore, a secure approach for storing API keys and database credentials during local development? Are there any additional precautions I should take to prevent sensitive information from being exposed?" (Nov 19) | Said yes for local development, since it keeps passwords out of the code and off GitHub, but warned that `.env` is still a plain-text file anyone using my computer could read. | **Accepted.** Passwords live only in `.env`, and the app connects to MySQL as a limited user that can only read and change rows. |

### Back end and business rules

| My prompt | What the AI did | What I decided |
|---|---|---|
| "Can you walk me through how the SQL query works within the PATCH API endpoint? Specifically, I'd like to understand how the UPDATE statement modifies an application's status, how the row is located and protected during the operation, and how the query prevents unsafe input from affecting the database." (Nov 19) | Walked me through `change_status` in `backend/main.py`: the `SELECT … FOR UPDATE` that finds and locks the row, the `UPDATE` with `%s` placeholders so nothing in a request can change the SQL, and `COALESCE`, which fills in the first reply date only if it's empty. | **Accepted** once I understood it. **Checked:** the API refuses Rejected → Interview (409), another user's application (404) and a made-up status (422), and the tests cover all three. |
| "Could we revise the allowed status transitions to let an application move directly from Applied to Interview? Some companies may skip the screening stage, so I think the workflow should account for that possibility. Also, could you clarify whether the screening stage typically refers to an initial phone interview?" (Dec 2) | The proposal only allowed Applied → Screen → Interview. It changed one line in the allowed moves and in the tests' copy of the rule. | **Revised** Rule 2, my decision, because some companies skip the screen. **Checked:** all 64 from → to status pairs are tested, and all 137 tests pass. |

### Front end

| My prompt | What the AI did | What I decided |
|---|---|---|
| "Since I need to demonstrate one complete end-to-end workflow, I want to show how a feature connects the frontend, API, and database. Could we start by developing the React frontend and then connect each component to demonstrate the entire process?" (Nov 18) | Built a React page that lists my applications with a status dropdown, then the two API calls behind it: list my applications, and change a status. | **Accepted.** This is the workflow I demoed at the Week 12 check-in. |
| "Why does the 'All' filter remain highlighted when I select 'Not Applied Yet'? Shouldn't selecting a specific filter automatically deactivate 'All' since I'm narrowing the results to applications that have not yet been submitted? Could we adjust the filter behavior to reflect that?" (Dec 2) | Explained that "All" meant all job types, and recommended renaming it to "All types". | **Rejected** its pick. Clicking "Not applied yet" now turns "All" off. It tested each filter combination in Chrome. |

### Testing

| My prompt | What the AI did | What I decided |
|---|---|---|
| "Could we begin developing a comprehensive test suite for the application? I want to make sure the core functionality, database operations, authentication, and application requirements are all properly tested." (Dec 2) | Wrote 137 pytest tests: sign-up and login, every status move, privacy between users, the all-or-nothing transaction, the database constraints, and the 6 dashboard queries against answers worked out by hand. | **Accepted.** **Checked:** all 137 pass (`python -m pytest`), and they delete every row they add. |
| "Have we verified the application's use cases through actual browser interaction, rather than relying exclusively on automated tests? Could you manually test the main user workflows to identify any usability issues or unexpected behavior that automated testing might overlook?", then "Can you do those by hand" (Dec 2) | Its automated browser test had passed all 29 of its checks. Testing by hand found 3 problems it missed: error messages could show up off screen, the Edit button didn't jump to the form, and some messages were worded for programmers ("String should have at least 1 character"). | **Accepted** the fixes. It re-tested each one by hand. |

### Checking my work against the assignment

| My prompt | What the AI did | What I decided |
|---|---|---|
| "Could you review my project repository against the final term project instructions and grading criteria? I want to identify which requirements I've already completed, what is still missing, and which tasks need to be prioritized before the final submission." (Dec 2), and the same question on Dec 7 | On Dec 2 the gaps were postings CRUD, real dashboard data, login and tests. On Dec 7 they were documents (this summary, a test matrix, diagrams, the report and slides) and pushing my work to GitHub. | **Accepted.** We built the Dec 2 list over the next two days, and the Dec 7 list became my plan for the final submission. |

## Accepted, revised, rejected

| Decision | Examples |
|---|---|
| Accepted | The job-tracker topic, the first end-to-end workflow, `.env` for passwords, the tests, the fixes from testing by hand |
| Revised | 8 tables cut to 4, ghosted after 3 months instead of 21 days, Applied → Interview allowed |
| Rejected | The meal-prep planner, the skill tables, "the repo doesn't exist yet", renaming "All" to "All types" |

## How I checked the AI's work

- **Answers worked out by hand.** Each dashboard query in `database/queries.sql` has its expected answer written above it, and `tests/test_dashboard.py` checks the queries against a history worked out by hand.
- **A failure case for every rule.** Illegal status moves, another user's data, applying twice and a transaction that fails halfway each have a test in `tests/`.
- **Using the app.** That's how I found the filter problem, and testing by hand found 3 problems the automated tests missed.
- **Explanations before keeping code.** I asked how the status update works, where the dashboard numbers are calculated, and how the whole app works.
- **Reviewing before it writes.** Before it added anything to my AI notes, I had it show me first: "Could you show me what you intend to add before making any changes?" (Nov 18).

## What I learned

- **A design I can explain beats a bigger one.** Cutting 8 tables to 4 means I can defend every table, query and rule myself.
- **AI can be confidently wrong.** It told me my repo didn't exist because it looked in the wrong places. I knew better because I'd built it.
- **Passing tests don't prove the app is easy to use.** All 137 tests and a 29-check browser test passed, and testing by hand still found 3 problems.
- **Its defaults aren't always right for my users.** The 21-day ghost rule, the skills table and the "All types" label made sense to the AI but not for a student tracking lots of applications.
- **Keep secrets out of the chat.** On Nov 5 my MySQL root password ended up in a chat, which the course says not to do. Passwords now live only in `.env`.
- **The plan and the reality were different.** My proposal said AI would mostly review my work. In practice it wrote most of the code while I set the direction, made the design calls and tested the results, so asking it to explain each part mattered more than I expected.
