# Dify Website-Build Workflow (LLM-backed + HIL)

A standardised, repeatable pipeline for **designing and building websites** in
**Dify**. Three LLM generation stages (design -> spec -> code) are each gated by
a native Dify **Human-Input (HIL)** node, so a human reviews/decides before the
next stage runs. The graph is **parameterised at the start**, so building a
different website only changes the start inputs — never the workflow.

> Spec-first: the binding specification for this folder lives in
> `spec/001-dify-website-build-workflow/`. Read that before editing the DSL.

## What is in this folder

| Path | What it is |
|---|---|
| `workflow-dify.json` | The Dify CE 1.17.1 import envelope (import into Dify CE). |
| `workflow.json` | The bare workflow graph (used by tests). |
| `spec/001-.../spec.md` | speckit feature specification (FR/SC). |
| `spec/001-.../constitution.md` | Project principles (zero lock-in, HIL authority). |
| `spec/001-.../plan.md` | Technical design: nodes, HIL branching, wiring. |
| `spec/001-.../tasks.md` | Dependency-ordered tasks + validation command. |

## Pipeline (one line)

```
start -> [LLM REA design] -> HIL(design) -> [LLM speckit spec] -> HIL(spec)
      -> [LLM code scaffold] -> HIL(build) --ship--> deploy -> manifest -> end
        (revise/rework edges loop back to the upstream LLM with feedback)
```

- **LLM-backed nodes** (`llm_rea_design`, `llm_gen_spec`, `llm_gen_code`):
  each emits a structured artefact and re-runs when its HIL gate sends it back.
- **HIL nodes** (`hil_design`, `hil_spec`, `hil_build`): pause the run for a
  human approve/revise (or ship/rework) decision.
- **`deploy`** (python code node, optional): assembles the `wrangler deploy` command + target URL from the build feedback, project name, and domain. Replaced the original empty `http` tool node that had no provider configured.
- **`build_manifest`** (python3): assembles the final manifest at `end`.

## Prerequisites

1. **Dify CE on pop-os** (compose file at
   `/home/terry/projects/paperclip-dify/docker-compose.dify.yaml`):
   ```bash
   cd /home/terry/projects/paperclip-dify
   docker compose -f docker-compose.dify.yaml up -d
   ```
   Confirm the Human-Input feature is available (Dify v1.13+).
2. **`APP_WEB_URL`** set in Dify (used to build HIL form links).
3. **A chat LLM provider/model** bound to each LLM node after import.
4. **REA** (`rea-agents`) on the build host for reference-site observation:
   ```bash
   npx --yes rea-agents@latest doctor
   ```
   (See the `rea-reverse-engineering` skill, `references/browser-and-process.md`
   for the website-observation mode.)

## How to use

1. Start the Dify stack + set `APP_WEB_URL`.
2. Import `workflow-dify.json`; bind a chat model to each LLM node.
3. Provide start inputs: `project_name`, `domain`, `reference_urls`
   (e.g. `site123.com, base-44`), `target_site_type`, `tech_stack`,
   `brand_brief`.
4. Respond at each HIL gate:
   - **design** — approve, or revise with design feedback.
   - **spec** — approve, or revise with spec feedback.
   - **build** — ship (-> `deploy`) or rework.
5. The run ends at `end` with `design_tokens`, `spec`, `site_code`,
   `manifest`.
6. To build a different site: run again with new start inputs (no graph edit).

## Design reference approach

The `reference_urls` start input names the sites whose design you want to
reference. The design LLM node applies the REA "observe, then separate observed
behaviour from design intent" method to produce a portable **design-token set**
(palette, type scale, spacing, components, layout, motion, a11y). Those tokens
are the standardised, reusable output that makes the next build fast.

## Verification before "Done"

Run the T2.4 test suite in `tests/test_workflow_dsl.py` (38 pytest tests,
validates every `{{#..#}}` prompt reference, code-node `value_selector`, HIL
wiring, start variables, and end outputs), then complete T3–T5 against the
running Dify instance. Record evidence here.

## Known open items

- LLM model `provider`/`name` are placeholders in the DSL (bind in UI).
- `deploy` code node emits `deploy_cmd` (wrangler command) and `target_url` — adjust the Python template per site before "ship".
- Re-confirm the exact Human-Input import contract against the running Dify
  version; adjust the DSL if the runtime schema differs.
