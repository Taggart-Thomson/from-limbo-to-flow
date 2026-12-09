# Architecture on one page

The reasons behind each choice are in `notes/decision_record.md`.

## In one paragraph

Two ATS feed one small unified layer that knows who is the same person and which jobs are the same job. The limbo flow and the dashboard read from that layer. Recruiters keep working in their ATS and in one approval queue. Nothing reaches a candidate or changes an ATS record without a recruiter's approval, and every action is logged and can be undone. Over 90 days ATS B is wound down, and what remains is one ATS, one flow and one dashboard.

## Diagram

```mermaid
flowchart LR
    subgraph Sources["Systems of record"]
        A["ATS A<br/>target system<br/>380 applications, 9 jobs"]
        B["ATS B<br/>winding down by day 90<br/>250 applications, 6 jobs"]
    end

    subgraph Layer["Unified layer (rebuilt on every run)"]
        M["Merge rules<br/>phone key, job match, survivor rule"]
        T["people 520<br/>jobs 12<br/>applications 622"]
        X["crosswalk<br/>every source ID kept"]
        R["review list<br/>29 doubtful pairs"]
    end

    subgraph Flow["Limbo flow"]
        D1["1 Detect<br/>active, over 60 days idle"]
        D2["2 Decide<br/>agent drafts, tier assigned"]
        Q["Approval queue<br/>recruiter approves, edits or rejects"]
        D3["3 Act<br/>send or update through the ATS API"]
        D4["4 Record<br/>audit log with undo"]
    end

    Dash["Funnel dashboard"]
    Priv["Privacy owner"]

    A -->|read only| M
    B -->|read only| M
    M --> T
    M --> X
    M --> R
    T --> D1 --> D2 --> Q --> D3 --> D4
    D3 -->|approved writes only| A
    D3 -->|approved writes only| B
    T --> Dash
    D4 --> Dash
    D1 -->|privacy hold, no message| Priv
    R -->|human resolves| M
```

## The pieces

| Piece | What it does | Owner | Status |
|---|---|---|---|
| ATS A | System of record for application state. Target for all new jobs. | Recruiters | Exists |
| ATS B | System of record for its own records until retired | Recruiters, mainly Rec 5 | Exists, winding down |
| Unified layer | Matches people and jobs, builds one table per entity, keeps the crosswalk | TA process and data role (me) | Built: `src/merge.py` |
| Limbo detection | Finds limbo cases, assigns a route and a review tier | TA process and data role | Built: `src/limbo.py` |
| Agent | Prepares every case: a draft message, a recommendation or a case brief. Never sends. | TA process and data role | Built: `flow/limbo_1_detect_decide.json` |
| Approval queue | Where the recruiter approves, edits or rejects each proposal. One review page per recruiter, grouped by how much attention each case needs | Each recruiter for their own candidates | Built: `flow/limbo_3_review_page.json` |
| Audit log | One row per proposal and per action, with before and after values | TA process and data role. Read access for the privacy owner. | Built: `flow/limbo_2_act_record.json` |
| Dashboard | Time in stage, conversion, source quality, where candidates wait | TA lead | Built: `src/dashboard.py`. A limbo trend needs more than one snapshot |

## What holds the truth

| Fact | Lives in |
|---|---|
| Stage, status and notes of an application | The ATS that holds it |
| Which records are the same person or the same job | The crosswalk |
| What was proposed, approved, sent and undone | The audit log |

## Security and privacy by design

- **Least privilege.** One read-only credential per ATS for the merge. A separate write credential, scoped to messaging and stage updates, used only by the Act step. Credentials live in `.env`, never in code.
- **Human approval before any external action.** Messages, rejections and stage moves all wait in the queue.
- **Privacy holds come first.** A deletion or do-not-contact request on any record puts the whole person on hold in both ATS. Those cases produce a task for the privacy owner and no candidate message.
- **The agent sees the minimum.** Notes flagged as sensitive are withheld. Text in notes is treated as data, never as instructions. 3 planted injections in the data are test cases for this.
- **Unknown country means the strictest rule.** 121 people have no known country, so they are handled under the strictest of the three regimes until it is collected.
- **No message is sent twice.** Every proposal has one ID, and the Act step refuses to run an ID that already ran. A candidate also gets at most one automated message per application in any 14 days, whatever the flow proposes.
- **A stop switch.** One setting pauses the Act step for everyone. Detection and drafting keep running, nothing goes out, and approved items wait in the queue. Any recruiter can ask for it, and the TA process and data role owns it.
- **Undo.** Raw exports are never changed. Every merge can be reversed by one crosswalk row. Every automated action stores the previous value.

## What it looks like after day 90

```mermaid
flowchart LR
    A["ATS A<br/>single system of record"] -->|read only| F["Limbo flow<br/>detect, decide, approve, act, record"]
    F -->|approved writes only| A
    A --> Dash["Funnel dashboard"]
    F --> Dash
    Arch["Crosswalk archive<br/>read only"] -.-> F
```

The merge step is no longer needed for new records, because every person and job is created once, in one system. The match rules stay on as a duplicate check when a candidate applies again.
