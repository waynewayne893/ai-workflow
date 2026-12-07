"""Semantic companion verifier for REVIEW-003 behaviors on FIX05 (EXECUTOR SELF-TEST).

Executes the 5 compatible scenarios imported directly from unmodified REVIEW-003
verify_same_core.py alongside explicit pre- vs post-admission ValueError recovery controls,
showing why raw verify_same_core.py's old NONSTORAGE-EXCEPTION post-admission assertion
(`unconfirmed == 0`) was invalidated when closing REVIEW004-F01.
"""

from dataclasses import replace
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


def main():
    review003_script = Path(sys.argv[1]).resolve()
    proto_dir = Path(sys.argv[2]).resolve()
    sys.path.insert(0, str(proto_dir))

    import importlib.util
    spec = importlib.util.spec_from_file_location("review003_orig", str(review003_script))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    from atomic_state import Event, Denied
    out = []
    for fn in (
        mod.acquired_before_release,
        lambda p: mod.controls(p, True),
        lambda p: mod.controls(p, False),
        mod.p01,
        mod.p02_ordering,
    ):
        with TemporaryDirectory(prefix="rev003-sem-") as td:
            out.append(fn(Path(td) / "state.db"))

    # 6a) Exact setup of old nonstorage_exception (admitted contradictory FAILED event raising ValueError):
    # Under FIX05, this acquired/admitted contradictory event MUST stay protected in _unconfirmed_evidence!
    with TemporaryDirectory(prefix="rev003-sem-post-") as td:
        state, fake, core, grant, run, _ = mod.setup(Path(td) / "state.db")
        event = Event(grant, run, "error-propagation", 2, "FAILED")
        with patch.object(state, "_event", side_effect=ValueError("synthetic unexpected callback error")):
            evidence = mod.result(lambda: core.record_event(event))
        after = mod.snapshot(state, fake, core, grant)
        assert evidence["status"] == "ValueError" and after["unconfirmed"] == 1
        rel_blocked = mod.result(lambda: core.release(grant, "must-fail-unresolved"))
        assert rel_blocked["status"] == "Denied" and "needs reconciliation" in rel_blocked["detail"]
        retry_res = core.record_event(event)
        assert retry_res == "CONFLICT"
        final_post = mod.snapshot(state, fake, core, grant)
        assert final_post["unconfirmed"] == 0 and final_post["blocked"] == 1
        out.append({
            "id": "NONSTORAGE-EXCEPTION-POST-ADMISSION-FIX05",
            "evidence": evidence,
            "after_failure": after,
            "release_while_unresolved": rel_blocked,
            "exact_retry_result": retry_res,
            "final": final_post,
            "self_test": "EXECUTOR_SELF_TEST",
        })

    # 6b) Pre-acquisition ValueError (before FakeStarter returns observation): cleans up & permits valid release.
    with TemporaryDirectory(prefix="rev003-sem-pre-") as td:
        state, fake, core, grant, _, _ = mod.setup(Path(td) / "state.db")
        with patch.object(fake, "observe", side_effect=ValueError("pre-acquisition fake error")):
            pre_ev = mod.result(lambda: core.reconcile_external(grant))
        after_pre = mod.snapshot(state, fake, core, grant)
        assert pre_ev["status"] == "ValueError" and after_pre["unconfirmed"] == 0
        rel_ok = mod.result(lambda: core.release(grant, "valid-before-acquisition-release"))
        assert rel_ok["status"] == "RETURNED"
        final_pre = mod.snapshot(state, fake, core, grant)
        assert final_pre["owner"] == "RELEASED"
        out.append({
            "id": "NONSTORAGE-EXCEPTION-BEFORE-ACQUISITION-FIX05",
            "evidence": pre_ev,
            "after_failure": after_pre,
            "release": rel_ok,
            "final": final_pre,
            "self_test": "EXECUTOR_SELF_TEST",
        })

    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
