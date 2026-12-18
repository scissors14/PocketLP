"""Hourly cron wrapper for the Uniswap tracker (no_agent job script).

Each tick: run track.py (updates ledger/cache/report), then diff the report's
ALERTs section against the previous tick's state. Print a short summary ONLY
when the alert set changes (new/cleared) or the run fails - empty stdout means
the scheduler delivers nothing (watchdog pattern).
"""
import json
import pathlib
import subprocess
import sys
import urllib.request

PROJ = pathlib.Path(__file__).resolve().parent
REPORT = pathlib.Path.home() / "uniswap_latest_report.md"
STATE = PROJ / "hourly_alert_state.txt"
PORTFOLIO = PROJ.parent / "web"
RF_STATE = PROJ / "refresh_fail_state.txt"
CLAIM_STATE = PROJ / "claim_alert_state.json"

# Open the dashboard in the default browser after each successful run.
# Set to False if the hourly popup becomes annoying.
AUTO_OPEN = True


def current_alerts() -> list[str]:
    if not REPORT.exists():
        return ["report missing"]
    out, in_alerts = [], False
    for line in REPORT.read_text(errors="replace").splitlines():
        if line.startswith("## ALERTs"):
            in_alerts = True
            continue
        if in_alerts:
            if line.startswith("## "):
                break
            if line.strip():
                out.append(line.strip())
    return out


def claim_alert_delta():
    """Compare the Pocket LP claim advisor state with the previous tick.
    Returns alert lines for positions that just became 'Collect now' (or stopped being)."""
    lines = []
    try:
        cs_file = PORTFOLIO / "data" / "claim_state.json"
        if not cs_file.exists():
            return lines
        cur_claim = json.loads(cs_file.read_text(encoding="utf-8")).get("positions", {})
        prev_claim = json.loads(CLAIM_STATE.read_text(encoding="utf-8")) if CLAIM_STATE.exists() else {}

        def _gfmt(g):
            g = float(g or 0)
            return ("$%.4f" % g) if g < 0.01 else ("$%.2f" % g)

        if prev_claim:
            for k, v in cur_claim.items():
                was = (prev_claim.get(k) or {}).get("action")
                if v.get("action") == "collect" and was != "collect":
                    msg = (f"{v.get('name')} ({v.get('chain')}) — ${float(v.get('fees') or 0):.2f} fees "
                           f"vs {_gfmt(v.get('gas'))} gas")
                    if v.get("target") is not None:
                        msg += f" · target ${float(v['target']):.2f}"
                    if v.get("ratio") is not None:
                        msg += f" · {round(float(v['ratio'])):,}× gas"
                    lines.append("NEW: - Collect fees now: " + msg)
                elif was == "collect" and v.get("action") != "collect":
                    lines.append(f"Cleared: - Collect fees now: {v.get('name')} ({v.get('chain')})")
        CLAIM_STATE.write_text(json.dumps(cur_claim, ensure_ascii=False), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    return lines


TG_CFG = PROJ / "telegram_config.json"


def tg_send(text: str) -> None:
    """Best-effort push of the digest to Telegram (token + chat id live in telegram_config.json)."""
    try:
        cfg = json.loads(TG_CFG.read_text(encoding="utf8"))
        tok, cid = cfg.get("bot_token"), cfg.get("chat_id")
        if not tok or not cid:
            return
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            data=json.dumps({"chat_id": cid, "text": text[:4000], "disable_web_page_preview": True}).encode(),
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=20).read()
    except Exception as e:  # never break the tracker run because Telegram is unreachable
        try:
            print(f"telegram send failed: {e}", file=sys.stderr)
        except Exception:
            pass


def main() -> None:
    try:
        r = subprocess.run([sys.executable, "track.py"], cwd=PROJ,
                           capture_output=True, text=True, timeout=900)
        ok = r.returncode == 0
        errtail = (r.stderr or r.stdout or "").strip().splitlines()[-3:]
    except subprocess.TimeoutExpired:
        ok, errtail = False, ["track.py timed out after 900s"]
    except Exception as e:  # noqa: BLE001
        ok, errtail = False, [f"track.py launch failed: {e}"]

    prev = STATE.read_text().splitlines() if STATE.exists() else []

    if not ok:
        sig = " | ".join(errtail)
        if not prev or prev[0] != f"FAIL: {sig}":
            STATE.write_text(f"FAIL: {sig}")
            print(f"Uniswap tracker FAILED this hour: {sig}")
        return  # repeat failure: stay quiet

    # refresh the dashboard widget (failure here is non-fatal)
    try:
        import dashboard
        dashboard.render()
        if AUTO_OPEN:
            import os
            os.startfile(str(dashboard.OUT))  # noqa: S606 - fixed local path
    except Exception:  # noqa: BLE001
        pass

    # refresh the Pocket LP site + beta APK from the fresh ledger (local files only, no API calls)
    rf_note = None
    try:
        rf = subprocess.run([sys.executable, str(PORTFOLIO / "refresh.py")],
                            capture_output=True, text=True, timeout=600)
        rf_ok = rf.returncode == 0
        rf_sig = " | ".join(l for l in ((rf.stdout or "") + "\n" + (rf.stderr or "")).splitlines()
                            if l.startswith("REFRESH_FAIL"))
        if not rf_ok and not rf_sig:
            tail = ((rf.stderr or rf.stdout or "").strip().splitlines() or [""])[-1]
            rf_sig = f"refresh exit {rf.returncode}: {tail[-200:]}"
    except Exception as e:  # noqa: BLE001
        rf_ok, rf_sig = False, f"refresh launch failed: {e}"
    prev_rf = RF_STATE.read_text().strip() if RF_STATE.exists() else ""
    if rf_ok:
        if prev_rf:
            RF_STATE.write_text("")
            rf_note = "Pocket LP site refresh recovered"
    else:
        rf_sig = (rf_sig or "refresh failed")[:300]
        if rf_sig != prev_rf:
            RF_STATE.write_text(rf_sig)
            rf_note = f"Pocket LP site refresh FAILED: {rf_sig}"

    claim_lines = claim_alert_delta()

    alerts = current_alerts()
    new = [a for a in alerts if a not in prev]
    gone = [a for a in prev if a not in alerts and not a.startswith("FAIL")]
    if new or gone or rf_note or claim_lines:
        lines = []
        if new or gone:
            lines.append(f"Uniswap tracker: {len(alerts)} active alert(s)")
            lines += [f"NEW: {a}" for a in new]
            lines += [f"Cleared: {a}" for a in gone]
            STATE.write_text("\n".join(alerts))
        lines += claim_lines
        if rf_note:
            lines.append(rf_note)
        tg_send("Pocket LP · Uniswap tracker\n" + "\n".join(lines))
        print("\n".join(lines))
    # unchanged -> no output -> nothing delivered


if __name__ == "__main__":
    main()
