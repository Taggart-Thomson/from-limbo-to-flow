# Decision record

Each decision lists what was chosen, why, what was rejected, and what would change it. Effort figures are my estimates, not quotes. Numbers come from the Nov 30, 2026 snapshot.

## D1. Consolidate into ATS A, in phases

**Decision.** ATS A becomes the single ATS. ATS B is wound down over 90 days. Nothing is migrated in bulk.

**The goal it serves.** Clara starts a large hiring push in early 2027 and wants one central place to manage hiring, with clean records, before that volume arrives. The test for every option was: does it end with fewer pieces, and can it be in place before the push?

**Why ATS A.**

| What matters | ATS A | ATS B |
|---|---|---|
| Stage history (needed for time in stage and conversion) | Yes, 1,089 rows | No, current stage only |
| Person ID | Yes | No, only an application ID |
| Country (decides which privacy law applies) | Yes, 22 blanks, all recoverable | No field. Unknown for 121 people |
| Format consistency | Consistent names, emails, phones, ISO dates | 3 phone formats, uppercase and dotless emails, shortened names |
| Share of the work today | 9 of 15 jobs, 380 of 630 applications | 6 of 15 jobs, 250 of 630 applications |

**How small the wind-down is.** ATS B has 6 jobs, but only 2 need to keep running there:

| ATS B jobs | Jobs | Active applications | What happens |
|---|---|---|---|
| Duplicates of a job already in ATS A | 3 | 62 | Job continues in ATS A. B's active candidates are moved over one by one as the recruiter next touches them. |
| Open, only in B (SDR, Analista de Compliance) | 2 | 44 | Run to completion in B. No new applicants accepted after day 60. |
| Closed (Analista Financeiro) | 1 | 14 | Closing messages through the limbo flow. Nothing to move. |

**Who is affected.** Rec 3 and Rec 4 already work only in ATS A. Rec 1 and Rec 2 work in both and go from two systems to one. Rec 5 works only in ATS B (116 applications) and is the one person who changes tools. That is where the adoption effort goes.

**Timeline.**

| When | What |
|---|---|
| Before the hiring push starts | Rule: every new job opens in ATS A only. Limbo backlog cleared. Merge review list (29 pairs) resolved. |
| Days 1 to 60 | The 3 duplicated jobs run in A only. B's 2 open jobs run out. Rec 5 onboarded to A, starting with new jobs. |
| By day 90 | ATS B is read-only, then retired. Its records stay reachable through the crosswalk. |

**Alternatives rejected.**

| Option | Cost | Risk | Why rejected |
|---|---|---|---|
| Phased consolidation into ATS B | Same change effort, plus building stage history, a person ID and a country field into B | Funnel metrics cannot be computed without history. Privacy regime unknown without country. 2 recruiters change tools (Rec 3 and Rec 4) instead of 1. | Same plan with a worse target. Becomes the answer only if contract or cost rules out A. |
| Big-bang migration into A now | 2 to 3 intense weeks and a freeze on both systems | 332 active applications move mid-process. The 6 conflicting records and 29 review pairs get decided in a hurry and dirty data enters the one system that should be clean. | Fastest to one system, but carries the mess with it. |
| Permanent coexistence with a sync layer | Lowest change for recruiters. The sync is owned forever. | Duplicated jobs and double-counted headcount (26 vs 20) keep appearing. Every privacy request must be honored twice. | Two systems forever is the opposite of simpler. |
| A new third ATS | Procurement, two migrations, all 5 recruiters retrained | Months of disruption. The push would start mid-migration. | Cannot be ready by early 2027. |

**What would make me wrong.** The choice of A rests on data quality, because that is all the data pack shows. If ATS A's contract is ending, if B is far cheaper per seat, or if B carries job posting channels in Brazil that A cannot replace, the target flips to B. The plan, the unified layer and the first 30 days stay the same.

## D2. Split the source of truth by type of fact

**Decision.**

| Fact | Source of truth |
|---|---|
| Application state: stage, status, notes | The ATS that holds the record. After day 90, ATS A for everything. |
| Identity: which records are the same person, which jobs are the same job | The crosswalk in the unified layer |
| Automated actions: what the flow proposed, who approved, what was sent | The audit log |

**Why.** Neither ATS can know about the other, so identity has to live between them. Keeping application state in the ATS means recruiters keep working where they already work, and the unified layer never becomes a second place to edit.

**Rejected.** Making the unified layer the master record for everything. It would turn a bridge into a third system that someone has to own, and it is exactly the extra moving part the brief warns against.

## D3. The unified layer is a small set of tables rebuilt from the sources

**Decision.** Five tables (people, jobs, applications, crosswalk, review list), rebuilt in full on every run by one script. Nothing is edited by hand except resolutions of the review list.

**Why.** A full rebuild cannot drift from the sources. Any number in the deck can be reproduced with one command. When ATS B is retired, the layer shrinks to a read-only archive of the crosswalk.

**Rejected.**

| Option | Why rejected |
|---|---|
| A data warehouse with incremental sync | More to run and monitor than 630 records justify. Worth revisiting if volume grows tenfold. |
| A unified ATS API product | A new vendor and contract to bridge a system that is being retired in 90 days. |
| Recruiters reconcile by hand in a spreadsheet | No rules, no tests, no way to undo. This is how the 3 duplicated jobs happened. |

## D4. No bulk migration of ATS B history

**Decision.** Active candidates on the 3 duplicated jobs move to ATS A individually. Everything else in B stays there until retirement, then is archived and deleted on the retention schedule.

**Why.** 130 of B's 250 applications are already rejected, archived or hired. Copying them into A adds personal data to a second system with no hiring purpose, which works against data minimization under LGPD and the Mexican and Colombian laws. The crosswalk already answers "has this person applied before."

**Rejected.** Migrating all 250 for completeness. More personal data in more places, plus 6 known status conflicts to resolve for records nobody is working.

## D5. Every write back to an ATS goes through approval and the audit log

**Decision.** The flow reads from both ATS freely. It writes (message, stage move, rejection, closing) only after a recruiter approves, using an API key scoped to that action, and logs the before and after values so the action can be undone.

**Why.** Required by the brief, and it is what makes the tiers safe: the agent prepares every case, a person decides.

Two more limits sit on the Act step, because a wrong message repeated is worse than a wrong message once:

| Guardrail | What it does |
|---|---|
| No duplicate sends | Each proposal has one ID and can be carried out once. A candidate gets at most one automated message per application in any 14 days. |
| Stop switch | One setting pauses all sending. Detection and drafting continue, and approved items wait. |

**Rejected.** Direct agent writes for the routine tier from day one. The test plan defines what has to be proven before any tier earns that.

## D6. Tool choices: the fewest parts that do the job

**Decision.** The brief offers a menu of tools and says the reasoning counts, not the brand. I picked from it by one test: does this part solve a problem the data shows today?

| From the menu | What I chose | Why |
|---|---|---|
| ATS API or MCP | The flow calls an ATS API. In the prototype that API is a local simulator (`src/ats_sim.py`) standing in for both ATS | I have no access to a real ATS. The guardrails live in the API layer, not in the workflow, so the design carries over. The real connection replaces the simulator between days 31 and 60, after the test plan's fifth test |
| MCP | Not used. The agent's two tools are plain API calls | Two read-only tools in one flow. An MCP server would be one more part to run, secure and patch. It becomes worth it if several agents or tools need the same ATS access |
| Unified ATS layers | Not used | They pay off when two or more ATS stay. ATS B is retired by day 90, so this would be a permanent bridge to a system that is leaving |
| Automation | n8n, run locally | The flow exports as plain files anyone can read and import, it needs no license, and the approval step is easy to see in it |
| Data and BI | Python scripts and one static dashboard page | One snapshot of 630 records does not need a BI server. Metabase or similar earns its place once the data is live and people want to ask their own questions |
| Channels | Email, simulated. No WhatsApp | The data pack has no field showing that a candidate agreed to be contacted on a messaging app. Adding the channel is a consent question before it is a technical one |
| AI and sourcing tools | Not used | They find new candidates. The problem in the data is 108 candidates Clara already has and has stopped answering |
| The agent | One model call per case, with tool use | It writes and recommends. Rules decide who is in limbo, which route applies and how much review a case needs |

**Rejected.** Using more of the menu to show range. Every added tool is a credential to protect, a place personal data travels to and a thing that breaks. The brief says simple solutions with few moving parts count in the candidate's favor.

**What would change it.** Access to a real ATS test environment (the simulator goes away), a decision to keep both ATS (a unified layer becomes reasonable), or consent records for messaging apps (WhatsApp becomes the better channel in all three countries).

## Open questions for Clara

- When does each ATS contract renew, and what does each cost per seat?
- Does ATS B provide job posting channels in Brazil that ATS A cannot?
- Is the order of Case and Entrevista Gestor in ATS B the one I assumed?
- Is headcount kept up to date? 9 of 12 jobs show hires at or above headcount and 7 of those are still open.
