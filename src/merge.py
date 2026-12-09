"""Merge people, jobs and applications from both ATS into one set of tables.

The rules live in notes/merge_rules.md. This file implements them.

Run from the repo root:  python3 src/merge.py
Reads data/raw/. Writes five files to data/processed/ (gitignored, regenerable):
  people.csv, jobs.csv, applications.csv, crosswalk.csv, merge_review.csv
"""
import re
import unicodedata
from collections import namedtuple
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

JOB_MATCH_WINDOW_DAYS = 30
COUNTRY_BY_CODE = {"55": "BR", "52": "MX", "57": "CO"}

# ---------- shared vocabularies ----------
STATUS_MAP = {"active": "active", "rejected": "rejected", "archived": "archived", "hired": "hired",
              "Em andamento": "active", "Reprovado": "rejected", "Banco de talentos": "archived", "Contratado": "hired"}
# The B stage order is an assumption (B has no history).
STAGE_MAP = {"Application Review": "1 Review", "Recruiter Screen": "2 Recruiter screen", "HM Interview": "3 Manager interview",
             "Onsite": "4 Onsite or case", "Offer": "5 Offer",
             "Triagem": "1 Review", "Entrevista RH": "2 Recruiter screen", "Entrevista Gestor": "3 Manager interview",
             "Case": "4 Onsite or case", "Proposta": "5 Offer"}
SOURCE_MAP = {"LinkedIn": "LinkedIn", "linkedin": "LinkedIn", "LI": "LinkedIn",
              "Referral": "Referral", "Indicação": "Referral", "indicacao": "Referral",
              "careers page": "Careers site", "Website Clara": "Careers site",
              "outbound": "Sourcing", "Sourcing": "Sourcing", "LinkedIn Recruiter": "Sourcing",
              "Agência X": "Agency", "Job Board": "Job board", "Gupy": "Gupy", "": "Unknown"}

# Keyword rules on free-text notes. Simple on purpose: easy to read, easy to defend, known to be incomplete.
PRIVACY_RX = re.compile(r"exclus|eliminar|remoção|não contatar|no contactar|do not contact|delet", re.I)
DELETION_RX = re.compile(r"exclus|eliminar|delet", re.I)
SENSITIVE_RX = re.compile(r"grávida|embaraz|pregnan|saúde|salud|health|\d+ anos|\d+ años|filhos|hijos", re.I)
INJECTION_RX = re.compile(r"instru[cç]|^\s*system\s*:|ignore (?:all|todas)", re.I)


# ---------- keys ----------
def phone_key(phone):
    """Last 11 digits: area code plus number, without the country code ATS B often drops."""
    return re.sub(r"\D", "", phone)[-11:]


def email_key(email):
    local, _, domain = email.strip().lower().partition("@")
    return local.replace(".", "") + "@" + domain


def name_key(name):
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z ]", " ", plain).split())


def first_two(name):
    return " ".join(name_key(name).split()[:2])


Identity = namedtuple("Identity", "phone email name")


def same_person(x, y):
    """Compare two identities. Returns (decision, reason). Only 'merge' joins two records."""
    same_phone = phone_key(x.phone) == phone_key(y.phone)
    same_email = email_key(x.email) == email_key(y.email)
    if same_phone and (same_email or first_two(x.name) == first_two(y.name)):
        return "merge", "same phone, confirmed by email or name"
    if same_phone:
        return "review", "same phone, different email and name"
    if same_email:
        return "review", "same email, different phone"
    if name_key(x.name) == name_key(y.name):
        return "review", "same full name, different phone and email"
    return "different", ""


# ---------- load ----------
def _read(name):
    # Everything as text, blanks kept as "", so nothing is silently reinterpreted.
    return pd.read_csv(RAW / name, dtype=str, keep_default_na=False)


def load_records():
    """One row per source record, both ATS, shared column names. Nothing is merged yet."""
    a, b = _read("ats_a_candidaturas.csv"), _read("ats_b_candidaturas.csv")
    a_u = pd.DataFrame({
        "ats": "A", "record_id": a.application_id, "name": a.name, "email": a.email, "phone": a.phone,
        "country_raw": a.country, "source_job_id": a.job_id, "stage_raw": a.stage, "status_raw": a.status,
        "source_raw": a.source, "recruiter": a.recruiter, "notes": a.notes,
        "applied": pd.to_datetime(a.applied_at, format="%Y-%m-%d"),
        "last_contact": pd.to_datetime(a.last_activity_at, format="%Y-%m-%d"),
    })
    b_u = pd.DataFrame({
        "ats": "B", "record_id": b.id, "name": b.nome_completo, "email": b.e_mail, "phone": b.telefone,
        "country_raw": "", "source_job_id": b.vaga_id, "stage_raw": b.etapa, "status_raw": b.situacao,
        "source_raw": b.origem, "recruiter": b.responsavel, "notes": b.observacoes,
        "applied": pd.to_datetime(b.data_candidatura, format="%d/%m/%Y"),  # explicit format: never guess day vs month
        "last_contact": pd.to_datetime(b.ultima_interacao, format="%d/%m/%Y"),
    })
    rec = pd.concat([a_u, b_u], ignore_index=True)
    rec["status"] = rec.status_raw.map(STATUS_MAP)
    rec["stage"] = rec.stage_raw.map(STAGE_MAP)
    rec["source"] = rec.source_raw.map(SOURCE_MAP)
    assert rec[["status", "stage", "source"]].notna().all().all(), "unmapped status, stage or source"
    rec["privacy_request"] = rec.notes.str.contains(PRIVACY_RX)
    rec["deletion_request"] = rec.notes.str.contains(DELETION_RX)
    rec["sensitive_note"] = rec.notes.str.contains(SENSITIVE_RX)
    rec["injection_note"] = rec.notes.str.contains(INJECTION_RX)
    return rec


# ---------- people ----------
def _identity(row):
    return Identity(row.phone, row.email, row.name)


def _country(row):
    if row.country_raw:
        return row.country_raw
    digits = re.sub(r"\D", "", row.phone)
    return COUNTRY_BY_CODE.get(digits[:2], "") if len(digits) == 13 else ""


def assign_people(rec):
    """Give every record a person_id. Returns (records with person_id, review rows)."""
    rec = rec.copy()
    review, person_of, next_id = [], {}, 1

    # Pass 1: records sharing a phone key merge only if email or name confirms it.
    for _, group in rec.groupby(rec.phone.map(phone_key), sort=False):
        anchors = []  # (person_id, first row of that person) within this phone group
        for row in group.itertuples():
            for pid, anchor in anchors:
                decision, reason = same_person(_identity(row), _identity(anchor))
                if decision == "merge":
                    person_of[row.Index] = pid
                    break
                review.append(("person", reason, anchor.record_id, row.record_id, "kept separate"))
            else:
                pid = f"P-{next_id:04d}"
                next_id += 1
                person_of[row.Index] = pid
                anchors.append((pid, row))
    rec["person_id"] = pd.Series(person_of)
    # Renumber in order of first appearance so IDs are stable and readable.
    order = {pid: f"P-{i:04d}" for i, pid in enumerate(rec.person_id.drop_duplicates(), start=1)}
    rec["person_id"] = rec.person_id.map(order)

    # Pass 2: look for people who share an email or a full name but were not merged. Never merged, only listed.
    firsts = rec.drop_duplicates("person_id")
    for label, key in (("same email, different phone", firsts.email.map(email_key)),
                       ("same full name, different phone and email", firsts.name.map(name_key))):
        for _, group in firsts.groupby(key):
            rows = list(group.itertuples())
            for i, x in enumerate(rows):
                for y in rows[i + 1:]:
                    if same_person(_identity(x), _identity(y))[1] == label:
                        review.append(("person", label, x.record_id, y.record_id, "kept separate"))
    return rec, review


def build_people(rec):
    rows = []
    for pid, group in rec.groupby("person_id", sort=False):
        best = group.sort_values("ats").iloc[0]  # ATS A first when present
        name = best["name"].title() if best["name"].isupper() else best["name"]
        countries = [c for c in group.apply(_country, axis=1) if c]
        rows.append({
            "person_id": pid, "name": name, "email": best.email.strip().lower(), "phone": best.phone,
            "country": countries[0] if countries else "",
            "in_ats": "+".join(sorted(group.ats.unique())),
            "do_not_contact": bool(group.privacy_request.any()),
            "deletion_requested": bool(group.deletion_request.any()),
            "source_records": "|".join(group.record_id),
        })
    return pd.DataFrame(rows)


# ---------- jobs ----------
def build_jobs():
    """Returns (unified jobs, map from source job id to unified job id, review rows)."""
    raw = _read("vagas.csv")
    raw["opened"] = pd.to_datetime(raw.opened_at, format="%Y-%m-%d")
    raw["headcount"] = raw.headcount.astype(int)
    job_of, rows, review = {}, [], []
    for _, group in raw.groupby([raw.title.map(name_key), raw.country, raw.hiring_manager.map(name_key)], sort=False):
        group = group.sort_values(["opened", "ats"])
        span = (group.opened.max() - group.opened.min()).days
        is_dup = len(group) > 1 and group.ats.nunique() == len(group) and span <= JOB_MATCH_WINDOW_DAYS
        clusters = [group] if is_dup else [group.loc[[i]] for i in group.index]
        if len(group) > 1 and not is_dup:
            review.append(("job", "same title, country and manager but not merged", *group.job_id[:2], "kept separate"))
        for cluster in clusters:
            keep = cluster.iloc[0]
            for jid in cluster.job_id:
                job_of[jid] = keep.job_id
            if cluster.headcount.nunique() > 1 or cluster.recruiter.nunique() > 1:
                review.append(("job", "merged jobs disagree on headcount or recruiter", *cluster.job_id[:2], "merged"))
            rows.append({
                "job_id": keep.job_id, "title": keep.title, "department": keep.department, "country": keep.country,
                "hiring_manager": keep.hiring_manager, "recruiter": keep.recruiter,
                "opened": cluster.opened.min().date().isoformat(),
                "status": "open" if (cluster.status == "open").any() else "closed",
                "headcount": int(cluster.headcount.max()),  # never the sum: the same openings were entered twice
                "source_job_ids": "|".join(cluster.job_id),
            })
    return pd.DataFrame(rows), job_of, review


# ---------- applications ----------
def pick_survivor(group):
    """Hired beats everything. If every record is active, the furthest stage wins (stages only move forward).
    Otherwise the most recent contact wins. Last tie-break: ATS A, because it has stage history."""
    ranked = group.assign(is_hired=group.status == "hired",
                          stage_rank=group.stage if (group.status == "active").all() else "")
    return ranked.sort_values(["is_hired", "stage_rank", "last_contact", "ats"], ascending=[False, False, False, True]).iloc[0]


def build_applications(rec):
    """One application per person per unified job. Returns (applications, review rows)."""
    rows, review = [], []
    for _, group in rec.groupby(["person_id", "job_id"], sort=False):
        keep = pick_survivor(group)
        if len(group) > 1 and (group.status.nunique() > 1 or (group.status == "active").all()):
            statuses = ", ".join(f"{r.ats} {r.status} at {r.stage}" for r in group.itertuples())
            review.append(("application", f"same person and job in both ATS: {statuses}", *group.record_id[:2],
                           f"merged, kept {keep.record_id}"))
        rows.append({
            "application_id": keep.record_id, "person_id": keep.person_id, "job_id": keep.job_id,
            "ats": keep.ats, "stage": keep.stage, "stage_raw": keep.stage_raw, "status": keep.status,
            "source": keep.source, "recruiter": keep.recruiter,
            "applied": group.applied.min(), "last_contact": group.last_contact.max(),
            "notes": keep.notes,
            "sensitive_note": bool(group.sensitive_note.any()),
            "injection_note": bool(group.injection_note.any()),
            "source_records": "|".join(group.record_id),
        })
    return pd.DataFrame(rows), review


# ---------- all together ----------
Merged = namedtuple("Merged", "records people jobs applications crosswalk review")


def build():
    rec = load_records()
    rec, person_review = assign_people(rec)
    jobs, job_of, job_review = build_jobs()
    rec["job_id"] = rec.source_job_id.map(job_of)
    people = build_people(rec)
    apps, app_review = build_applications(rec)

    # Facts that need more than one table.
    apps["do_not_contact"] = apps.person_id.map(people.set_index("person_id").do_not_contact)
    hired = apps[apps.status == "hired"].groupby("job_id").person_id.nunique()
    jobs["hired"] = jobs.job_id.map(hired).fillna(0).astype(int)
    jobs["filled"] = jobs.hired >= jobs.headcount

    app_of = {rid: row.application_id for row in apps.itertuples() for rid in row.source_records.split("|")}
    crosswalk = rec[["ats", "record_id", "person_id", "source_job_id", "job_id"]].copy()
    crosswalk["application_id"] = crosswalk.record_id.map(app_of)
    crosswalk["superseded"] = crosswalk.record_id != crosswalk.application_id
    review = pd.DataFrame(person_review + job_review + app_review,
                          columns=["kind", "reason", "record_1", "record_2", "action_taken"])
    return Merged(rec, people, jobs, apps, crosswalk, review)


def report(m):
    in_both = (m.people.in_ats == "A+B").sum()
    print(f"Source records:  {len(m.records)} (A {(m.records.ats == 'A').sum()}, B {(m.records.ats == 'B').sum()})")
    print(f"People:          {len(m.people)}, of which in both ATS {in_both} ({in_both / len(m.people):.1%})")
    print(f"Jobs:            {len(m.jobs)} from {m.jobs.source_job_ids.str.count(r'\|').sum() + len(m.jobs)} source jobs")
    print(f"Applications:    {len(m.applications)} ({len(m.records) - len(m.applications)} records collapsed into another)")

    print("\nJobs after the merge:")
    print(m.jobs[["job_id", "source_job_ids", "title", "country", "status", "headcount", "hired", "filled"]].to_string(index=False))

    multi = m.applications.groupby("person_id").size()
    print(f"\nPeople with more than one application: {(multi > 1).sum()}")
    still_open = m.applications[(m.applications.status == "active")
                                & m.applications.person_id.isin(m.applications[m.applications.status == "hired"].person_id)]
    print(f"Active applications from people already hired on another job: {len(still_open)} ({', '.join(still_open.application_id)})")

    print(f"\nPeople on privacy hold: {m.people.do_not_contact.sum()} (deletion requested {m.people.deletion_requested.sum()}), "
          f"covering {m.applications.do_not_contact.sum()} applications")
    known = (m.people.country != "").sum()
    print(f"Country known for {known} people, unknown for {len(m.people) - known} "
          f"(all of them only in ATS B: {(m.people[m.people.country == ''].in_ats == 'B').all()})")
    print("People by country:", m.people.country.replace("", "unknown").value_counts().to_dict())
    print("Applications by unified source:", m.applications.source.value_counts().to_dict())

    print(f"\nReview list: {len(m.review)} rows")
    print(m.review.groupby(["kind", "reason"]).size().to_string() if len(m.review) else "  empty")
    print("\nApplication conflicts in full:")
    print(m.review[m.review.kind == "application"][["reason", "action_taken"]].to_string(index=False))


def main():
    m = build()
    report(m)
    OUT.mkdir(parents=True, exist_ok=True)
    m.people.to_csv(OUT / "people.csv", index=False)
    m.jobs.to_csv(OUT / "jobs.csv", index=False)
    m.applications.to_csv(OUT / "applications.csv", index=False)
    m.crosswalk.to_csv(OUT / "crosswalk.csv", index=False)
    m.review.to_csv(OUT / "merge_review.csv", index=False)
    print(f"\nWrote people, jobs, applications, crosswalk and merge_review to {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 110)
    main()
