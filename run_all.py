"""Reproduce every exhibit of the paper from data/.

    python run_all.py                    # everything, ~15 minutes
    python run_all.py --only age_bands   # re-estimate some analyses, then redraw everything
    python run_all.py --exhibits-only    # redraw from the saved estimates, no estimation

Three steps:

  1. analyses/*.py   each estimates one thing and saves it to outputs/estimates/<name>.json.
                     Each runs in its own Python process, so its panels are freed when it
                     ends and the peak memory is that of the largest single analysis.
  2. tools/paper_numbers.py   the numbers the text quotes -> outputs/paper_numbers.txt
  3. exhibits/figures.py      Figures 1-2 and Extended Data Fig. 1 -> outputs/
     exhibits/extended_data.py   Extended Data Tables 1-8 -> outputs/Extended_Data.tex

The analyses are independent of one another, so a failure in one does not invalidate the
others; the exhibits need all of them.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

CODE_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(CODE_ROOT))

import config  # noqa: E402

STEPS = [CODE_ROOT / "tools" / "paper_numbers.py",
         CODE_ROOT / "exhibits" / "figures.py",
         CODE_ROOT / "exhibits" / "extended_data.py"]


def analyses(only: list[str] | None) -> list[Path]:
    found = sorted((CODE_ROOT / "analyses").glob("[a-z]*.py"))
    if only:
        found = [p for p in found if p.stem in only]
        missing = set(only) - {p.stem for p in found}
        if missing:
            raise SystemExit(f"no analysis named {sorted(missing)}")
    return found


def run(script: Path, env: dict, label: str) -> bool:
    print(f"{label} {script.relative_to(CODE_ROOT).as_posix()}", flush=True)
    start = time.time()
    ok = subprocess.run([sys.executable, str(script)], cwd=str(CODE_ROOT),
                        env=env).returncode == 0
    print(f"    {'ok' if ok else 'FAILED'} ({time.time() - start:.0f}s)", flush=True)
    return ok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", metavar="NAME",
                    help="analyses to re-run, by file name without .py")
    ap.add_argument("--exhibits-only", action="store_true",
                    help="skip estimation; redraw from outputs/estimates/")
    args = ap.parse_args()

    config.ensure_dirs()
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    t0 = time.time()
    failed: list[str] = []

    scripts = [] if args.exhibits_only else analyses(args.only)
    for i, script in enumerate(scripts, start=1):
        if not run(script, env, f"[{i}/{len(scripts)}]"):
            failed.append(script.stem)

    if failed:
        print(f"\n{len(failed)} analyses failed: {', '.join(failed)} -- exhibits not drawn")
        return 1
    for script in STEPS:
        if not run(script, env, "[exhibits]"):
            print("\nexhibit step failed")
            return 1

    print(f"\ndone in {time.time() - t0:.0f}s -- outputs in {config.OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
