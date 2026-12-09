# Assumptions and limits

What I assumed, what the prototype does not do, and what I could not know from the brief and the data pack. Each assumption says what changes if it is wrong.

## Assumptions about the scenario

| # | Assumption | If it is wrong |
|---|---|---|
| 1 | The snapshot date is November 30, 2026, and "days without contact" is counted to that date | Every limbo count moves. The script takes the date from one constant |
| 2 | Limbo means active status and more than 60 days since last contact, as in the brief's footnote | At 30 days the count is 129, at 90 days it is 92. Most cases are far past the line, so the threshold matters little |
| 3 | `last_activity_at` in ATS A and `ultimo_contato` in ATS B both mean the last contact with the candidate | If either means the last internal change, limbo is overstated in that ATS |
| 4 | ATS A is the better target for consolidation, judged on data quality alone | If A's contract is ending, B is far cheaper, or B has posting channels A lacks, the target becomes B. The plan and the unified layer stay the same |
| 5 | ATS B's stages come in the same order as ATS A's (Entrevista Gestor before Case) | B has no history, so the data cannot confirm it. Stage 3 and 4 counts for B would swap |
| 6 | Onsite (ATS A) and Case (ATS B) are the same point in the funnel | They would need separate stages, and conversion across the two ATS could not be compared at that step |
| 7 | Two records are the same person only on stronger evidence than an email match: 520 people, not 509 | Shared family or agency emails would merge different people. 29 uncertain pairs are left for a person to decide |
| 8 | The 3 pairs of jobs with the same title, country, manager, recruiter and headcount, opened two days apart, are the same job opened twice | Total headcount is 20 with the merge and 26 without. Each pair that is really two openings adds its headcount back |
| 9 | A job with hires at or above headcount "looks filled" even if its status is open | 38 closing recommendations rest on this. It is why they are never batch approved, and why hiring managers confirm first |
| 10 | Message language follows the person's country, or the job's country when the person's is unknown | A Spanish speaker applying to a job in Brazil gets Portuguese. One likely case was found (B00131) |
| 11 | A deletion or do-not-contact request on any record covers the whole person in both ATS | If the request was meant for one application only, the hold is wider than needed. I prefer that error to the opposite one |
| 12 | For the 121 people with no known country, the strictest of the three privacy regimes applies | Some processing may be more restricted than the law requires |
| 13 | `LinkedIn Recruiter` is outbound sourcing, not inbound LinkedIn. Gupy is kept apart from generic job boards | Source counts shift between two categories |

## Assumptions in the business case

| # | Assumption | If it is wrong |
|---|---|---|
| 14 | Handling one stalled candidate by hand takes 12 minutes | At 6 minutes the weekly return falls from 15 hours to 5. Not measured: to be timed in week 1 |
| 15 | With the flow, a quick approval takes 1 minute, a "pick one" 3, a judgment case 6 | Not measured. The pilot measures it from the audit log |
| 16 | About 194 candidates need a contact every 14 days | Upper end. It is today's count of candidates past 14 days and should fall once the backlog is cleared |
| 17 | The agent costs $0.028 per case | Measured on 98 cases at the published price. It changes with the model, the price and the length of the instructions |
| 18 | Running the flow takes me 2 to 4 hours a week | A guess |

## Limits of the prototype

- **Nothing is sent.** The ATS is a local simulator with the same guardrails a real connection needs. Real API errors, rate limits and delivery failures are unseen.
- **No recruiter has used it.** The review page is my guess at what a busy recruiter needs.
- **No native speaker has read the drafts.** They pass automatic checks for language, name, sign-off, length and forbidden content. Nobody fluent has judged the tone.
- **The agent is not fully consistent.** One of 13 cases changed its answer between identical runs. For that kind of case the rule now decides, not the agent.
- **One failing case can cost a batch its results.** Failed cases are retried on the next run and never reach a recruiter, but the proper fix is to prepare one case at a time.
- **A hold does not come back.** When a recruiter holds a case to talk to a colleague, nothing reminds them afterwards.
- **The review page has no login.** It runs on one machine, and "Reviewing as" is a filter, not an identity check. A real version sits behind company sign-on.
- **The flow is started by hand** and nothing alerts when a run fails.
- **Replies are not handled.** The flow ends at the send. What happens when a candidate answers is not built.
- **Three planted instructions is a small test.** They are the ones in the data, not the ones an attacker would write.
- **One snapshot.** There is no trend, so I cannot say whether limbo is growing or shrinking.
- **Time in stage and conversion cover ATS A only.** ATS B keeps no stage history.
- **Conversion is understated** while half of all applications are still active.
- **Source quality cannot be ranked on hires.** There are 22 hires in total.

## What I could not know

- When each ATS contract renews, and what each costs.
- Whether ATS B offers job posting channels in Brazil that ATS A cannot replace.
- Whether headcount is kept up to date.
- Why candidates stall: recruiter time, or hiring managers who do not decide. The data shows where people wait, not why.
- The legal basis Clara uses to contact candidates, and its retention period, in each of the three countries.
- Where n8n would run, and who would maintain it.

## How I worked

The brief asks for explicit rules, results with errors, and a plan I can defend. I used AI coding tools to build the prototype. Every rule, threshold and decision in it is one I chose and can explain, and every number in the deck can be reproduced with one command from the README.
