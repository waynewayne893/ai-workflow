#!/usr/bin/env python3
"""Deterministic Draft 2020-12 subset validator & Python-vs-Node parity checker for 0.2.0-experimental.3.

Uses Python 3.12 stdlib ONLY (no third-party JSON Schema package installed).
Supported keywords:
  $schema, $id, title, $defs, $ref, type, enum, pattern, minimum, maximum,
  minItems, items, anyOf, properties, required, additionalProperties.
"""

import json
import pathlib
import re
import subprocess

ART_DIR = pathlib.Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4")
WORK = ART_DIR / "scratch" / "wf5-br-b2-agy-002"
OUT = ART_DIR / "wf5-br-b2-agy-002"
FIX01 = WORK / "repo-fix01"
B2_ROOT = FIX01 / "experiments" / "wf5-bridge-b2"
IFACE_DIR = B2_ROOT / "interfaces"

EXPECTED_INTERFACE_VERSION = "0.2.0-experimental.3"
EXPECTED_INPUT_SHA = "ed637c00109c206803b13dba512c190bf22c820f"
EXPECTED_OPERATIONS = [
    "capabilities", "health", "quota", "start", "status", "cancel",
    "checkpoint", "resume", "receipt", "reconcile", "verify_stop",
]
SUPPORTED_KEYWORDS = {
    "$schema", "$id", "title", "$defs", "$ref", "type", "enum", "pattern",
    "minimum", "maximum", "minItems", "items", "anyOf", "properties",
    "required", "additionalProperties",
}


def collect_keywords(node, out: set[str]):
    if isinstance(node, dict):
        for k, v in node.items():
            out.add(k)
            if k in ("properties", "$defs") and isinstance(v, dict):
                for sub in v.values():
                    collect_keywords(sub, out)
            elif k == "anyOf" and isinstance(v, list):
                for sub in v:
                    collect_keywords(sub, out)
            elif k == "items":
                collect_keywords(v, out)


def resolve_ref(root: dict, ref: str) -> dict:
    if not ref.startswith("#/$defs/"):
        raise ValueError(f"Unsupported $ref: {ref}")
    return root["$defs"][ref[len("#/$defs/"):]]


def check_type(val, t: str) -> bool:
    if t == "object":
        return isinstance(val, dict)
    if t == "array":
        return isinstance(val, list)
    if t == "string":
        return isinstance(val, str)
    if t == "integer":
        return isinstance(val, int) and not isinstance(val, bool)
    if t == "null":
        return val is None
    raise ValueError(f"Unsupported type: {t}")


def py_accepts(val, shape: dict, root: dict) -> bool:
    if "$ref" in shape:
        return py_accepts(val, resolve_ref(root, shape["$ref"]), root)
    if "anyOf" in shape and not any(py_accepts(val, opt, root) for opt in shape["anyOf"]):
        return False
    if "enum" in shape:
        if not any(type(val) is type(opt) and val == opt for opt in shape["enum"]):
            return False
    if "type" in shape:
        t = shape["type"]
        if not check_type(val, t):
            return False
        if t == "object":
            fields = shape.get("properties", {})
            if not all(req in val for req in shape.get("required", [])):
                return False
            for k, v in val.items():
                if k in fields:
                    if not py_accepts(v, fields[k], root):
                        return False
                elif shape.get("additionalProperties", True) is False:
                    return False
            return True
        if t == "array":
            if len(val) < shape.get("minItems", 0):
                return False
            if "items" in shape and not all(py_accepts(item, shape["items"], root) for item in val):
                return False
            return True
        if t == "string":
            if "pattern" in shape:
                if re.search(shape["pattern"], val) is None:
                    return False
            return True
        if t == "integer":
            lo = shape.get("minimum", float("-inf"))
            hi = shape.get("maximum", float("inf"))
            return lo <= val <= hi
        if t == "null":
            return True
    return True


def meta():
    return {
        "input_sha": EXPECTED_INPUT_SHA,
        "host_os": {"name": "synthetic", "version": None},
        "runtime_version": "mock-runtime/0.2",
        "observed_at": 100,
    }


def make_descriptor():
    return {
        **meta(),
        "interface_version": EXPECTED_INTERFACE_VERSION,
        "provider_id": "synthetic",
        "adapter_id": "mock-adapter",
        "adapter_version": "0.2",
        "environment": "isolated",
        "source_ref": "test/fixtures.ts#descriptor",
        "compatibility": "internal experiment",
        "operations": {
            op: {
                "native_support": "NATIVE",
                "bridge_support": "CUSTOM",
                "evidence": "STATIC_VERIFIED",
                "observed_availability": "AVAILABLE",
                "availability_ref": "fixture:static-claim",
                "admission_hint": "ALLOWED",
                "field_sources": ["synthetic"],
                "source_ref": "test/fixtures.ts#descriptor",
                "limits": ["fixture only"],
            }
            for op in EXPECTED_OPERATIONS
        },
    }


def make_event():
    return {
        **meta(),
        "interface_version": EXPECTED_INTERFACE_VERSION,
        "observation": {"kind": "SYNTHETIC", "source_ref": "fixture:event-ingress"},
        "launch_observation": None,
        "stop_observation": None,
        "native_event_id": "native-event-1",
        "native_sequence": 1,
        "runtime_epoch": "epoch-1",
        "execution_instance_id": "instance-1",
        "session_id": "session-shared",
        "message_id": "message-1",
        "turn_id": "turn-1",
        "lineage": [{"kind": "parent_session", "id": "session-parent"}],
        "raw_status": "vendor-running",
        "semantics": "RUNNING",
        "evidence_refs": ["fixture:event"],
        "identity_correlation": "MATCHED",
        "binding": {
            "project_id": "synthetic-project",
            "logical_task_id": "task-one",
            "stage": "implement",
            "attempt": 1,
            "ownership_version": 1,
            "dispatch_id": "dispatch-1",
        },
    }


def main():
    cap_sc = json.loads((IFACE_DIR / "native-capability-descriptor.schema.json").read_text(encoding="utf-8"))
    evt_sc = json.loads((IFACE_DIR / "native-event-envelope.schema.json").read_text(encoding="utf-8"))
    fix_sc = json.loads((IFACE_DIR / "native-adapter-fixture.schema.json").read_text(encoding="utf-8"))
    ex_fix = json.loads((IFACE_DIR / "example-fixture.json").read_text(encoding="utf-8"))

    # 1. Keyword coverage & v3 metadata checks
    kw_cov = {}
    for fname, sc in [
        ("native-capability-descriptor.schema.json", cap_sc),
        ("native-event-envelope.schema.json", evt_sc),
        ("native-adapter-fixture.schema.json", fix_sc),
    ]:
        used = set()
        collect_keywords(sc, used)
        unsup = sorted(k for k in used if k not in SUPPORTED_KEYWORDS)
        kw_cov[fname] = {
            "keywords_used": sorted(used),
            "unsupported_keywords": unsup,
            "fully_covered": len(unsup) == 0,
            "$id": sc.get("$id"),
            "interface_version": sc["properties"]["interface_version"]["enum"],
            "input_sha": sc["properties"]["input_sha"]["enum"],
            "has_host_os_runtime_observed_at": all(
                k in sc["properties"] for k in ("host_os", "runtime_version", "observed_at")
            ),
        }

    # 2. Construct identical test vector suite for Python validator & Node src/interfaces.ts parity
    d0 = make_descriptor()
    d_v2 = {**d0, "interface_version": "0.2.0-experimental.2"}
    d_blank = {**d0, "provider_id": " \t\n"}
    d_empty_fs = {**d0, "operations": {**d0["operations"], "start": {**d0["operations"]["start"], "field_sources": []}}}
    d_empty_limits = {**d0, "operations": {**d0["operations"], "start": {**d0["operations"]["start"], "limits": []}}}
    d_bad_enum = {**d0, "operations": {**d0["operations"], "start": {**d0["operations"]["start"], "native_support": "BOGUS"}}}
    d_extra = {**d0, "extra": 1}

    e0 = make_event()
    e_v2 = {**e0, "interface_version": "0.2.0-experimental.2"}
    e_vendor_id = {**e0, "native_event_id": "vendor@evt #1=é", "native_sequence": 2}
    e_long_id = {**e0, "native_event_id": "e" * 200}
    e_stop = {
        **e0,
        "launch_observation": "ACK_LOST",
        "stop_observation": {
            "scopes": {
                "instance": "STOPPED",
                "process_tree": "STOPPED",
                "background_jobs": "STOPPED",
                "child_agents": "UNKNOWN",
                "remote_runs": None,
                "other_writers": "STOPPED",
            },
            "evidence_refs": ["source @ team #1"],
        },
    }
    e_empty_ev = {**e0, "evidence_refs": []}
    e_blank_id = {**e0, "native_event_id": "   "}
    e_bad_binding_space = {**e0, "binding": {**e0["binding"], "dispatch_id": "has space"}}
    e_bad_binding_nl = {**e0, "binding": {**e0["binding"], "dispatch_id": "dispatch-1\n"}}
    e_partial_stop = {**e0, "stop_observation": {"scopes": {"instance": "STOPPED"}, "evidence_refs": ["x"]}}
    e_no_raw = {k: v for k, v in e0.items() if k != "raw_status"}
    e_extra = {**e0, "extra": True}

    f0 = ex_fix
    f_v2 = {**f0, "interface_version": "0.2.0-experimental.2"}
    f_native_and_ctrl = {
        **f0,
        "observations": [
            {"kind": "NATIVE", "source": "HOST_OS_PROCESS_TREE", "fact": "alive", "evidence_ref": "ev:1", "observed_at": 103},
            {"kind": "CONTROL_DECISION", "source": "core-fixture", "fact": "held", "evidence_ref": "ev:2", "observed_at": 104, "decision_ref": "dec:1"},
        ],
    }
    f_ctrl_no_ref = {
        **f0,
        "observations": [{"kind": "CONTROL_DECISION", "source": "core", "fact": "held", "evidence_ref": "ev:2", "observed_at": 104}],
    }
    f_native_with_dec_ref = {
        **f0,
        "observations": [{"kind": "NATIVE", "source": "host", "fact": "ok", "evidence_ref": "ev:1", "observed_at": 104, "decision_ref": "self"}],
    }
    f_empty_inputs = {**f0, "native_inputs": []}
    f_empty_obs = {**f0, "observations": []}
    f_empty_refs = {**f0, "formal_assertion_refs": []}
    f_synth_int = {**f0, "synthetic": 1}

    vectors = {
        "descriptor": [
            ("d_valid", d0, True),
            ("d_v2_rejected", d_v2, False),
            ("d_blank_provider_rejected", d_blank, False),
            ("d_empty_field_sources_rejected", d_empty_fs, False),
            ("d_empty_limits_allowed", d_empty_limits, True),
            ("d_bad_enum_rejected", d_bad_enum, False),
            ("d_extra_prop_rejected", d_extra, False),
        ],
        "event": [
            ("e_valid", e0, True),
            ("e_v2_rejected", e_v2, False),
            ("e_vendor_id_allowed", e_vendor_id, True),
            ("e_long_id_allowed", e_long_id, True),
            ("e_stop_and_launch_allowed", e_stop, True),
            ("e_empty_evidence_refs_rejected", e_empty_ev, False),
            ("e_blank_native_id_rejected", e_blank_id, False),
            ("e_bad_binding_space_rejected", e_bad_binding_space, False),
            ("e_bad_binding_newline_rejected", e_bad_binding_nl, False),
            ("e_partial_stop_rejected", e_partial_stop, False),
            ("e_missing_raw_status_rejected", e_no_raw, False),
            ("e_extra_prop_rejected", e_extra, False),
        ],
        "fixture": [
            ("f_example_valid", f0, True),
            ("f_v2_rejected", f_v2, False),
            ("f_native_and_control_decision_valid", f_native_and_ctrl, True),
            ("f_control_without_decision_ref_rejected", f_ctrl_no_ref, False),
            ("f_native_with_decision_ref_rejected", f_native_with_dec_ref, False),
            ("f_empty_inputs_rejected", f_empty_inputs, False),
            ("f_empty_observations_rejected", f_empty_obs, False),
            ("f_empty_formal_refs_rejected", f_empty_refs, False),
            ("f_synthetic_int_1_rejected", f_synth_int, False),
        ],
    }

    schemas = {"descriptor": cap_sc, "event": evt_sc, "fixture": fix_sc}

    # Evaluate in Python
    py_results = {}
    for kind, items in vectors.items():
        py_results[kind] = {}
        for name, val, expected in items:
            actual = py_accepts(val, schemas[kind], schemas[kind])
            py_results[kind][name] = {"expected": expected, "python_actual": actual, "matches_expected": actual == expected}

    # Evaluate identical payloads in Node src/interfaces.ts
    node_script = """
import { validateDescriptor, validateEnvelope, validateFixture } from './src/interfaces.ts';
const input = JSON.parse(process.argv[1]);
const fns = { descriptor: validateDescriptor, event: validateEnvelope, fixture: validateFixture };
const out = {};
for (const [kind, cases] of Object.entries(input)) {
  out[kind] = {};
  for (const [name, val] of Object.entries(cases)) {
    out[kind][name] = fns[kind](val);
  }
}
console.log(JSON.stringify(out));
"""
    payload_arg = json.dumps({
        kind: {name: val for name, val, _ in items}
        for kind, items in vectors.items()
    })
    node_raw = subprocess.check_output(
        ["node", "--input-type=module", "-e", node_script, payload_arg],
        cwd=B2_ROOT, text=True
    )
    node_results = json.loads(node_raw)

    parity_diffs = []
    for kind, items in vectors.items():
        for name, _, expected in items:
            py_val = py_results[kind][name]["python_actual"]
            nd_val = node_results[kind][name]
            py_results[kind][name]["node_actual"] = nd_val
            py_results[kind][name]["parity"] = (py_val == nd_val == expected)
            if not (py_val == nd_val == expected):
                parity_diffs.append({"kind": kind, "case": name, "expected": expected, "python": py_val, "node": nd_val})

    # Merge V06_node_parity_probes from boundary-evidence.json if available
    be_path = OUT / "D05-independent-boundary-tests" / "boundary-evidence.json"
    node_extra_probes = {}
    if be_path.exists():
        node_extra_probes = json.loads(be_path.read_text(encoding="utf-8")).get("V06_node_parity_probes", {})

    out = {
        "validator_scope": "Python 3.12 stdlib Draft 2020-12 subset validator + Node src/interfaces.ts cross-engine parity",
        "keyword_coverage": kw_cov,
        "all_3_schemas_100pct_covered": all(v["fully_covered"] for v in kw_cov.values()),
        "all_3_schemas_pin_v3_and_input_sha": all(
            v["interface_version"] == [EXPECTED_INTERFACE_VERSION]
            and v["input_sha"] == [EXPECTED_INPUT_SHA]
            and v["has_host_os_runtime_observed_at"]
            for v in kw_cov.values()
        ),
        "capability_operations_match_11": list(cap_sc["properties"]["operations"]["properties"].keys()) == EXPECTED_OPERATIONS
            and list(cap_sc["properties"]["operations"]["required"]) == EXPECTED_OPERATIONS,
        "parity_vectors_total": sum(len(v) for v in vectors.values()),
        "parity_diffs": parity_diffs,
        "all_vectors_100pct_parity": len(parity_diffs) == 0,
        "vectors": py_results,
        "node_extra_probes": node_extra_probes,
    }
    (OUT / "D06-interface-check-results.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "all_3_schemas_100pct_covered": out["all_3_schemas_100pct_covered"],
        "all_3_schemas_pin_v3_and_input_sha": out["all_3_schemas_pin_v3_and_input_sha"],
        "capability_operations_match_11": out["capability_operations_match_11"],
        "parity_vectors_total": out["parity_vectors_total"],
        "parity_diffs_count": len(parity_diffs),
        "all_vectors_100pct_parity": out["all_vectors_100pct_parity"],
    }, indent=2))


if __name__ == "__main__":
    main()
