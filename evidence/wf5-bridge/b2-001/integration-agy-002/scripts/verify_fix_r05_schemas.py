#!/opt/pipx/venvs/check-jsonschema/bin/python
"""Independent FIX-R05 regeneration, provenance audit, FX06 check, and universal Draft 2020-12 validation."""

from __future__ import annotations

import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import shutil
import subprocess

from jsonschema import Draft202012Validator, ValidationError

ART_DIR = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4")
WORK = ART_DIR / "scratch/wf5-br-b2-int-agy-002"
REPO_RO = WORK / "repo-ro"
EV = WORK / "repo-delivery/evidence/wf5-bridge/b2-001/integration-agy-002"
SCRATCH = WORK / "schema-rebuild"

PARENT = "9d0535e02da38b436109c93222adc375872ecf20"
PATCH = REPO_RO / "evidence/wf5-bridge/b2-001/integration-fix01/D12-source.patch"


def pointer(archive: Path, ref: str):
    path, indices = ref.split("#/", 1)
    value = json.loads((archive / path).read_text(encoding="utf-8"))
    for comp in indices.split("/"):
        value = value[int(comp)] if isinstance(value, list) else value[comp]
    return value


def main() -> None:
    if SCRATCH.exists():
        shutil.rmtree(SCRATCH)
    repo_copy = SCRATCH / "repo"
    repo_copy.mkdir(parents=True)
    tar_bytes = subprocess.check_output(["git", "-C", str(REPO_RO), "archive", PARENT])
    subprocess.run(["tar", "-x", "-C", str(repo_copy)], input=tar_bytes, check=True)
    subprocess.check_call(["git", "apply", "--check", str(PATCH)], cwd=str(repo_copy))
    subprocess.check_call(["git", "apply", str(PATCH)], cwd=str(repo_copy))

    # 1. Regenerate fixtures independently via generate.ts
    regen_bytes = subprocess.check_output(
        ["node", "experiments/wf5-bridge-b2/test/dsh/generate.ts"], cwd=str(repo_copy)
    )
    regen_sha256 = hashlib.sha256(regen_bytes).hexdigest()
    regen_json = json.loads(regen_bytes.decode("utf-8"))

    cand_path = REPO_RO / "evidence/wf5-bridge/b2-001/integration-fix01/D06-normalized-fixtures.json"
    cand_bytes = cand_path.read_bytes()
    cand_sha256 = hashlib.sha256(cand_bytes).hexdigest()
    assert regen_sha256 == cand_sha256 and regen_json == json.loads(cand_bytes.decode("utf-8"))

    # 2. Export live dshDescriptor
    desc_out = subprocess.check_output(
        [
            "node", "-e",
            "import('./experiments/wf5-bridge-b2/src/dsh/capabilities.ts').then(m => console.log(JSON.stringify(m.dshDescriptor)))",
        ],
        cwd=str(repo_copy),
    )
    live_descriptor = json.loads(desc_out.decode("utf-8"))

    # 3. Validate all 3 experimental.3 Draft 2020-12 schemas
    iface_dir = repo_copy / "experiments/wf5-bridge-b2/interfaces"
    schema_files = {
        "fixture": iface_dir / "native-adapter-fixture.schema.json",
        "envelope": iface_dir / "native-event-envelope.schema.json",
        "descriptor": iface_dir / "native-capability-descriptor.schema.json",
    }
    schemas = {k: json.loads(p.read_text(encoding="utf-8")) for k, p in schema_files.items()}
    for s in schemas.values():
        Draft202012Validator.check_schema(s)
    v_fixture = Draft202012Validator(schemas["fixture"])
    v_envelope = Draft202012Validator(schemas["envelope"])
    v_descriptor = Draft202012Validator(schemas["descriptor"])

    # 4. Validate 16 M03 fixtures, 25 M03 envelopes, 8 M02 envelopes, 1 M02 exit envelope, and descriptor
    archive = repo_copy / "evidence/wf5-bridge/b2-001"
    m03_files = sorted((archive / "m03-001").glob("D0[2-5]-*.json"))
    expected_m03 = [row for f in m03_files for row in json.loads(f.read_text(encoding="utf-8"))]
    assert len(expected_m03) == 16
    control_decision_count = sum(
        1 for f in expected_m03 for o in f["observations"] if o.get("kind") == "CONTROL_DECISION"
    )
    assert control_decision_count == 0

    m03_ids = []
    seen_obs_refs = []
    for row in regen_json["m03_fixtures"]:
        orig = pointer(archive, row["source"])
        v_fixture.validate(orig)
        assert orig["synthetic"] is True
        assert orig["fixture_id"] == row["fixture_id"]
        assert orig["unknowns"] == row["unknowns"] and len(orig["unknowns"]) > 0
        assert orig["formal_assertion_refs"] == row["original_assertion_refs"]
        assert orig["native_inputs"] == row["original_native_inputs"]
        assert len(row["observations"]) == len(orig["observations"])
        for i, obs in enumerate(row["observations"]):
            orig_obs = orig["observations"][i]
            assert pointer(archive, obs["source"]) == orig_obs == obs["original"]
            assert orig_obs["kind"] == "SYNTHETIC"
            assert obs["envelope"]["observation"]["kind"] == "SYNTHETIC"
            assert obs["envelope"]["observation"]["source_ref"] == f"fixture:m03:{orig_obs['source']}"
            assert obs["envelope"]["evidence_refs"] == [orig_obs["evidence_ref"]]
            assert obs["envelope"]["observed_at"] == orig_obs["observed_at"]
            seen_obs_refs.append(orig_obs["evidence_ref"])
            v_envelope.validate(obs["envelope"])
        m03_ids.append(row["fixture_id"])
    assert sorted(m03_ids) == sorted(f["fixture_id"] for f in expected_m03)
    assert len(seen_obs_refs) == 25 and len(set(seen_obs_refs)) == 25

    m02_orig = json.loads((archive / "m02-001/D05-synthetic-envelope-examples.json").read_text(encoding="utf-8"))
    assert len(m02_orig) == 8
    m02_ids = []
    m02_extra = 0
    for row in regen_json["m02_examples"]:
        orig = pointer(archive, row["source"])
        assert orig["SYNTHETIC"] is True and orig["example"] == row["id"]
        assert orig["unknown"] == row["unknowns"] and len(orig["unknown"]) > 0
        assert orig["bridge_context"] == row["original_context"]
        assert row["envelope"]["observation"]["kind"] == "SYNTHETIC"
        assert row["envelope"]["observation"]["source_ref"] == "fixture:m02"
        assert row["envelope"]["evidence_refs"] == [row["source"]]
        v_envelope.validate(row["envelope"])
        m02_ids.append(row["id"])
        for extra in row["additional"]:
            assert extra["envelope"]["observation"]["kind"] == "SYNTHETIC"
            assert extra["envelope"]["evidence_refs"] == [row["source"] + "/deterministic/process_exit"]
            v_envelope.validate(extra["envelope"])
            m02_extra += 1
    assert len(set(m02_ids)) == 8 and m02_extra == 1
    v_descriptor.validate(live_descriptor)

    # 5. Negative Draft 2020-12 probes
    neg_probes = {}
    bad_fixture = dict(expected_m03[0], interface_version="0.2.0-experimental.2")
    bad_envelope = dict(regen_json["m02_examples"][0]["envelope"], extra_forged_key=True)
    bad_descriptor = dict(live_descriptor, operations={**live_descriptor["operations"]})
    del bad_descriptor["operations"]["verify_stop"]
    for label, validator, bad in [
        ("fixture_bad_version", v_fixture, bad_fixture),
        ("envelope_additional_property", v_envelope, bad_envelope),
        ("descriptor_missing_verify_stop", v_descriptor, bad_descriptor),
    ]:
        try:
            validator.validate(bad)
            raise AssertionError(f"Expected validation failure for {label}")
        except ValidationError as exc:
            neg_probes[label] = {"rejected": True, "message": exc.message}

    # 6. Deep FX06 audit vs M03 D04-stop-downstream-fixtures.json
    fx06_map = {
        r["fixture_id"]: r
        for r in regen_json["m03_fixtures"]
        if r["fixture_id"] in ("fx06-process-tree-jobs-unknown", "fx06-remote-other-writers")
    }
    d04_orig = {row["fixture_id"]: row for row in json.loads((archive / "m03-001/D04-stop-downstream-fixtures.json").read_text(encoding="utf-8"))}

    j_obs1, j_obs2 = fx06_map["fx06-process-tree-jobs-unknown"]["observations"]
    assert j_obs1["envelope"]["stop_observation"]["scopes"]["process_tree"] == "STOPPED"
    assert j_obs2["envelope"]["stop_observation"]["scopes"]["process_tree"] == "UNKNOWN"
    assert j_obs2["envelope"]["stop_observation"]["scopes"]["background_jobs"] == "UNKNOWN"
    assert j_obs2["raw"].get("observed_scope") == "background_jobs"
    assert j_obs2["original"] == d04_orig["fx06-process-tree-jobs-unknown"]["observations"][1]

    r_obs1, r_obs2 = fx06_map["fx06-remote-other-writers"]["observations"]
    assert r_obs1["envelope"]["stop_observation"]["scopes"]["remote_runs"] == "ACTIVE"
    assert r_obs2["envelope"]["stop_observation"]["scopes"]["remote_runs"] == "UNKNOWN"
    assert r_obs2["envelope"]["stop_observation"]["scopes"]["other_writers"] == "UNKNOWN"
    assert r_obs2["raw"].get("observed_scope") == "other_writers"
    assert r_obs2["original"] == d04_orig["fx06-remote-other-writers"]["observations"][1]

    shutil.rmtree(SCRATCH)
    report = {
        "schema_version": 1,
        "task_id": "WF5-BR-B2-INTEGRATION-AGY-002",
        "validator": {
            "engine": "jsonschema.Draft202012Validator",
            "version": version("jsonschema"),
            "all_three_schemas_checked": True,
        },
        "regeneration": {
            "regenerated_sha256": regen_sha256,
            "fix01_d06_sha256": cand_sha256,
            "byte_identical_to_fix01_d06": regen_sha256 == cand_sha256,
        },
        "validated_counts": {
            "original_m03_fixtures": len(m03_ids),
            "m03_observation_envelopes": len(seen_obs_refs),
            "m02_example_envelopes": len(m02_ids),
            "m02_additional_exit_envelopes": m02_extra,
            "total_envelopes": len(seen_obs_refs) + len(m02_ids) + m02_extra,
            "capability_descriptors": 1,
            "control_decision_observations": control_decision_count,
        },
        "negative_schema_probes": neg_probes,
        "fx06_audit": {
            "fx06_process_tree_jobs_unknown": {
                "obs1_process_tree": j_obs1["envelope"]["stop_observation"]["scopes"]["process_tree"],
                "obs2_process_tree": j_obs2["envelope"]["stop_observation"]["scopes"]["process_tree"],
                "obs2_background_jobs": j_obs2["envelope"]["stop_observation"]["scopes"]["background_jobs"],
                "obs2_observed_scope": j_obs2["raw"].get("observed_scope"),
                "obs2_evidence_refs": j_obs2["envelope"]["evidence_refs"],
                "obs2_observed_at": j_obs2["envelope"]["observed_at"],
                "obs2_source_ref": j_obs2["envelope"]["observation"]["source_ref"],
                "matches_m03_original": True,
            },
            "fx06_remote_other_writers": {
                "obs1_remote_runs": r_obs1["envelope"]["stop_observation"]["scopes"]["remote_runs"],
                "obs2_remote_runs": r_obs2["envelope"]["stop_observation"]["scopes"]["remote_runs"],
                "obs2_other_writers": r_obs2["envelope"]["stop_observation"]["scopes"]["other_writers"],
                "obs2_observed_scope": r_obs2["raw"].get("observed_scope"),
                "obs2_evidence_refs": r_obs2["envelope"]["evidence_refs"],
                "obs2_observed_at": r_obs2["envelope"]["observed_at"],
                "obs2_source_ref": r_obs2["envelope"]["observation"]["source_ref"],
                "matches_m03_original": True,
            },
        },
    }
    (EV / "D07-schema-and-fixture-results.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "regen_match": True,
        "m03_fixtures": len(m03_ids),
        "total_envelopes": len(seen_obs_refs) + len(m02_ids) + m02_extra,
        "descriptor_valid": True,
        "fx06_audit": "PASS",
    }, indent=2))


if __name__ == "__main__":
    main()
