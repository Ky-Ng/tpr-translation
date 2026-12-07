"""Tests for the watcher of slurm/run.sbatch (`bash slurm/run.sbatch watch`).

The watcher runs against stand-ins for squeue, scontrol and sleep, so no test talks to
the real cluster. The squeue stand-in prints a job list prepared by the test; the
scontrol stand-in records every `requeue` it is asked for.
"""

import os
import subprocess
from pathlib import Path

RUN_SBATCH = Path(__file__).resolve().parents[2] / "slurm" / "run.sbatch"

STAND_INS = {
    # One file per check ("poll") of the job list; no file left means no job left.
    "squeue": """
        n=$(cat "$STUB/polls_done" 2>/dev/null || echo 0)
        echo $((n + 1)) > "$STUB/polls_done"
        cat "$STUB/poll_$n" 2>/dev/null
        """,
    "scontrol": """
        if [[ $1 == requeue ]]; then echo "$2" >> "$STUB/requeued"; fi
        """,
    "sleep": "exit 0",
}

TAG = "requeue-on-preempt"


def requeued_by_watcher(tmp_path, polls):
    """Run the watcher over a scripted job list and return the job ids it requeued, in order.

    polls: one string per check, lines of "<job id> <state> <comment>" as squeue prints them.

    >>> requeued_by_watcher(tmp_path, [f"7 PREEMPTED {TAG}"])
    ['7']
    """
    stub = tmp_path / "stub"
    bin_dir = tmp_path / "bin"
    stub.mkdir()
    bin_dir.mkdir()
    for name, body in STAND_INS.items():
        path = bin_dir / name
        path.write_text(f"#!/bin/bash\n{body}\n")
        path.chmod(0o755)
    for n, text in enumerate(polls):
        (stub / f"poll_{n}").write_text(text + "\n")

    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "STUB": str(stub)}
    done = subprocess.run(
        ["bash", str(RUN_SBATCH), "watch"], env=env, capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 0, done.stderr
    assert "watcher exits" in done.stdout
    requeued = stub / "requeued"
    return requeued.read_text().split() if requeued.exists() else []


def test_requeues_a_job_that_ended_as_preempted(tmp_path):
    assert requeued_by_watcher(tmp_path, [f"7 PREEMPTED {TAG}"]) == ["7"]


def test_requeues_every_preempted_job_and_array_task(tmp_path):
    polls = [f"7_0 PREEMPTED {TAG}\n7_1 RUNNING {TAG}\n9 PREEMPTED {TAG}"]
    assert requeued_by_watcher(tmp_path, polls) == ["7_0", "9"]


def test_ignores_jobs_without_the_tag(tmp_path):
    polls = [f"7 PREEMPTED (null)\n8 RUNNING {TAG}"]
    assert requeued_by_watcher(tmp_path, polls) == []


def test_never_requeues_a_job_that_is_running_or_waiting(tmp_path):
    # In particular a job running on nlp is not moved to nlp_hiprio.
    states = ["RUNNING", "PENDING", "CONFIGURING", "SUSPENDED", "COMPLETING"]
    polls = ["\n".join(f"{n} {state} {TAG}" for n, state in enumerate(states))] * 3
    assert requeued_by_watcher(tmp_path, polls) == []


def test_keeps_watching_until_no_tagged_job_is_left(tmp_path):
    polls = [f"7 RUNNING {TAG}", f"7 RUNNING {TAG}", f"7 PREEMPTED {TAG}", f"7 PENDING {TAG}"]
    assert requeued_by_watcher(tmp_path, polls) == ["7"]
