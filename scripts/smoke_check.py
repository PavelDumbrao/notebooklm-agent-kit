#!/usr/bin/env python3
"""Universal smoke test for Google NotebookLM CLI (notebooklm-py >= 0.8.7).

Stdlib-only (macOS / Linux / Windows). Never prints cookies, tokens, or secrets.

Checks:
  1. Binary lookup (`notebooklm`) and version >= 0.8.7
  2. Network reachability of https://notebooklm.google.com/ (respecting HTTPS_PROXY/ALL_PROXY)
     and detection of regional/account "unsupported" markers
  3. `notebooklm auth check --test --passive --json` (status == ok, token_fetch == true)
  4. `notebooklm list --json` (valid JSON, no unsupported/AuthError/403)
  5. With `--full`: create temp notebook -> add inline text source with unique token ->
     wait for ready -> real `notebooklm ask` -> verify token returned -> delete temp notebook
"""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Any

MIN_VERSION = (0, 8, 7)
UNSUPPORTED_MARKERS = (
    "unsupported",
    "not available in your country",
    "not available in your region",
    "region is not supported",
    "country is not supported",
    "access to notebooklm is disabled",
    "your organization doesn't allow",
    "isn't available for your account",
)


def parse_version(text: str) -> tuple[int, ...] | None:
    m = re.search(r"\b(\d+)\.(\d+)\.(\d+)\b", text or "")
    if not m:
        return None
    return tuple(int(x) for x in m.groups())


def find_unsupported(text: str) -> str | None:
    low = (text or "").lower()
    for marker in UNSUPPORTED_MARKERS:
        if marker in low:
            return marker
    return None


def redact_secrets(text: str) -> str:
    if not text:
        return ""
    out = re.sub(r"(?i)(cookie|authorization|bearer|token|sid|__secure-[a-z0-9_-]+)\s*[:=]\s*\S+", r"\1=<redacted>", text)
    out = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<email>", out)
    out = re.sub(r"/(?:Users|home)/[^/\s\"']+", "/<user>", out)
    return out[:600]


def run_cli(nblm_bin: str, args: list[str], profile: str | None = None, timeout: int = 90) -> subprocess.CompletedProcess[str]:
    cmd = [nblm_bin]
    if profile:
        cmd.extend(["--profile", profile])
    cmd.extend(args)
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")


def extract_json(raw: str) -> Any:
    txt = (raw or "").strip()
    if not txt:
        raise ValueError("empty stdout")
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        for opener, closer in (("{", "}"), ("[", "]")):
            i = txt.find(opener)
            j = txt.rfind(closer)
            if i != -1 and j > i:
                return json.loads(txt[i : j + 1])
        raise


def find_id(obj: Any, keys: tuple[str, ...] = ("id", "notebook_id", "source_id")) -> str:
    if isinstance(obj, dict):
        for k in keys:
            val = obj.get(k)
            if isinstance(val, str) and val.strip():
                return val.strip()
        for nested in ("notebook", "source", "data", "result"):
            if nested in obj:
                found = find_id(obj[nested], keys)
                if found:
                    return found
    return ""


def check_network(timeout: int = 15) -> dict[str, Any]:
    url = "https://notebooklm.google.com/"
    proxy_used = bool(os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or os.environ.get("ALL_PROXY") or os.environ.get("all_proxy"))
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; notebooklm-agent-kit-smoke/1.0)",
            "Accept-Language": "en-US,en;q=0.9",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            final_url = resp.geturl()
            body = resp.read(32768).decode("utf-8", errors="replace")
            hit = find_unsupported(final_url) or find_unsupported(body)
            if hit:
                return {
                    "ok": False,
                    "status": resp.status,
                    "final_url": final_url[:140],
                    "proxy_env": proxy_used,
                    "error": f"Detected unsupported marker '{hit}'. Terminal IP/VPN likely not in a supported region.",
                }
            return {
                "ok": resp.status < 400,
                "status": resp.status,
                "final_url": final_url[:140],
                "proxy_env": proxy_used,
                "detail": "Reachable without unsupported marker",
            }
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read(8192).decode("utf-8", errors="replace")
        except Exception:
            pass
        hit = find_unsupported(str(e.geturl() or "")) or find_unsupported(body)
        if e.code == 403 or hit:
            return {
                "ok": False,
                "status": e.code,
                "proxy_env": proxy_used,
                "error": f"HTTP {e.code} ({hit or 'forbidden'}). Enable VPN TUN mode or set HTTPS_PROXY/ALL_PROXY in terminal.",
            }
        # Redirect/302/401 to accounts.google.com means reachable
        if e.code in (301, 302, 303, 307, 308, 401):
            return {"ok": True, "status": e.code, "proxy_env": proxy_used, "detail": "Reachable (login redirect)"}
        return {"ok": False, "status": e.code, "proxy_env": proxy_used, "error": f"HTTP {e.code}"}
    except Exception as exc:
        return {
            "ok": False,
            "proxy_env": proxy_used,
            "error": f"{type(exc).__name__}: {str(exc)[:180]}",
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke-check Google NotebookLM CLI & anti-unsupported gate.")
    parser.add_argument("--full", action="store_true", help="Run full E2E: create -> source add -> wait -> ask -> delete")
    parser.add_argument("--keep-notebook", action="store_true", help="Do not delete the temporary test notebook in --full mode")
    parser.add_argument("--profile", default=None, help="Optional notebooklm CLI profile name")
    parser.add_argument("--timeout", type=int, default=120, help="Per-command timeout in seconds")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args()

    checks: list[dict[str, Any]] = []
    overall_ok = True

    def record(name: str, ok: bool, detail: str = "", extra: dict[str, Any] | None = None) -> None:
        nonlocal overall_ok
        if not ok:
            overall_ok = False
        row: dict[str, Any] = {"check": name, "ok": ok, "detail": detail}
        if extra:
            row.update(extra)
        checks.append(row)

    # 1. Binary & version
    nblm_bin = shutil.which("notebooklm")
    if not nblm_bin:
        record(
            "cli_binary",
            False,
            "Binary 'notebooklm' not found in PATH. Install: uv tool install --force \"notebooklm-py[mcp,browser,cookies,markdown,android,headless]==0.8.7\"",
        )
        return _finish(checks, overall_ok, args.json)

    try:
        vr = subprocess.run([nblm_bin, "--version"], capture_output=True, text=True, timeout=20, encoding="utf-8", errors="replace")
        vtxt = ((vr.stdout or "") + " " + (vr.stderr or "")).strip()
        ver = parse_version(vtxt)
        ver_ok = vr.returncode == 0 and ver is not None and ver >= MIN_VERSION
        record(
            "cli_version",
            ver_ok,
            f"path={nblm_bin} version={vtxt[:80]}",
            {"min_version": ".".join(map(str, MIN_VERSION))},
        )
    except Exception as exc:
        record("cli_version", False, f"{type(exc).__name__}: {exc}")

    # 2. Network / regional unsupported check
    net = check_network(timeout=15)
    record("network_access", bool(net.get("ok")), str(net.get("detail") or net.get("error") or ""), {"proxy_env": net.get("proxy_env"), "http_status": net.get("status")})

    # 3. Passive auth check
    try:
        ar = run_cli(nblm_bin, ["auth", "check", "--test", "--passive", "--json"], args.profile, timeout=min(args.timeout, 60))
        combined = (ar.stdout or "") + "\n" + (ar.stderr or "")
        unsup = find_unsupported(combined)
        if unsup:
            record("auth_check", False, f"Detected unsupported marker '{unsup}'. Check VPN region or Google Workspace policy.")
        elif ar.returncode != 0:
            detail_msg = ""
            try:
                adata = extract_json(ar.stdout or ar.stderr)
                if isinstance(adata, dict):
                    chk = adata.get("checks") or {}
                    detail_msg = f"status={adata.get('status')} token_fetch={chk.get('token_fetch')} cookies_present={chk.get('cookies_present')}"
            except Exception:
                detail_msg = redact_secrets(ar.stderr or ar.stdout)
            record("auth_check", False, f"Exit {ar.returncode}: {detail_msg}. Run: notebooklm login --browser chrome")
        else:
            adata = extract_json(ar.stdout)
            status = str(adata.get("status", "")).lower() if isinstance(adata, dict) else ""
            token_fetch = adata.get("token_fetch") if isinstance(adata, dict) else None
            auth_ok = status == "ok" and (token_fetch is True or token_fetch is None)
            record("auth_check", auth_ok, f"status={status} token_fetch={token_fetch}")
    except Exception as exc:
        record("auth_check", False, f"{type(exc).__name__}: {redact_secrets(str(exc))}")

    # 4. Real notebook list
    if overall_ok or checks[-1]["ok"]:
        try:
            lr = run_cli(nblm_bin, ["list", "--json"], args.profile, timeout=min(args.timeout, 60))
            combined = (lr.stdout or "") + "\n" + (lr.stderr or "")
            unsup = find_unsupported(combined)
            if unsup:
                record("notebook_list", False, f"Detected unsupported marker '{unsup}' in notebook list.")
            elif lr.returncode != 0:
                record("notebook_list", False, f"Exit {lr.returncode}: {redact_secrets(lr.stderr or lr.stdout)}")
            else:
                ldata = extract_json(lr.stdout)
                items = ldata if isinstance(ldata, list) else (ldata.get("notebooks") or ldata.get("items") or ldata.get("data") or [])
                cnt = len(items) if isinstance(items, list) else -1
                record("notebook_list", True, f"notebooks_visible={cnt}")
        except Exception as exc:
            record("notebook_list", False, f"{type(exc).__name__}: {redact_secrets(str(exc))}")

    # 5. Full E2E round-trip (only if prior checks succeeded)
    if args.full and overall_ok:
        nb_id = ""
        token = f"NBLM-OK-{secrets.token_hex(4).upper()}"
        title = f"NotebookLM Smoke Check {int(time.time())}"
        try:
            # 5a. Create
            cr = run_cli(nblm_bin, ["create", title, "--json"], args.profile, timeout=args.timeout)
            comb = (cr.stdout or "") + "\n" + (cr.stderr or "")
            if find_unsupported(comb):
                record("e2e_create", False, f"unsupported: {find_unsupported(comb)}")
            elif cr.returncode != 0:
                record("e2e_create", False, f"Exit {cr.returncode}: {redact_secrets(cr.stderr or cr.stdout)}")
            else:
                nb_id = find_id(extract_json(cr.stdout), ("id", "notebook_id"))
                record("e2e_create", bool(nb_id), f"notebook_id={nb_id or 'missing'}")

            # 5b. Add inline text source
            src_id = ""
            if nb_id:
                note_text = f"Smoke test verification document. The unique verification code is {token}. Repeat verbatim when asked."
                sr = run_cli(nblm_bin, ["source", "add", note_text, "--type", "text", "--title", "Smoke Verification", "-n", nb_id, "--json"], args.profile, timeout=args.timeout)
                comb = (sr.stdout or "") + "\n" + (sr.stderr or "")
                if find_unsupported(comb):
                    record("e2e_source_add", False, f"unsupported: {find_unsupported(comb)}")
                elif sr.returncode != 0:
                    record("e2e_source_add", False, f"Exit {sr.returncode}: {redact_secrets(sr.stderr or sr.stdout)}")
                else:
                    src_id = find_id(extract_json(sr.stdout), ("id", "source_id"))
                    record("e2e_source_add", bool(src_id), f"source_id={src_id or 'missing'}")

            # 5c. Wait until source is ready
            if nb_id and src_id:
                wr = run_cli(nblm_bin, ["source", "wait", src_id, "-n", nb_id], args.profile, timeout=args.timeout)
                if wr.returncode != 0:
                    # Fallback polling via source list --json
                    ready = False
                    for _ in range(12):
                        time.sleep(3)
                        sl = run_cli(nblm_bin, ["source", "list", "-n", nb_id, "--json"], args.profile, timeout=45)
                        if sl.returncode == 0 and "error" not in (sl.stdout or "").lower():
                            if "ready" in (sl.stdout or "").lower() or "completed" in (sl.stdout or "").lower():
                                ready = True
                                break
                    record("e2e_source_wait", ready, "polled source list" if ready else redact_secrets(wr.stderr or wr.stdout))
                else:
                    record("e2e_source_wait", True, f"source_id={src_id} ready")

            # 5d. Real ask & verify verification token
            if nb_id and src_id:
                ar = run_cli(
                    nblm_bin,
                    ["ask", "What is the unique verification code in the source? Reply with that exact code only.", "-n", nb_id, "--json"],
                    args.profile,
                    timeout=args.timeout,
                )
                comb = (ar.stdout or "") + "\n" + (ar.stderr or "")
                unsup = find_unsupported(comb)
                if unsup:
                    record("e2e_ask", False, f"unsupported: {unsup}")
                elif ar.returncode != 0:
                    record("e2e_ask", False, f"Exit {ar.returncode}: {redact_secrets(ar.stderr or ar.stdout)}")
                else:
                    ok_tok = token in (ar.stdout or "").upper()
                    record("e2e_ask", ok_tok, "verification code matched in grounded answer" if ok_tok else f"code mismatch: {redact_secrets(ar.stdout)}")
        finally:
            if nb_id and not args.keep_notebook:
                dr = run_cli(nblm_bin, ["delete", "-n", nb_id, "-y"], args.profile, timeout=60)
                record("e2e_cleanup", dr.returncode == 0, f"deleted={nb_id}" if dr.returncode == 0 else redact_secrets(dr.stderr or dr.stdout))

    return _finish(checks, overall_ok, args.json)


def _finish(checks: list[dict[str, Any]], overall_ok: bool, as_json: bool) -> int:
    if as_json:
        print(json.dumps({"ok": overall_ok, "checks": checks}, ensure_ascii=False, indent=2))
    else:
        print("=== NotebookLM Agent Kit Smoke Check ===")
        for c in checks:
            mark = "PASS" if c["ok"] else "FAIL"
            print(f"  [{mark}] {c['check']}: {c['detail']}")
        print(f"RESULT: {'ALL PASSED (0 unsupported)' if overall_ok else 'FAILED — see FAIL items above'}")
    return 0 if overall_ok else 1


if __name__ == "__main__":
    sys.exit(main())
