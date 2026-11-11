# Feature Specification: Dify-Backed Standard Website Build Workflow

**Feature Branch**: `001-dify-website-build-workflow`

**Created**: 2026-11-11

**Status**: Draft

**Input**: User description: "Design and create a Dify workflow to standardise the website design and construction process where the nodes are backed by LLM and some nodes must be HIL for review/input/decisioning, so the workflow can be repeated building different websites. Use speckit to define specifications. Reference design from site123/base-44 via the REA reverse-engineering skill; Dify is the container installed on pop-os. Output to the project code base docs/."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - One-click start for a new site (Priority: P1)

A site builder submits a short brief (project name, domain, reference sites,
site type, tech stack, brand brief) and the workflow produces a design system,
a spec, and a buildable scaffold — with human checkpoints in between.

**Why this priority**: This is the core value: turning "build a website" into a
repeatable, parameterised pipeline instead of a one-off manual effort.

**Independent Test**: Fill the 6 start inputs and run the workflow to the first
HIL gate; a well-formed design-token JSON appears in the form for review.

**Acceptance Scenarios**:

1. **Given** valid start inputs, **When** the run reaches `hil_design`, **Then**
   the reviewer sees a JSON design-token document generated from the reference
   sites (not fabricated content).
2. **Given** the same workflow definition, **When** different start inputs are
   used, **Then** the run produces a different but structurally consistent
   design-token document — proving repeatability.

---

### User Story 2 - Human-in-the-loop quality gates (Priority: P1)

At each LLM-generated milestone (design, spec, code) a Human-Input node pauses
the run and lets a reviewer approve or send it back with feedback.

**Why this priority**: The issue explicitly requires HIL for review/input/
decisioning. Without these gates the pipeline is untrusted.

**Independent Test**: Approve one gate, then send another back with feedback
and confirm the upstream LLM node re-runs incorporating that feedback.

**Acceptance Scenarios**:

1. **Given** a design-token draft, **When** the reviewer picks "Revise &
   re-run" and adds feedback, **Then** the design LLM node re-executes using
   the feedback and a new draft returns to the same HIL gate.
2. **Given** a spec draft, **When** the reviewer picks "Approve", **Then** the
   run proceeds to the spec-approval HIL gate and, from there, to codegen.

---

### User Story 3 - Repeatable build of different websites (Priority: P2)

The same workflow definition is reused, unchanged, to build different websites
by changing only the start inputs.

**Why this priority**: "so that the workflow can be repeated building
different websites" is the stated goal.

**Independent Test**: Run the workflow twice with two distinct start briefs;
both complete to `end` with independent manifests.

**Acceptance Scenarios**:

1. **Given** the same `workflow.json`, **When** it is re-run with new inputs,
   **Then** no workflow edits are required and a new, independent manifest is
   produced.

---

### User Story 4 - Ship or rework decision at the end (Priority: P3)

On the final build gate the reviewer decides "Ship" (route to the deploy tool)
or "Rework" (route back into codegen with feedback).

**Why this priority**: Closes the loop between generation and delivery.

**Independent Test**: From `hil_build`, choosing "Ship" reaches the deploy
tool node; choosing "Rework" re-enters the code LLM node.

**Acceptance Scenarios**:

1. **Given** a generated scaffold, **When** the reviewer picks "Ship", **Then**
   the deploy tool node runs and the run ends with a `ready-for-commit`
   manifest.
2. **Given** a generated scaffold, **When** the reviewer picks "Rework &
   re-run", **Then** the code LLM node re-executes with the build feedback.

---

### Edge Cases

- What happens when a reference site is unreachable or blocked? The REA
  observation step degrades and the design LLM must state, in
  `design_rationale`, which references it could not verify rather than
  fabricating their design.
- How does the pipeline handle a reviewer who never responds to a HIL gate?
  The Human-Input node times out (per-node `timeout`) and the run is flagged,
  not silently completed.
- What happens when the LLM emits invalid JSON at a generation node? The
  downstream `code` node tolerates it (returns `[]` + a manual-parse note) so
  the manifest still completes, and the reviewer can route back to rework.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The workflow MUST accept a parameterised start (project name,
  domain, reference URLs, site type, tech stack, brand brief) so different
  sites are built by changing inputs, not the graph.
- **FR-002**: The design node MUST reverse-engineer a design system from the
  reference sites using the REA website-observation method and emit a
  machine-readable design-token JSON.
- **FR-003**: The spec node MUST generate a Spec-Kit (speckit) shaped
  specification (user stories, FR/SC requirements, page inventory, component
  list, acceptance criteria) from the approved design tokens + brand brief.
- **FR-004**: The code node MUST emit a buildable site scaffold (file manifest
  + primary files) that respects the approved design tokens and spec.
- **FR-005**: The workflow MUST contain at least one Human-Input node per LLM
  generation milestone (design, spec, code) for review/input/decisioning.
- **FR-006**: Each HIL node MUST support an "approve" action that advances the
  run and a "revise/rework" action that routes back to the upstream LLM node.
- **FR-007**: The revise/rework routing MUST carry the reviewer's feedback into
  the re-run prompt so the regenerated artefact actually reflects it.
- **FR-008**: A final gate MUST support "ship" (to the deploy tool) and
  "rework" (back into codegen).
- **FR-009**: The run MUST terminate at an End node that exposes the design
  tokens, the spec, the site code, and an assembled build manifest.
- **FR-010**: The workflow MUST import into Dify CE (pop-os) without structural
  errors, after the model provider/name is bound in the UI.

### Key Entities

- **DesignTokens**: colour palette, typography, spacing scale, components,
  layout patterns, motion, accessibility notes + rationale/reuse notes.
- **Spec**: a speckit feature-specification markdown document.
- **SiteScaffold**: a list of `{ path, content }` files plus `next_steps`.
- **ReviewFeedback**: free-text reviewer input attached to a HIL node action.
- **BuildManifest**: the assembled set of artefacts + status, emitted at End.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The same `workflow.json` builds two distinct sites by changing
  only the start inputs (repeatability).
- **SC-002**: Every LLM-generated artefact passes through at least one HIL
  gate before the next stage consumes it.
- **SC-003**: The spec produced conforms to the Spec-Kit spec-template
  section headings.
- **SC-004**: The workflow imports into Dify CE and reaches the first HIL gate
  for a valid start.

## Assumptions

- The Dify container on pop-os exposes a workflow app (CE image) capable of
  Human-Input nodes; `APP_WEB_URL` is set so reviewer form links resolve.
- A chat LLM provider/model is bound to each LLM node in the UI after import.
- REA (`rea-agents`) is available on the build host for the reference-site
  observation step; if absent, the design LLM notes the limitation rather than
  fabricating.
- Deploy tool target (wrangler / CI) is configured per site before "ship".
