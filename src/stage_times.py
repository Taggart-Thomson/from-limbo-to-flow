"""Time in stage and SLA counts. Prints every number used in notes/stage_map.md.

Run from the repo root:  python3 src/stage_times.py
Stage history exists only for ATS A, so time in stage is measured there.
"""
from pathlib import Path

import pandas as pd

import merge

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
SNAPSHOT = pd.Timestamp("2026-11-30")
CONTACT_SLA_DAYS = 14
STAGE_ORDER = ["Application Review", "Recruiter Screen", "HM Interview", "Onsite", "Offer"]


def load_history():
    """ATS A stage history with a 'valid' flag. Invalid rows are kept and flagged, never repaired."""
    h = pd.read_csv(RAW / "ats_a_historico_etapas.csv", parse_dates=["entered_at", "exited_at"])
    exit_before_entry = h.exited_at < h.entered_at
    after_snapshot = (h.entered_at > SNAPSHOT) | (h.exited_at > SNAPSHOT)
    h["valid"] = ~(exit_before_entry | after_snapshot)
    return h


def completed_stays(h):
    done = h[h.valid & h.exited_at.notna()]
    return done.assign(days=(done.exited_at - done.entered_at).dt.days)


def open_stays(h):
    still = h[h.valid & h.exited_at.isna()]
    return still.assign(days=(SNAPSHOT - still.entered_at).dt.days)


def main():
    h = load_history()
    print(f"ATS A stage history: {len(h)} rows, {int((~h.valid).sum())} flagged invalid "
          f"({int((h.exited_at < h.entered_at).sum())} exit before entry, "
          f"{int(((h.entered_at > SNAPSHOT) | (h.exited_at > SNAPSHOT)).sum())} dated after the snapshot)\n")

    done = completed_stays(h)
    table = done.groupby("stage").days.agg(stays="count", median="median", longest="max").reindex(STAGE_ORDER)
    print("Completed stays in a stage (days):")
    print(table.astype(int).to_string())

    still = open_stays(h)
    print(f"\nStays still open at the snapshot: {len(still)}, median {still.days.median():.0f} days, "
          f"{int((still.days > CONTACT_SLA_DAYS).sum())} of them over {CONTACT_SLA_DAYS} days")

    apps = merge.build().applications
    active = apps[apps.status == "active"]
    idle = (SNAPSHOT - active.last_contact).dt.days
    print(f"\nActive applications (both ATS, merged): {len(active)}")
    for days, label in ((CONTACT_SLA_DAYS, "past contact SLA"), (30, "at risk or worse"), (60, "limbo")):
        print(f"  more than {days} days without contact ({label}): {int((idle > days).sum())}")


if __name__ == "__main__":
    main()
