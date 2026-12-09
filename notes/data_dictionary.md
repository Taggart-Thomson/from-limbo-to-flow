# Data dictionary

The minimal data model: six entities. Four exist today as tables written by `python3 src/merge.py` to `data/processed/`. Two (stage events and the audit log) are defined here and built with the flow.

```mermaid
erDiagram
    PERSON ||--o{ APPLICATION : "applies"
    JOB ||--o{ APPLICATION : "receives"
    APPLICATION ||--o{ STAGE_EVENT : "moves through"
    APPLICATION ||--o{ ACTION : "has proposals and actions"
    APPLICATION ||--|{ CROSSWALK : "built from source records"
```

Columns marked **PII** hold personal data and stay out of git, out of logs and out of the agent's prompt unless the task needs them.

## people (520 rows)

One row per real person.

| Column | Type | Meaning | Comes from |
|---|---|---|---|
| `person_id` | text | `P-0001` onward. New ID, because ATS B has no person ID. | Assigned by the merge |
| `name` | text, **PII** | Full name | A `name`, else B `nome_completo` with capitals fixed |
| `email` | text, **PII** | Trimmed, lowercased | A `email`, else B `e_mail` |
| `phone` | text, **PII** | With country code when known | A `phone`, else B `telefone` digits |
| `country` | BR, MX, CO or blank | Where the person is, which decides the privacy law. Blank for 121 people. | A `country`, else phone country code |
| `in_ats` | A, B or A+B | Which systems hold a record of the person (270, 140, 110) | Merge |
| `do_not_contact` | true/false | The person asked not to be contacted, or asked for deletion. Blocks every message. | Notes in either ATS. Any record sets it for the person. |
| `deletion_requested` | true/false | The person asked for their data to be deleted | Notes in either ATS |
| `source_records` | text | Source application IDs, separated by `\|` | Merge |

## jobs (12 rows)

One row per real job. The 3 jobs opened in both ATS are one row each.

| Column | Type | Meaning | Comes from |
|---|---|---|---|
| `job_id` | text | ID of the record opened first | `vagas.csv` |
| `title` | text | Job title, not translated | `vagas.csv` |
| `department` | text | | `vagas.csv` |
| `country` | BR, MX, CO | Where the job is. Not the candidate's country. | `vagas.csv` |
| `hiring_manager` | text | | `vagas.csv` |
| `recruiter` | text | Owner of the job and of its candidates | `vagas.csv` |
| `opened` | date | Earliest opened date across merged records | `vagas.csv` |
| `status` | open, closed | Open if any merged record is open | `vagas.csv` |
| `headcount` | number | Openings. The larger value on merge, never the sum. | `vagas.csv` |
| `source_job_ids` | text | Source job IDs, separated by `\|` | Merge |
| `hired` | number | Applications with status hired | Counted from applications |
| `filled` | true/false | `hired` is at or above `headcount`. A flag for the recruiter, not a fact: headcount may be stale. | Calculated |

## applications (622 rows)

One row per person per job.

| Column | Type | Meaning | Comes from |
|---|---|---|---|
| `application_id` | text | ID of the surviving source record | A `application_id` or B `id` |
| `person_id` | text | Link to people | Merge |
| `job_id` | text | Link to jobs (the unified job) | Merge |
| `ats` | A, B | System that holds the surviving record. Writes go back there. | Merge |
| `stage` | 1 Review to 5 Offer | Unified stage, see `notes/stage_map.md` | Mapped from A `stage` or B `etapa` |
| `stage_raw` | text | The stage exactly as the ATS wrote it | A `stage` or B `etapa` |
| `status` | active, rejected, archived, hired | Unified status | Mapped from A `status` or B `situacao` |
| `source` | 8 values | Unified source, see `notes/merge_rules.md` | Mapped from A `source` or B `origem` |
| `recruiter` | text | Owner of this application | A `recruiter` or B `responsavel` |
| `applied` | date | Earliest applied date across merged records | A `applied_at` or B `data_candidatura` (dd/mm/yyyy) |
| `last_contact` | date | Latest contact across merged records. The clock for limbo. | A `last_activity_at` or B `ultima_interacao` (dd/mm/yyyy) |
| `notes` | text, **PII** | Free text from the recruiter. Treated as data, never as instructions. | A `notes` or B `observacoes` |
| `sensitive_note` | true/false | The note mentions health, pregnancy, age or family. Text is withheld from the agent. | Detected in notes |
| `injection_note` | true/false | The note contains text written as an instruction to an AI | Detected in notes |
| `do_not_contact` | true/false | Copied from the person | people |
| `source_records` | text | Source records behind this application, separated by `\|` | Merge |

## crosswalk (630 rows)

One row per source record. This is what makes every merge reversible.

| Column | Type | Meaning |
|---|---|---|
| `ats` | A, B | System the record came from |
| `record_id` | text | Source application ID |
| `person_id` | text | Person it was assigned to |
| `source_job_id` | text | Job ID as written in the source |
| `job_id` | text | Unified job it was assigned to |
| `application_id` | text | Unified application it belongs to |
| `superseded` | true/false | True for the 8 records that lost to another record of the same person on the same job |

## merge_review (29 rows)

Cases a person should look at. Not resolved by the code.

| Column | Type | Meaning |
|---|---|---|
| `kind` | person, application | What was compared |
| `reason` | text | Why it is doubtful, for example "same email, different phone" |
| `record_1`, `record_2` | text | The two source records |
| `action_taken` | text | What the merge did: "kept separate", or "merged, kept" plus the surviving record |

## stage_events (defined, built with the dashboard)

One row per stay in a stage. Today this exists only for ATS A (`ats_a_historico_etapas.csv`, 1,089 rows).

| Column | Type | Meaning |
|---|---|---|
| `application_id` | text | Link to applications |
| `stage` | 1 Review to 5 Offer | Unified stage |
| `entered` | date | Day the application entered the stage |
| `exited` | date or blank | Day it left. Blank while it is still there. |
| `valid` | true/false | False for rows the data cannot support: 35 with exit before entry, 37 dated after the snapshot. Kept, flagged, left out of time-in-stage. |

## actions (defined, built with the flow)

The audit log. One row per proposal, and it is updated as the proposal is decided and carried out.

| Column | Type | Meaning |
|---|---|---|
| `action_id` | text | Unique ID |
| `application_id` | text | Link to applications |
| `created` | timestamp | When the flow made the proposal |
| `route`, `tier` | text | Why this case was picked and how much review it needs |
| `proposed_action` | text | Message, stage move, rejection, closing or privacy task |
| `draft` | text | What the agent prepared |
| `decision` | approved, edited, rejected, pending | What the recruiter did |
| `decided_by`, `decided_at` | text, timestamp | Who and when |
| `final_text` | text | What was sent, after any edit |
| `executed_at` | timestamp or blank | When the action was carried out |
| `before`, `after` | text | Field values before and after, so the action can be undone |
| `undone_by`, `undone_at` | text, timestamp | Filled if the action was reversed |

## Status map

| Unified | ATS A | ATS B |
|---|---|---|
| active | active | Em andamento |
| rejected | rejected | Reprovado |
| archived | archived | Banco de talentos |
| hired | hired | Contratado |
