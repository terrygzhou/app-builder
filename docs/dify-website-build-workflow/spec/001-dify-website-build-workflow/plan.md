# Technical Plan: Dify Website-Build Workflow

Binds to `spec/001-dify-website-build-workflow/spec.md` (binding authority) and
the constitution. This is the design of `workflow.json` plus how it maps to
Dify node types, how HIL branching is realised, and the import/run sequence.

## 1. Node inventory

| id | Dify node type | LLM-backed? | Role |
|---|---|---|---|
| `start-1` | `start` | no | Parameterised inputs (6 vars) |
| `llm_rea_design` | `llm` | yes | REA-style design-system extraction -> tokens JSON |
| `hil_design` | `human-input` | no (HIL) | Review design tokens: approve / revise |
| `llm_gen_spec` | `llm` | yes | speckit-style spec from approved tokens + brief |
| `hil_spec` | `human-input` | no (HIL) | Review spec: approve / revise |
| `llm_gen_code` | `llm` | yes | Buildable scaffold (files + next_steps) |
| `hil_build` | `human-input` | no (HIL) | Review scaffold: ship / rework |
| `deploy` | `code` (python3) | no | Assemble `wrangler deploy` command + target URL from HIL build feedback, project name, and domain. Replaced original `tool` (http) node with no provider configured. |
| `build_manifest` | `code` (python3) | no | Assemble End manifest |
| `end-1` | `end` | no | Expose tokens / spec / code / manifest |

LLM-backed generation nodes: `llm_rea_design`, `llm_gen_spec`, `llm_gen_code`.
HIL nodes: `hil_design`, `hil_spec`, `hil_build` (three human decision points).

## 2. HIL branching model

Each `human-input` node declares `user_actions`. Dify routes the run out of the
HIL node on a branch handle equal to the chosen action `id`:

- `hil_design` -> `approve` | `revise`
- `hil_spec` -> `approve` | `revise`
- `hil_build` -> `ship` | `rework`

Edges use `sourceHandle = <action-id>` to encode this. The "revise"/"rework"
edge loops back into the upstream LLM node; that node's prompt references the
matching HIL feedback variable (`hil_design.design_feedback`,
`hil_spec.spec_feedback`, `hil_build.build_feedback`), which is empty on the
first pass and carries the reviewer's text on a re-run. This is Dify's
documented human-in-the-loop iterate pattern.

Each HIL node carries at least one enabled `delivery_method`
(`webapp`), which Dify's `checkValid` requires; reviewer form links resolve to
`{APP_WEB_URL}/form/{token}`.

## 3. Variable wiring

- HIL input `default.value` seeds the review field from the upstream node's
  text, e.g. `{{#llm_rea_design.text#}}` -> `hil_design.design_tokens`.
- Downstream HIL fields feed forward: `{{#hil_design.design_tokens#}}` ->
  `llm_gen_spec`; `{{#hil_spec.spec#}}` -> `llm_gen_code`.
- `build_manifest` (python3) reads `hil_design.design_tokens`,
  `hil_spec.spec`, `llm_gen_code.text`, `start-1.project_name` and tolerates
  unparsable codegen JSON.
- `end-1` exposes `design_tokens`, `spec`, `site_code`, `manifest`.

## 4. Import & run sequence

1. Start the Dify stack on pop-os (see `README.md` §Prereqs) and set
   `APP_WEB_URL`.
2. In Dify, import `workflow.json` (DSL). Bind a chat model to each LLM node.
3. Configure `deploy` tool parameters (per-site endpoint) when shipping.
4. Run with start inputs; respond at each HIL gate (approve/revise or
   ship/rework) until `end`.
5. Verify SC-001..SC-004 in the spec.

## 5. Risks / open items

- Model provider + name are placeholders in the DSL; must be bound in the UI.
- `deploy` URL is a placeholder; bind per site before "ship".
- Confirm exact Human-Input import contract (input shape, `delivery_methods`)
  against the running Dify version on import; adjust the DSL if the runtime
  schema differs.
