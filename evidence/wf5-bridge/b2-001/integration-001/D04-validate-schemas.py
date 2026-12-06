import json
import sys
from importlib.metadata import version
from pathlib import Path

from jsonschema import Draft202012Validator

root, generated_path = map(Path, sys.argv[1:])
base = root / "experiments/wf5-bridge-b2/interfaces"
fixture_schema = json.loads((base / "native-adapter-fixture.schema.json").read_text(encoding="utf-8"))
event_schema = json.loads((base / "native-event-envelope.schema.json").read_text(encoding="utf-8"))
Draft202012Validator.check_schema(fixture_schema)
Draft202012Validator.check_schema(event_schema)
fixtures = Draft202012Validator(fixture_schema)
events = Draft202012Validator(event_schema)
archive = root / "evidence/wf5-bridge/b2-001"
derived = json.loads(generated_path.read_text(encoding="utf-8"))

def pointer(ref):
    path, indices = ref.split("#/", 1)
    value = json.loads((archive / path).read_text(encoding="utf-8"))
    for component in indices.split("/"):
        value = value[int(component)] if isinstance(value, list) else value[component]
    return value

origin_files = list((archive / "m03-001").glob("D0[2-5]-*.json"))
expected = [row for f in origin_files for row in json.loads(f.read_text(encoding="utf-8"))]
checked = []
seen_refs = set()
for row in derived["m03_fixtures"]:
    original = pointer(row["source"])
    fixtures.validate(original)
    assert original["synthetic"] is True
    assert original["fixture_id"] == row["fixture_id"]
    assert original["unknowns"] == row["unknowns"]
    assert original["formal_assertion_refs"] == row["original_assertion_refs"]
    assert original["native_inputs"] == row["original_native_inputs"]
    assert len(row["observations"]) == len(original["observations"])
    for i, obs in enumerate(row["observations"]):
        orig = original["observations"][i]
        assert pointer(obs["source"]) == orig == obs["original"]
        assert orig["kind"] == "SYNTHETIC"
        assert obs["envelope"]["observation"]["kind"] == "SYNTHETIC"
        assert obs["envelope"]["evidence_refs"] == [orig["evidence_ref"]]
        assert orig["evidence_ref"] not in seen_refs
        seen_refs.add(orig["evidence_ref"])
        events.validate(obs["envelope"])
    checked.append(row["fixture_id"])
assert sorted(checked) == sorted(row["fixture_id"] for row in expected) and len(checked) == 16
assert len(seen_refs) == 25
names = []
extra_count = 0
for row in derived["m02_examples"]:
    original = pointer(row["source"])
    assert original["SYNTHETIC"] is True and original["example"] == row["id"]
    assert original["unknown"] == row["unknowns"]
    names.append(original["example"])
    assert row["envelope"]["observation"]["kind"] == "SYNTHETIC"
    events.validate(row["envelope"])
    for extra in row["additional"]:
        assert extra["envelope"]["observation"]["kind"] == "SYNTHETIC"
        events.validate(extra["envelope"])
        extra_count += 1
assert len(set(names)) == 8 and extra_count == 1
print(json.dumps({
    "engine": "jsonschema.Draft202012Validator",
    "version": version("jsonschema"),
    "fixture_schema": fixture_schema["$id"],
    "envelope_schema": event_schema["$id"],
    "original_m03_fixture_ids": checked,
    "m03_observations": len(seen_refs),
    "m02_example_ids": names,
    "additional_m02_observations": extra_count,
    "status": "PASS",
}, indent=2))
