"""Business case numbers: recruiter hours with and without the flow, and what the flow costs to run.

Run from the repo root:  python3 src/business_case.py
Change an assumption:    python3 src/business_case.py --by-hand 8 --volume 3

Counts come from the data. Minutes and prices are assumptions, listed below, and every one can be changed
from the command line. Measured values (agent cost per case) come from the run in notes/flow_results.md.
"""
import argparse

import limbo
import merge
import stage_times as st

# ---- assumptions (minutes of recruiter time per case) ----
BY_HAND = 12       # open the record, check the other ATS, check the job, write in the right language, log it
QUICK = 1          # flow, quick approval: read the message and approve
PICK_ONE = 3       # flow, pick one: confirm whether the job is filled, choose a message
JUDGMENT = 6       # flow, needs judgment: read the brief, edit the message, or talk to the other recruiter
CONTACT_EVERY_DAYS = 14

# ---- measured in Run 2 (98 cases, Claude Sonnet 5.5) ----
INPUT_TOKENS, OUTPUT_TOKENS, CASES_MEASURED = 662_672, 138_238, 98
PRICE_IN, PRICE_OUT = 2.00, 10.00          # US dollars per million tokens, published price
AGENT_SECONDS_PER_CASE = 11


def counts():
    apps = merge.build().applications
    active = apps[apps.status == "active"]
    idle = (st.SNAPSHOT - active.last_contact).dt.days
    cases = limbo.classify(limbo.load_applications())
    cases = cases[cases.limbo]
    tiers = cases.tier.value_counts().to_dict()
    return {"active": len(active), "past_contact": int((idle > CONTACT_EVERY_DAYS).sum()), "limbo": len(cases), "tiers": tiers}


def minutes_with_flow(tiers, a):
    return tiers.get("routine", 0) * a.quick + tiers.get("needs_choice", 0) * a.pick_one + tiers.get("needs_judgment", 0) * a.judgment


def hours(minutes):
    return minutes / 60


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--by-hand", type=float, default=BY_HAND, help="minutes per case without the flow")
    p.add_argument("--quick", type=float, default=QUICK)
    p.add_argument("--pick-one", type=float, default=PICK_ONE)
    p.add_argument("--judgment", type=float, default=JUDGMENT)
    p.add_argument("--volume", type=float, default=1, help="multiply the ongoing volume, for example 3 for the hiring push")
    a = p.parse_args()

    c = counts()
    t = c["tiers"]
    worked = c["limbo"] - t.get("hard_stop", 0)      # privacy holds take the same time either way
    cost_per_case = (INPUT_TOKENS * PRICE_IN + OUTPUT_TOKENS * PRICE_OUT) / 1e6 / CASES_MEASURED

    print("1. Clearing today's backlog (one time)")
    hand, flow = worked * a.by_hand, minutes_with_flow(t, a)
    print(f"   Limbo cases: {c['limbo']} ({t.get('routine', 0)} quick, {t.get('needs_choice', 0)} pick one, "
          f"{t.get('needs_judgment', 0)} judgment, {t.get('hard_stop', 0)} privacy hold)")
    print(f"   By hand:   {worked} x {a.by_hand:g} min = {hours(hand):.1f} hours")
    print(f"   With flow: {hours(flow):.1f} hours of review")
    print(f"   Returned:  {hours(hand - flow):.1f} hours. Agent cost: ${c['limbo'] * cost_per_case:.2f}")

    print(f"\n2. Keeping the {CONTACT_EVERY_DAYS}-day contact standard (every {CONTACT_EVERY_DAYS} days)")
    per_case_flow = flow / worked
    n = c["past_contact"] * a.volume
    print(f"   Active applications: {c['active']}. Past {CONTACT_EVERY_DAYS} days without contact today: {c['past_contact']}"
          + (f". At {a.volume:g}x volume: {n:.0f}" if a.volume != 1 else ""))
    hand2, flow2 = n * a.by_hand, n * per_case_flow
    print(f"   By hand:   {n:.0f} x {a.by_hand:g} min = {hours(hand2):.0f} hours per {CONTACT_EVERY_DAYS} days")
    print(f"   With flow: {n:.0f} x {per_case_flow:.1f} min = {hours(flow2):.0f} hours per {CONTACT_EVERY_DAYS} days")
    weekly = hours(hand2 - flow2) * 7 / CONTACT_EVERY_DAYS
    print(f"   Returned:  {hours(hand2 - flow2):.0f} hours per {CONTACT_EVERY_DAYS} days, about {weekly:.0f} hours a week, "
          f"{weekly / 5:.1f} per recruiter")

    print("\n3. What the agent costs to run")
    print(f"   Measured: {INPUT_TOKENS:,} input and {OUTPUT_TOKENS:,} output tokens for {CASES_MEASURED} cases")
    print(f"   = ${cost_per_case:.3f} per case, about {AGENT_SECONDS_PER_CASE} seconds each")
    print(f"   Ongoing: {n:.0f} cases per {CONTACT_EVERY_DAYS} days = ${n * cost_per_case * 30 / CONTACT_EVERY_DAYS:.0f} a month")


if __name__ == "__main__":
    main()
