#!/usr/bin/env python3
"""Invoke a local CLI coding agent for Baxian (cross-runtime cast layer).

Host Task/delegation remains preferred when available. This script covers
machine-local CLIs (Claude Code / Codex / Grok / …) with:
- anti-recursion via BAXIAN_CAST env mark
- failure cooldown
- optional readonly snapshot check
- scene prompt composition
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any


SKILL_DIR = Path(__file__).resolve().parent.parent
MARK = "BAXIAN_CAST"
STATE_PATH = Path.home() / ".baxian" / "cast_state.json"
DEFAULT_COOLDOWN = 300
DEFAULT_TIMEOUT_MIN = 60


def load_yaml_lite(path: Path) -> dict[str, Any]:
    """Minimal YAML subset reader for cast.yaml (no PyYAML dependency)."""
    try:
        import yaml  # type: ignore

        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:
        text = path.read_text(encoding="utf-8")
        # fallback: only grab a few known keys with regex
        conf: dict[str, Any] = {"cast": {}}
        for key, default in (
            ("timeout_minutes", DEFAULT_TIMEOUT_MIN),
            ("retry_cooldown_seconds", DEFAULT_COOLDOWN),
        ):
            m = re.search(rf"{key}:\s*(\d+)", text)
            conf["cast"][key] = int(m.group(1)) if m else default
        conf["cast"]["mark_env"] = MARK
        return conf


def cast_conf() -> dict[str, Any]:
    path = SKILL_DIR / "config" / "cast.yaml"
    data = load_yaml_lite(path) if path.exists() else {}
    return data.get("cast") or {}


def load_agents() -> list[dict[str, Any]]:
    path = SKILL_DIR / "data" / "cast_agents.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_state() -> dict[str, Any]:
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        return {"schema": 1, "failures": {}, "success": {}}


def save_state(state: dict[str, Any]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(STATE_PATH)


def which_agent(spec: dict[str, Any]) -> str | None:
    for name in spec.get("binaries") or []:
        found = shutil.which(name)
        if found:
            return found
    for raw in spec.get("paths") or []:
        p = Path(os.path.expanduser(raw))
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return None


def cmd_scan() -> int:
    rows = []
    for spec in load_agents():
        if spec.get("kind") == "host":
            rows.append({"id": spec["id"], "status": "host", "path": None})
            continue
        path = which_agent(spec)
        rows.append(
            {
                "id": spec["id"],
                "short": spec.get("short"),
                "status": "found" if path else "missing",
                "path": path,
            }
        )
    print(json.dumps({"ok": True, "agents": rows}, ensure_ascii=False, indent=2))
    return 0


def scene_dirs() -> list[Path]:
    conf = cast_conf()
    dirs = [SKILL_DIR / "scenes"]
    user = Path(os.path.expanduser(conf.get("user_dir") or "~/.baxian/scenes"))
    if user.is_dir():
        dirs.insert(0, user)  # user overrides
    return dirs


def parse_scene(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    meta: dict[str, str] = {}
    for line in parts[1].strip().splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip()
    body = parts[2].lstrip("\n")
    return meta, body


def load_scene(name: str) -> tuple[dict[str, str], str]:
    for folder in scene_dirs():
        path = folder / f"{name}.md"
        if path.is_file():
            return parse_scene(path.read_text(encoding="utf-8"))
    raise SystemExit(f"scene not found: {name}")


def cmd_show_scenes() -> int:
    names: dict[str, str] = {}
    for folder in reversed(scene_dirs()):
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.md")):
            names[path.stem] = str(path)
    out = []
    for name, path in sorted(names.items()):
        meta, _ = parse_scene(Path(path).read_text(encoding="utf-8"))
        out.append({"id": name, "name": meta.get("name", name), "access": meta.get("access", "read"), "path": path})
    print(json.dumps({"ok": True, "scenes": out}, ensure_ascii=False, indent=2))
    return 0


def cooldown_left(agent_id: str) -> float:
    conf = cast_conf()
    seconds = float(conf.get("retry_cooldown_seconds") or DEFAULT_COOLDOWN)
    state = load_state()
    fail = (state.get("failures") or {}).get(agent_id) or {}
    ts = float(fail.get("at") or 0)
    return max(0.0, seconds - (time.time() - ts))


def note_failure(agent_id: str, why: str) -> None:
    state = load_state()
    state.setdefault("failures", {})[agent_id] = {"at": time.time(), "why": why[:300]}
    save_state(state)


def note_success(agent_id: str) -> None:
    state = load_state()
    state.setdefault("failures", {}).pop(agent_id, None)
    state.setdefault("success", {})[agent_id] = {"at": time.time()}
    save_state(state)


def compose_prompt(scene: str | None, task: str, access: str) -> str:
    parts: list[str] = []
    if access == "read":
        parts.append("【约束】只读：不要改文件、不要提交、不要再转派其他 Agent。")
    else:
        parts.append("【约束】只在当前工作目录改动；不要 git push / 发版 / 改生产；禁止再转派其他 Agent。")
    parts.append("【约束】你的结论给主入口作线索；事实请标明「查过」或「推测」。")
    if scene:
        meta, body = load_scene(scene)
        if meta.get("name"):
            parts.append(f"【场景】{meta['name']}")
        if body.strip():
            # use first segment before follow-up marker for initial round
            primary = body.split("=== 再来一轮 ===", 1)[0].strip()
            parts.append(primary)
    parts.append("【任务】\n" + task.strip())
    return "\n\n".join(parts) + "\n"


def build_command(spec: dict[str, Any], binary: str, model: str | None, effort: str | None, prompt: str) -> list[str]:
    cmd = [binary]
    for flag in spec.get("print_flags") or []:
        cmd.append(flag)
    if model and spec.get("model_flag"):
        cmd.extend([spec["model_flag"], model])
    if effort and spec.get("effort_flag"):
        tmpl = spec.get("effort_template")
        if tmpl:
            cmd.extend([spec["effort_flag"], tmpl.format(effort=effort)])
        else:
            cmd.extend([spec["effort_flag"], effort])
    # most CLIs accept prompt as final arg; codex exec takes prompt positionally
    cmd.append(prompt)
    return cmd


def cmd_invoke(args: argparse.Namespace) -> int:
    if os.environ.get(MARK) == "1" and cast_conf().get("refuse_nested_cast", True):
        print(json.dumps({"ok": False, "error": "nested cast refused (already inside BAXIAN_CAST)"}))
        return 3

    if args.me and args.runtime == args.me:
        print(json.dumps({"ok": False, "error": f"skip self runtime: {args.me}"}))
        return 4

    left = cooldown_left(args.runtime)
    if left > 0 and not args.force:
        print(json.dumps({"ok": False, "error": "cooldown", "retry_in_seconds": int(left)}))
        return 5

    specs = {s["id"]: s for s in load_agents()}
    spec = specs.get(args.runtime)
    if not spec:
        print(json.dumps({"ok": False, "error": f"unknown runtime: {args.runtime}"}))
        return 1
    if spec.get("kind") == "host" or not spec.get("invoke"):
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": "host runtime — use host Task/delegation, not cast-invoke",
                    "runtime": args.runtime,
                }
            )
        )
        return 1

    binary = which_agent(spec)
    if not binary:
        print(json.dumps({"ok": False, "error": f"binary missing for {args.runtime}"}))
        return 1

    task = args.task
    if args.task_file:
        task = Path(args.task_file).read_text(encoding="utf-8")
    if not task or not task.strip():
        print(json.dumps({"ok": False, "error": "empty task"}))
        return 1

    access = args.access
    if args.scene:
        meta, _ = load_scene(args.scene)
        access = meta.get("access", access)

    if args.scene == "review" or (args.scene and load_scene(args.scene)[0].get("diff") == "true"):
        guard = SKILL_DIR / "scripts" / "workspace-guard.py"
        diff = subprocess.run(
            [sys.executable, str(guard), "attach-diff", "--cwd", args.cwd],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if diff.stdout.strip():
            task = task.rstrip() + "\n\n" + diff.stdout.strip() + "\n"

    prompt = compose_prompt(args.scene, task, access)
    cwd = str(Path(args.cwd).expanduser().resolve())

    snap_path = None
    if access == "read" and cast_conf().get("readonly_snapshot_check", True):
        guard = SKILL_DIR / "scripts" / "workspace-guard.py"
        fd, snap_path = tempfile.mkstemp(prefix="baxian-snap-", suffix=".json")
        os.close(fd)
        subprocess.run(
            [sys.executable, str(guard), "snapshot", "--cwd", cwd, "--out", snap_path],
            check=False,
            capture_output=True,
        )

    conf = cast_conf()
    timeout = float(args.timeout or conf.get("timeout_minutes") or DEFAULT_TIMEOUT_MIN) * 60
    cmd = build_command(spec, binary, args.model, args.effort, prompt)
    env = dict(os.environ)
    env[MARK] = "1"
    # drop host session vars that might confuse nested CLIs
    for var in ("CURSOR_AGENT", "CLAUDE_CODE_ENTRYPOINT", "CODEX_THREAD_ID"):
        env.pop(var, None)

    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        note_failure(args.runtime, "timeout")
        print(json.dumps({"ok": False, "error": "timeout", "runtime": args.runtime}))
        return 6
    except OSError as err:
        note_failure(args.runtime, str(err))
        print(json.dumps({"ok": False, "error": str(err), "runtime": args.runtime}))
        return 1

    touched = None
    if snap_path:
        guard = SKILL_DIR / "scripts" / "workspace-guard.py"
        diff = subprocess.run(
            [sys.executable, str(guard), "diff-snapshot", "--cwd", cwd, "--before", snap_path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        try:
            touched = json.loads(diff.stdout).get("touched")
        except json.JSONDecodeError:
            touched = None
        try:
            os.unlink(snap_path)
        except OSError:
            pass

    ok = proc.returncode == 0
    if ok:
        note_success(args.runtime)
    else:
        note_failure(args.runtime, (proc.stderr or proc.stdout or "nonzero")[:300])

    result = {
        "ok": ok,
        "runtime": args.runtime,
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr[-2000:] if proc.stderr else "",
        "readonly_touched": touched,
        "warning": "readonly scene modified files" if touched else None,
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0 if ok else 7


def cmd_cooldown() -> int:
    state = load_state()
    conf = cast_conf()
    seconds = float(conf.get("retry_cooldown_seconds") or DEFAULT_COOLDOWN)
    rows = []
    for agent_id, info in (state.get("failures") or {}).items():
        left = max(0.0, seconds - (time.time() - float(info.get("at") or 0)))
        rows.append({"id": agent_id, "retry_in_seconds": int(left), "why": info.get("why")})
    print(json.dumps({"ok": True, "cooldowns": rows}, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Baxian local cast invoke")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan", help="Scan local castable CLIs")
    sub.add_parser("scenes", help="List builtin + user scenes")
    sub.add_parser("cooldown", help="Show failure cooldowns")

    inv = sub.add_parser("invoke", help="Invoke a local CLI agent")
    inv.add_argument("--runtime", required=True)
    inv.add_argument("--model", default="")
    inv.add_argument("--effort", default="")
    inv.add_argument("--cwd", default=".")
    inv.add_argument("--scene", default="")
    inv.add_argument("--access", choices=["read", "write"], default="read")
    inv.add_argument("--task", default="")
    inv.add_argument("--task-file", default="")
    inv.add_argument("--me", default="", help="Current host runtime id to skip")
    inv.add_argument("--timeout", type=float, default=0, help="Minutes")
    inv.add_argument("--force", action="store_true", help="Ignore cooldown")

    args = parser.parse_args()
    if args.cmd == "scan":
        return cmd_scan()
    if args.cmd == "scenes":
        return cmd_show_scenes()
    if args.cmd == "cooldown":
        return cmd_cooldown()
    if args.cmd == "invoke":
        args.model = args.model or None
        args.effort = args.effort or None
        args.scene = args.scene or None
        args.me = args.me or None
        args.timeout = args.timeout or None
        return cmd_invoke(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
