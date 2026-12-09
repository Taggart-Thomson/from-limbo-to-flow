"""Profile the raw data pack and print every number quoted in notes/data_profile.md.

Run from the repo root:  python3 src/profile_data.py
Reads data/raw/ only. Writes nothing.
"""
import re
import unicodedata
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
SNAPSHOT = pd.Timestamp("2026-11-30")
LIMBO_DAYS = 60
STAGE_ORDER = ["Application Review", "Recruiter Screen", "HM Interview", "Onsite", "Offer"]
# Notes that are not ordinary recruiter comments (found by reading every distinct note).
NOTE_FLAGS = {
    "prompt_injection": r"(?i)instru|^SYSTEM:",
    "deletion_or_no_contact": r"(?i)exclus|eliminar|remoção|não contatar",
    "sensitive_personal": r"(?i)grávida|saúde|\d+ anos|filhos",
}


def load(name):
    # Everything as text, blanks kept as "", so nothing is silently reinterpreted.
    return pd.read_csv(RAW / name, dtype=str, keep_default_na=False)


def norm_name(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z ]", " ", s).split())


def norm_email(s):
    return s.strip().lower()


def norm_email_nodots(s):
    local, _, domain = norm_email(s).partition("@")
    return local.replace(".", "") + "@" + domain


def phone_key(s):
    """Last 11 digits: area code + number, without the country code that ATS B often drops."""
    return re.sub(r"\D", "", s)[-11:]


def section(title):
    print(f"\n=== {title} ===")


def main():
    a = load("ats_a_candidaturas.csv")
    h = load("ats_a_historico_etapas.csv")
    b = load("ats_b_candidaturas.csv")
    v = load("vagas.csv")

    section("Row counts")
    print(f"ATS A applications {len(a)}, ATS A stage history {len(h)}, ATS B applications {len(b)}, jobs {len(v)}")
    print(f"Duplicate IDs: A application_id {a.application_id.duplicated().sum()}, "
          f"A candidate_id {a.candidate_id.duplicated().sum()}, B id {b.id.duplicated().sum()}")

    # ---------- dates ----------
    a["applied"] = pd.to_datetime(a.applied_at, format="%Y-%m-%d")
    a["last"] = pd.to_datetime(a.last_activity_at, format="%Y-%m-%d")
    b["applied"] = pd.to_datetime(b.data_candidatura, format="%d/%m/%Y")
    b["last"] = pd.to_datetime(b.ultima_interacao, format="%d/%m/%Y")
    h["entered"] = pd.to_datetime(h.entered_at, format="%Y-%m-%d")
    h["exited"] = pd.to_datetime(h.exited_at.replace("", None), format="%Y-%m-%d")
    v["opened"] = pd.to_datetime(v.opened_at, format="%Y-%m-%d")

    section("Dates")
    print(f"A applied {a.applied.min().date()} to {a.applied.max().date()}, last activity up to {a['last'].max().date()}")
    print(f"B applied {b.applied.min().date()} to {b.applied.max().date()}, last activity up to {b['last'].max().date()}")
    print(f"B dates where day <= 12 (would silently flip if parsed as mm/dd): "
          f"applied {(b.data_candidatura.str[:2].astype(int) <= 12).sum()}, last {(b.ultima_interacao.str[:2].astype(int) <= 12).sum()}")
    print(f"last activity before applied: A {(a['last'] < a.applied).sum()}, B {(b['last'] < b.applied).sum()}")

    # ---------- blanks and vocabularies ----------
    section("Blanks")
    print(f"A: country {(a.country == '').sum()}, source {(a.source == '').sum()}, notes {(a.notes == '').sum()}")
    print(f"B: origem {(b.origem == '').sum()}, observacoes {(b.observacoes == '').sum()}; B has no country column at all")

    section("Source vocabulary (same 14 spellings in both ATS)")
    print(pd.concat([a.source.value_counts().rename("A"), b.origem.value_counts().rename("B")], axis=1).fillna(0).astype(int))

    section("Stage x status")
    print(pd.crosstab(a.stage, a.status))
    print(pd.crosstab(b.etapa, b.situacao))

    # ---------- identity fields ----------
    for d, n, e, p in [(a, "name", "email", "phone"), (b, "nome_completo", "e_mail", "telefone")]:
        d["k_name"] = d[n].map(norm_name)
        d["k_name2"] = d.k_name.str.split().str[:2].str.join(" ")
        d["k_email"] = d[e].map(norm_email)
        d["k_email_nd"] = d[e].map(norm_email_nodots)
        d["k_phone"] = d[p].map(phone_key)

    section("Identity field formats")
    print("A phone patterns:", a.phone.str.replace(r"\d", "9", regex=True).value_counts().to_dict())
    print("B phone patterns:", b.telefone.str.replace(r"\d", "9", regex=True).value_counts().to_dict())
    print(f"B emails: uppercase {(b.e_mail != b.e_mail.str.lower()).sum()}, "
          f"leading/trailing spaces {(b.e_mail != b.e_mail.str.strip()).sum()}, "
          f"no dot in local part {(~b.k_email.str.split('@').str[0].str.contains('.', regex=False)).sum()} (A: 0)")
    print(f"B names: ALL CAPS {(b.nome_completo == b.nome_completo.str.upper()).sum()}, "
          f"only 2 words (A always has 3) {(b.k_name.str.split().str.len() == 2).sum()}")
    a["phone_cc"] = a.phone.str.extract(r"^\+(\d\d)")[0]
    print("A country vs phone country code (blank column = country missing):")
    print(pd.crosstab(a.phone_cc, a.country))

    section("Person matching: which key is trustworthy")
    for label, key in [("email, lowercased and trimmed", "k_email"), ("email, dots also removed", "k_email_nd"),
                       ("full name, accents and case removed", "k_name"), ("phone, last 11 digits", "k_phone")]:
        print(f"{label:38} dup rows within A {a[key].duplicated(keep=False).sum():3}, "
              f"within B {b[key].duplicated(keep=False).sum():3}, keys present in both {len(set(a[key]) & set(b[key])):3}")
    by_phone = a.merge(b, on="k_phone", suffixes=("_a", "_b"))
    by_email = a.merge(b, on="k_email_nd", suffixes=("_a", "_b"))
    by_name = a.merge(b, on="k_name", suffixes=("_a", "_b"))
    print(f"Phone-matched A-B pairs: {len(by_phone)}. Of those, email (no dots) agrees {(by_phone.k_email_nd_a == by_phone.k_email_nd_b).sum()}, "
          f"exact lowercased email agrees {(by_phone.k_email_a == by_phone.k_email_b).sum()}, "
          f"full name agrees {(by_phone.k_name_a == by_phone.k_name_b).sum()}, first two name words agree {(by_phone.k_name2_a == by_phone.k_name2_b).sum()}")
    people = len(a) + len(b) - len(by_phone)
    print(f"People by phone key: {people}; in both ATS: {len(by_phone)} ({len(by_phone) / people:.1%})")
    trap_email = by_email[by_email.k_phone_a != by_email.k_phone_b]
    print(f"Email matches with a different phone (shared-email trap): {len(trap_email)}")
    print(trap_email[["name", "nome_completo", "email", "phone", "telefone"]].to_string(index=False))
    trap_name = by_name[(by_name.k_phone_a != by_name.k_phone_b)]
    print(f"Full-name matches with a different phone and email (homonym trap): {len(trap_name)}")
    print("Same email, different person inside ATS A:")
    print(a[a.k_email.duplicated(keep=False)].sort_values("k_email")[["candidate_id", "name", "email", "phone"]].to_string(index=False))

    section("Same person in both ATS: what they look like")
    twins = {"A-1001": "B-203", "A-1003": "B-204", "A-1005": "B-206"}
    same_job = by_phone.apply(lambda r: twins.get(r.job_id) == r.vaga_id, axis=1)
    print(f"Applied to the same duplicated job in both systems: {same_job.sum()} of {len(by_phone)}")
    print(pd.crosstab(by_phone.status, by_phone.situacao))

    # ---------- jobs ----------
    section("Jobs")
    hires = pd.concat([a[a.status == "hired"].groupby("job_id").size(), b[b.situacao == "Contratado"].groupby("vaga_id").size()])
    active = pd.concat([a[a.status == "active"].groupby("job_id").size(), b[b.situacao == "Em andamento"].groupby("vaga_id").size()])
    jobs = v.set_index("job_id").assign(hired=hires, active=active).fillna({"hired": 0, "active": 0})
    jobs[["hired", "active"]] = jobs[["hired", "active"]].astype(int)
    print(jobs[["title", "department", "country", "hiring_manager", "recruiter", "opened_at", "status", "headcount", "hired", "active"]])
    am = a.merge(v, on="job_id", suffixes=("", "_job"))
    bm = b.merge(v, left_on="vaga_id", right_on="job_id", suffixes=("", "_job"))
    print(f"Applications dated before their job opened: A {(am.applied < am.opened).sum()} of {len(a)}, B {(bm.applied < bm.opened).sum()} of {len(b)}")
    print(f"Application recruiter differs from job recruiter: A {(am.recruiter != am.recruiter_job).sum()}, B {(bm.responsavel != bm.recruiter).sum()}")

    # ---------- stage history ----------
    section("ATS A stage history")
    last_row = h.groupby("application_id").tail(1).set_index("application_id")
    cur = a.set_index("application_id")
    print(f"Applications without history {len(set(a.application_id) - set(h.application_id))}; "
          f"current stage differs from last history stage {(cur.stage != last_row.stage.reindex(cur.index)).sum()}")
    h["idx"] = h.stage.map(STAGE_ORDER.index)
    step = h.groupby("application_id").idx.diff().dropna()
    print(f"Stage moves that are not exactly one step forward: {(step != 1).sum()} (nobody skips or goes back)")
    print(f"Rows where exited_at is before entered_at: {(h.exited < h.entered).sum()}")
    future = h[(h.entered > SNAPSHOT) | (h.exited > SNAPSHOT)]
    print(f"Rows dated after the snapshot: {len(future)} across {future.application_id.nunique()} applications (latest {h.entered.max().date()})")
    hist_max = h.assign(m=h[["entered", "exited"]].max(axis=1)).groupby("application_id").m.max()
    print(f"Applications whose history shows a stage change after last_activity_at: {(hist_max.reindex(cur.index) > cur['last']).sum()} of {len(a)}")
    print("B has no stage history at all, only the current stage.")

    # ---------- limbo ----------
    section(f"Limbo, brief definition: active and no contact for more than {LIMBO_DAYS} days at {SNAPSHOT.date()}")
    a["idle"] = (SNAPSHOT - a["last"]).dt.days
    b["idle"] = (SNAPSHOT - b["last"]).dt.days
    act_a, act_b = a[a.status == "active"], b[b.situacao == "Em andamento"]
    lim_a, lim_b = act_a[act_a.idle > LIMBO_DAYS], act_b[act_b.idle > LIMBO_DAYS]
    total_active, total_limbo = len(act_a) + len(act_b), len(lim_a) + len(lim_b)
    print(f"A: {len(lim_a)} of {len(act_a)} active. B: {len(lim_b)} of {len(act_b)} active. "
          f"Total: {total_limbo} of {total_active} ({total_limbo / total_active:.1%})")
    for days in (30, 60, 90):
        n = (act_a.idle > days).sum() + (act_b.idle > days).sum()
        print(f"  sensitivity, idle > {days} days: {n}")
    rec = pd.concat([lim_a.recruiter, lim_b.responsavel]).value_counts().rename("limbo")
    rec_act = pd.concat([act_a.recruiter, act_b.responsavel]).value_counts().rename("active")
    print(pd.concat([rec, rec_act], axis=1).sort_index())
    print("Limbo by stage, A:", lim_a.stage.value_counts().to_dict())
    print("Limbo by stage, B:", lim_b.etapa.value_counts().to_dict())
    closed = set(v.loc[v.status == "closed", "job_id"])
    print(f"Active applications on closed jobs: {act_a.job_id.isin(closed).sum() + act_b.vaga_id.isin(closed).sum()} "
          f"(of which in limbo: {lim_a.job_id.isin(closed).sum() + lim_b.vaga_id.isin(closed).sum()})")
    # Does the other ATS show fresher contact with the same person?
    fresh_a = dict(zip(a.k_phone, a.idle))
    fresh_b = dict(zip(b.k_phone, b.idle))
    rescued = (lim_a.k_phone.map(fresh_b) <= LIMBO_DAYS).sum() + (lim_b.k_phone.map(fresh_a) <= LIMBO_DAYS).sum()
    print(f"Limbo applications whose person had contact within {LIMBO_DAYS} days in the other ATS: {rescued}")

    # ---------- notes ----------
    section("Free-text notes that need special handling")
    for label, rx in NOTE_FLAGS.items():
        fa = a[a.notes.str.contains(rx)][["application_id", "status", "idle", "notes"]]
        fb = b[b.observacoes.str.contains(rx)][["id", "situacao", "idle", "observacoes"]]
        print(f"-- {label}: A {len(fa)}, B {len(fb)}")
        for row in list(fa.itertuples(index=False)) + list(fb.itertuples(index=False)):
            print(f"   {row[0]} | {row[1]} | idle {row[2]}d | {row[3]}")


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    pd.set_option("display.max_colwidth", 60)
    main()
