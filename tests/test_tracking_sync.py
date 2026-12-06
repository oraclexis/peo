"""Maintenance script scripts/tracking/sync_specs_to_backlog.py (not shipped in src/peo)."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sync", ROOT / "scripts/tracking/sync_specs_to_backlog.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


def test_clean_redacts_and_truncates():
    out = sync.clean("[P] [US1] see /Users/x/a and https://h.example 10.0.0.1 " + "y" * 200)
    assert "<redacted>" in out and "/Users/" not in out and "10.0.0.1" not in out
    assert len(out) <= sync.TITLE_MAX


def test_existing_survives_dashes_in_title_and_folded_scalars(tmp_path):
    (tmp_path / "backlog/tasks").mkdir(parents=True)
    (tmp_path / "backlog/tasks/t.md").write_text(
        "---\nid: TASK-7\ntitle: >-\n  T039 ignore (`---`)\nstatus: Done\nlabels:\n  - 012-x\n---\n\nbody\n"
    )
    assert sync.existing(tmp_path) == {("012-x", "T039"): ("TASK-7", "Done")}
