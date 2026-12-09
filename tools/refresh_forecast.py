"""Download fresh weather forecasts for the Iowa scenario and rebuild everything from them.

Steps:

1. Move ``met_cache/map_met_all.json`` into ``met_cache_retrieved_<UTC time>/`` (git-ignored).
   The folder name gives the time when that copy was downloaded.
2. Fetch the maps' finer weather grid (``sky_grid.py --fetch``, display only). Then run
   ``make_map_picker.py --build``. It downloads new forecasts into ``met_cache/`` and
   rebuilds all the maps and the page.
3. If the new forecasts hold the same numbers as the old ones (only the download times
   are different), put the old files back. Then exit with status 3: there is nothing to
   publish.
4. Otherwise, regenerate the golden regression data (``tests/data/``) from the new file.

The script does not commit, deploy or publish. Run it by hand
(``python tools/refresh_forecast.py``), or let ``.github/workflows/refresh-forecast.yml``
run it and open a pull request.

With ``--staged``, it does the same for the staged Wednesday-Friday maps
(``scenarios/iowa-aap-lead-azide/staged.py``). These maps have their own saved file
(``met_cache/staged_forecasts.json``). It rebuilds only those maps
(``staged.py --build``), and it makes no golden data. The first run, before that file
exists, downloads it. The ``refresh-staged.yml`` workflow runs it every 6 hours through
Friday, Nov. 27. That workflow also runs when you start it by hand.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "scenarios" / "iowa-aap-lead-azide"
CACHE = SCENARIO / "met_cache" / "map_met_all.json"
STAGED_CACHE = SCENARIO / "met_cache" / "staged_forecasts.json"
# the finer weather grid shown on the maps only (sky_grid.py); fetched with the forecasts
SKY_CACHE = SCENARIO / "met_cache" / "sky_grid.json"
UNCHANGED = 3


def fetched(data: dict[str, Any]) -> list[dt.datetime]:
    """Return the download times recorded in a forecast cache."""
    return [dt.datetime.fromisoformat(v) for v in (data.get("__fetched__") or {}).values()]


def forecasts(data: dict[str, Any]) -> dict[str, Any]:
    """Return the cached responses without their download times or recorded failures."""
    return {k: v for k, v in data.items() if k not in ("__fetched__", "__failed__")}


def archive_name(data: dict[str, Any]) -> str:
    """Name the archive folder for the oldest download in ``data`` (UTC)."""
    stamps = fetched(data)
    when = min(stamps) if stamps else dt.datetime.now(dt.timezone.utc)
    return f"met_cache_retrieved_{when.astimezone(dt.timezone.utc):%Y%m%dT%H%M}"


def run(args: list[str], cwd: Path, env: dict[str, str] | None = None) -> None:
    """Run a step and echo it; stop on failure."""
    print("+", " ".join(args), file=sys.stderr)
    subprocess.run(args, cwd=cwd, env=env, check=True)  # noqa: S603 - our own scripts


def main(argv: list[str] | None = None) -> int:
    """Refresh the forecasts; return 0 when they changed, 3 when they didn't."""
    args = sys.argv[1:] if argv is None else argv
    if any(a != "--staged" for a in args):
        raise SystemExit("usage: refresh_forecast.py [--staged]")
    if "--staged" in args:
        return refresh(STAGED_CACHE, ["staged.py", "--build"], golden=False)
    return refresh(CACHE, ["make_map_picker.py", "--build"], golden=True)


def keep_sky_grid(archive: Path) -> bytes | None:
    """Copy the saved weather grid into ``archive``; return its contents (None if none)."""
    if not SKY_CACHE.exists():
        return None
    old = SKY_CACHE.read_bytes()
    (archive / SKY_CACHE.name).write_bytes(old)
    return old


def restore_sky_grid(old: bytes | None) -> None:
    """Put back the weather grid that keep_sky_grid() saw (or remove a new one)."""
    if old is None:
        SKY_CACHE.unlink(missing_ok=True)
    else:
        SKY_CACHE.write_bytes(old)


def refresh(cache: Path, build: list[str], *, golden: bool) -> int:
    """Download new forecasts into ``cache`` and rebuild; return 0 when changed, 3 when not."""
    if not cache.exists():
        if golden:
            raise SystemExit(f"no saved forecasts at {cache}")
        run([sys.executable, *build], cwd=SCENARIO)  # first download
        print(f"downloaded {cache.relative_to(ROOT)}", file=sys.stderr)
        return 0
    old_text = cache.read_text(encoding="utf-8")
    old = json.loads(old_text)
    archive = SCENARIO / archive_name(old)
    archive.mkdir(exist_ok=True)
    kept = archive / cache.name
    shutil.move(cache, kept)
    print(f"moved the saved forecasts to {kept.relative_to(ROOT)}", file=sys.stderr)
    # The main refresh also fetches the maps' finer weather grid, before the build reads it.
    sky_old = keep_sky_grid(archive) if golden else None

    def restore() -> None:  # leave the repo as it was
        shutil.copy2(kept, cache)
        if golden:
            restore_sky_grid(sky_old)

    if golden:  # the weather layer is display only: never let it stop the refresh
        try:
            run([sys.executable, "sky_grid.py", "--fetch"], cwd=SCENARIO)
        except subprocess.CalledProcessError:
            print("the weather layer's grid wasn't updated; keeping the saved one", file=sys.stderr)
            restore_sky_grid(sky_old)
    try:
        run([sys.executable, *build], cwd=SCENARIO)
    except subprocess.CalledProcessError:
        restore()
        raise

    new = json.loads(cache.read_text(encoding="utf-8"))
    if forecasts(new) == forecasts(old):
        restore()
        print("the forecasts haven't changed; kept the saved files", file=sys.stderr)
        return UNCHANGED

    if golden:
        env = {**os.environ, "PYTHONPATH": str(SCENARIO)}
        run([sys.executable, "-m", "tests.test_regression"], cwd=ROOT, env=env)
    pulled = min(fetched(new)).astimezone(dt.timezone(dt.timedelta(hours=-6)))
    print(f"new forecasts pulled {pulled:%Y-%m-%d %H:%M} CST", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
