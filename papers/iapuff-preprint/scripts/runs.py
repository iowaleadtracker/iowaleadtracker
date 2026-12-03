"""Run the model for every case the paper's tables and figures use.

Usage::

    python papers/iapuff-preprint/scripts/runs.py OUT_DIR

Writes one map per run to ``OUT_DIR``, from saved weather only (no network):

- ``arch_<case>.html``: the four release cases on archived HRRR weather, at the magazine
  midpoint, with the site's own model options and this checkout's code.
- ``archem_<case>.html``: the same with the Emerson et al. (2020) deposition scheme.
- ``<pull>_<case>.html``: the four cases on the 9 a.m. forecast as the site ran it, from
  the pull at 8:36 a.m. (``c9f8e59``) and the pull at 9:05 a.m. (``182e5e9``), each with
  that commit's own code and saved forecast. Each commit is checked out once as a git
  worktree in ``OUT_DIR/wt_<commit>``, so the clone needs those commits
  (``git fetch --depth=200 origin main`` in a shallow clone).

``measure.py`` and ``figures.py`` read these maps.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCENARIO = ROOT / "scenarios/iowa-aap-lead-azide"
RUN_FORECAST = SCENARIO / "postmortem/scripts/run_forecast_case.py"
CASES = ("low", "mid", "high", "permit")
PULLS = {"0836": "c9f8e59", "0905": "182e5e9"}
ENV = {**os.environ, "PUFF_MET_CACHE_ONLY": "1"}


def archived_command(case: str, out: Path, deposition: str = "zhang") -> list[str]:
    """Return the site build's own archived-weather command for ``case``, writing to ``out``.

    The command is ``make_map_picker.archived_runs``'s for the 9 a.m. blast, so it carries
    every option the site's archived map has, including the saved HYSPLIT run.
    """
    sys.path[:0] = [str(ROOT), str(SCENARIO)]
    import make_map_picker as m  # noqa: PLC0415 - the site build's own settings

    run = next(r for r in m.archived_runs(sys.executable) if r.which == f"archived {case} 09:00")
    cmd = list(run.cmd)
    cmd[cmd.index("-o") + 1] = str(out)
    return [*cmd, "--deposition", deposition]


def worktree(out_dir: Path, commit: str) -> Path:
    """Return a checkout of ``commit`` under ``out_dir``, adding it if it is missing."""
    path = out_dir / f"wt_{commit}"
    if not path.exists():
        subprocess.run(  # noqa: S603
            ["git", "-C", str(ROOT), "worktree", "add", "--detach", str(path), commit],  # noqa: S607
            check=True,
        )
    return path


def main(out_dir: Path) -> None:
    """Start every run in parallel and wait for all of them."""
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs: list[tuple[str, list[str], Path]] = []
    for case in CASES:
        for tag, deposition in (("arch", "zhang"), ("archem", "emerson")):
            out = out_dir / f"{tag}_{case}.html"
            jobs.append((f"{tag}_{case}", archived_command(case, out, deposition), ROOT))
    for pull, commit in PULLS.items():
        tree = worktree(out_dir, commit)
        for case in CASES:
            out = out_dir / f"{pull}_{case}.html"
            cmd = [sys.executable, str(RUN_FORECAST), str(tree), case, str(out)]
            jobs.append((f"{pull}_{case}", cmd, ROOT))
    procs = []
    for name, cmd, cwd in jobs:
        log = (out_dir / f"{name}.log").open("w")
        procs.append((name, subprocess.Popen(cmd, cwd=cwd, env=ENV, stdout=log, stderr=log)))  # noqa: S603
    failed = [name for name, p in procs if p.wait() != 0]
    if failed:
        raise SystemExit(f"runs failed (see their .log files): {', '.join(failed)}")
    print(f"{len(procs)} runs in {out_dir}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]).resolve())
