#!/opt/pipx/venvs/check-jsonschema/bin/python
"""Independent fixture regeneration, traceability, and universal Draft 2020-12 schema verification."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from importlib.metadata import version
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError

REPO = Path(__file__).resolve().parents[5]
OUT_DIR = Path(__file__).resolve().parents[1]
SCRATCH = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "429ce236-15c8-455f-8326-07a8309c726a/scratch/wf5-br-b2-integration-agy-001/schema-rebuild"
)

PARENT = "4b8b92226e727385abc288f994b86e51ee0e4cef"
PATCH = REPO / "evidence/wf5-bridge/b2-001/integration-001/D12-source.patch"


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
    tar_bytes = subprocess.check_output(["git", "-C", str(REPO), "archive", PARENT])
    subprocess.run(["tar", "-x", "-C", str(repo_copy)], input=tar_bytes, check=True)
    subprocess.check_call(["git", "apply", "--check", str(PATCH)], cwd=str(repo_copy))
    subprocess.check_call(["git", "apply", str(PATCH)], cwd=str(repo_copy))

    # 1. Regenerate fixtures independently
    regen_bytes = subprocess.check_output(
        ["node", "experiments/wf5-bridge-b2/test/dsh/generate.ts"], cwd=str(repo_copy)
    )
    regen_sha256 = hashlib.sha256(regen_bytes).hexdigest()
    regen_json = json.loads(regen_bytes.decode("utf-8"))

    cand_fixtures_path = REPO / "evidence/wf5-bridge/b2-001/integration-001/D04-fixtures.json"
    cand_fixtures_bytes = cand_fixtures_path.read_bytes()
    cand_fixtures_sha256 = hashlib.sha256(cand_fixtures_bytes).hexdigest()
    cand_fixtures_json = json.loads(cand_fixtures_bytes.decode("utf-8"))

    assert regen_sha256 == cand_fixtures_sha256
    assert regen_json == cand_fixtures_json

    # 2. Export live dshDescriptor via node and compare to D02-capability-descriptor.json
    desc_out = subprocess.check_output(
        [
            "node",
            "-e",
            "import('./experiments/wf5-bridge-b2/src/dsh/capabilities.ts').then(m => console.log(JSON.stringify(m.dshDescriptor)))",
        ],
        cwd=str(repo_copy),
    )
    live_descriptor = json.loads(desc_out.decode("utf-8"))
    cand_desc_json = json.loads(
        (REPO / "evidence/wf5-bridge/b2-001/integration-001/D02-capability-descriptor.json").read_text(encoding="utf-8")
    )
    assert live_descriptor == cand_desc_json["descriptor"]

    # 3. Load and check all 3 experimental.3 schemas with universal Draft202012Validator
    iface_dir = repo_copy / "experiments/wf5-bridge-b2/interfaces"
    schema_files = {
        "fixture": iface_dir / "native-adapter-fixture.schema.json",
        "envelope": iface_dir / "native-event-envelope.schema.json",
        "descriptor": iface_dir / "native-capability-descriptor.schema.json",
    }
    schemas = {k: json.loads(p.read_text(encoding="utf-8")) for k, p in schema_files.items()}
    for k, s in schemas.items():
        Draft202012Validator.check_schema(s)

    v_fixture = Draft202012Validator(schemas["fixture"])
    v_envelope = Draft202012Validator(schemas["envelope"])
    v_descriptor = Draft202012Validator(schemas["descriptor"])

    # 4. Validate all 16 M03 fixtures, 25 M03 envelopes, 8 M02 envelopes, 1 M02 exit envelope, and 1 descriptor
    archive = repo_copy / "evidence/wf5-bridge/b2-001"
    m03_files = sorted((archive / "m03-001").glob("D0[2-5]-*.json"))
    expected_m03_all = [row for f in m03_files for row in json.loads(f.read_text(encoding="utf-8"))]
    assert len(expected_m03_all) == 16
    control_decision_count = sum(
        1 for f in expected_m03_all for o in f["observations"] if o.get("kind") == "CONTROL_DECISION"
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

    assert sorted(m03_ids) == sorted(f["fixture_id"] for f in expected_m03_all)
    assert len(seen_obs_refs) == 25 and len(set(seen_obs_refs)) == 25

    m02_orig_all = json.loads((archive / "m02-001/D05-synthetic-envelope-examples.json").read_text(encoding="utf-8"))
    assert len(m02_orig_all) == 8
    m02_ids = []
    m02_extra_count = 0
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
            m02_extra_count += 1

    assert len(set(m02_ids)) == 8 and m02_extra_count == 1
    v_descriptor.validate(live_descriptor)

    # 5. Negative Draft 2020-12 probes to confirm non-vacuous schema enforcement
    neg_probes = {}
    bad_fixture = dict(expected_m03_all[0], interface_version="0.2.0-experimental.2")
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

    # 6. Check inputs.json duplication nuance on fx06
    fx06_obs = {
        r["fixture_id"]: r["observations"]
        for r in regen_json["m03_fixtures"]
        if r["fixture_id"] in ("fx06-process-tree-jobs-unknown", "fx06-remote-other-writers")
    }
    fx06_identical_obs_raw = {
        fid: (obs[0]["raw"] == obs[1]["raw"]) for fid, obs in fx06_obs.items()
    }

    report = {
        "task_id": "waynewayne893/ai-workflow#5",
        "review_id": "WF5-BR-B2-INTEGRATION-AGY-001",
        "status": "PASS WITH NOTES",
        "validator": {
            "engine": "jsonschema.Draft202012Validator",
            "version": version("jsonschema"),
            "all_three_schemas_checked": True,
        },
        "regeneration": {
            "regenerated_sha256": regen_sha256,
            "candidate_d04_sha256": cand_fixtures_sha256,
            "byte_identical_to_d04": regen_sha256 == cand_fixtures_sha256,
            "descriptor_matches_d02": live_descriptor == cand_desc_json["descriptor"],
        },
        "validated_counts": {
            "original_m03_fixtures": len(m03_ids),
            "m03_observation_envelopes": len(seen_obs_refs),
            "m02_example_envelopes": len(m02_ids),
            "m02_additional_exit_envelopes": m02_extra_count,
            "total_envelopes": len(seen_obs_refs) + len(m02_ids) + m02_extra_count,
            "capability_descriptors": 1,
            "control_decision_observations": control_decision_count,
        },
        "negative_schema_probes": neg_probes,
        "fidelity_observations": {
            "fx06_obs2_duplicates_obs1_raw": fx06_identical_obs_raw,
        },
    }
    (OUT_DIR / "D06-schema-verification.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"SCHEMA_PASS regen_match={regen_sha256 == cand_fixtures_sha256} "
        f"m03_fix={len(m03_ids)} envelopes={len(seen_obs_refs)+len(m02_ids)+m02_extra_count} desc=1"
    )


if __name__ == "__main__":
    main()
