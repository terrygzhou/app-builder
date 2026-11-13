"""QA test suite for the Dify website-build workflow DSL.

Seam under test (per qa-verification-loop): the public DSL file
``docs/dify-website-build-workflow/workflow.json`` — a Dify import DSL in
JSON (not YAML) shape with top-level keys ``nodes`` and ``edges``. The
suite validates structure, node ids, edge references, HIL
configuration, prompt-reference resolution, code-node value selectors,
feedback-variable wiring, start-node variables, and end-node outputs.

Run:
    python3 -m pytest tests/test_workflow_dsl.py -v
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Path to the DSL under test (the public seam).
# ---------------------------------------------------------------------------
WORKFLOW_PATH = Path(__file__).resolve().parent.parent / "docs" / "dify-website-build-workflow" / "workflow-dify.json"

# Dify variable-reference syntax: {{#<node>.<variable>#}}
REF_RE = re.compile(r"\{\{#([^.#]+)\.([^.#]+)#\}")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def dsl() -> dict:
    """Parsed workflow DSL graph (top-level keys: nodes, edges).

    Reads the wrapped import envelope (workflow-dify.json) and extracts
    the graph from data["workflow"]["graph"]. Falls back to the bare
    shape if the wrapped key is missing (defensive).
    """
    with open(WORKFLOW_PATH, encoding="utf-8") as fh:
        raw = json.load(fh)
    if "workflow" in raw:
        return raw["workflow"]["graph"]
    return raw


@pytest.fixture(scope="module")
def nodes_by_id(dsl: dict) -> dict:
    """Map of node id -> node object."""
    return {n["id"]: n for n in dsl.get("nodes", [])}


# ---------------------------------------------------------------------------
# Known-good expectations (from spec/tasks.md, not from the DSL itself).
# ---------------------------------------------------------------------------
EXPECTED_NODE_TYPES = {
    "start": "start",
    "llm_rea_design": "llm",
    "hil_design": "human-input",
    "llm_gen_spec": "llm",
    "hil_spec": "human-input",
    "llm_gen_code": "llm",
    "hil_build": "human-input",
    "deploy": "code",
    "build_manifest": "code",
    "end-1": "end",
}

HIL_USER_ACTIONS = {
    "hil_design": {"approve", "revise"},
    "hil_spec": {"approve", "revise"},
    "hil_build": {"ship", "rework"},
}

START_REQUIRED_VARS = {
    "project_name",
    "domain",
    "reference_urls",
    "target_site_type",
    "tech_stack",
    "brand_brief",
}

HIL_OUTPUT_VARS = {
    "hil_design": {"design_tokens", "design_feedback"},
    "hil_spec": {"spec", "spec_feedback"},
    "hil_build": {"code", "build_feedback"},
}

HIL_UPSTREAM_FEEDBACK_SEED = {
    # hil -> (upstream llm node id, upstream output variable)
    "hil_design": ("llm_rea_design", "text"),
    "hil_spec": ("llm_gen_spec", "text"),
    "hil_build": ("llm_gen_code", "text"),
}

END_OUTPUTS = {
    "design_tokens": ["hil_design", "design_tokens"],
    "spec": ["hil_spec", "spec"],
    "site_code": ["llm_gen_code", "text"],
    "manifest": ["build_manifest", "manifest"],
}

LLM_NODES = ("llm_rea_design", "llm_gen_spec", "llm_gen_code")
CODE_NODES = ("deploy", "build_manifest")


def node_data(node: dict) -> dict:
    return node.get("data") or {}


def iter_prompt_texts(node: dict):
    """Yield all template text fields for a node (LLM prompt, HIL form)."""
    data = node_data(node)
    for pt in data.get("prompt_template") or []:
        if pt.get("text"):
            yield pt["text"]
    form = data.get("form_content")
    if isinstance(form, str):
        yield form
    for inp in data.get("inputs") or []:
        default = inp.get("default")
        if isinstance(default, dict) and "value" in default:
            yield str(default["value"])


# ---------------------------------------------------------------------------
# 1. JSON parses and top-level structure
# ---------------------------------------------------------------------------
class TestTopLevelStructure:
    def test_json_parses_and_is_object(self, dsl: dict) -> None:
        assert isinstance(dsl, dict)

    def test_top_level_keys(self, dsl: dict) -> None:
        assert "nodes" in dsl, "top-level 'nodes' key missing"
        assert "edges" in dsl, "top-level 'edges' key missing"

    def test_nodes_is_list(self, dsl: dict) -> None:
        assert isinstance(dsl["nodes"], list)

    def test_edges_is_list(self, dsl: dict) -> None:
        assert isinstance(dsl["edges"], list)


# ---------------------------------------------------------------------------
# 2. All 10 expected node ids exist with correct types
# ---------------------------------------------------------------------------
class TestNodeInventory:
    def test_all_expected_node_ids_exist(self, nodes_by_id: dict) -> None:
        missing = [i for i in EXPECTED_NODE_TYPES if i not in nodes_by_id]
        assert not missing, f"missing node ids: {missing}"

    def test_node_count_is_ten(self, dsl: dict) -> None:
        assert len(dsl["nodes"]) == 10, (
            f"expected 10 nodes, found {len(dsl['nodes'])}"
        )

    @pytest.mark.parametrize("node_id", sorted(EXPECTED_NODE_TYPES))
    def test_node_type(self, nodes_by_id: dict, node_id: str) -> None:
        expected = EXPECTED_NODE_TYPES[node_id]
        actual = node_data(nodes_by_id[node_id]).get("type")
        assert actual == expected, f"node {node_id}: expected type {expected!r}, got {actual!r}"


# ---------------------------------------------------------------------------
# 3. All edges reference existing source/target node ids
# ---------------------------------------------------------------------------
class TestEdgeReferences:
    def test_edge_endpoints_exist(self, dsl: dict, nodes_by_id: dict) -> None:
        unknown = []
        for i, edge in enumerate(dsl["edges"]):
            src, tgt = edge.get("source"), edge.get("target")
            if src not in nodes_by_id:
                unknown.append((i, "source", src))
            if tgt not in nodes_by_id:
                unknown.append((i, "target", tgt))
        assert not unknown, f"edges reference unknown node ids: {unknown}"

    def test_every_node_has_at_least_one_incoming_or_is_start(
        self, dsl: dict, nodes_by_id: dict
    ) -> None:
        has_incoming = {e["target"] for e in dsl["edges"]}
        orphans = [n for n in nodes_by_id if n != "start" and n not in has_incoming]
        assert not orphans, f"unreachable nodes (no incoming edge): {orphans}"


# ---------------------------------------------------------------------------
# 4. HIL user_actions
# ---------------------------------------------------------------------------
class TestHilUserActions:
    @pytest.mark.parametrize("hil_id,expected", sorted(HIL_USER_ACTIONS.items()))
    def test_user_actions(self, nodes_by_id: dict, hil_id: str, expected: set) -> None:
        data = node_data(nodes_by_id[hil_id])
        actions = {a["id"] for a in data.get("user_actions") or []}
        assert actions == expected, f"{hil_id}: expected actions {expected}, got {actions}"


# ---------------------------------------------------------------------------
# 5. HIL delivery_methods: at least one enabled
# ---------------------------------------------------------------------------
class TestHilDeliveryMethods:
    @pytest.mark.parametrize("hil_id", sorted(HIL_OUTPUT_VARS))
    def test_at_least_one_enabled_delivery_method(
        self, nodes_by_id: dict, hil_id: str
    ) -> None:
        data = node_data(nodes_by_id[hil_id])
        methods = data.get("delivery_methods") or []
        assert methods, f"{hil_id}: no delivery_methods declared"
        enabled = [m for m in methods if m.get("enabled")]
        assert enabled, f"{hil_id}: no delivery_method is enabled"


# ---------------------------------------------------------------------------
# 6. Prompt references {{#node.var#}} in LLM nodes resolve
# ---------------------------------------------------------------------------
class TestLlmPromptReferences:
    def _valid_refs(self, nodes_by_id: dict) -> set:
        valid = set()
        # start node variables
        start_vars = {
            v["variable"]
            for v in (node_data(nodes_by_id["start"]).get("variables") or [])
        }
        for var in start_vars:
            valid.add(("start", var))
        # HIL input output variables
        for hil_id, vars_ in HIL_OUTPUT_VARS.items():
            for var in vars_:
                valid.add((hil_id, var))
        # LLM nodes expose a text output
        for llm_id in LLM_NODES:
            valid.add((llm_id, "text"))
        return valid

    @pytest.mark.parametrize("llm_id", LLM_NODES)
    def test_all_ref_nodes_exist(self, dsl: dict, nodes_by_id: dict, llm_id: str) -> None:
        refs = []
        for text in iter_prompt_texts(nodes_by_id[llm_id]):
            refs.extend(REF_RE.findall(text))
        unknown_nodes = [n for n, _ in refs if n not in nodes_by_id]
        assert not unknown_nodes, (
            f"{llm_id}: prompt references unknown node ids: {sorted(set(unknown_nodes))}"
        )

    @pytest.mark.parametrize("llm_id", LLM_NODES)
    def test_all_ref_variables_known(
        self, dsl: dict, nodes_by_id: dict, llm_id: str
    ) -> None:
        valid = self._valid_refs(nodes_by_id)
        bad = []
        for text in iter_prompt_texts(nodes_by_id[llm_id]):
            for node, var in REF_RE.findall(text):
                if (node, var) not in valid:
                    bad.append(f"{node}.{var}")
        assert not bad, f"{llm_id}: unknown variable references: {sorted(set(bad))}"


# ---------------------------------------------------------------------------
# 7. Code node value_selectors resolve to existing node ids
# ---------------------------------------------------------------------------
class TestCodeValueSelectors:
    @pytest.mark.parametrize("code_id", CODE_NODES)
    def test_value_selector_nodes_exist(
        self, dsl: dict, nodes_by_id: dict, code_id: str
    ) -> None:
        data = node_data(nodes_by_id[code_id])
        unknown = []
        for var in data.get("variables") or []:
            sel = var.get("value_selector") or []
            if sel and sel[0] not in nodes_by_id:
                unknown.append((var.get("variable"), sel))
        assert not unknown, f"{code_id}: value_selector references unknown nodes: {unknown}"


# ---------------------------------------------------------------------------
# 8. HIL feedback variables wired: each HIL input default seeds from upstream
# ---------------------------------------------------------------------------
class TestHilFeedbackWiring:
    @pytest.mark.parametrize("hil_id", sorted(HIL_OUTPUT_VARS))
    def test_output_vars_declared(
        self, nodes_by_id: dict, hil_id: str
    ) -> None:
        declared = {
            i.get("output_variable_name") for i in node_data(nodes_by_id[hil_id]).get("inputs") or []
        }
        missing = HIL_OUTPUT_VARS[hil_id] - declared
        assert not missing, f"{hil_id}: missing input output_variable_name(s): {missing}"

    def test_each_hil_default_seeds_from_upstream_llm_text(
        self, nodes_by_id: dict
    ) -> None:
        for hil_id, (upstream, var) in HIL_UPSTREAM_FEEDBACK_SEED.items():
            data = node_data(nodes_by_id[hil_id])
            defaults = {
                i.get("output_variable_name"): i.get("default")
                for i in data.get("inputs") or []
            }
            default = defaults.get(upstream and var)
            # Find the seed input: the one named after the upstream LLM output
            seed_var = var  # e.g. 'text' is exposed as design_tokens/spec/code
            # The seed input variable is the HIL output var that the upstream
            # LLM text is loaded into; check any input's default references it.
            ref = f"{{{{#{upstream}.{var}#}}}}"
            found = False
            for val in defaults.values():
                if isinstance(val, dict) and val.get("value") == ref:
                    found = True
            assert found, (
                f"{hil_id}: no input default seeds from {ref}"
            )


# ---------------------------------------------------------------------------
# 9. Start node declares all 6 required variables
# ---------------------------------------------------------------------------
class TestStartVariables:
    def test_all_six_required_vars(self, nodes_by_id: dict) -> None:
        declared = {
            v["variable"] for v in (node_data(nodes_by_id["start"]).get("variables") or [])
        }
        missing = START_REQUIRED_VARS - declared
        assert not missing, f"start node missing required variables: {sorted(missing)}"


# ---------------------------------------------------------------------------
# 10. End node exposes the 4 expected outputs
# ---------------------------------------------------------------------------
class TestEndOutputs:
    def test_end_node_exposes_expected_outputs(self, nodes_by_id: dict) -> None:
        data = node_data(nodes_by_id["end-1"])
        outputs = {o["variable"]: o.get("value_selector") for o in data.get("outputs") or []}
        for var, expected_sel in END_OUTPUTS.items():
            assert var in outputs, f"end node missing output {var!r}"
            assert outputs[var] == expected_sel, (
                f"end output {var!r}: expected selector {expected_sel}, got {outputs[var]}"
            )
