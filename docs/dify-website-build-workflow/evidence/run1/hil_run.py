#!/usr/bin/env python3
"""Drive a Dify HIL-gated workflow run end-to-end via the console API.

Usage:
  python3 hil_run.py RUN_DIR [brief_json]

The brief JSON supplies start inputs. Default sample brief provided.
Prints a summary dict at the end and saves evidence under RUN_DIR.
"""
import json, sys, os, time, base64, re, urllib.request, urllib.error

BASE = "http://127.0.0.1:3002/console/api"
APP = "352d3629-89ab-4c34-b57a-b05fdedc4dce"

DEFAULT_BRIEF = {
    "project_name": "Nimbus Analytics",
    "domain": "nimbus-analytics.example",
    "reference_urls": "https://linear.app, https://stripe.com",
    "target_site_type": "marketing/landing",
    "tech_stack": "nextjs",
    "brand_brief": "Modern B2B SaaS analytics platform. Clean, data-dense, trustworthy. Navy + electric blue accents.",
}

# HIL default actions (override via DSH_{NODE}_ACTION / DSH_{NODE}_FEEDBACK env vars)
HIL_ACTIONS = {
    "hil_design": {"action": "approve", "feedback": ""},
    "hil_spec":   {"action": "approve", "feedback": ""},
    "hil_build":  {"action": "ship", "feedback": ""},
}
for _n in ("hil_design", "hil_spec", "hil_build"):
    for _k, _e in (("action", f"DSH_{_n.upper()}_ACTION"), ("feedback", f"DSH_{_n.upper()}_FEEDBACK")):
        _v = os.environ.get(_e)
        if _v:
            HIL_ACTIONS[_n][_k] = _v

TERMINAL = ("succeeded", "failed", "stopped", "partial-succeeded")

def login():
    body = json.dumps({"email": "ceo@eywalink.org",
                      "password": base64.b64encode(b"DifyEYW465#trial").decode()}).encode()
    r = urllib.request.Request(BASE + "/login", data=body,
                               headers={"Content-Type": "application/json"}, method="POST")
    resp = urllib.request.urlopen(r)
    access = csrf = None
    for c in (resp.headers.get_all("Set-Cookie") or []):
        if c.startswith("access_token="):
            access = c.split(";")[0].split("=", 1)[1]
        if c.startswith("csrf_token="):
            csrf = c.split(";")[0].split("=", 1)[1]
    if not access or not csrf:
        raise RuntimeError(f"login failed, cookies={resp.headers.get_all('Set-Cookie')}")
    return access, csrf

def make_client():
    A, C = login()
    def req(method, path, body=None, raw_json=True, stream=False):
        url = BASE + path
        data = json.dumps(body).encode() if body is not None else None
        h = {"Content-Type": "application/json",
             "Cookie": f"access_token={A}; csrf_token={C}",
             "X-CSRF-Token": C}
        r = urllib.request.Request(url, data=data, headers=h, method=method)
        try:
            resp = urllib.request.urlopen(r, timeout=600)
            raw = resp.read().decode()
            if stream:
                return raw
            try:
                return json.loads(raw)
            except Exception:
                return {"_raw": raw}
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            try:
                out = json.loads(raw)
            except Exception:
                out = {"_raw": raw}
            out["_status"] = e.code
            return out
    return req

def parse_stream(raw):
    """Extract task_id + workflow_run_id + status from an SSE stream text."""
    events = []
    for chunk in raw.split("data:"):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            obj = json.loads(chunk)
        except Exception:
            continue
        events.append(obj)
    task_id = run_id = None
    last_status = None
    for e in events:
        ev = e.get("event")
        if ev == "workflow_started":
            task_id = e.get("task_id") or task_id
            run_id = e.get("workflow_run_id") or run_id
        if ev == "workflow_finished":
            last_status = e.get("data", {}).get("status") or e.get("data", {}).get("run_result")
    return task_id, run_id, last_status, events

def find_listed_run(req, run_id, task_id):
    """In this build, in-stream run/task ids are not retrievable via the
    inspector or legacy detail endpoints. Instead, match by recency against
    the legacy workflow-runs list."""
    out = req("GET", f"/apps/{APP}/workflow-runs?limit=20")
    runs = (out.get("runs") or out.get("data") or []) if isinstance(out, dict) else []
    matches = []
    for r in runs:
        rid = r.get("id")
        if rid in (run_id, task_id):
            return r
        matches.append(r)
    return matches[0] if matches else None

def list_runs(req, limit=20):
    out = req("GET", f"/apps/{APP}/workflow-runs?limit={limit}")
    return (out.get("runs") or out.get("data") or []) if isinstance(out, dict) else []

def run_detail(req, rid):
    return req("GET", f"/apps/{APP}/workflow-runs/{rid}")

def main():
    run_dir = sys.argv[1] if len(sys.argv) > 1 else "run1"
    brief = json.loads(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_BRIEF
    os.makedirs(run_dir, exist_ok=True)
    req = make_client()

    # ---- start the draft run (streaming; capture task_id from the stream)
    raw = req("POST", f"/apps/{APP}/workflows/draft/run",
              {"inputs": brief, "response_mode": "streaming"}, stream=True)
    task_id, wf_run_id, fin_status, events = parse_stream(raw)
    with open(os.path.join(run_dir, "stream-raw.txt"), "w") as f:
        f.write(raw)
    if not task_id:
        print("no task_id in stream. raw tail:", raw[-800:])
        sys.exit(1)
    print("run started:", task_id, "workflow_run_id:", wf_run_id, "finished_in_stream:", fin_status)
    with open(os.path.join(run_dir, "run-start.json"), "w") as f:
        json.dump({"run_id": task_id, "workflow_run_id": wf_run_id, "brief": brief,
                   "in_stream_finished": fin_status}, f, indent=2)

    # Map of HIL node id -> submission record
    hil_submissions = {}

    # If the run finished in-stream (e.g. start-node-only), it can't be
    # resumed; record and bail out early with evidence.
    if fin_status in TERMINAL:
        print(f"run terminated in-stream with status={fin_status}; no HIL pauses to resume")
        listed = find_listed_run(req, wf_run_id, task_id)
        if listed:
            lid = listed.get("id")
            detail = run_detail(req, lid)
            with open(os.path.join(run_dir, "run-final.json"), "w") as f:
                json.dump(detail, f, indent=2)
            with open(os.path.join(run_dir, "run-listed.json"), "w") as f:
                json.dump(listed, f, indent=2)
        else:
            print("WARNING: could not find the new run in the workflow-runs list")
        summary = {
            "run_id": task_id,
            "workflow_run_id": wf_run_id,
            "final_status": fin_status,
            "in_stream_finished": True,
            "brief": brief,
            "hil_submissions": hil_submissions,
            "stream_events": [e.get("event") for e in events],
        }
        with open(os.path.join(run_dir, "summary.json"), "w") as f:
            json.dump(summary, f, indent=2)
        print("SUMMARY:", json.dumps(summary, indent=2)[:2000])
        return

    # ---- poll for paused HIL nodes. Use list + detail to find the run.
    deadline = time.time() + 1800
    submitted = {}
    last_status = None
    matched = None
    while time.time() < deadline:
        listed = list_runs(req, 10)
        # Identify our run: most recent, matching our start time
        if not matched:
            for r in listed:
                if r.get("id") in (wf_run_id, task_id):
                    matched = r; break
            if not matched and listed:
                # In-stream ids aren't retrievable; take the newest list run
                matched = listed[0]
            else:
                print("[poll] no runs in list yet")
                time.sleep(5)
                continue
        lid = matched.get("id")
        detail = run_detail(req, lid)
        status = (detail.get("status") or "").lower() if isinstance(detail, dict) else None
        if status != last_status:
            print(f"[poll] status={status}")
            last_status = status
            with open(os.path.join(run_dir, f"status-{status or 'unknown'}.json"), "w") as f:
                json.dump(detail, f, indent=2)
        if status in TERMINAL:
            print("final run status:", status)
            break

        # Find paused HIL nodes
        nodes = detail.get("node_executions") or detail.get("nodes") or []
        for n in nodes:
            if not isinstance(n, dict):
                continue
            nid = n.get("node_id") or n.get("id")
            ntype = (n.get("node_type") or n.get("type") or "").lower()
            nstatus = (n.get("status") or "").lower()
            if ntype == "human-input" and nstatus in ("paused", "waiting", "pending") and nid not in submitted:
                print(f"[pause] {nid} status={nstatus}")
                # Submit default action
                act = HIL_ACTIONS.get(nid)
                if not act:
                    print(f"[pause] no default action for {nid}; skipping")
                    continue
                body = {"action": act["action"]}
                if act.get("feedback"):
                    body["feedback"] = act["feedback"]
                form_id = n.get("form_id") or n.get("id") or nid
                sub = req("POST", f"/api/form/human_input/{form_id}", body)
                with open(os.path.join(run_dir, f"form-{nid}.json"), "w") as f:
                    json.dump({"submitted": body, "response": sub}, f, indent=2)
                submitted[nid] = body
                hil_submissions[nid] = body
                print(f"[submit] {nid} -> {body}")
        time.sleep(3)

    # ---- final evidence
    if matched:
        lid = matched.get("id")
        detail = run_detail(req, lid)
        with open(os.path.join(run_dir, "run-final.json"), "w") as f:
            json.dump(detail, f, indent=2)
        with open(os.path.join(run_dir, "run-listed.json"), "w") as f:
            json.dump(matched, f, indent=2)
        execs = req("GET", f"/apps/{APP}/workflow-runs/{lid}/node-executions")
        with open(os.path.join(run_dir, "node-executions.json"), "w") as f:
            json.dump(execs, f, indent=2)

    summary = {
        "run_id": task_id,
        "workflow_run_id": wf_run_id,
        "listed_run_id": matched.get("id") if matched else None,
        "final_status": (matched or {}).get("status") or fin_status,
        "brief": brief,
        "hil_submissions": hil_submissions,
        "stream_events": [e.get("event") for e in events],
    }
    with open(os.path.join(run_dir, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    print("SUMMARY:", json.dumps(summary, indent=2)[:2000])

if __name__ == "__main__":
    main()
