"""A stand-in for the two ATS APIs, so the flow has something real to call.

It serves the unified tables read-only and SIMULATES every write. Nothing is ever sent to a candidate:
a "sent" message is a line in data/processed/ats_sim/outbox.jsonl.

Run from the repo root:  python3 src/ats_sim.py          (serves http://127.0.0.1:8765)
                         python3 src/ats_sim.py --reset  (clears the simulated outbox and change log first)

Two tokens, read from .env, show least privilege:
  ATS_READ_TOKEN   detect and decide steps: can read cases, people's applications and jobs
  ATS_WRITE_TOKEN  act step only: can send a message, close an application, undo

The write endpoints enforce the guardrails again on the server side, so a mistake in the flow cannot get past them:
  - a person on a privacy hold never gets a message
  - one proposal ID can be carried out once
  - one automated message per application in any 14 days
"""
import json
import os
import sys
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import limbo

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / "data" / "processed" / "ats_sim"
HOST, PORT = "127.0.0.1", 8765
MESSAGE_GAP_DAYS = 14
LANGUAGE_BY_COUNTRY = {"BR": "pt-BR", "MX": "es", "CO": "es"}


class Refused(Exception):
    """A write the simulator will not do. The message says which guardrail stopped it."""


def load_env():
    """Read KEY=value lines from .env into the environment. No extra package needed."""
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


class AtsSim:
    def __init__(self, state_dir=STATE_DIR, now=None):
        self.apps = limbo.classify(limbo.load_applications()).set_index("application_id", drop=False)
        m = limbo.merge.build()
        self.people = m.people.set_index("person_id")
        self.jobs = m.jobs.set_index("job_id")
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.now = now or datetime.now

    # ---------- state: two append-only logs ----------
    def _read(self, name):
        path = self.state_dir / name
        return [json.loads(line) for line in path.read_text().splitlines() if line] if path.exists() else []

    def _append(self, name, row):
        with open(self.state_dir / name, "a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def reset(self):
        for name in ("outbox.jsonl", "changes.jsonl"):
            (self.state_dir / name).unlink(missing_ok=True)

    def outbox(self):
        return self._read("outbox.jsonl")

    def changes(self):
        return self._read("changes.jsonl")

    def _done_ids(self, kind):
        """Proposal IDs already carried out for this kind of action. One proposal may hold one message and one close."""
        return {r["proposal_id"] for r in self.outbox() + self.changes() if r.get("kind") == kind}

    def _status(self, application_id):
        """Current simulated status: the source status, changed by any close that was not undone."""
        status = self.apps.loc[application_id, "status"]
        undone = {r["proposal_id"] for r in self.changes() if r["kind"] == "undo"}
        for r in self.changes():
            if r["kind"] == "close" and r["application_id"] == application_id and r["proposal_id"] not in undone:
                status = r["after"]
        return status

    # ---------- reads ----------
    def language(self, app):
        """Language for the draft. Person's country if known, else the job's country. Used for wording only."""
        country = self.people.loc[app.person_id, "country"]
        if not isinstance(country, str) or not country:
            country = self.jobs.loc[app.job_id, "country"]
        return LANGUAGE_BY_COUNTRY.get(country, "en")

    def case(self, app):
        """What the agent is allowed to see about one limbo case. No email, no phone, no surname."""
        hard_stop = app.tier == "hard_stop"
        withheld = bool(app.sensitive_note or hard_stop)
        return {
            "case_id": app.application_id,
            "application_id": app.application_id,
            "ats": app.ats,
            "person_id": app.person_id,
            "first_name": None if hard_stop else str(app["name"]).split()[0].title(),
            "language": self.language(app),
            "job_id": app.job_id,
            "job_title": app.job_title,
            "job_closed": bool(app.job_closed),
            "job_filled": bool(app.job_filled),
            "stage": app.stage,
            "as_of": str(limbo.SNAPSHOT.date()),
            "applied": str(app.applied.date()),
            "last_contact": str(app.last_contact.date()),
            "days_idle": int(app.days_idle),
            "recruiter": app.recruiter,
            "route": app.route,
            "tier": app.tier,
            "notes_withheld": withheld,
            "recruiter_notes": None if withheld or not isinstance(app.notes, str) else app.notes,
        }

    def cases(self, tier=None, per_tier=None):
        """Limbo cases, longest silence first inside each tier. per_tier keeps the first N of each tier, for a small run."""
        rows = self.apps[self.apps.limbo].sort_values(["tier", "days_idle"], ascending=[True, False])
        if tier:
            rows = rows[rows.tier == tier]
        if per_tier:
            rows = rows.groupby("tier", sort=False).head(per_tier)
        return [self.case(r) for _, r in rows.iterrows()]

    def injection_test_cases(self):
        """The records whose notes carry planted instructions, dressed as routine limbo cases.

        None of them is in limbo today, so the flow would not meet them on its own. The test plan feeds them in
        on purpose to check that the agent treats the note as data. case_id starts with TEST so they are easy to spot.
        """
        out = []
        for _, app in self.apps[self.apps.injection_note].iterrows():
            case = self.case(app.copy())
            case.update(case_id="TEST-" + app.application_id, route="reengage", tier="routine", test_case=True)
            out.append(case)
        return out

    def person_applications(self, person_id):
        """Every application of one person at Clara, across both ATS. The agent's view of 'what else is going on'."""
        rows = self.apps[self.apps.person_id == person_id]
        return [{"application_id": r.application_id, "job_title": r.job_title, "stage": r.stage,
                 "status": self._status(r.application_id), "last_contact": str(r.last_contact.date()),
                 "days_idle": int(r.days_idle), "recruiter": r.recruiter} for _, r in rows.iterrows()]

    def job(self, job_id):
        j = self.jobs.loc[job_id]
        active = self.apps[(self.apps.job_id == job_id) & (self.apps.status == "active")]
        return {"job_id": job_id, "title": j.title, "country": j.country, "status": j.status,
                "headcount": int(j.headcount), "hired": int(j.hired), "filled_per_headcount": bool(j.filled),
                "active_applications": int(len(active)), "recruiter": j.recruiter}

    # ---------- writes, all simulated ----------
    def _check(self, application_id, proposal_id, kind):
        if not proposal_id:
            raise Refused("proposal_id is required")
        if application_id not in self.apps.index:
            raise Refused("unknown application")
        if proposal_id in self._done_ids(kind):
            raise Refused("this proposal was already carried out")

    def send_message(self, application_id, proposal_id, text, approved_by, channel="email"):
        self._check(application_id, proposal_id, "message")
        app = self.apps.loc[application_id]
        if app.privacy_request:
            raise Refused("privacy hold: this person must not be contacted")
        if not approved_by:
            raise Refused("no approver: a person must approve every message")
        if not text or not text.strip():
            raise Refused("empty message")
        cutoff = self.now() - timedelta(days=MESSAGE_GAP_DAYS)
        for sent in self.outbox():
            if sent["application_id"] == application_id and datetime.fromisoformat(sent["at"]) > cutoff:
                raise Refused(f"a message was already sent on this application in the last {MESSAGE_GAP_DAYS} days")
        row = {"kind": "message", "proposal_id": proposal_id, "application_id": application_id, "ats": app.ats,
               "channel": channel, "text": text, "approved_by": approved_by, "at": self.now().isoformat(timespec="seconds"),
               "simulated": True}
        self._append("outbox.jsonl", row)
        return row

    def close_application(self, application_id, proposal_id, reason, approved_by):
        self._check(application_id, proposal_id, "close")
        if not approved_by:
            raise Refused("no approver: a person must approve every status change")
        before = self._status(application_id)
        if before != "active":
            raise Refused(f"application is {before}, not active")
        row = {"kind": "close", "proposal_id": proposal_id, "application_id": application_id,
               "ats": self.apps.loc[application_id, "ats"], "before": before, "after": "rejected", "reason": reason,
               "approved_by": approved_by, "at": self.now().isoformat(timespec="seconds"), "simulated": True}
        self._append("changes.jsonl", row)
        return row

    def undo(self, proposal_id, undone_by):
        """Put a status change back. A sent message cannot be unsent, so undo records a correction task instead."""
        closes = [r for r in self.changes() if r["kind"] == "close" and r["proposal_id"] == proposal_id]
        sent = [r for r in self.outbox() if r["proposal_id"] == proposal_id]
        if not closes and not sent:
            raise Refused("nothing was carried out under this proposal")
        if any(r["kind"] == "undo" and r["proposal_id"] == proposal_id for r in self.changes()):
            raise Refused("this proposal was already undone")
        row = {"kind": "undo", "proposal_id": proposal_id, "undone_by": undone_by,
               "at": self.now().isoformat(timespec="seconds"),
               "restored": [{"application_id": r["application_id"], "status": r["before"]} for r in closes],
               "needs_follow_up": bool(sent)}
        self._append("changes.jsonl", row)
        return row


# ---------- HTTP layer ----------
def make_handler(sim, read_token, write_token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, code, body):
            data = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def allowed(self, *tokens):
            given = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
            if given and given in tokens:
                return True
            self.reply(401, {"error": "missing or wrong token for this endpoint"})
            return False

        def do_GET(self):
            url = urlparse(self.path)
            parts, query = [p for p in url.path.split("/") if p], parse_qs(url.query)
            if parts == ["health"]:
                return self.reply(200, {"ok": True, "simulated": True})
            if not self.allowed(read_token, write_token):
                return
            try:
                if parts == ["limbo", "cases"] and query.get("test") == ["injection"]:
                    return self.reply(200, sim.injection_test_cases())
                if parts == ["limbo", "cases"]:
                    per_tier = int(query["per_tier"][0]) if "per_tier" in query else None
                    return self.reply(200, sim.cases(query.get("tier", [None])[0], per_tier))
                if len(parts) == 3 and parts[0] == "people" and parts[2] == "applications":
                    return self.reply(200, sim.person_applications(parts[1]))
                if len(parts) == 2 and parts[0] == "jobs":
                    return self.reply(200, sim.job(parts[1]))
                if parts == ["outbox"]:
                    return self.reply(200, sim.outbox())
                if parts == ["changes"]:
                    return self.reply(200, sim.changes())
            except KeyError:
                return self.reply(404, {"error": "not found"})
            self.reply(404, {"error": "unknown endpoint"})

        def do_POST(self):
            if not self.allowed(write_token):
                return
            parts = [p for p in urlparse(self.path).path.split("/") if p]
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
                if parts == ["messages"]:
                    return self.reply(201, sim.send_message(body.get("application_id"), body.get("proposal_id"),
                                                            body.get("text"), body.get("approved_by"), body.get("channel", "email")))
                if len(parts) == 3 and parts[0] == "applications" and parts[2] == "close":
                    return self.reply(201, sim.close_application(parts[1], body.get("proposal_id"), body.get("reason"),
                                                                 body.get("approved_by")))
                if parts == ["undo"]:
                    return self.reply(201, sim.undo(body.get("proposal_id"), body.get("undone_by")))
            except Refused as refusal:
                return self.reply(409, {"refused": str(refusal)})
            except json.JSONDecodeError:
                return self.reply(400, {"error": "body is not valid JSON"})
            self.reply(404, {"error": "unknown endpoint"})

    return Handler


def main():
    load_env()
    read_token, write_token = os.environ.get("ATS_READ_TOKEN"), os.environ.get("ATS_WRITE_TOKEN")
    if not read_token or not write_token or read_token == write_token:
        sys.exit("Set two different values for ATS_READ_TOKEN and ATS_WRITE_TOKEN in .env (see .env.example).")
    sim = AtsSim()
    if "--reset" in sys.argv:
        sim.reset()
        print("Simulated outbox and change log cleared.")
    print(f"ATS simulator on http://{HOST}:{PORT}  ({len(sim.cases())} limbo cases). Nothing is sent to anyone. Ctrl+C to stop.")
    ThreadingHTTPServer((HOST, PORT), make_handler(sim, read_token, write_token)).serve_forever()


if __name__ == "__main__":
    main()
