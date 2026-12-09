# Merge rules: people, jobs and applications

Rules first, results at the bottom. Implemented in `src/merge.py`, tested in `tests/test_merge.py`.

Principles that apply to every rule:

1. **Raw data is never changed.** The merge builds new tables next to it.
2. **Every merge is reversible.** A crosswalk keeps every source record ID and where it went. Undoing a merge means changing one crosswalk row.
3. **When in doubt, do not merge.** A missed match leaves two profiles for one person, which is untidy. A wrong match attaches one person's history, status or privacy request to someone else, which is harmful. Doubtful cases go to a review list for a human.
4. **The most restrictive privacy flag wins.** If any record for a person carries a deletion or do-not-contact request, the whole person is on hold.

## 1. People

### Keys

| Key | How it is built | Why |
|---|---|---|
| Phone key | Digits only, last 11 (area code plus number) | ATS B drops the country code in 217 of 250 rows, so the full number cannot be compared |
| Email key | Trimmed, lowercased, dots removed from the part before the @ | ATS B has uppercase, stray spaces and missing dots |
| Name key | Accents and case removed. "First two words" is used for comparison | ATS B cuts 17 names to two words and writes 27 in capitals |

### Decision table

| Phone key | Email key | Name | Decision |
|---|---|---|---|
| Same | Same, or first two words same | any | **Merge** |
| Same | Different | First two words different | Keep separate, send to review (recycled or shared phone) |
| Different | Same | any | Keep separate, send to review (shared email or new phone) |
| Different | Different | Full name same | Keep separate, logged as a homonym |
| Different | Different | Different | Different people |

Phone is the match key and email or name is the confirmation. Rejected alternatives:

| Alternative | Result on this data | Why rejected |
|---|---|---|
| Email as the key | 509 people. 11 emails are each used by two different people, never with the same full name. | Merges different people |
| Exact email | Finds 97 of the 110 true pairs | Misses 13 that differ only by dots, case or spaces |
| Full name | 12 names are each used by two different people, and 17 true pairs fail because B shortens names | Wrong in both directions |
| Fuzzy matching with a similarity score | Not tried | A threshold is hard to explain and defend, and the exact rules already reproduce the brief's 520 |

Risk I accept: two people in different countries could share the same last 11 digits. The confirmation step protects against it, since they would also need the same email or name.

### Which value survives (the person record)

| Field | Rule |
|---|---|
| `person_id` | New ID, `P-0001` onward, in order of first appearance. Neither ATS's ID is reused, because ATS B has no person ID. |
| Name | ATS A's if the person is in A. Otherwise ATS B's, converted from all capitals if needed. |
| Email | ATS A's if present. Otherwise ATS B's, trimmed and lowercased. Missing dots are not guessed back. |
| Phone | ATS A's if present (it has the country code). Otherwise ATS B's digits. |
| Country | ATS A's country field, else the phone's country code, else unknown. |
| `do_not_contact`, `deletion_requested` | True if any of the person's records says so. |

ATS A wins on contact fields because its formats are consistent, not because it is the system of record. That decision belongs to the architecture step.

## 2. Jobs

Two job records are the same job when **title, country and hiring manager are equal, they come from different ATS, and they were opened within 30 days of each other.**

| Field | Rule on merge |
|---|---|
| `job_id` | The record opened first keeps its ID. The other ID is kept in the crosswalk. |
| Opened date | Earliest |
| Status | Open if either record is open |
| Headcount | The larger value. Never the sum: the same openings were entered twice. If the two differ, flag for review. |
| Recruiter, department | From the surviving record. If they differ, flag for review. |

Rejected: matching on title alone (two countries could each have a "Data Analyst"), and matching translated titles such as "Analista Financeiro" to an English equivalent (no such pair exists here, and guessing translations would invent duplicates).

## 3. Applications

An application is one person on one job.

- **Different jobs:** a person in both ATS on different jobs has two real applications. Both are kept. Different statuses there are not a conflict.
- **Same merged job:** if a person has a record in each ATS for the same merged job, the two records become one application.

When two records collapse into one:

| Field | Rule |
|---|---|
| Surviving record | Hired beats everything. If both records are active, the one at the further stage wins, because stages only move forward in this data. Otherwise the record with the most recent contact. If still tied, ATS A, because it has stage history. |
| Stage, status, recruiter, notes | From the surviving record |
| Applied date | Earliest of the two |
| Last contact | Latest of the two |
| Note flags (privacy, sensitive, injected text) | True if either record has it |
| Review | If the two records disagree on status, or both are active, the pair goes on the review list |

Rejected: keeping both as separate applications. It double counts the person in that job's funnel and lets two recruiters work the same candidate without knowing.

## 4. Shared vocabularies

Stage and status maps are the ones in `notes/data_profile.md`. Source is mapped as follows:

| Unified source | Raw values |
|---|---|
| LinkedIn | `LinkedIn`, `linkedin`, `LI` |
| Referral | `Referral`, `Indicação`, `indicacao` |
| Careers site | `careers page`, `Website Clara` |
| Sourcing | `outbound`, `Sourcing`, `LinkedIn Recruiter` |
| Agency | `Agência X` |
| Job board | `Job Board` |
| Gupy | `Gupy` |
| Unknown | blank |

Assumptions to confirm with the recruiters: `LinkedIn Recruiter` is the outbound sourcing tool, so it counts as Sourcing and not as inbound LinkedIn. Gupy is kept apart from generic job boards because it is a named channel in Brazil.

## 5. What the merge does not fix

- **Country is unknown for most people who exist only in ATS B.** No country field and no country code. Job country is not used as a guess, because candidate and job country often differ. Until it is collected, these people should be handled under the strictest of the three privacy regimes.
- **ATS B has no stage history,** so a collapsed application only has history if an ATS A record is part of it.
- **The review list is not resolved here.** It is an output for a human.

## Results (Nov 30, 2026 snapshot)

Reproduce with `python3 src/merge.py`. It writes `people.csv`, `jobs.csv`, `applications.csv`, `crosswalk.csv` and `merge_review.csv` to `data/processed/`.

| | Before | After |
|---|---|---|
| People | 630 records (380 in A, 250 in B) | 520 people, 110 of them in both ATS (21.2%) |
| Jobs | 15 | 12 |
| Applications | 630 | 622 |

Both people figures match the brief exactly.

### Jobs

| Merged job | Source jobs | Headcount | Hired | Looks filled |
|---|---|---|---|---|
| Account Executive (MX) | A-1001, B-203 | 3 | 0 | no |
| Data Analyst (BR) | A-1003, B-204 | 1 | 3 | yes |
| Customer Success Manager (CO) | A-1005, B-206 | 2 | 2 | yes |

Each pair was opened two days apart with the same manager, recruiter and headcount, so nothing went to review. Without the merge, total headcount reads 26. With it, 20.

Across all 12 jobs, 9 have hires at or above headcount and 7 of those are still open. Either headcount is stale or hires are logged against the wrong job. This is a question for the recruiters, not something the merge can settle.

### Applications

102 people have applications on two different jobs. Those are kept as two applications each.

8 people had a record in each ATS for the same merged job. Each pair became one application. 2 pairs agreed (both rejected). 6 disagreed and are on the review list:

| ATS A record | ATS B record | Kept | Why |
|---|---|---|---|
| active, recruiter screen | talent pool, recruiter screen | A | more recent contact |
| active, onsite | rejected, case | A | more recent contact |
| active, offer | rejected, manager interview | A | more recent contact |
| talent pool, recruiter screen | active, offer | B | more recent contact |
| talent pool, manager interview | active, case | B | more recent contact |
| active, review | active, offer | B | both active, further stage |

The last row is the reason for the "further stage" rule. With "most recent contact" alone, the merge kept the ATS A record at review, three days fresher, and hid the fact that the same person is at offer stage in ATS B. I caught it in the first run and added the rule.

Also found: 2 people are marked hired on one job and are still active on another (A-APP00162 and B00201). They need closing.

### People sent to review, all kept separate

| Reason | Pairs |
|---|---|
| Same email, different phone | 11 |
| Same full name, different phone and email | 12 |
| Same phone, different email and name | 0 |

In all 11 shared-email pairs the full names differ, so they look like different people who were given the same address, not one person with a new phone.

### Privacy

6 people are on hold (4 deletion requests, 2 do-not-contact). None of them has a second application, so the hold covers 6 applications.

### Country

Known for 399 people (221 BR, 124 MX, 54 CO), unknown for 121. All 121 exist only in ATS B. The 22 blanks in ATS A were all recovered from the phone country code.

### Source after mapping

| Source | Applications |
|---|---|
| Sourcing | 129 |
| Referral | 128 |
| LinkedIn | 120 |
| Careers site | 88 |
| Agency | 46 |
| Gupy | 41 |
| Unknown | 36 |
| Job board | 34 |

### Effect on limbo

The limbo count stays at 108. Active applications go from 333 to 332. The filled-job group grows from 41 to 45 because Customer Success Manager is now counted as one job. Details are in `notes/limbo_definition.md`.
