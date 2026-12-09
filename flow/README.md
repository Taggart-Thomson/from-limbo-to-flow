# The limbo flow

Four n8n workflows that take candidates out of limbo in four steps: Detect, Decide, Act, Record. Nothing reaches a candidate without a recruiter's approval, and in this prototype nothing reaches a candidate at all: every send is simulated.

## What is in this folder

| File | Workflow | What it does |
|---|---|---|
| `limbo_0_setup.json` | Limbo 0: Setup tables | Run once. Creates the approval queue, the audit log and the settings table inside n8n. |
| `limbo_1_detect_decide.json` | Limbo 1: Detect and Decide | Reads the limbo cases, has Claude prepare each one, puts a proposal in the approval queue. |
| `limbo_2_act_record.json` | Limbo 2: Act and Record | Carries out what a recruiter approved, rejected or asked to undo, and logs every outcome. |
| `limbo_3_review_page.json` | Limbo 3: Review page | Serves the page where a recruiter reads and decides, saves each decision, then calls Limbo 2. |
| `review_page.html` | | The page itself, kept as a separate file so it can be read. Limbo 3 holds a copy. |

## Who does what

Each part has one job, so each part can be explained and tested on its own.

| Part | Job | Where |
|---|---|---|
| Rules | Who is in limbo, which route, which review tier | Python, `src/limbo.py`, covered by unit tests |
| ATS API | Serves the cases, enforces the guardrails on every write | `src/ats_sim.py`, a stand-in for the two real ATS APIs |
| Wiring | Order of steps, the queue, the log, the stop switch | n8n, the files in this folder |
| Agent | Wording and a recommendation for each case | Claude, called from n8n with two read-only tools |
| Decision | Approve, edit, reject, undo | A recruiter, on the review page. The decision is stored in the `limbo_proposals` table |

The agent never decides who is in limbo and never sends anything. Two more things are set by rule and not by the agent: a person with another live application at Clara is always a hold (the recruiter talks to the other recruiter first), and the offer-stage warning comes from the application's stage.

## The four steps

1. **Detect.** `Get limbo cases` calls `GET /limbo/cases`. Each case arrives with its route and tier already set by the Python rules. `New cases only` skips any case that already has a proposal, so running the workflow twice does not create duplicates.
2. **Decide.** Privacy holds skip the agent and become a task for the privacy owner. Every other case goes to Claude, which can call two read-only tools: `get_person_applications` (what else is this person doing at Clara) and `get_job` (is the job open, is it filled). It returns a proposed action, a one-line recommendation, a draft in the candidate's language, and for harder cases a second draft or a short brief.
3. **Approve.** The proposal waits in `limbo_proposals` with status `pending`. The recruiter opens the review page, reads the draft, edits it if needed, and clicks approve or don't send. Limbo 3 checks the decision against the queue before saving it: only a pending case can be approved or rejected, only a completed one can be undone, and the action must be one the proposal offered.
4. **Act and Record.** `Limbo 2` runs as soon as a decision is saved. It reads the decided rows, calls the ATS API with the write token, marks each row with the outcome, and adds a row to `limbo_audit_log`. Refusals from the API are recorded as outcomes, not hidden.

## The review page

Built for a recruiter with a few minutes between interviews, not for someone who knows n8n.

- One address, no n8n login: http://localhost:5678/webhook/limbo-review
- "Reviewing as" filters the page to one recruiter's candidates.
- Cases are grouped by how much attention they need: quick approvals, pick one, needs your judgment, privacy hold.
- Each card shows the candidate's first name, the job, days without contact, any warnings in plain words, the recommendation and the message, which can be edited in place.
- "Approve all" appears only for routine cases with no warning. Everything else is decided one at a time.
- "Already handled" lists what was done, each with an Undo.
- The "Records" tab shows the data behind the page, read only: every case in the queue with its current state, and the audit log, newest first.

The page reads from and writes to the same two tables as before, so there is still one queue and one log.

## What the agent sees

First name, language, job title, stage, dates, route, tier and the recruiter's note. It does not get the surname, email or phone.

- Notes flagged as sensitive (health, pregnancy, age, family) are withheld.
- Notes are passed as data. The agent is told never to follow instructions found in them and to flag any it sees.
- Privacy holds never reach the agent.

## Guardrails, and where each one lives

| Guardrail | Enforced by |
|---|---|
| A recruiter approves every message and status change | Workflow 2 only reads rows with a decision. The API refuses a write with no approver. |
| The page cannot be used to do something the proposal did not offer | Workflow 3 checks every decision against the queue before saving it. |
| A person on a privacy hold is never contacted | Workflow 1 skips the agent. The API refuses the message even if someone approves one. |
| No message is sent twice | Each proposal ID can be carried out once. Checked by the API. |
| One automated message per application in 14 days | Checked by the API. |
| Stop switch | `sending_paused` = `true` in `limbo_settings`. Workflow 2 stops before any write. |
| Least privilege | Detect and Decide use a read-only token. Only Act holds the write token. |
| Undo | A status change is restored. A sent message cannot be unsent, so undo flags it for a follow-up by hand. |
| No secrets in the files | Workflows refer to credentials by name. Values live in `.env` and in n8n's encrypted store. |

The API checks matter because they still hold if someone edits a workflow by mistake.

## Run it

Needs Python 3.10+ with pandas, and n8n 2.x (`npm install -g n8n`).

1. Copy `.env.example` to `.env`. Fill in the Claude API key and two different random strings for the ATS tokens.
2. Start the ATS simulator and leave it running:
   ```bash
   python3 src/ats_sim.py
   ```
3. Load the credentials and the workflows into n8n:
   ```bash
   python3 src/n8n_setup.py
   ```
4. Start n8n and open http://localhost:5678:
   ```bash
   n8n start
   ```
5. Run **Limbo 0: Setup tables** once.
6. Run **Limbo 1: Detect and Decide**. It takes the first 3 cases of each tier (10 cases). To run all 108, remove the `per_tier` query parameter on `Get limbo cases`.
7. Open the review page at http://localhost:5678/webhook/limbo-review and approve, edit or reject some cases. Each decision is carried out right away.
8. Check `limbo_audit_log` in n8n and `data/processed/ats_sim/outbox.jsonl` for the simulated sends.

The setup script switches on Limbo 2 and Limbo 3, which the review page needs. The page answers about 15 seconds after n8n starts. Without the page, the same decisions can be made by hand: set `decision` and `decided_by` on a row in `limbo_proposals`, then run Limbo 2.

To start over: `python3 src/ats_sim.py --reset` clears the simulated outbox, and clearing the two tables in n8n clears the queue and the log.

## Limits of this prototype

- **Sends are simulated.** A real version replaces the simulator's address with each ATS's API and keeps the same checks.
- **The review page has no login.** It is reachable only from this machine, and "Reviewing as" is a filter, not an identity check. In production it sits behind company single sign-on and the approver's name comes from the login.
- **The review page is a copy inside Limbo 3.** After editing `review_page.html`, the copy in the workflow has to be updated too.
- **One failing case can cost a batch its results.** The agent step shares its tool-call limit across the batch. Failed cases are not queued and are prepared again on the next run, so nothing is lost, but the proper fix is one case at a time.
- **A hold does not come back.** Approving a hold marks the case done. A real version needs a date on which it returns to the queue.
- **Workflows are started by hand.** A schedule trigger is one node to add once the test plan is passed.
- **If a status change is refused but its message is sent,** the row shows the message outcome only. The audit log and the API logs hold both.
