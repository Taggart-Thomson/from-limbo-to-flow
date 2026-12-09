"""Load the credentials from .env and the four workflows from flow/ into a local n8n.

Run from the repo root, with n8n installed:  python3 src/n8n_setup.py
Set N8N_BIN if the n8n command is not on your PATH.

Secrets go from .env into n8n's own encrypted store. They are written to a temporary file that only
this user can read, and the file is deleted as soon as n8n has read it. They never appear in flow/.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ats_sim import ROOT, load_env

FLOW_DIR = ROOT / "flow"
PUBLISHED = ("limbo2act0000001", "limbo3review0001")  # Act and Record, Review page


def n8n_bin():
    found = os.environ.get("N8N_BIN") or shutil.which("n8n") or str(Path.home() / "n8n-local/node_modules/.bin/n8n")
    if not Path(found).exists():
        sys.exit("n8n not found. Install it (npm install -g n8n) or set N8N_BIN.")
    return found


def credentials():
    creds = [
        {"id": "limboAtsReadToken1", "name": "ATS read token", "type": "httpHeaderAuth",
         "data": {"name": "Authorization", "value": "Bearer " + os.environ["ATS_READ_TOKEN"]}},
        {"id": "limboAtsWriteToken", "name": "ATS write token", "type": "httpHeaderAuth",
         "data": {"name": "Authorization", "value": "Bearer " + os.environ["ATS_WRITE_TOKEN"]}},
    ]
    if os.environ.get("ANTHROPIC_API_KEY"):
        creds.append({"id": "limboAnthropicKey1", "name": "Claude API key", "type": "anthropicApi",
                      "data": {"apiKey": os.environ["ANTHROPIC_API_KEY"]}})
    else:
        print("ANTHROPIC_API_KEY is empty in .env: the Decide step will not run until you add it and run this again.")
    return creds


def main():
    load_env()
    for key in ("ATS_READ_TOKEN", "ATS_WRITE_TOKEN"):
        if not os.environ.get(key):
            sys.exit(f"{key} is missing in .env (see .env.example).")
    n8n = n8n_bin()
    fd, tmp = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:  # mkstemp creates the file readable by this user only
            json.dump(credentials(), f)
        subprocess.run([n8n, "import:credentials", f"--input={tmp}"], check=True)
    finally:
        os.remove(tmp)
    for path in sorted(FLOW_DIR.glob("limbo_*.json")):
        subprocess.run([n8n, "import:workflow", f"--input={path}"], check=True)
    # An import switches a workflow off. The review page and the workflow it calls must be on.
    for workflow_id in PUBLISHED:
        subprocess.run([n8n, "publish:workflow", f"--id={workflow_id}"], check=True)
    print("Done. Open http://localhost:5678 and run 'Limbo 0: Setup tables' once.")
    print("Review page, about 15 seconds after n8n starts: http://localhost:5678/webhook/limbo-review")


if __name__ == "__main__":
    main()
