# Unified stage map, owners and SLAs

One set of five stages for both ATS. Implemented as `STAGE_MAP` in `src/merge.py`.

## In short

- **One stage vocabulary.** Five stages, each with one owner and one exit rule, replacing two sets of names.
- **A first set of SLAs.** A decision within 10 days at each stage (7 at offer), and no active candidate left more than 14 days without hearing from Clara.
- **A first baseline.** Completed stages take a median of 8 days and never more than 14. Against the 14-day contact SLA, 138 of 332 active applications are on track today and 194 are not.
- **A rule for silence.** Past 14 days the recruiter sees it, past 30 the agent prepares an update, past 60 it enters the limbo flow.

## Stage map

| Unified stage | ATS A | ATS B | Owner of the decision | The stage ends when |
|---|---|---|---|---|
| 1 Review | Application Review | Triagem | Recruiter | The recruiter advances or rejects the application |
| 2 Recruiter screen | Recruiter Screen | Entrevista RH | Recruiter | The screen is done and the result is recorded |
| 3 Manager interview | HM Interview | Entrevista Gestor | Hiring manager | The manager gives a yes or no |
| 4 Onsite or case | Onsite | Case | Hiring manager | The panel or case is scored |
| 5 Offer | Offer | Proposta | Recruiter, with the manager's approval | The offer is accepted (hired) or declined |

**The recruiter always owns contact with the candidate,** including at stages where the hiring manager owns the decision. That gives every candidate one named person responsible for the silence.

Assumptions to confirm with the recruiters:

- **Order of stages 3 and 4 in ATS B.** B has no history, so the data cannot show whether Case comes before or after Entrevista Gestor. I assumed the same order as ATS A.
- **Onsite and Case are not the same activity.** They are the closest equivalents and sit at the same point in the funnel, so they share one stage.

What the data confirms for ATS A: every move in the history is exactly one step forward. Nobody skips a stage or goes back. Hires happen only at offer, in both ATS.

## Statuses

| Unified | ATS A | ATS B | Meaning |
|---|---|---|---|
| active | active | Em andamento | In process. The only status that can be in limbo. |
| rejected | rejected | Reprovado | Closed by Clara |
| archived | archived | Banco de talentos | Talent pool. Not in process, may be contacted for future jobs if consent allows. |
| hired | hired | Contratado | Offer accepted |

## SLAs

### Where the numbers come from

Reproduce with `python3 src/stage_times.py`. In ATS A's stage history, the completed stays in a stage look like this (rows with impossible dates left out):

| Stage | Completed stays | Median days | Longest |
|---|---|---|---|
| Review | 337 | 8 | 14 |
| Recruiter screen | 249 | 8 | 14 |
| Manager interview | 150 | 9 | 14 |
| Onsite or case | 71 | 8 | 14 |
| Offer | 11 | 5 | 11 |

No completed stay ever took more than 14 days. The 200 stays that are still open have a median of 54 days, and 175 of them are past 14 days. So applications either move within two weeks or they stall. There is very little in between. That makes 14 days a natural line: past it, an application is not slow, it is stuck.

### Proposed SLAs

| Stage | Decision within | Candidate hears something at least every |
|---|---|---|
| 1 Review | 10 days | 14 days |
| 2 Recruiter screen | 10 days | 14 days |
| 3 Manager interview | 10 days | 14 days |
| 4 Onsite or case | 10 days | 14 days |
| 5 Offer | 7 days | 7 days |

The decision SLA sits just above today's median, so a healthy process already meets it. The offer stage is tighter because completed offers took 5 days at the median and a silent offer is the most expensive silence.

### What happens when the clock runs

| Days without contact | State | What happens | Active applications today |
|---|---|---|---|
| Over 14 | Past SLA | Shown to the recruiter in their own queue. No automated action. | 194 of 332 |
| Over 30 | At risk | The agent prepares a short update message for approval, before the case becomes limbo | 129 |
| Over 60 | Limbo | Enters the limbo flow: route, tier, draft, approval | 108 |

Each row includes the ones below it. Today 21 applications are at risk and not yet in limbo.

How to read the first row: 194 of 332 active applications are past the 14-day contact SLA today. That is the baseline, and it is the number the limbo flow is built to bring down.

Rollout in two steps, so the SLA starts as a measure and becomes a commitment:

| Step | When | What |
|---|---|---|
| 1. Measure | From day 1 | The SLA is on the dashboard for every recruiter and job. Nobody is held to it yet, because the backlog makes it unreachable on day 1. |
| 2. Commit | Once the limbo backlog is cleared, target day 30 | The SLA becomes the working rule for every new application. The weekly review looks at breaches by stage and by owner. |

### Who owns what

| Thing | Owner |
|---|---|
| Stage definitions and this map | TA process and data role |
| Contact SLA for each candidate | The recruiter on the job |
| Decision SLA at stages 3 and 4 | Hiring manager. The recruiter chases, the dashboard shows it. |
| Weekly review of SLA and limbo numbers | TA lead |
| Privacy holds and deletion requests | Privacy owner (DPO or delegate) |
