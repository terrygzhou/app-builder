# Project Constitution

EyWALink — zero lock-in, budget-friendly, enterprise private-AI strategies.

Principles that govern this Dify website-build workflow:

1. **Spec-first.** No generation node is wired without a spec that names its
   inputs, outputs, and acceptance criteria. The spec in `spec/` is the source
   of truth for the graph.
2. **Zero lock-in.** The workflow is a portable Dify DSL JSON. No proprietary
   Dify-only artefact beyond what CE ships; the LLM provider is a bindable
   variable, not hard-coded.
3. **Human authority at every generation boundary.** LLM output never advances
   past a HIL gate unreviewed. A reviewer's decision (approve / revise / ship /
   rework) is the only forward movement.
4. **Repeatable by construction.** The graph is parameterised at the start;
   different sites are built by changing inputs, never by editing the graph.
5. **Honest degradation.** When a source (reference site) cannot be observed,
   the pipeline says so instead of fabricating.
