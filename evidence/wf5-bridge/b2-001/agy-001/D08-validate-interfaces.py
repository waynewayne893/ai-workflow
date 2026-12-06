#!/usr/bin/env python3
"""Deterministic Draft 2020-12 JSON Schema subset validator & interface compatibility audit.

Uses Python standard library ONLY (no third-party JSON Schema package installed).
Supported/checked JSON Schema keywords:
  $schema, $id, title, $defs, $ref (internal '#/$defs/...'),
  type ('object', 'array', 'string', 'integer', 'boolean'),
  properties, required, additionalProperties,
  enum, minLength, minItems, minimum, maximum, items, anyOf.
Unsupported/not-used keywords (none appear in the 3 target schemas):
  pattern, maxLength, format, oneOf, allOf, if/then/else, dependentRequired, unevaluatedProperties.
"""

import json
import pathlib
import re

ART_DIR = pathlib.Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4")
WORK = ART_DIR / "scratch" / "wf5-br-b2-agy-001"
OUT = ART_DIR / "wf5-br-b2-agy-001"
CAND = WORK / "repo-candidate"
B2_ROOT = CAND / "experiments" / "wf5-bridge-b2"
IFACE_DIR = B2_ROOT / "interfaces"

EXPECTED_INTERFACE_VERSION = "0.2.0-experimental.2"
EXPECTED_INPUT_SHA = "ed637c00109c206803b13dba512c190bf22c820f"
EXPECTED_OPERATIONS = [
    "capabilities", "health", "quota", "start", "status", "cancel",
    "checkpoint", "resume", "receipt", "reconcile", "verify_stop",
]
EXPECTED_DIMENSIONS = {
    "SUPPORT": ["NATIVE", "CONFIG", "PLUGIN", "CUSTOM", "UNSUPPORTED", "UNKNOWN"],
    "EVIDENCE": ["DOCUMENTED", "STATIC_VERIFIED", "RUNTIME_VERIFIED", "UNVERIFIED"],
    "AVAILABILITY": ["AVAILABLE", "UNAVAILABLE", "UNKNOWN"],
    "ADMISSION": ["ALLOWED", "RESTRICTED", "BLOCKED", "PENDING"],
}
SUPPORTED_KEYWORDS = {
    "$schema", "$id", "title", "$defs", "$ref", "type", "properties", "required",
    "additionalProperties", "enum", "minLength", "minItems", "minimum", "maximum",
    "items", "anyOf",
}


def collect_used_keywords(schema_node, out_set: set[str]):
    if isinstance(schema_node, dict):
        for k, v in schema_node.items():
            out_set.add(k)
            if k in ("properties", "$defs") and isinstance(v, dict):
                for sub in v.values():
                    collect_used_keywords(sub, out_set)
            elif k == "anyOf" and isinstance(v, list):
                for sub in v:
                    collect_used_keywords(sub, out_set)
            elif k == "items":
                collect_used_keywords(v, out_set)


def resolve_ref(root: dict, ref: str) -> dict:
    if not ref.startswith("#/$defs/"):
        raise ValueError(f"Unsupported $ref: {ref}")
    key = ref[len("#/$defs/"):]
    return root["$defs"][key]


def check_type(value, expected_type: str) -> bool:
    if expected_type == "object":
        return isinstance(value, dict)
    if expected_type == "array":
        return isinstance(value, list)
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == "boolean":
        return isinstance(value, bool)
    if expected_type == "null":
        return value is None
    raise ValueError(f"Unsupported type: {expected_type}")


def validate(value, schema: dict, root: dict, path: str = "$") -> list[str]:
    errors: list[str] = []
    if "$ref" in schema:
        schema = resolve_ref(root, schema["$ref"])

    if "anyOf" in schema:
        branch_errors = []
        for branch in schema["anyOf"]:
            errs = validate(value, branch, root, path)
            if not errs:
                branch_errors = []
                break
            branch_errors.append(errs)
        else:
            errors.append(f"{path}: failed all anyOf branches ({branch_errors})")
        return errors

    if "enum" in schema:
        # In JSON/Python, True == 1 and False == 0, so preserve strict type matching on enum.
        matched = any(
            type(value) is type(opt) and value == opt
            for opt in schema["enum"]
        )
        if not matched:
            errors.append(f"{path}: value {value!r} not in enum {schema['enum']!r}")

    if "type" in schema:
        if not check_type(value, schema["type"]):
            errors.append(f"{path}: expected type {schema['type']}, got {type(value).__name__}")
            return errors

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: string length {len(value)} < minLength {schema['minLength']}")

    if isinstance(value, int) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} > maximum {schema['maximum']}")

    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: array length {len(value)} < minItems {schema['minItems']}")
        if "items" in schema:
            for i, item in enumerate(value):
                errors.extend(validate(item, schema["items"], root, f"{path}[{i}]"))

    if isinstance(value, dict):
        props = schema.get("properties", {})
        for req in schema.get("required", []):
            if req not in value:
                errors.append(f"{path}: missing required property '{req}'")
        for k, v in value.items():
            if k in props:
                errors.extend(validate(v, props[k], root, f"{path}.{k}"))
            elif schema.get("additionalProperties", True) is False:
                errors.append(f"{path}: unexpected additionalProperty '{k}'")

    return errors


def synthetic_descriptor():
    return {
        "interface_version": EXPECTED_INTERFACE_VERSION,
        "input_sha": EXPECTED_INPUT_SHA,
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


def synthetic_event():
    return {
        "interface_version": EXPECTED_INTERFACE_VERSION,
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
        "observed_at": 100,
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
    cap_schema = json.loads((IFACE_DIR / "native-capability-descriptor.schema.json").read_text(encoding="utf-8"))
    evt_schema = json.loads((IFACE_DIR / "native-event-envelope.schema.json").read_text(encoding="utf-8"))
    fix_schema = json.loads((IFACE_DIR / "native-adapter-fixture.schema.json").read_text(encoding="utf-8"))
    example_fix = json.loads((IFACE_DIR / "example-fixture.json").read_text(encoding="utf-8"))

    # Check schema keywords coverage
    keyword_coverage = {}
    for name, sc in [
        ("native-capability-descriptor.schema.json", cap_schema),
        ("native-event-envelope.schema.json", evt_schema),
        ("native-adapter-fixture.schema.json", fix_schema),
    ]:
        used: set[str] = set()
        collect_used_keywords(sc, used)
        # Note property names under 'properties' and '$defs' aren't keywords because collect_used_keywords skips keys of properties/$defs
        unsupported = sorted(k for k in used if k not in SUPPORTED_KEYWORDS)
        keyword_coverage[name] = {
            "keywords_used": sorted(used),
            "unsupported_keywords": unsupported,
            "fully_covered_by_subset_validator": len(unsupported) == 0,
            "$schema": sc.get("$schema"),
            "$id": sc.get("$id"),
            "interface_version_enum": sc.get("properties", {}).get("interface_version", {}).get("enum"),
            "input_sha_enum": sc.get("properties", {}).get("input_sha", {}).get("enum"),
        }

    # Check TypeScript alignment for capabilities.ts
    cap_ts = (B2_ROOT / "src" / "capabilities.ts").read_text(encoding="utf-8")
    op_schema_props = list(cap_schema["properties"]["operations"]["properties"].keys())
    op_schema_req = list(cap_schema["properties"]["operations"]["required"])
    op_def = cap_schema["$defs"]["operation"]["properties"]

    cap_alignment = {
        "operations_schema_props_match_11": op_schema_props == EXPECTED_OPERATIONS,
        "operations_schema_req_match_11": op_schema_req == EXPECTED_OPERATIONS,
        "dimensions_match_contract": {
            "native_support": op_def["native_support"]["enum"] == EXPECTED_DIMENSIONS["SUPPORT"],
            "bridge_support": op_def["bridge_support"]["enum"] == EXPECTED_DIMENSIONS["SUPPORT"],
            "evidence": op_def["evidence"]["enum"] == EXPECTED_DIMENSIONS["EVIDENCE"],
            "observed_availability": op_def["observed_availability"]["enum"] == EXPECTED_DIMENSIONS["AVAILABILITY"],
            "admission_hint": op_def["admission_hint"]["enum"] == EXPECTED_DIMENSIONS["ADMISSION"],
        },
        "ts_contains_expected_version": f"INTERFACE_VERSION = '{EXPECTED_INTERFACE_VERSION}'" in cap_ts,
        "ts_contains_expected_input_sha": f"INPUT_SHA = '{EXPECTED_INPUT_SHA}'" in cap_ts,
    }

    # Validate test vectors against schemas
    d_valid = synthetic_descriptor()
    d_empty_fs = synthetic_descriptor()
    d_empty_fs["operations"]["start"]["field_sources"] = []
    d_whitespace = synthetic_descriptor()
    d_whitespace["provider_id"] = "   "
    d_bad_enum = synthetic_descriptor()
    d_bad_enum["operations"]["start"]["native_support"] = "BAD_ENUM"
    d_missing_op = synthetic_descriptor()
    del d_missing_op["operations"]["verify_stop"]
    d_extra_prop = synthetic_descriptor()
    d_extra_prop["unexpected"] = True

    cap_cases = {
        "valid_descriptor": validate(d_valid, cap_schema, cap_schema),
        "empty_field_sources_schema_errors": validate(d_empty_fs, cap_schema, cap_schema),
        "whitespace_provider_schema_errors": validate(d_whitespace, cap_schema, cap_schema),
        "bad_enum_schema_errors": validate(d_bad_enum, cap_schema, cap_schema),
        "missing_verify_stop_schema_errors": validate(d_missing_op, cap_schema, cap_schema),
        "extra_top_prop_schema_errors": validate(d_extra_prop, cap_schema, cap_schema),
    }

    e_valid = synthetic_event()
    e_nulls = {
        **synthetic_event(),
        "native_event_id": None,
        "native_sequence": None,
        "runtime_epoch": None,
        "execution_instance_id": None,
        "session_id": None,
        "message_id": None,
        "turn_id": None,
        "binding": None,
    }
    e_empty_ev = {**synthetic_event(), "evidence_refs": []}
    e_at_id = {**synthetic_event(), "native_event_id": "vendor@evt 1"}
    e_long_id = {**synthetic_event(), "native_event_id": "e" * 129}
    e_conflict = {**synthetic_event(), "identity_correlation": "CONFLICT"}
    e_bad_enum = {**synthetic_event(), "semantics": "INVALID_SEM"}
    e_extra_prop = {**synthetic_event(), "extra": 123}

    evt_cases = {
        "valid_event": validate(e_valid, evt_schema, evt_schema),
        "valid_nullable_unknowns": validate(e_nulls, evt_schema, evt_schema),
        "empty_evidence_refs_schema_errors": validate(e_empty_ev, evt_schema, evt_schema),
        "vendor_at_space_id_schema_errors": validate(e_at_id, evt_schema, evt_schema),
        "long_129_id_schema_errors": validate(e_long_id, evt_schema, evt_schema),
        "conflict_enum_schema_errors": validate(e_conflict, evt_schema, evt_schema),
        "bad_semantics_enum_schema_errors": validate(e_bad_enum, evt_schema, evt_schema),
        "extra_prop_schema_errors": validate(e_extra_prop, evt_schema, evt_schema),
    }

    # Check fixture schema & example-fixture.json
    fix_ops = fix_schema["properties"]["native_inputs"]["items"]["properties"]["operation"]["enum"]
    fix_obs_sources = fix_schema["properties"]["observations"]["items"]["properties"]["source"]["enum"]
    fix_example_errors = validate(example_fix, fix_schema, fix_schema)

    # Check whether any TS file loads/validates native-adapter-fixture.schema.json or example-fixture.json
    ts_files = list((B2_ROOT / "src").glob("*.ts")) + list((B2_ROOT / "test").glob("*.ts"))
    fixture_refs_in_ts = {}
    for tf in ts_files:
        txt = tf.read_text(encoding="utf-8")
        hits = [needle for needle in ["native-adapter-fixture", "example-fixture"] if needle in txt]
        if hits:
            fixture_refs_in_ts[str(tf.relative_to(B2_ROOT))] = hits

    # Merge with Node runtime probe results if already generated
    ce_path = OUT / "D06-counterexamples" / "counterexamples-evidence.json"
    runtime_probes = {}
    if ce_path.exists():
        ce_data = json.loads(ce_path.read_text(encoding="utf-8"))
        runtime_probes = ce_data.get("V06_runtime_probes", {})

    results = {
        "validator_scope": {
            "implementation": "stdlib Python subset validator (no external JSON Schema package installed)",
            "supported_keywords": sorted(SUPPORTED_KEYWORDS),
            "keyword_coverage": keyword_coverage,
        },
        "capability_descriptor": {
            "alignment": cap_alignment,
            "schema_validation_cases": cap_cases,
            "schema_vs_runtime_mismatch": {
                "empty_field_sources_passes_schema": len(cap_cases["empty_field_sources_schema_errors"]) == 0,
                "empty_field_sources_fails_normalize": runtime_probes.get("capability_empty_field_sources_normalized", {}).get("admission") == "BLOCKED",
                "whitespace_provider_passes_schema": len(cap_cases["whitespace_provider_schema_errors"]) == 0,
                "whitespace_provider_passes_normalize": runtime_probes.get("capability_whitespace_provider_normalized", {}).get("support") == "NATIVE",
            },
        },
        "native_event_envelope": {
            "has_input_sha": "input_sha" in evt_schema.get("properties", {}),
            "has_trusted_conflict_provenance_field": any(
                k in evt_schema.get("properties", {})
                for k in ["provenance", "authority", "trusted", "source_trust", "reporter"]
            ),
            "schema_validation_cases": evt_cases,
            "schema_vs_runtime_mismatch": {
                "empty_evidence_refs_passes_schema": len(evt_cases["empty_evidence_refs_schema_errors"]) == 0,
                "empty_evidence_refs_rejected_at_runtime": runtime_probes.get("event_empty_evidence_refs_consume", {}).get("status") == "HISTORY_UNCORRELATED",
                "vendor_at_space_id_passes_schema": len(evt_cases["vendor_at_space_id_schema_errors"]) == 0,
                "vendor_at_space_id_rejected_at_runtime": runtime_probes.get("event_vendor_at_space_id_consume", {}).get("status") == "HISTORY_UNCORRELATED",
                "long_129_id_passes_schema": len(evt_cases["long_129_id_schema_errors"]) == 0,
                "long_129_id_rejected_at_runtime": runtime_probes.get("event_129_char_id_consume", {}).get("status") == "HISTORY_UNCORRELATED",
            },
        },
        "native_adapter_fixture": {
            "native_inputs_operations_match_11": fix_ops == EXPECTED_OPERATIONS,
            "observation_sources_enum": fix_obs_sources,
            "has_input_sha": "input_sha" in fix_schema.get("properties", {}),
            "example_fixture_errors": fix_example_errors,
            "example_fixture_valid": len(fix_example_errors) == 0,
            "example_fixture_separates_assertions": (
                isinstance(example_fix.get("native_inputs"), list)
                and isinstance(example_fix.get("formal_assertion_refs"), list)
                and all(r.startswith("test/b2.test.ts#") for r in example_fix.get("formal_assertion_refs", []))
            ),
            "ts_files_referencing_fixture_schema_or_example": fixture_refs_in_ts,
        },
        "runtime_probes_summary": runtime_probes,
    }

    (OUT / "D08-interface-check-results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "all_schemas_100pct_covered_by_subset": all(v["fully_covered_by_subset_validator"] for v in keyword_coverage.values()),
        "cap_alignment_ok": all(cap_alignment["dimensions_match_contract"].values()) and cap_alignment["operations_schema_props_match_11"],
        "cap_mismatch": results["capability_descriptor"]["schema_vs_runtime_mismatch"],
        "evt_mismatch": results["native_event_envelope"]["schema_vs_runtime_mismatch"],
        "example_fixture_valid": results["native_adapter_fixture"]["example_fixture_valid"],
        "fixture_refs_in_ts": fixture_refs_in_ts,
    }, indent=2))


if __name__ == "__main__":
    main()
