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
- [x] T2.4 Verify JSON parses and every `value_selector` / prompt `{{#..#}}`
      reference resolves to an existing node output.
      Validated by `tests/test_workflow_dsl.py` (38 pytest tests, all passing).
- [x] T2.5 Author `workflow-dify.json` — wrapped import envelope
      (`version: 0.7.0`, `kind: app`, `kind: app`) wrapping the graph for
      Dify CE 1.17.1 import. `workflow.json` remains the bare graph.

## T3 — Import & validate against running Dify
- [x] T3.1 Start Dify stack on pop-os; set `APP_WEB_URL`.
- [x] T3.2 Import `workflow-dify.json`; verify all 10 nodes, 12 edges,
      3 HIL nodes (with delivery_methods), 3 LLM nodes, 2 code nodes
      present in the running Dify console. App ID `352d3629-89ab-4c34-b57a-b05fdedc4dce`.
- [ ] T3.3 Bind a chat model to each LLM node (Dify model provider setup).
- [ ] T3.4 Run with sample start inputs; reach `hil_design`; confirm tokens JSON.
- [ ] T3.5 Exercise revise loop at one gate; confirm upstream LLM re-runs.

## T4 — Repeatability proof (SC-001)
- [ ] T4.1 Run the same workflow with two distinct start briefs (blocked on T3.3 model binding).
- [ ] T4.2 Confirm both reach `end` with independent manifests (blocked on T4.1).

## T5 — Delivery
- [ ] T5.1 Bind `deploy` tool per site (blocked on T3.4 sample run).
- [ ] T5.2 Record run evidence (screenshots/logs) next to this folder (blocked on T5.1).

### Validation command (T2.4)

```bash
python3 - <<'PY'
import json, re, sys
p = "/home/terry/projects/app-builder/docs/dify-website-build-workflow/workflow.json"
d = json.load(open(p))
nodes = {n["id"]: n for n in d.get("workflow", d.get("graph", d)).get("nodes", d.get("nodes", []))}
# node output vars available for reference
refs = set(re.findall(r"\{\{#([a-zA-Z0-9_\-]+)\.([a-zA-Z0-9_]+)#\}",
                      json.dumps(d)))
unknown = [(n, v) for n, v in refs if n not in nodes]
sel = [v["value_selector"] for n in nodes.values()
       if n["type"] == "code" for v in (n.get("data", {}).get("variables") or [])]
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
