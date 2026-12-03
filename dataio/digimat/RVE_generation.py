# command to run this script from python is
# for lab pc:
# import os
# os.chdir(r"C:\MSC.Software\Digimat\working")
# exec(open('automatic_coupon_generation.py').read())

# for office pc:
# import os
# os.chdir(r"C:\MSC.Software\Digimat2018\Digimat\working")
# exec(open('automatic_coupon_generation.py').read())

"""
Generate Digimat-FE RVEs in batches, with a watchdog around every Digimat run.

Digimat can get stuck in two ways:
1. The matrix phase is not continuous. Digimat only writes
   "Generation of matrix phase failed" to its output and then carries on meshing
   a geometry that is useless.
2. Meshing hangs (sometimes for 10-12 hours).

The watchdog runs one job at a time (only one licence), reads Digimat's output
while it runs, and stops the job as soon as one of these happens:
- a failure line appears in the output (see FAIL_PATTERNS),
- nothing has happened for `stall_s` seconds (no new output and no file in the
  working folder has changed),
- the job has run longer than `hard_limit_s` seconds.

A stopped or failed job is retried with a new random seed, up to `max_attempts`
times. Every attempt is written to `rve_attempts.csv` in `log_path` (and one row
per job to `rve_summary.csv` at the end of the batch); jobs already
marked "ok" there are skipped, so a batch can be restarted after a crash.

Each attempt's Digimat output is saved to
`<output_path>\\logs\\output-<job>-attempt<N>.txt`, with a timestamp on each line,
so you can see afterwards how long Digimat normally goes quiet during meshing
(the `longest_quiet_s` column in the CSV) and tune `stall_s`.
"""

import csv
import datetime
import math
import os
import queue
import re
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from random import randint

import tqdm
from loguru import logger

# adjust this
# pc="lab"
pc = "office"

digimat_path = r"C:\MSC.Software\Digimat\2025.1\DigimatFE\exec\DigimatFE.bat"

# Lines in Digimat's output that mean the RVE is no good. The job is stopped as
# soon as one appears (Digimat would otherwise go on to mesh it).
FAIL_PATTERNS: dict[str, str] = {
    "Generation of matrix phase failed": "matrix_failed",
    # Generation finished with warnings but no matrix error. Seen on runs that were
    # later deleted by hand; remove this entry to keep such runs instead.
    "DIGIMATFE ANALYSIS TERMINATED WITH WARNINGS": "generation_warnings",
}
SUCCESS_PATTERN = "DIGIMATFE ANALYSIS COMPLETED"

# Default watchdog limits (seconds). All can be changed per call.
DEFAULT_STALL_S = 30 * 60
DEFAULT_HARD_LIMIT_S = 4 * 60 * 60
DEFAULT_MAX_ATTEMPTS = 5
POLL_S = 5
LICENCE_RELEASE_WAIT_S = 15

MANIFEST_NAME = "rve_attempts.csv"
MANIFEST_FIELDS = [
    "finished_at",
    "job",
    "attempt",
    "seed",
    "status",
    "reason",
    "duration_s",
    "longest_quiet_s",
    "output_log",
]

_SEED_LINE = re.compile(r"^random_seed\s*=.*$", re.MULTILINE)
_SEED_LINE_START = re.compile(r"random_seed\s*=")
_SEED_TYPE_LINE_START = re.compile(r"random_seed_type\s*=")


def _fill_template(template_daf_lines: list[str], name: str) -> list[str]:
    """Copy of the template lines with the analysis name set and a new random seed.

    Replaces whatever seed the template has (not only "random_seed = 1"), and sets
    random_seed_type to custom. With "automatic", Digimat stores one seed in the
    .daf and reuses it, so every sample would otherwise be the same RVE.
    """
    out: list[str] = []
    found_seed = False
    for line in template_daf_lines:
        if line == "name = Template\n":
            line = f"name = {name}\n"
        elif _SEED_TYPE_LINE_START.match(line):
            line = "random_seed_type = custom\n"
        elif _SEED_LINE_START.match(line):
            line = f"random_seed = {randint(1**10, 9**10)}\n"
            found_seed = True
        out.append(line)
    if not found_seed:
        raise ValueError(
            "Template has no 'random_seed =' line, so every sample would get the "
            "same RVE. Add one (e.g. 'random_seed = 1' with "
            "'random_seed_type = custom') to the template."
        )
    return out


def generate_daf(
    new_daf_name: str,
    num_samples: int,
    template_directory: str,
    output_dir: str,
    template_file_name: str = "Template",
):

    with open(f"{template_directory}/{template_file_name}.daf", "r") as in_file:
        template_daf_lines = in_file.readlines()

    fill_len = int(math.log10(num_samples)) + 1
    for i in range(num_samples):
        state_number = str(i).zfill(fill_len)
        name = f"{new_daf_name}_{state_number}"
        with open(f"{output_dir}/{name}.daf", "w") as out_file:
            out_file.writelines(_fill_template(template_daf_lines, name))


def generate_single_daf(
    new_daf_name: str,
    template_directory: str,
    output_dir: str,
    template_file_name: str = "Template",
):
    print(new_daf_name)
    with open(f"{template_directory}/{template_file_name}.daf", "r") as in_file:
        template_daf_lines = in_file.readlines()
    name = new_daf_name
    with open(f"{output_dir}/{name}.daf", "w") as out_file:
        out_file.writelines(_fill_template(template_daf_lines, name))


# ---------------------------------------------------------------------------
# Watchdog
# ---------------------------------------------------------------------------


@dataclass
class AttemptResult:
    status: str  # "ok" or "failed"
    reason: str  # completed, matrix_failed, generation_warnings, stalled, hard_limit, ...
    duration_s: float
    longest_quiet_s: float
    output_log: Path


def _read_seed(daf_path: Path) -> str:
    match = _SEED_LINE.search(daf_path.read_text())
    return match.group(0).split("=", 1)[1].strip() if match else ""


def _set_new_seed(daf_path: Path) -> str:
    """Replace the random_seed line in the .daf file with a new random seed."""
    text = daf_path.read_text()
    seed = str(randint(1**10, 9**10))
    new_text, count = _SEED_LINE.subn(f"random_seed = {seed}", text, count=1)
    if count == 0:
        raise ValueError(f"No 'random_seed =' line found in {daf_path}")
    daf_path.write_text(new_text)
    return seed


def _install_root(exe: str) -> Path:
    """C:\\MSC.Software\\Digimat\\2025.1 for ...\\2025.1\\DigimatFE\\exec\\DigimatFE.bat"""
    parents = Path(exe).parents
    return parents[2] if len(parents) > 2 else parents[0]


def _leftover_pids(install_root: Path, started_after: datetime.datetime) -> list[int]:
    """Processes run from the Digimat install folder that started during this attempt.

    Matches on the last two folder names (e.g. "\\Digimat\\2025.1\\") rather than the
    full path, because Digimat may report its path in the short Windows form
    (C:\\MSC~1.SOF\\Digimat\\2025.1\\...) instead of C:\\MSC.Software\\Digimat\\2025.1\\...
    """
    since = started_after.strftime("%Y-%m-%dT%H:%M:%S")
    tail = f"\\{install_root.parent.name}\\{install_root.name}\\".replace("'", "''")
    script = (
        "Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -like "
        f"'*{tail}*' -and $_.CreationDate -ge [datetime]'{since}' }} | "
        "ForEach-Object { $_.ProcessId }"
    )
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        capture_output=True,
        text=True,
    ).stdout
    return [int(p) for p in out.split() if p.isdigit()]


def _kill_digimat(
    proc: subprocess.Popen, install_root: Path, started_after: datetime.datetime
):
    """Stop the job's whole process tree, plus any Digimat process it left behind,
    so the licence is free for the next job."""
    subprocess.run(
        ["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True
    )
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        logger.warning(f"Digimat process {proc.pid} did not exit after taskkill")

    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        pids = _leftover_pids(install_root, started_after)
        if not pids:
            return
        logger.warning(f"Stopping leftover Digimat processes: {pids}")
        for pid in pids:
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True
            )
        time.sleep(2)
    logger.error(
        "Digimat processes are still running after being killed; "
        "the next job may not get the licence"
    )


def _newest_mtime(folder: Path) -> float:
    newest = 0.0
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if entry.is_file():
                    newest = max(newest, entry.stat().st_mtime)
    except OSError:
        pass
    return newest


def _check_fail(text: str) -> str | None:
    for pattern, reason in FAIL_PATTERNS.items():
        if pattern in text:
            return reason
    return None


def run_with_watchdog(
    daf_path: Path,
    output_path: Path,
    output_log: Path,
    stall_s: float = DEFAULT_STALL_S,
    hard_limit_s: float = DEFAULT_HARD_LIMIT_S,
    exe: str = digimat_path,
) -> AttemptResult:
    """Run Digimat once on one .daf file and watch it. Returns how it ended."""
    job = daf_path.stem
    inp_file = output_path / f"{job}.inp"
    gen_log = output_path / f"DefaultJobName_{job}.log"

    # Remove results of an earlier attempt so they can't be mistaken for this one's.
    for stale in (inp_file, gen_log):
        if stale.exists():
            stale.unlink()

    command = [
        str(exe),
        "-runFEWorkflow",
        f"input={daf_path}",
        f"workingDir={output_path}",
    ]

    started_at = datetime.datetime.now() - datetime.timedelta(seconds=2)
    start = time.monotonic()
    last_activity = start
    last_dir_mtime = _newest_mtime(output_path)
    last_gen_log_mtime = 0.0
    longest_quiet = 0.0
    seen_success = False
    fail_reason: str | None = None

    lines: queue.Queue[str | None] = queue.Queue()

    try:
        proc = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        )
    except OSError as exc:
        output_log.write_text(f"FAILED TO START DIGIMAT: {exc}\n")
        return AttemptResult("failed", "could_not_start", 0.0, 0.0, output_log)

    def _reader():
        assert proc.stdout is not None
        for line in proc.stdout:
            lines.put(line)
        lines.put(None)

    threading.Thread(target=_reader, daemon=True).start()

    stopped_reason: str | None = None
    output_done = False
    with open(output_log, "w", encoding="utf-8") as log:
        while True:
            # 1. Read whatever Digimat has printed.
            got_output = False
            while True:
                try:
                    line = lines.get(timeout=POLL_S if not got_output else 0)
                except queue.Empty:
                    break
                if line is None:
                    output_done = True
                    break
                got_output = True
                log.write(f"[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] {line}")
                if SUCCESS_PATTERN in line:
                    seen_success = True
                fail_reason = fail_reason or _check_fail(line)
            log.flush()

            now = time.monotonic()

            # 2. Activity: new output, or any file in the working folder changed.
            dir_mtime = _newest_mtime(output_path)
            if got_output or dir_mtime > last_dir_mtime:
                longest_quiet = max(longest_quiet, now - last_activity)
                last_activity = now
                last_dir_mtime = max(last_dir_mtime, dir_mtime)

            # 3. The generation log is written directly (not through stdout), so
            #    check it too in case stdout is buffered.
            if gen_log.exists():
                mtime = gen_log.stat().st_mtime
                if mtime != last_gen_log_mtime:
                    last_gen_log_mtime = mtime
                    text = gen_log.read_text(encoding="utf-8", errors="replace")
                    seen_success = seen_success or SUCCESS_PATTERN in text
                    fail_reason = fail_reason or _check_fail(text)

            # 4. Decide.
            if output_done and proc.poll() is not None:
                break
            if fail_reason:
                stopped_reason = fail_reason
            elif now - last_activity > stall_s:
                stopped_reason = "stalled"
            elif now - start > hard_limit_s:
                stopped_reason = "hard_limit"

            if stopped_reason:
                log.write(
                    f"\n[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] "
                    f"WATCHDOG: stopping Digimat ({stopped_reason})\n"
                )
                log.flush()
                _kill_digimat(proc, _install_root(exe), started_at)
                break

    duration = time.monotonic() - start
    longest_quiet = max(longest_quiet, time.monotonic() - last_activity)

    if stopped_reason:
        return AttemptResult("failed", stopped_reason, duration, longest_quiet, output_log)
    if fail_reason:
        return AttemptResult("failed", fail_reason, duration, longest_quiet, output_log)
    if not seen_success:
        return AttemptResult("failed", "no_completed_line", duration, longest_quiet, output_log)
    if not inp_file.exists():
        return AttemptResult("failed", "no_inp_file", duration, longest_quiet, output_log)
    return AttemptResult("ok", "completed", duration, longest_quiet, output_log)


def _jobs_already_done(manifest: Path, output_path: Path) -> set[str]:
    done: set[str] = set()
    if not manifest.exists():
        return done
    with open(manifest, newline="") as f:
        for row in csv.DictReader(f):
            if row["status"] == "ok" and (output_path / f"{row['job']}.inp").exists():
                done.add(row["job"])
    return done


def _append_manifest(manifest: Path, row: dict):
    new_file = not manifest.exists()
    with open(manifest, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow(row)


def run_job(
    daf_path: Path,
    output_path: Path,
    manifest: Path,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    stall_s: float = DEFAULT_STALL_S,
    hard_limit_s: float = DEFAULT_HARD_LIMIT_S,
    exe: str = digimat_path,
) -> bool:
    """Run one .daf job, retrying with a new seed until it works or attempts run out.
    Returns True if the job produced a good RVE."""
    job = daf_path.stem
    logs_dir = output_path / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    for attempt in range(1, max_attempts + 1):
        seed = _read_seed(daf_path) if attempt == 1 else _set_new_seed(daf_path)
        output_log = logs_dir / f"output-{job}-attempt{attempt}.txt"
        logger.info(f"{job}: attempt {attempt}/{max_attempts} (seed {seed})")

        result = run_with_watchdog(
            daf_path, output_path, output_log, stall_s, hard_limit_s, exe
        )

        _append_manifest(
            manifest,
            {
                "finished_at": datetime.datetime.now().isoformat(timespec="seconds"),
                "job": job,
                "attempt": attempt,
                "seed": seed,
                "status": result.status,
                "reason": result.reason,
                "duration_s": round(result.duration_s),
                "longest_quiet_s": round(result.longest_quiet_s),
                "output_log": str(output_log),
            },
        )

        if result.status == "ok":
            logger.success(
                f"{job}: done in {result.duration_s / 60:.1f} min (attempt {attempt})"
            )
            return True

        logger.warning(
            f"{job}: attempt {attempt} failed ({result.reason}) "
            f"after {result.duration_s / 60:.1f} min"
        )
        # Give the licence server a moment before the next run.
        time.sleep(LICENCE_RELEASE_WAIT_S)

    logger.error(f"{job}: gave up after {max_attempts} attempts")
    return False


SUMMARY_NAME = "rve_summary.csv"
SUMMARY_FIELDS = [
    "job",
    "final_status",
    "attempts",
    "failures_by_reason",
    "total_time_min",
    "successful_seed",
    "longest_quiet_s",
]


def write_summary(manifest: Path, summary: Path | None = None) -> Path:
    """Write one row per job from rve_attempts.csv (all runs, including resumed ones).

    final_status is "ok" if any attempt succeeded, otherwise "gave_up".
    longest_quiet_s is the longest quiet stretch over all of the job's attempts.
    """
    summary = summary or manifest.with_name(SUMMARY_NAME)
    jobs: dict[str, list[dict]] = {}
    with open(manifest, newline="") as f:
        for row in csv.DictReader(f):
            jobs.setdefault(row["job"], []).append(row)

    with open(summary, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=SUMMARY_FIELDS)
        writer.writeheader()
        for job in sorted(jobs):
            rows = jobs[job]
            ok_rows = [r for r in rows if r["status"] == "ok"]
            failures: dict[str, int] = {}
            for r in rows:
                if r["status"] != "ok":
                    failures[r["reason"]] = failures.get(r["reason"], 0) + 1
            writer.writerow(
                {
                    "job": job,
                    "final_status": "ok" if ok_rows else "gave_up",
                    "attempts": len(rows),
                    "failures_by_reason": "; ".join(
                        f"{reason}: {n}" for reason, n in sorted(failures.items())
                    ),
                    "total_time_min": round(
                        sum(float(r["duration_s"] or 0) for r in rows) / 60, 1
                    ),
                    "successful_seed": ok_rows[-1]["seed"] if ok_rows else "",
                    "longest_quiet_s": max(
                        int(float(r["longest_quiet_s"] or 0)) for r in rows
                    ),
                }
            )
    return summary


def create_rve(daf_file_path: str, daf_name: str, output_path: str, log_path: str):
    """Run a single .daf file (with the watchdog and retries)."""
    out_dir = Path(output_path)
    run_job(
        Path(daf_file_path) / f"{daf_name}.daf",
        out_dir,
        Path(log_path) / MANIFEST_NAME if log_path else out_dir / MANIFEST_NAME,
    )


def batched_run(
    daf_file_path: str,
    output_path: str,
    log_path: str,
    timeout_s: float | None = None,
    stall_s: float = DEFAULT_STALL_S,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    exe: str = digimat_path,
):
    """Run every .daf file in `daf_file_path`, one at a time, with the watchdog.

    Args:
        daf_file_path: folder with the .daf files.
        output_path: Digimat working folder (results go here, logs in `logs\\`).
        log_path: folder for `rve_attempts.csv` (one row per attempt) and
            `rve_summary.csv` (one row per job, rewritten at the end of each batch).
        timeout_s: hard limit per attempt in seconds (default 4 h).
        stall_s: stop an attempt after this long with no activity (default 30 min).
        max_attempts: tries per .daf file, each with a new seed (default 5).
    """
    daf_dir = Path(daf_file_path)
    out_dir = Path(output_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = Path(log_path) / MANIFEST_NAME if log_path else out_dir / MANIFEST_NAME
    hard_limit_s = timeout_s if timeout_s is not None else DEFAULT_HARD_LIMIT_S

    daf_files = sorted(daf_dir.glob("*.daf"))
    done = _jobs_already_done(manifest, out_dir)
    if done:
        logger.info(f"Skipping {len(done)} job(s) already done: {sorted(done)}")

    succeeded, failed = [], []
    for daf_path in tqdm.tqdm(daf_files, desc="Processing RVE Generation"):
        if daf_path.stem in done:
            continue
        ok = run_job(
            daf_path, out_dir, manifest, max_attempts, stall_s, hard_limit_s, exe
        )
        (succeeded if ok else failed).append(daf_path.stem)

    logger.info(
        f"Batch finished: {len(succeeded)} ok, {len(failed)} gave up"
        + (f" ({failed})" if failed else "")
    )
    if manifest.exists():
        logger.info(f"Per-job summary written to {write_summary(manifest)}")
    return succeeded, failed


if __name__ == "__main__":
    generate_daf(
        template_file_name="Template",
        new_daf_name="test",
        num_samples=5,
        template_directory=r"C:\Users\harryhz\Documents\digimat_scripts\digimat\Template",
        output_dir=r"C:\Users\harryhz\Documents\digimat_scripts\digimat\Template\test",
    )

    batched_run(
        daf_file_path=r"C:\Users\harryhz\Documents\digimat_scripts\digimat\Template\test",
        output_path=r"D:\digimat_test",
        log_path=r"D:\digimat_test",
        timeout_s=4 * 60 * 60,
    )
