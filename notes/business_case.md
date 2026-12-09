# Business case

Every number here comes from `python3 src/business_case.py`. Counts come from the data. Minutes are my assumptions and can be changed on the command line, for example `--by-hand 8 --volume 3`.

## In short

- **The backlog:** 108 candidates in limbo. Clearing it by hand is about 21 hours of recruiter time. With the flow it is about 5 hours of review. **16 hours returned, once.**
- **The standard:** keeping every active candidate contacted at least every 14 days is about 39 hours of recruiter time every two weeks by hand, and about 10 with the flow. **Between 5 and 15 hours a week returned, 1 to 3 per recruiter,** depending on how long a case takes by hand.
- **The one number I have not measured:** minutes per case by hand. I use 12 and show 6 as the low case. Nobody has been timed, so the first week of a pilot times 10 real cases.
- **The cost:** 3 US cents per case for the agent, measured. About $11 a month at today's volume. No new license.
- **The honest framing:** recruiters are not spending those 39 hours today. That is why 194 of 332 active candidates have gone more than 14 days without contact. The flow does not cut work that is being done. It makes a standard affordable that is not being met.

## 1. The backlog, once

| | Cases | Minutes each | Hours |
|---|---|---|---|
| By hand | 107 | 12 | 21.4 |
| With the flow: quick approvals | 41 | 1 | 0.7 |
| With the flow: pick one | 39 | 3 | 2.0 |
| With the flow: needs your judgment | 27 | 6 | 2.7 |
| **With the flow, total** | 107 | 3 on average | **5.3** |

The privacy hold is left out: it takes the same time either way.

What this buys beyond hours:

- **19 of the 108 are at offer stage.** These are finalists who have heard nothing for over 60 days. With 22 hires in the whole data set, they are the most valuable people in the backlog.
- **The funnel becomes readable.** Half of all applications are still marked active. Conversion and source quality cannot be trusted until the stalled ones have an answer.
- **62 active applications sit on jobs opened twice.** Merging the 3 duplicate jobs stops two recruiters working the same opening.

## 2. Keeping the 14-day standard, ongoing

| | Cases per 14 days | Minutes each | Hours per 14 days |
|---|---|---|---|
| By hand | 194 | 12 | 39 |
| With the flow | 194 | 3 | 10 |
| **Returned** | | | **29, about 15 a week** |

194 is the number of active candidates past 14 days today. Once the backlog is cleared the real number should be lower, so I treat this as the upper end.

If the assumptions change:

| What changes | Hours returned a week |
|---|---|
| As above: 12 minutes by hand | 15 |
| By hand takes 6 minutes, not 12 | 5 |
| Volume triples for the hiring push, 12 minutes by hand | 44 |

At triple volume the by-hand version is 116 hours every two weeks across 5 recruiters. That does not happen, so without the flow limbo comes back.

## 3. Cost

| Item | Cost | Source |
|---|---|---|
| Agent | $0.028 per case. $3 for the backlog, about $11 a month ongoing, about $35 at triple volume | Measured in Run 2: 662,672 input and 138,238 output tokens for 98 cases, at the published price |
| n8n | Self-hosted community edition has no license fee. A small server is needed | Assumption: to be confirmed with IT, including who patches it |
| ATS API access | Unknown | Depends on Clara's contracts. To be confirmed |
| My time to run it | 2 to 4 hours a week: review the audit log, the weekly sample, fix what breaks | Assumption |
| New tools for recruiters | None | The review page is the only new screen |

Not counted as a saving: retiring ATS B by day 90. The brief gives no license cost, so I leave it at zero until someone gives me the number.

## 4. Assumptions I would check first

| Assumption | Why it matters | How to check |
|---|---|---|
| 12 minutes per case by hand | It drives every "returned" number. At 6 minutes the weekly return drops from 15 hours to 5. My reasoning for 12: open the record, look for the person in the other ATS, check whether the job is still open, write a message in the right language, log it. It is an estimate, not a measurement | Time 10 real cases with one recruiter in week 1 |
| 1, 3 and 6 minutes with the flow | Not measured. I timed nobody | The audit log records when a case is prepared and when it is decided. Add when it is opened, and measure in the pilot |
| 194 cases every 14 days | Upper end. Lower once the backlog is gone | Count new cases per week from the first month of running |
| Recruiters use the page | If they do not, the return is zero | Adoption plan, and the number of cases decided per week |

## 5. Risks

| Risk | How likely | What limits it |
|---|---|---|
| A wrong or clumsy message reaches a candidate | Low | A recruiter approves every message. Nothing is automatic until the test plan is passed |
| A candidate is told a job is gone when it is not | Medium today | 38 closings rest on headcount data that may be stale. They are never batch approved, and the job data gets confirmed first |
| A person who asked for no contact is messaged | Very low | Blocked in three places: the rules, the workflow and the API |
| Text in a recruiter note steers the agent | Low | The agent's tools are read-only and it cannot send. 3 planted notes were flagged and ignored |
| Recruiters approve without reading | Medium | Planted mistakes during the pilot, weekly sample of 1 in 10 |
| The flow breaks and nobody notices | Medium | Today nothing alerts on a failed run. An alert is needed before it is scheduled |
| Personal data leaves the ATS | Low | The agent gets a first name, the job and dates. No surname, email or phone. Sensitive notes are withheld |

## 6. What would make me wrong

- **Limbo is not a time problem.** If candidates stall because hiring managers do not decide, a faster nudge from the recruiter changes nothing. The data shows where candidates wait, not why. The first thing I would do is ask the recruiters about 20 of the 108.
- **By hand is faster than I think.** A recruiter with templates may take 4 minutes, not 12. Then the case for the agent is weak and the case for the rules, the queue and the one page still stands.
- **The standard does the work, not the flow.** If the 14-day standard and the dashboard alone bring limbo down, the agent is a convenience. I would be glad to find that out, and it is why the plan measures before it automates.
- **Volume does not triple.** At today's volume the return is 3 hours per recruiter per week. Worth having, not transformational.
