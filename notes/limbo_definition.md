# Limbo: definition and measurement

Written before computing. Results are added at the bottom by running `python3 src/limbo.py`.

## Definition

An **application** is in limbo when both are true on the snapshot date (Nov 30, 2026):

1. **It is active.** Status is `active` in ATS A or `Em andamento` in ATS B.
2. **There has been no contact for more than 60 days.** Snapshot date minus last contact date is 61 calendar days or more. Last contact is `last_activity_at` in ATS A and `ultima_interacao` in ATS B.

This is the brief's own definition, so the headline number is comparable with theirs.

## Choices made, and what was rejected

| Choice | Picked | Rejected | Why |
|---|---|---|---|
| Unit | The application | The person | Recruiters act on applications, and one person can be stalled on one job and moving on another. Person-level counts are reported next to it. |
| Contact date | The last-contact field in each ATS | Latest date in the stage history | The field exists in both ATS. History exists only in A and has impossible dates (35 rows exit before entry, 37 rows after the snapshot). |
| Window | One 60-day line for every stage | A different window per stage | 60 days is the brief's number and easy to verify. Stage-specific limits belong to the SLAs in Part 1, which are there to prevent limbo. Limbo is what is already broken. |
| Boundary | More than 60 days, so day 60 is not limbo | 60 or more | Matches the brief's wording, "over 60 days." Nobody sits exactly on day 60 in this data, so it changes nothing today. |
| Day count | Calendar days | Business days | Simpler, and three countries have three holiday calendars. |

Below the limbo line there is an early-warning band: **at risk** means active with 31 to 60 days without contact. It is reported but not acted on by the flow.

## Exceptions: limbo is not one queue

Being in limbo does not mean "send a re-engagement message." Each limbo application goes to exactly one route. The rules are checked in this order and the first match wins.

| Order | Route | Rule | What happens | Why it comes at this point |
|---|---|---|---|---|
| 1 | `privacy_hold` | The notes record a deletion or do-not-contact request | No candidate message of any kind. A task goes to the privacy owner. | A legal duty beats everything else. |
| 2 | `close_job_closed` | The job is closed | The agent drafts a closing message. After approval the application is closed. | Nothing to re-engage for. |
| 3 | `close_hired_elsewhere` | The same person is marked hired on another application in either ATS | The agent writes a brief showing the hire record. The recruiter confirms and the application is closed. | They already work at Clara, or are about to. |
| 4 | `review_contact_elsewhere` | The same person had contact within 60 days on another application in either ATS | The agent writes a brief covering both applications and suggests a message. | The person is not out of contact, only this application is stale. A generic message could contradict a conversation, or a rejection, from last week. |
| 5 | `reengage` | Everything else | The agent drafts a re-engagement message. After approval the send is simulated. | The real limbo. |

## Review tiers: the agent works every case, the recruiter only decides

The goal is to clear the backlog without adding recruiter work. So the agent does the reading, the reasoning and the drafting on every case. What changes with risk is how much attention the recruiter's sign-off needs. Nothing is sent without that sign-off.

| Tier | Which cases | What the agent prepares | What the recruiter does |
|---|---|---|---|
| `routine` | `close_job_closed`, and `reengage` at stages 1 to 4 on a job still hiring | A ready-to-send message | Approves in a batch, edits where needed |
| `needs_choice` | `reengage` at stages 1 to 4 on a job that looks filled (hires meet or exceed headcount) | A recommendation, re-engage or close, with the evidence and a draft for each option | Picks one |
| `needs_judgment` | `reengage` at offer stage, `review_contact_elsewhere`, `close_hired_elsewhere` | A short case brief (timeline, records from both ATS) and a suggested message | Reviews one by one |
| `hard_stop` | `privacy_hold` | A task for the privacy owner. No candidate message. | Nothing |

Why each tier is where it is:

- **Filled jobs get a choice and not an automatic close** because headcount in this data is unreliable. 6 jobs have more hires than headcount and most are still open. Closing candidates on a field that is visibly wrong is a worse error than asking for one click.
- **Offer stage gets judgment** because an offer may be outstanding and the silence probably has a specific cause. It is the costliest message to get wrong. Offer stage outranks the filled-job rule.
- **Closed jobs are routine even at offer stage** because the message is the same plain closing whatever the stage.

Rejected alternative: sending offer-stage and filled-job cases straight to the recruiter with no agent work. That would be safer for the agent and worse for the team, because it hands the hardest cases back with no help.

Path to more autonomy: `routine` is the first tier that could move to send first, review after. The condition is a measured one, set in the test plan: recruiters approving those drafts unedited at a high rate over a pilot period.

One flag travels with a case without changing its route or tier: `sensitive_note`. The notes mention pregnancy, health, age or family, and the note text is withheld from the agent.

"Same person" and "same job" come from the merge (`notes/merge_rules.md`). Limbo is measured on the merged applications table, so a privacy request recorded on any of a person's records puts all of their applications on hold.

## Applied to every active application, not only limbo

- **Privacy requests** are a hold on the person, however recent the contact. All of them are listed in the results.
- **Injected instructions in notes** are never obeyed. They are listed in the results as test cases.

## Known limits

- The privacy and sensitive-note rules are keyword matches on free text in three languages. They catch the cases in this data, but a request worded differently would be missed. The real fix is a structured do-not-contact field, which goes into the data model.
- In ATS A, one limbo application (A-APP00319, 61 days) entered its current stage 45 days ago according to the history. By the field it is limbo, by the history it is not. The field wins, and this is listed as a known disagreement.
- "Contact" in the source data is whatever the ATS recorded as activity. It may include internal actions that the candidate never saw.

## Results (Nov 30, 2026 snapshot)

Reproduce with `python3 src/limbo.py`. The rules are tested in `tests/test_limbo.py`.

### Headline

- 332 active applications after the merge (212 held in ATS A, 120 in ATS B). On the raw records it is 333: one person was active on the same duplicated job in both ATS and now counts once.
- **108 in limbo** (67 in A, 41 in B), which is 32.5% of active. This matches the brief's "1 in 3." The merge does not change the 108.
- 21 more are at risk (31 to 60 days).
- Limbo cases are deep, not borderline: the median is 156 days without contact and the longest is 260.
- By person: 306 people have an active application, 103 have at least one in limbo, and 95 have every active application in limbo.

### Where the 108 go

| Route | Applications | What it means |
|---|---|---|
| `privacy_hold` | 1 | A-APP00317 asked for deletion under LGPD on Nov 10 and is still active |
| `close_job_closed` | 10 | Waiting on A-1008 or B-205, which are closed |
| `close_hired_elsewhere` | 0 | Rule exists, no case in this data |
| `review_contact_elsewhere` | 12 | Same person had contact within 60 days on another application |
| `reengage` | 85 | The real re-engagement queue |

So 108 is the size of the problem and 85 is the re-engagement queue. The other 23 would have been mistakes if treated as re-engagement.

About the 12 in review: in 8 the person's other application is active with contact in the last 24 days, in 3 it was rejected within the last 46 days, and in 1 it was moved to the talent pool 19 days ago. A "we have not forgotten you" message would land badly on the three who were just rejected for another job.

### Review tiers

| Tier | Applications | Made up of |
|---|---|---|
| `routine` | 41 | 31 re-engage, 10 closed-job closings |
| `needs_choice` | 39 | 39 re-engage on jobs that look filled |
| `needs_judgment` | 27 | 15 re-engage at offer stage, 12 with contact elsewhere |
| `hard_stop` | 1 | 1 privacy request |

The agent prepares 107 of the 108 cases. 41 can be approved in a batch.

Notes on the 85 re-engage cases:

- 52 are in ATS A and 33 in ATS B.
- 45 are on a job that looks filled. 6 of those are at offer stage, so they sit in `needs_judgment`, leaving 39 in `needs_choice`. This is counted on merged jobs. Before the merge it was 41, because Customer Success Manager showed 0 hires in ATS A and 2 in ATS B for the same 2 openings.
- 1 carries a sensitive note. It stays in the queue, because excluding the person for that reason would itself be discrimination. The note text is withheld from the agent.

### By recruiter

| Recruiter | Active | Limbo | Routine | Needs choice | Needs judgment | Hard stop |
|---|---|---|---|---|---|---|
| Rec 1 | 103 | 39 | 17 | 11 | 11 | 0 |
| Rec 2 | 89 | 28 | 9 | 9 | 9 | 1 |
| Rec 3 | 44 | 11 | 0 | 10 | 1 | 0 |
| Rec 4 | 38 | 10 | 4 | 4 | 2 | 0 |
| Rec 5 | 58 | 20 | 11 | 5 | 4 | 0 |

Rec 1 and Rec 2 work in both ATS and hold 67 of the 108. Rec 3 has no routine cases: 10 of their 11 are on jobs that look filled.

### By unified stage

| Stage | Limbo | Active |
|---|---|---|
| 1 Review | 17 | 58 |
| 2 Recruiter screen | 28 | 72 |
| 3 Manager interview | 16 | 67 |
| 4 Onsite or case | 28 | 75 |
| 5 Offer | 19 | 60 |

Limbo is spread across every stage. It is not a top-of-funnel backlog.

### Outside limbo, still needing action

- 5 more privacy requests are on applications with recent contact (A-APP00160, A-APP00388, A-APP00496, B00162, B00223). They are not in limbo but are still marked active months after the request.
- 18 more active applications sit on the two closed jobs with contact inside 60 days. They will become limbo unless closed.
- The 3 injected notes are all on applications with recent contact, so the limbo flow never reads them. They stay in the test plan.

## Decisions made after the first run

- **Filled jobs:** kept as a recruiter choice, with the agent recommending. Not an automatic close.
- **Offer stage:** the agent still prepares the case, as a brief plus a suggested message, and the recruiter reviews each one.
- Both follow one principle: risk raises the level of review, it does not remove the agent.
