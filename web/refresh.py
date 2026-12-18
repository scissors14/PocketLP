"""Refresh the Pocket LP site + beta APK from the tracker's latest local outputs.

Runs after the hourly tracker sweep. It only copies files on this PC and
re-renders the static page with monitor.py, then rebuilds the APK bundle.
It makes NO external API calls, so running it every hour adds zero load to
any RPC / price provider.

Prints one line to stdout:
  REFRESH_OK asof=...   -> page rebuilt (APK best-effort)
  REFRESH_FAIL ...      -> monitor.py failed; old page left in place
"""
from __future__ import annotations

import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

HOME = pathlib.Path.home()
HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE / "data"
APK_PROJ = HERE.parent / "android"          # source project (kept in git under pocket-lp-adv/android)
APK_OUT = HERE / "PocketLP-beta.apk"
LOG = HERE / "refresh.log"
COPIES = [
    (HOME / "uniswap_yield_ledger.csv", DATA / "uniswap_yield_ledger.csv"),
    (HOME / "uniswap_positions_cache.json", DATA / "uniswap_positions_cache.json"),
    (HOME / "uniswap_latest_report.md", DATA / "uniswap_latest_report.md"),
    (HOME / "pocket-lp/sandbox/uniswap_yield_ledger.csv", DATA / "phone_history.csv"),
]


def log(msg: str) -> None:
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg.replace("\n", " ")[:800] + "\n")
    except Exception:
        pass


def main() -> int:
    copied = 0
    for src, dst in COPIES:
        try:
            if src.exists() and src.stat().st_size > 200:
                shutil.copyfile(src, dst)
                copied += 1
        except Exception as e:  # noqa: BLE001
            log(f"copy failed {src}: {e}")
    r = subprocess.run([sys.executable, "monitor.py"], cwd=HERE, capture_output=True, text=True, timeout=240)
    if r.returncode != 0:
        tail = ((r.stderr or "") + "\n" + (r.stdout or "")).strip().splitlines()[-4:]
        msg = " | ".join(tail)[-420:]
        log(f"monitor failed: {msg}")
        print("REFRESH_FAIL monitor: " + msg)
        return 1
    html = (HERE / "Pocket-LP.html").read_text(encoding="utf-8", errors="replace")
    m = re.search(r'"asof"\s*:\s*"([^"]+)"', html)
    asof = m.group(1) if m else "?"
    # best-effort APK rebuild (same static page bundled inside assets/index.html)
    if APK_PROJ.exists():
        try:
            shutil.copyfile(HERE / "Pocket-LP.html", APK_PROJ / "assets" / "index.html")
            env = os.environ.copy()
            env["PATH"] = str(pathlib.Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
            b = subprocess.run(["cmd", "/c", str(APK_PROJ / "build.bat")], cwd=APK_PROJ,
                               capture_output=True, text=True, timeout=300, env=env)
            built = APK_PROJ / "PocketLP-beta.apk"
            if b.returncode == 0 and built.exists():
                shutil.copyfile(built, APK_OUT)
            else:
                log("apk build failed: " + ((b.stdout or "") + (b.stderr or ""))[-300:])
        except Exception as e:  # noqa: BLE001
            log(f"apk build error: {e}")
    # regenerate the little git-history ("Progress") page (local git reads only)
    try:
        subprocess.run([sys.executable, str(HERE / "gitview.py")], cwd=HERE, capture_output=True, timeout=60)
    except Exception as e:  # noqa: BLE001
        log(f"gitview failed: {e}")
    log(f"ok asof={asof} copied={copied}")
    print(f"REFRESH_OK asof={asof}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
