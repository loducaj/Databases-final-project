-- Extra demo data (fake): more open applications for Alex, so there are plenty of status
-- changes to try in the app, and more postings that nobody has applied to yet, so there are
-- plenty to apply to. Kept out of seed.sql so the hand-worked answers in queries.sql
-- still match. database/setup.py loads it after seed.sql (setup.py --seed-only leaves it out).
USE jobtrail;

INSERT INTO company (company_id, name, industry) VALUES
    (6, 'Harbor Logistics',    'Logistics'),
    (7, 'Pinecrest Bank',      'Finance'),
    (8, 'Riverbend Analytics', 'Software');

INSERT INTO job_posting (posting_id, company_id, title, job_type, location, created_by) VALUES
    (11, 6, 'Software Engineer Intern', 'Internship', 'Milwaukee, WI',   1),
    (12, 6, 'Data Engineer',            'Full-time',  'Milwaukee, WI',   1),
    (13, 7, 'Application Developer',    'Full-time',  'Chicago, IL',     1),
    (14, 7, 'QA Engineer Intern',       'Internship', 'Chicago, IL',     1),
    (15, 8, 'Machine Learning Intern',  'Internship', 'Remote',          1),
    (16, 3, 'Full Stack Developer',     'Full-time',  'Remote',          1),
    (17, 5, 'Embedded Software Intern', 'Internship', 'Minneapolis, MN', 1),
    (18, 2, 'Cloud Engineer',           'Full-time',  'Chicago, IL',     1);

-- All Alex's (user 1): 3 Applied, 2 Screen, 2 Interview, 1 Offer.
INSERT INTO application (application_id, user_id, posting_id, applied_on, applied_via, status, responded_on) VALUES
    (13, 1, 11, '2026-11-10', 'Handshake',    'Applied',   NULL),
    (14, 1, 12, '2026-11-12', 'LinkedIn',     'Applied',   NULL),
    (15, 1, 13, '2026-11-03', 'Company site', 'Applied',   NULL),
    (16, 1, 14, '2026-10-20', 'Handshake',    'Screen',    '2026-10-27'),
    (17, 1, 15, '2026-10-22', 'Referral',     'Screen',    '2026-10-30'),
    (18, 1, 16, '2026-10-08', 'Company site', 'Interview', '2026-10-15'),
    (19, 1, 17, '2026-10-01', 'Handshake',    'Interview', '2026-10-09'),
    (20, 1, 18, '2026-09-21', 'Referral',     'Offer',     '2026-09-29');

-- Postings nobody has applied to yet (20 of them): jobs to apply to in a demo, and plenty for the
-- "Not applied yet" filter. Sam (user 2) added most of them, so Alex sees them without the edit and
-- delete buttons; Alex (user 1) added 6, which he can edit. No company + title repeats an earlier
-- posting, so none of them is flagged as a possible repost, and the dashboard doesn't change.
INSERT INTO company (company_id, name, industry) VALUES
    (9,  'Copperline Automotive', 'Automotive'),
    (10, 'Ironbridge Security',   'Cybersecurity'),
    (11, 'Bluestone Retail',      'Retail'),
    (12, 'Oakline Education',     'Education');

INSERT INTO job_posting (posting_id, company_id, title, job_type, location, created_by) VALUES
    (19, 1,  'Robotics Software Intern',       'Internship', 'Milwaukee, WI',   2),
    (20, 1,  'Manufacturing Systems Engineer', 'Full-time',  'Milwaukee, WI',   1),
    (21, 2,  'Health Informatics Intern',      'Internship', 'Chicago, IL',     2),
    (22, 2,  'Security Analyst',               'Full-time',  'Chicago, IL',     2),
    (23, 3,  'Mobile Developer Intern',        'Internship', 'Remote',          1),
    (24, 3,  'DevOps Engineer',                'Full-time',  'Remote',          2),
    (25, 4,  'Data Science Intern',            'Internship', 'Madison, WI',     2),
    (26, 4,  'Business Intelligence Analyst',  'Full-time',  'Madison, WI',     1),
    (27, 5,  'Firmware Engineer Intern',       'Internship', 'Minneapolis, MN', 2),
    (28, 5,  'Systems Engineer',               'Full-time',  'Minneapolis, MN', 1),
    (29, 6,  'Supply Chain Analyst Intern',    'Internship', 'Milwaukee, WI',   2),
    (30, 7,  'Cybersecurity Intern',           'Internship', 'Chicago, IL',     2),
    (31, 8,  'Data Analyst',                   'Full-time',  'Remote',          1),
    (32, 8,  'Analytics Engineer Intern',      'Internship', 'Remote',          2),
    (33, 9,  'Embedded Systems Intern',        'Internship', 'Detroit, MI',     2),
    (34, 9,  'Software Test Engineer',         'Full-time',  'Detroit, MI',     2),
    (35, 10, 'Security Engineering Intern',    'Internship', 'Remote',          2),
    (36, 10, 'Network Engineer',               'Full-time',  'Chicago, IL',     1),
    (37, 11, 'Web Developer Intern',           'Internship', 'Milwaukee, WI',   2),
    (38, 12, 'Software Developer Intern',      'Internship', 'Madison, WI',     2);
