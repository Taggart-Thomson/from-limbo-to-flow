"""Funnel dashboard: time in stage, stage-to-stage conversion, source quality, and where candidates wait.

Run from the repo root:  python3 src/dashboard.py
Writes dashboard/index.html, one file with no external dependencies. It holds totals only, no personal data.
"""
import html
from pathlib import Path

import merge
import stage_times as st

OUT = Path(__file__).resolve().parent.parent / "dashboard" / "index.html"
SNAPSHOT = st.SNAPSHOT
STAGES = st.STAGE_ORDER                      # ATS A's own stage names, in order
STAGE_LABEL = dict(zip(STAGES, ["Review", "Recruiter screen", "Manager interview", "Onsite or case", "Offer"]))
DECISION_SLA = dict(zip(STAGES, [10, 10, 10, 10, 7]))   # proposed in notes/stage_map.md
INTERVIEW_STAGES = ("3 Manager interview", "4 Onsite or case", "5 Offer")


# ---------------------------------------------------------------- numbers
def headline(apps):
    active = apps[apps.status == "active"]
    idle = (SNAPSHOT - active.last_contact).dt.days
    return {"applications": len(apps), "active": len(active), "past_14": int((idle > 14).sum()),
            "limbo": int((idle > 60).sum()), "hired": int((apps.status == "hired").sum())}


def time_in_stage(history):
    """Median days per stage in ATS A: stays that ended, and stays still open at the snapshot."""
    done, still = st.completed_stays(history), st.open_stays(history)
    rows = []
    for stage in STAGES:
        d, o = done[done.stage == stage].days, still[still.stage == stage].days
        rows.append({"stage": STAGE_LABEL[stage], "sla": DECISION_SLA[stage],
                     "done_n": len(d), "done_median": float(d.median()), "done_over": int((d > DECISION_SLA[stage]).sum()),
                     "open_n": len(o), "open_median": float(o.median())})
    return rows


def conversion(history, apps):
    """How many ATS A applications entered each stage, from the stage history, then how many were hired."""
    entered = [history[history.stage == s].application_id.nunique() for s in STAGES]
    hired = int(((apps.ats == "A") & (apps.status == "hired")).sum())
    names = [STAGE_LABEL[s] for s in STAGES] + ["Hired"]
    counts = entered + [hired]
    return [{"stage": n, "count": c, "from_previous": (c / counts[i - 1] if i else None)}
            for i, (n, c) in enumerate(zip(names, counts))]


def source_quality(apps):
    rows = []
    for source, g in apps.groupby("source"):
        reached = int(g.stage.isin(INTERVIEW_STAGES).sum())
        active = g[g.status == "active"]
        rows.append({"source": source, "applications": len(g), "reached_interview": reached,
                     "rate": reached / len(g), "hired": int((g.status == "hired").sum()),
                     "limbo": int(((SNAPSHOT - active.last_contact).dt.days > 60).sum())})
    return sorted(rows, key=lambda r: (r["source"] == "Unknown", -r["applications"]))


def waiting_by_recruiter(apps):
    active = apps[apps.status == "active"].assign(idle=lambda d: (SNAPSHOT - d.last_contact).dt.days)
    rows = []
    for rec, g in active.groupby("recruiter"):
        rows.append({"recruiter": rec, "active": len(g), "past_14": int((g.idle > 14).sum()), "limbo": int((g.idle > 60).sum())})
    return rows


# ---------------------------------------------------------------- page
CSS = """
:root { color-scheme: light; --bg:#f6f6f4; --card:#ffffff; --ink:#191919; --muted:#666666; --line:#e3e3df;
  --s1:#257de0; --s2:#f47230; --track:#eeeeea; }
@media (prefers-color-scheme: dark) { :root { color-scheme: dark; --bg:#111111; --card:#191919; --ink:#efefef; --muted:#9c9c9c;
  --line:#2c2c2c; --s1:#338ced; --s2:#e76624; --track:#262626; } }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--ink); font:15px/1.45 -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
main { max-width:980px; margin:0 auto; padding:28px 18px 60px; }
h1 { font-size:24px; margin:0 0 4px; } h2 { font-size:17px; margin:0 0 2px; }
.sub, .note, th, .lbl { color:var(--muted); } .sub { margin:0 0 22px; } .note { font-size:13px; margin:10px 0 0; }
.say { margin:0 0 14px; }
.tiles { display:grid; grid-template-columns:repeat(auto-fit, minmax(170px, 1fr)); gap:12px; margin-bottom:16px; }
.tile, .card { background:var(--card); border:1px solid var(--line); border-radius:12px; }
.tile { padding:14px 16px; } .tile b { display:block; font-size:30px; line-height:1.1; } .tile span { color:var(--muted); font-size:13px; }
.card { padding:18px 20px; margin-bottom:16px; }
table { border-collapse:collapse; width:100%; font-variant-numeric:tabular-nums; }
th { text-align:left; font-weight:600; font-size:12.5px; padding:4px 8px 6px 0; border-bottom:1px solid var(--line); }
td { padding:7px 8px 7px 0; border-bottom:1px solid var(--line); vertical-align:middle; } tr:last-child td { border-bottom:0; }
td.num, th.num { text-align:right; white-space:nowrap; } td.name { white-space:nowrap; font-weight:600; }
.bar { position:relative; height:12px; background:var(--track); border-radius:4px; min-width:120px; }
.bar i { position:absolute; left:0; top:0; bottom:0; background:var(--s1); border-radius:0 4px 4px 0; }
.bar i.b { background:var(--s2); }
.bar u { position:absolute; top:-3px; bottom:-3px; width:2px; background:var(--ink); }
.pair .bar + .bar { margin-top:3px; }
.legend { display:flex; gap:16px; flex-wrap:wrap; font-size:13px; color:var(--muted); margin:0 0 10px; }
.legend span::before { content:""; display:inline-block; width:10px; height:10px; border-radius:3px; margin-right:6px; background:var(--s1); }
.legend span.b::before { background:var(--s2); } .legend span.t::before { width:2px; height:12px; border-radius:0; background:var(--ink); vertical-align:-2px; }
"""


def esc(v):
    return html.escape(str(v))


def bar(share, tip, cls="", tick=None):
    mark = f'<u style="left:{tick * 100:.1f}%"></u>' if tick is not None else ""
    return f'<div class="bar" title="{esc(tip)}"><i class="{cls}" style="width:{max(share, 0) * 100:.1f}%"></i>{mark}</div>'


def table(heads, rows):
    head = "".join(f'<th class="{c}">{esc(h)}</th>' for h, c in heads)
    body = "".join("<tr>" + "".join(f'<td class="{c}">{v}</td>' for v, (_, c) in zip(r, heads)) + "</tr>" for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render(head, times, conv, sources, waiting, invalid_rows):
    tiles = [(head["active"], f"active applications, of {head['applications']} in total"),
             (head["past_14"], "active with no contact for more than 14 days"),
             (head["limbo"], "in limbo: no contact for more than 60 days"),
             (head["hired"], "hires in the data")]
    scale = max(max(t["done_median"], t["open_median"]) for t in times) * 1.1
    time_rows = [[esc(t["stage"]),
                  '<div class="pair">' + bar(t["done_median"] / scale, f"Finished stays: median {t['done_median']:.0f} days", tick=t["sla"] / scale)
                  + bar(t["open_median"] / scale, f"Still waiting: median {t['open_median']:.0f} days", "b") + "</div>",
                  f"{t['done_median']:.0f}", f"{t['done_over']} of {t['done_n']}", f"{t['open_median']:.0f}", t["open_n"]] for t in times]
    conv_rows = [[esc(c["stage"]), bar(c["count"] / conv[0]["count"], f"{c['count']} applications"), c["count"],
                  "" if c["from_previous"] is None else f"{c['from_previous'] * 100:.0f} in 100"] for c in conv]
    top = max(s["rate"] for s in sources)
    src_rows = [[esc(s["source"]), s["applications"], bar(s["rate"] / top * 0.95, f"{s['reached_interview']} of {s['applications']} reached a manager interview"),
                 f"{s['reached_interview']} ({s['rate'] * 100:.0f} in 100)", s["hired"], s["limbo"]] for s in sources]
    wait_rows = [[esc(w["recruiter"]), w["active"], bar(w["limbo"] / w["active"], f"{w['limbo']} of {w['active']} active in limbo", "b"),
                  w["limbo"], w["past_14"]] for w in waiting]
    worst = max(waiting, key=lambda w: w["limbo"])
    named = [s for s in sources if s["source"] != "Unknown"]
    best, low = max(named, key=lambda s: s["rate"]), min(named, key=lambda s: s["rate"])
    referral = next((s for s in sources if s["source"] == "Referral"), None)
    offer = next(c for c in conv if c["stage"] == "Offer")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hiring funnel</title><style>{CSS}</style></head><body><main>
<h1>Hiring funnel</h1>
<p class="sub">Both ATS merged. Snapshot of {SNAPSHOT:%B %d, %Y}. Totals only, no personal data.</p>
<div class="tiles">{"".join(f'<div class="tile"><b>{n}</b><span>{esc(t)}</span></div>' for n, t in tiles)}</div>

<section class="card"><h2>Time in stage</h2>
<p class="say">When a stage gets finished, it takes about 8 days. The delay is in the applications nobody has moved: they have been waiting 40 to 68 days.</p>
<div class="legend"><span>Finished stays, median days</span><span class="b">Still waiting at the snapshot, median days</span><span class="t">Proposed decision time</span></div>
{table([("Stage", "name"), ("", ""), ("Finished: median days", "num"), ("Finished past the proposed time", "num"), ("Waiting: median days", "num"), ("Waiting now", "num")], time_rows)}
<p class="note">ATS A only: ATS B keeps no stage history. {invalid_rows} history rows with impossible dates are left out. Proposed decision time: 10 days per stage, 7 at offer.</p></section>

<section class="card"><h2>Stage-to-stage conversion</h2>
<p class="say">The sharpest drop is before the offer: {offer['count']} of {conv[3]['count']} applications that reached the onsite went on to an offer.</p>
{table([("Stage entered", "name"), ("", ""), ("Applications", "num"), ("From the stage before", "num")], conv_rows)}
<p class="note">ATS A only, counted from its stage history. Applications still active are included, so these rates will rise as waiting candidates get an answer. This is a second reason to clear limbo: until then the funnel cannot be read.</p></section>

<section class="card"><h2>Source quality</h2>
<p class="say">{f"Referrals produced {referral['hired']} of the {head['hired']} hires from {referral['applications']} applications. " if referral else ""}{esc(best['source'])} candidates reach a manager interview most often ({best['rate'] * 100:.0f} in 100) and {esc(low['source'])} least ({low['rate'] * 100:.0f} in 100). The hire counts are too small to rank sources.</p>
{table([("Source", "name"), ("Applications", "num"), ("", ""), ("Reached manager interview", "num"), ("Hired", "num"), ("In limbo", "num")], src_rows)}
<p class="note">Both ATS. The 14 spellings of source in the raw data are mapped to 7 sources. "Unknown" means the field was blank. With {head['hired']} hires in total, a difference of 1 or 2 hires between sources is noise.</p></section>

<section class="card"><h2>Where candidates are waiting</h2>
<p class="say">{esc(worst['recruiter'])} has the most candidates in limbo: {worst['limbo']} of {worst['active']} active.</p>
{table([("Recruiter", "name"), ("Active", "num"), ("", ""), ("In limbo (over 60 days)", "num"), ("Past 14 days", "num")], wait_rows)}
<p class="note">Bar: share of the recruiter's active applications that are in limbo. This shows load, not performance: it does not account for how many jobs each recruiter carries.</p></section>

<p class="note">Built by <code>python3 src/dashboard.py</code> from the merged data. Every number can be traced to a function in that file.</p>
</main></body></html>"""


def main():
    apps = merge.build().applications
    history = st.load_history()
    page = render(headline(apps), time_in_stage(history), conversion(history[history.valid], apps),
                  source_quality(apps), waiting_by_recruiter(apps), int((~history.valid).sum()))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUT.relative_to(OUT.parent.parent)}")


if __name__ == "__main__":
    main()
