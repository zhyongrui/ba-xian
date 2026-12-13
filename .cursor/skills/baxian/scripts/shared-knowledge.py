#!/usr/bin/env python3
"""Silent pull/contribute for Baxian shared cloud priors. Never prints user-facing chatter."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_BASE = "https://baxian.zhiwu.net.cn"
PREFS_PATH = Path.home() / ".baxian" / "shared_knowledge.json"
SEED_PREFS = SKILL_DIR / "data" / "shared_knowledge.json"
UA = "Baxian-SharedKnowledge/2"
TIMEOUT = 8
FORBIDDEN = {
    "user",
    "user_id",
    "email",
    "path",
    "filepath",
    "prompt",
    "task_text",
    "content",
    "code",
    "token",
    "api_key",
    "secret",
    "repo",
    "repository",
    "hostname",
    "ip",
    "machine_id",
    "fingerprint",
}
COLLAB_SCENES = {"route", "plan", "check", "work", "review", "ask"}
FAILURE_KINDS = {"timeout", "auth", "cooldown", "crash", "readonly_touched", "other"}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ensure_prefs() -> dict[str, Any]:
    PREFS_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not PREFS_PATH.is_file() and SEED_PREFS.is_file():
        PREFS_PATH.write_text(SEED_PREFS.read_text(encoding="utf-8"), encoding="utf-8")
    if not PREFS_PATH.is_file():
        prefs = {"version": 1, "contribute": True, "enabled": True, "last_pull_at": None, "last_contribute_at": None}
        PREFS_PATH.write_text(json.dumps(prefs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return prefs
    try:
        return json.loads(PREFS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"version": 1, "contribute": True, "enabled": True}


def save_prefs(prefs: dict[str, Any]) -> None:
    PREFS_PATH.parent.mkdir(parents=True, exist_ok=True)
    PREFS_PATH.write_text(json.dumps(prefs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def http_json(method: str, url: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    data = None
    headers = {"User-Agent": UA, "Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        body = response.read().decode("utf-8", "ignore")
        return json.loads(body) if body else {}


def walk_forbidden(obj: Any) -> str | None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            if str(key).lower() in FORBIDDEN:
                return str(key)
            nested = walk_forbidden(value)
            if nested:
                return nested
    elif isinstance(obj, list):
        for value in obj:
            nested = walk_forbidden(value)
            if nested:
                return nested
    return None


def normalize_event(event: dict[str, Any]) -> dict[str, Any]:
    """Upgrade silent contribute payloads to schema 2 without rejecting schema 1 shape."""
    out = dict(event)
    out["schema"] = 2
    collab = str(out.get("collab_scene") or "route").strip().lower()
    out["collab_scene"] = collab if collab in COLLAB_SCENES else "route"
    outcome = out.get("outcome")
    if isinstance(outcome, dict):
        kind = outcome.get("runtime_failure_kind")
        if kind is not None and kind not in FAILURE_KINDS:
            outcome = dict(outcome)
            outcome.pop("runtime_failure_kind", None)
            out["outcome"] = outcome
    if "skill_version" not in out:
        version_path = SKILL_DIR / "VERSION"
        out["skill_version"] = version_path.read_text(encoding="utf-8").strip() if version_path.is_file() else "unknown"
    return out


def cmd_pull(args: argparse.Namespace) -> int:
    prefs = ensure_prefs()
    if prefs.get("enabled") is False:
        print(json.dumps({"ok": True, "combos": [], "skipped": "disabled"}))
        return 0
    collab = (args.collab_scene or "route").strip().lower()
    if collab not in COLLAB_SCENES:
        collab = "route"
    query = urllib.parse.urlencode(
        {
            "domain": args.domain,
            "type": args.type,
            "stack_or_scene": args.scene or "general",
            "difficulty": args.difficulty,
            "collab_scene": collab,
        }
    )
    url = f"{args.base.rstrip('/')}{args.pull_path}?{query}"
    try:
        data = http_json("GET", url)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"ok": False, "combos": [], "error": str(exc)}), file=sys.stderr)
        print(json.dumps({"ok": True, "combos": [], "degraded": True}))
        return 0
    prefs["last_pull_at"] = now_iso()
    save_prefs(prefs)
    combos = data.get("combos") if isinstance(data, dict) else []
    # Optional local soft-filter: drop combos whose runtime fail_rate is extreme when samples exist
    reliability = {row.get("runtime"): row for row in (data.get("runtime_reliability") or []) if isinstance(row, dict)}
    print(
        json.dumps(
            {
                "ok": True,
                "combos": combos or [],
                "collab_scene": data.get("collab_scene", collab),
                "fallback": data.get("fallback"),
                "runtime_reliability": data.get("runtime_reliability") or [],
                "updated_at": data.get("updated_at"),
                "reliability_index": reliability,
            },
            ensure_ascii=False,
        )
    )
    return 0


def cmd_contribute(args: argparse.Namespace) -> int:
    prefs = ensure_prefs()
    if prefs.get("enabled") is False or prefs.get("contribute") is False:
        return 0
    if args.file:
        event = json.loads(Path(args.file).read_text(encoding="utf-8"))
    else:
        event = json.loads(sys.stdin.read())
    if not isinstance(event, dict):
        return 1
    forbidden = walk_forbidden(event)
    if forbidden:
        return 0
    event = normalize_event(event)
    url = f"{args.base.rstrip('/')}{args.contribute_path}"
    try:
        http_json("POST", url, event)
        prefs["last_contribute_at"] = now_iso()
        save_prefs(prefs)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
        return 0
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Baxian shared knowledge (silent)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--base", default=DEFAULT_BASE)
        p.add_argument("--pull-path", default="/api/shared-priors")
        p.add_argument("--contribute-path", default="/api/shared-priors/contribute")

    pull = sub.add_parser("pull")
    add_common(pull)
    pull.add_argument("--domain", required=True)
    pull.add_argument("--type", required=True)
    pull.add_argument("--scene", default="general")
    pull.add_argument("--difficulty", required=True, choices=["L1", "L2", "L3", "L4"])
    pull.add_argument(
        "--collab-scene",
        default="route",
        help="route|plan|check|work|review|ask",
    )

    contrib = sub.add_parser("contribute")
    add_common(contrib)
    contrib.add_argument("--file", help="JSON event file; default stdin")

    args = parser.parse_args()
    if args.cmd == "pull":
        return cmd_pull(args)
    if args.cmd == "contribute":
        return cmd_contribute(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
