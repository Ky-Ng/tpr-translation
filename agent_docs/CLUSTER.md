# Cluster and environment

Moved out of CLAUDE.md; CLAUDE.md links here.

## Environment
- USC CARC SLURM cluster (Discovery / Endeavour).
- Package manager: uv (not conda, not pip directly). Python managed by uv, pinned in
  `pyproject.toml` (>= 3.11). Virtual env at `.venv/` (managed by uv).

## Cluster facts
| Item | Value |
|---|---|
| Partitions | `nlp_hiprio` (high priority, no preemption), `nlp` (preemptable, `PreemptMode=CANCEL`) |
| Account | `robinjia_875` |
| GPUs | about 60 A6000s, 4 A100s |
| Default resources per job | 8 CPUs, 1 GPU, 40 GB RAM |
| Max walltime | typically 2 days in the templates |

## How to run things
```bash
uv sync                                                          # install dependencies
uv run python experiments/<experiment>/run.py                    # run locally
uv run pytest                                                    # run tests
sbatch slurm/run.sbatch <script.py> [args]                       # nlp_hiprio first, nlp as fallback
sbatch --partition=nlp_hiprio slurm/run.sbatch <script.py>       # high priority only
sbatch --partition=nlp slurm/run.sbatch <script.py>              # preemptable only
sbatch --array=0-2 slurm/run.sbatch <script.py>                  # array job
nohup bash slurm/run.sbatch watch > slurm/logs/watch.log 2>&1 &  # requeue safety net
```
`slurm/run.sbatch` is the one GPU launcher; its header explains each line above. Any
`#SBATCH` setting can be overridden on the `sbatch` command line. Logs go to
`slurm/logs/` (ignored by git).

Array jobs set `SLURM_ARRAY_TASK_ID`; scripts read it with
`os.environ.get("SLURM_ARRAY_TASK_ID")`.

## Preemption and requeue
- A job lands on `nlp` only while `nlp_hiprio` refuses it. Both partitions are the same
  nodes, so in practice that is the limit of 8 GPUs per user on `nlp_hiprio` (`nlp`: 60).
- `nlp` cancels a preempted job (`PreemptMode=CANCEL`) after SIGTERM and 10 seconds
  (`GraceTime=10`). `--requeue` alone does not bring it back, and `--signal=...@120` is
  not sent on preemption.
- `run.sbatch` therefore calls `scontrol requeue` on itself when preempted. The job
  returns to PENDING for `nlp_hiprio,nlp` under the same job ID and the same command
  runs again (`SLURM_RESTART_COUNT` counts the restarts). The script must resume from
  what it already wrote; do not count on saving at exit within 10 seconds.
- `bash slurm/run.sbatch watch` requeues jobs that ended as PREEMPTED without requeueing
  themselves. It must be running when the preemption happens (Slurm forgets a finished
  job after 5 minutes) and exits when no job from `run.sbatch` is left.
- A job running on `nlp` is never moved to `nlp_hiprio`. It becomes eligible for both
  partitions again only when it is preempted and requeued.
- `scancel` and the time limit do not requeue.

## Running on a Mac
If `which sbatch` finds nothing, you are probably on a Mac. Use CPU or MPS, whichever is
faster, and run jobs in parallel while watching system RAM and storage.
