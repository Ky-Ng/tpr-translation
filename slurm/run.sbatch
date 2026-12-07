#!/bin/bash
# The one GPU launcher: nlp_hiprio when the job can start there, otherwise nlp
# (preemptable), and back into the queue for both whenever nlp preempts it.
#
#   sbatch slurm/run.sbatch <script.py> [args]                  # hiprio first, nlp as fallback
#   sbatch --partition=nlp_hiprio slurm/run.sbatch <script.py>  # hiprio only (never preempted)
#   sbatch --partition=nlp slurm/run.sbatch <script.py>         # preemptable only
#   sbatch --array=0-3 slurm/run.sbatch <script.py>             # array; script reads SLURM_ARRAY_TASK_ID
#   nohup bash slurm/run.sbatch watch > slurm/logs/watch.log 2>&1 &   # safety net, see "Watcher" below
#
# Submit from the repository root. Any #SBATCH line below can be overridden on the
# sbatch command line (--time, --mem, --gres=gpu:2, --job-name, ...).
#
# What "hiprio first" means here: both partitions are the same nine nodes. Slurm tries
# nlp_hiprio first, so a job lands on nlp only while nlp_hiprio refuses it, which in
# practice is the limit of 8 GPUs per user on nlp_hiprio. A job running on nlp is never
# moved; it becomes eligible for nlp_hiprio again only when it is preempted and requeued.
#
# What a requeue means: the job goes back to PENDING under the same job ID and this
# file runs again from the top with the same arguments. Nothing here saves or restores
# state. <script.py> has to write its progress as it goes and pick it up when started
# again (SLURM_RESTART_COUNT is 1, 2, ... on a restart). Preemption gives 10 seconds of
# notice (SIGTERM), so resume from what was already on disk, not from a save at exit.
#
#SBATCH --account=robinjia_875
#SBATCH --partition=nlp_hiprio,nlp
#SBATCH --requeue
#SBATCH --comment=requeue-on-preempt
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=40G
#SBATCH --gres=gpu:1
#SBATCH --time=2-00:00:00
#SBATCH --output=slurm/logs/%x-%j.out
#SBATCH --open-mode=append

TAG=requeue-on-preempt      # same text as --comment above; how the watcher finds these jobs

log() { echo "[run.sbatch $(date '+%F %T')] $*"; }

# ---- Watcher -----------------------------------------------------------------------
# A job normally requeues itself (below). The watcher covers the case where it could
# not, for example because the 10 seconds ran out: once a minute it requeues any tagged
# job of yours that ended as PREEMPTED. Slurm forgets a finished job after 5 minutes
# (MinJobAge), so the watcher has to be running when the preemption happens. Start it
# after submitting; it exits by itself when no tagged job is left. It never touches a
# running job: a job that started on nlp stays there until it finishes or is preempted.
if [[ ${1:-} == watch ]]; then
    log "watching jobs tagged '$TAG'"
    while true; do
        tagged=$(squeue --me --noheader --format='%i %T %k' \
                        --states=PENDING,CONFIGURING,RUNNING,SUSPENDED,COMPLETING,PREEMPTED \
                 | grep " $TAG\$")
        if [[ -z $tagged ]]; then
            log "no job tagged '$TAG' is left; watcher exits"
            exit 0
        fi
        while read -r job_id state _; do
            if [[ $state == PREEMPTED ]]; then
                if scontrol requeue "$job_id"; then log "requeued $job_id (it ended as PREEMPTED)"
                else log "could not requeue $job_id"; fi
            fi
        done <<< "$tagged"
        sleep 60
    done
fi

# ---- Job ---------------------------------------------------------------------------
module purge
export PATH="$HOME/.local/bin:$PATH"          # uv
export HF_HOME=/scratch1/$USER/hf_cache       # model weights: large, re-downloadable, not backed up
export TMPDIR=/scratch1/$USER/tmp
export SRUN_CPUS_PER_TASK=$SLURM_CPUS_PER_TASK
mkdir -p "$HF_HOME" "$TMPDIR"

cd "$SLURM_SUBMIT_DIR" || exit 1
log "job $SLURM_JOB_ID  partition $SLURM_JOB_PARTITION  host $(hostname)  restarts ${SLURM_RESTART_COUNT:-0}  command: $*"

# Requeue this job if Slurm is preempting it. Two signs count as preemption:
#   - the job record has a PreemptTime, or
#   - this shell got SIGTERM while the job is still RUNNING. `scancel` and the time
#     limit change the state first (CANCELLED, TIMEOUT), so they do not requeue.
got_sigterm=0
requeued=0
requeue_if_preempted() {
    [[ $requeued == 1 ]] && return
    local record
    record=$(scontrol show job "$SLURM_JOB_ID" 2>&1)
    if [[ $record == *PreemptTime=* && $record != *PreemptTime=None* ]] ||
       [[ $got_sigterm == 1 && $record == *JobState=RUNNING* ]]; then
        log "preempted on $SLURM_JOB_PARTITION; requeueing for nlp_hiprio,nlp"
        if scontrol requeue "$SLURM_JOB_ID"; then
            requeued=1
            log "requeued"
        else
            log "requeue failed; 'bash slurm/run.sbatch watch' requeues it if it is running"
        fi
    fi
}
trap 'got_sigterm=1; log "SIGTERM in the batch shell"; requeue_if_preempted' TERM

# The script runs as a job step (srun) so that it receives the SIGTERM at the start of
# the 10 seconds, and in the background so that this shell can run its trap meanwhile.
# --no-sync: use the environment as it is. A sync from inside the job could change
# packages while someone is working in the same checkout.
srun uv run --no-sync python "$@" &
script_pid=$!
wait "$script_pid"; status=$?
while kill -0 "$script_pid" 2>/dev/null; do   # a trapped signal interrupts `wait`; wait again
    wait "$script_pid"; status=$?
done
log "script exit status $status"

requeue_if_preempted                          # the script may have been signalled, not this shell
exit "$status"
