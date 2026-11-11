# Tasks: Dify Website-Build Workflow

Dependency-ordered tasks. Each maps to an acceptance criterion in the spec.

## T1 — Spec baseline
- [x] T1.1 Write `spec.md` (FR-001..FR-010, SC-001..SC-004) — this file's parent.
- [x] T1.2 Write `constitution.md` (5 principles).
- [x] T1.3 Write `plan.md` (node inventory, HIL branching model, wiring).
- [x] T1.4 Write `tasks.md` (this file).

## T2 — Workflow DSL
- [x] T2.1 Author `workflow.json` (start, 3 LLM, 3 human-input, tool, code, end).
- [x] T2.2 Wire HIL revise/rework loops back into upstream LLM with feedback vars.
- [x] T2.3 Ensure every `human-input` node has an enabled `delivery_method`
      (Dify `checkValid`).
- [ ] T2.4 Verify JSON parses and every `value_selector` / prompt `{{#..#}}`
      reference resolves to an existing node output. (run the validator below)

## T3 — Import & validate against running Dify
- [ ] T3.1 Start Dify stack on pop-os; set `APP_WEB_URL`.
- [ ] T3.2 Import `workflow.json`; bind a chat model to each LLM node.
- [ ] T3.3 Run with sample start inputs; reach `hil_design`; confirm tokens JSON.
- [ ] T3.4 Exercise revise loop at one gate; confirm upstream LLM re-runs.

## T4 — Repeatability proof (SC-001)
- [ ] T4.1 Run the same `workflow.json` with two distinct start briefs.
- [ ] T4.2 Confirm both reach `end` with independent manifests.

## T5 — Delivery
- [ ] T5.1 Bind `deploy` tool per site.
- [ ] T5.2 Record run evidence (screenshots/logs) next to this folder.

### Validation command (T2.4)

```bash
python3 - <<'PY'
import json, re, sys
p = "/home/terry/projects/app-builder/docs/dify-website-build-workflow/workflow.json"
d = json.load(open(p))
nodes = {n["id"]: n for n in d["workflow"]["graph"]["nodes"]}
# node output vars available for reference
refs = set(re.findall(r"\{\{#([a-zA-Z0-9_\-]+)\.([a-zA-Z0-9_]+)#\}",
                      json.dumps(d)))
unknown = [(n, v) for n, v in refs if n not in nodes]
sel = [v["value_selector"] for n in d["workflow"]["graph"]["nodes"]
       if n["type"] == "code" for v in n["data"]["variables"]]
for s in sel:
    if s[0] not in nodes:
        print("UNKNOWN SELECTOR NODE:", s); sys.exit(1)
print("nodes:", len(nodes))
print("prompt refs:", sorted(set(n for n, _ in refs)))
if unknown:
    print("UNKNOWN REF NODES:", unknown); sys.exit(1)
print("OK: all {{#..#}} refs and code selectors resolve to existing nodes")
PY
```
