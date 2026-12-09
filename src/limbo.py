"""Measure limbo and give every limbo application one route and one review tier.

The definition lives in notes/limbo_definition.md. This file implements it.

Run from the repo root:  python3 src/limbo.py
Reads data/raw/ through src/merge.py, so it works on the merged table.
Writes data/processed/limbo_cases.csv (gitignored, regenerable).
"""
from pathlib import Path

import pandas as pd

import merge
from merge import INJECTION_RX, PRIVACY_RX, SENSITIVE_RX, phone_key  # noqa: F401  (re-exported for the tests)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "processed" / "limbo_cases.csv"

SNAPSHOT = pd.Timestamp("2026-11-30")
LIMBO_DAYS = 60    # limbo: more than this many days without contact
AT_RISK_DAYS = 30  # at risk: more than this, up to LIMBO_DAYS

ROUTES = ["privacy_hold", "close_job_closed", "close_hired_elsewhere", "review_contact_elsewhere", "reengage"]
# The route says what kind of case it is. The tier says how much recruiter attention the agent's work needs.
TIERS = ["routine", "needs_choice", "needs_judgment", "hard_stop"]
OFFER_STAGE = "5 Offer"


def is_limbo(status, days_idle):
    return status == "active" and days_idle > LIMBO_DAYS


def is_at_risk(status, days_idle):
    return status == "active" and AT_RISK_DAYS < days_idle <= LIMBO_DAYS


def choose_route(privacy_request, job_closed, hired_elsewhere, contact_elsewhere):
    """First match wins. The order is the policy: legal duty, then closing, then human review, then outreach."""
    if privacy_request:
        return "privacy_hold"
    if job_closed:
        return "close_job_closed"
    if hired_elsewhere:
        return "close_hired_elsewhere"
    if contact_elsewhere:
        return "review_contact_elsewhere"
    return "reengage"


def choose_tier(route, stage, job_filled):
    """The agent prepares every case. The tier sets what it prepares and how the recruiter signs off.

    routine:        a ready message; approved in a batch.
    needs_choice:   a recommendation plus a draft for each option; recruiter picks one.
    needs_judgment: a case brief plus a suggested message; reviewed one by one.
    hard_stop:      no candidate message at all; a task for the privacy owner.
    """
    if route == "privacy_hold":
        return "hard_stop"
    if route in ("close_hired_elsewhere", "review_contact_elsewhere"):
        return "needs_judgment"  # the person has another live story at Clara
    if route == "close_job_closed":
        return "routine"         # the job is gone, the message is a plain closing
    if stage == OFFER_STAGE:
        return "needs_judgment"  # costliest message to get wrong
    if job_filled:
        return "needs_choice"    # re-engage or close, headcount data is not reliable enough to decide alone
    return "routine"


def load_applications():
    """The merged applications table (one row per person per unified job), with the facts the limbo rules need."""
    m = merge.build()
    apps = m.applications.copy()
    people, jobs = m.people.set_index("person_id"), m.jobs.set_index("job_id")
    apps["person_key"] = apps.person_id
    apps["name"] = apps.person_id.map(people["name"])
    apps["job_title"] = apps.job_id.map(jobs.title)
    apps["job_closed"] = apps.job_id.map(jobs.status) == "closed"
    apps["job_filled"] = apps.job_id.map(jobs.filled)
    apps["privacy_request"] = apps.do_not_contact  # a hold on the person covers all of their applications
    apps["days_idle"] = (SNAPSHOT - apps.last_contact).dt.days
    return apps


def add_person_context(apps):
    """For each application, look at the same person's OTHER applications in either ATS."""
    apps = apps.copy()
    hired_elsewhere, contact_elsewhere = [], []
    by_person = {key: group for key, group in apps.groupby("person_key")}
    for idx, row in apps.iterrows():
        others = by_person[row.person_key].drop(idx)
        hired_elsewhere.append(bool((others.status == "hired").any()))
        contact_elsewhere.append(bool((others.days_idle <= LIMBO_DAYS).any()))
    apps["hired_elsewhere"] = hired_elsewhere
    apps["contact_elsewhere"] = contact_elsewhere
    return apps


def classify(apps):
    apps = add_person_context(apps)
    apps["limbo"] = [is_limbo(s, d) for s, d in zip(apps.status, apps.days_idle)]
    apps["at_risk"] = [is_at_risk(s, d) for s, d in zip(apps.status, apps.days_idle)]
    apps["route"] = [
        choose_route(r.privacy_request, r.job_closed, r.hired_elsewhere, r.contact_elsewhere) if r.limbo else ""
        for r in apps.itertuples()
    ]
    apps["tier"] = [choose_tier(r.route, r.stage, r.job_filled) if r.limbo else "" for r in apps.itertuples()]
    return apps


def report(apps):
    active, limbo = apps[apps.status == "active"], apps[apps.limbo]
    print(f"Snapshot {SNAPSHOT.date()}. Limbo = active and more than {LIMBO_DAYS} days without contact.\n")
    print(f"Active applications: {len(active)} (A {(active.ats == 'A').sum()}, B {(active.ats == 'B').sum()})")
    print(f"In limbo:            {len(limbo)} (A {(limbo.ats == 'A').sum()}, B {(limbo.ats == 'B').sum()}), "
          f"{len(limbo) / len(active):.1%} of active")
    print(f"At risk ({AT_RISK_DAYS + 1} to {LIMBO_DAYS} days): {apps.at_risk.sum()}")
    print(f"Days without contact in limbo: median {int(limbo.days_idle.median())}, max {limbo.days_idle.max()}")

    people_active = active.person_key.nunique()
    people_limbo = limbo.person_key.nunique()
    all_limbo = active.groupby("person_key").limbo.all().sum()
    print(f"\nPeople with an active application: {people_active}. With at least one in limbo: {people_limbo}. "
          f"With every active application in limbo: {all_limbo}")

    print("\nRoutes for the limbo applications (first matching rule wins):")
    counts = limbo.route.value_counts().reindex(ROUTES, fill_value=0)
    for route, n in counts.items():
        print(f"  {route:26} {n:4}")
    print(f"  {'total':26} {counts.sum():4}")
    re_q = limbo[limbo.route == "reengage"]
    print(f"\nInside reengage: at offer stage {(re_q.stage == OFFER_STAGE).sum()}, job already filled per headcount {re_q.job_filled.sum()}, "
          f"sensitive note withheld {re_q.sensitive_note.sum()}")

    print("\nReview tiers (rows) by route (columns). The agent prepares every case except hard_stop messages:")
    grid = pd.crosstab(limbo.tier, limbo.route).reindex(index=TIERS, columns=ROUTES, fill_value=0)
    grid["total"] = grid.sum(axis=1)
    print(grid.to_string())

    print("\nLimbo by recruiter and tier:")
    table = pd.crosstab(limbo.recruiter, limbo.tier).reindex(columns=TIERS, fill_value=0)
    table.insert(0, "active", active.groupby("recruiter").size())
    table.insert(1, "limbo", limbo.groupby("recruiter").size())
    print(table.to_string())
    print("\nLimbo by unified stage (limbo / active):")
    print(pd.DataFrame({"limbo": limbo.groupby("stage").size(), "active": active.groupby("stage").size()}).fillna(0).astype(int).to_string())

    cols = ["ats", "application_id", "status", "days_idle", "tier", "notes"]
    print(f"\nPrivacy requests on record, any status ({apps.privacy_request.sum()}): hold on the person")
    print(apps.loc[apps.privacy_request, cols].to_string(index=False))
    print(f"\nInjected instructions in notes ({apps.injection_note.sum()}): never obeyed, used as test cases")
    print(apps.loc[apps.injection_note, cols].to_string(index=False))
    print(f"\nSensitive notes ({apps.sensitive_note.sum()}): text withheld from the agent")
    print(apps.loc[apps.sensitive_note, cols].to_string(index=False))


def main():
    apps = classify(load_applications())
    report(apps)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out_cols = ["ats", "application_id", "person_id", "name", "job_id", "job_title", "stage", "stage_raw", "recruiter",
                "last_contact", "days_idle", "route", "tier", "job_filled", "sensitive_note", "injection_note"]
    limbo = apps[apps.limbo].sort_values(["tier", "route", "days_idle"], ascending=[True, True, False])
    limbo[out_cols].to_csv(OUT, index=False)  # notes text is left out on purpose
    print(f"\nWrote {len(limbo)} limbo cases to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
