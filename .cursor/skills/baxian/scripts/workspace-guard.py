#!/usr/bin/env python3
"""Baxian workspace guards: dirty check, snapshot/diff, isolated copy/worktree."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


IGNORE_DIRS = {".git", "node_modules", "__pycache__", ".baxian-cast", ".venv", "venv", "dist", "build"}


def run_git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def is_git_repo(cwd: Path) -> bool:
    return run_git(cwd, "rev-parse", "--is-inside-work-tree").returncode == 0


def cmd_dirty(cwd: Path) -> int:
    if not is_git_repo(cwd):
        print(json.dumps({"ok": True, "git": False, "dirty": False, "note": "not a git repo"}))
        return 0
    status = run_git(cwd, "status", "--porcelain")
    dirty = bool(status.stdout.strip())
    print(
        json.dumps(
            {
                "ok": True,
                "git": True,
                "dirty": dirty,
                "entries": len([ln for ln in status.stdout.splitlines() if ln.strip()]),
            },
            ensure_ascii=False,
        )
    )
    return 0 if not dirty else 2


def _iter_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS and not d.startswith(".baxian-")]
        for name in filenames:
            if name.endswith(".pyc"):
                continue
            path = Path(dirpath) / name
            try:
                if path.is_symlink():
                    continue
                files.append(path)
            except OSError:
                continue
    return files


def snapshot_tree(root: Path) -> dict[str, Any]:
    entries: dict[str, list[Any]] = {}
    for path in _iter_files(root):
        rel = path.relative_to(root).as_posix()
        try:
            st = path.stat()
            entries[rel] = [int(st.st_mtime), int(st.st_size)]
        except OSError:
            continue
    return {"schema": 1, "root": str(root), "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "files": entries}


def cmd_snapshot(cwd: Path, out: Path | None) -> int:
    data = snapshot_tree(cwd)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(json.dumps({"ok": True, "path": str(out), "file_count": len(data["files"])}))
    else:
        sys.stdout.write(text)
    return 0


def cmd_diff_snapshot(cwd: Path, before_path: Path) -> int:
    before = json.loads(before_path.read_text(encoding="utf-8"))
    after = snapshot_tree(cwd)
    old = before.get("files", {})
    new = after.get("files", {})
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    changed = sorted(k for k in set(old) & set(new) if old[k] != new[k])
    touched = bool(added or removed or changed)
    print(
        json.dumps(
            {
                "ok": True,
                "touched": touched,
                "added": added[:200],
                "removed": removed[:200],
                "changed": changed[:200],
                "added_count": len(added),
                "removed_count": len(removed),
                "changed_count": len(changed),
            },
            ensure_ascii=False,
        )
    )
    return 1 if touched else 0


def cmd_attach_diff(cwd: Path, base: str) -> int:
    if not is_git_repo(cwd):
        print("（非 git 仓库，无 diff 可附）")
        return 0
    if base == "HEAD":
        proc = run_git(cwd, "diff", "HEAD")
    else:
        proc = run_git(cwd, "diff", f"{base}...HEAD")
    chunks = [proc.stdout.rstrip()] if proc.returncode == 0 and proc.stdout.strip() else []
    untracked = run_git(cwd, "ls-files", "--others", "--exclude-standard")
    for rel in untracked.stdout.splitlines():
        rel = rel.strip()
        if not rel:
            continue
        path = cwd / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if len(text.encode("utf-8")) > 200_000:
            chunks.append(f"--- /dev/null\n+++ b/{rel}\n（新建文件过大，已省略正文）")
            continue
        body = "".join(f"+{line}" for line in text.splitlines(keepends=True))
        chunks.append(f"--- /dev/null\n+++ b/{rel}\n{body}")
    combined = "\n\n".join(c for c in chunks if c).strip()
    if not combined:
        print("（没有可附的改动）")
        return 0
    print(f"待审改动（git {base} + 未跟踪文件）：\n```diff\n{combined}\n```")
    return 0


def cmd_prepare(cwd: Path, mode: str, dest: Path | None) -> int:
    """Prepare an isolated workspace for write / multi-combo exploration."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    digest = hashlib.sha1(f"{cwd}:{stamp}:{os.getpid()}".encode()).hexdigest()[:8]
    if dest is None:
        dest = cwd.parent / f".baxian-cast-{stamp}-{digest}"

    if mode == "worktree" and is_git_repo(cwd):
        branch = f"baxian-cast/{stamp}-{digest}"
        create = run_git(cwd, "worktree", "add", "-b", branch, str(dest))
        if create.returncode != 0:
            # fallback copy
            mode = "copy"
        else:
            print(
                json.dumps(
                    {
                        "ok": True,
                        "mode": "worktree",
                        "path": str(dest),
                        "branch": branch,
                        "cleanup": f"git -C {cwd} worktree remove {dest}",
                    },
                    ensure_ascii=False,
                )
            )
            return 0

    dest.mkdir(parents=True, exist_ok=True)
    if shutil.which("rsync"):
        proc = subprocess.run(
            [
                "rsync",
                "-a",
                "--delete",
                "--exclude",
                ".git",
                "--exclude",
                "node_modules",
                "--exclude",
                ".baxian-cast*",
                f"{cwd}/",
                f"{dest}/",
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            print(json.dumps({"ok": False, "error": proc.stderr.strip() or "rsync failed"}), file=sys.stderr)
            return 1
        # optional: copy .git as reference? skip — copy mode is for isolated edits
    else:
        for item in cwd.iterdir():
            if item.name in IGNORE_DIRS or item.name.startswith(".baxian-cast"):
                continue
            target = dest / item.name
            if item.is_dir():
                shutil.copytree(item, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*IGNORE_DIRS))
            else:
                shutil.copy2(item, target)

    print(
        json.dumps(
            {
                "ok": True,
                "mode": "copy",
                "path": str(dest),
                "note": "验收通过后再由主入口合并回原工作区",
                "cleanup": f"rm -rf {dest}",
            },
            ensure_ascii=False,
        )
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Baxian workspace guards")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_dirty = sub.add_parser("dirty", help="Exit 2 if git worktree is dirty")
    p_dirty.add_argument("--cwd", default=".")

    p_snap = sub.add_parser("snapshot", help="Snapshot file mtimes/sizes")
    p_snap.add_argument("--cwd", default=".")
    p_snap.add_argument("--out", default="")

    p_diff = sub.add_parser("diff-snapshot", help="Compare current tree to snapshot")
    p_diff.add_argument("--cwd", default=".")
    p_diff.add_argument("--before", required=True)

    p_attach = sub.add_parser("attach-diff", help="Print git diff attachment for review scenes")
    p_attach.add_argument("--cwd", default=".")
    p_attach.add_argument("--base", default="HEAD")

    p_prep = sub.add_parser("prepare", help="Prepare isolated worktree or copy")
    p_prep.add_argument("--cwd", default=".")
    p_prep.add_argument("--mode", choices=["worktree", "copy", "auto"], default="auto")
    p_prep.add_argument("--dest", default="")

    args = parser.parse_args()
    cwd = Path(args.cwd).expanduser().resolve()

    if args.cmd == "dirty":
        return cmd_dirty(cwd)
    if args.cmd == "snapshot":
        out = Path(args.out).expanduser() if args.out else None
        return cmd_snapshot(cwd, out)
    if args.cmd == "diff-snapshot":
        return cmd_diff_snapshot(cwd, Path(args.before).expanduser())
    if args.cmd == "attach-diff":
        return cmd_attach_diff(cwd, args.base)
    if args.cmd == "prepare":
        mode = args.mode
        if mode == "auto":
            mode = "worktree" if is_git_repo(cwd) else "copy"
        dest = Path(args.dest).expanduser() if args.dest else None
        return cmd_prepare(cwd, mode, dest)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
