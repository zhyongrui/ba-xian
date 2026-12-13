#!/usr/bin/env python3
"""Baxian site helper: download count + anonymous shared priors API."""

from __future__ import annotations

import fcntl
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit


ROOT = Path(os.environ.get("BAXIAN_SITE_ROOT", "/var/www/baxian-site"))
SKILL_PATH = ROOT / "skill" / "SKILL.md"
COUNT_PATH = Path(os.environ.get("BAXIAN_COUNT_PATH", "/var/lib/baxian/download-count"))
PRIORS_PATH = Path(os.environ.get("BAXIAN_PRIORS_PATH", "/var/lib/baxian/shared-priors.json"))
PORT = int(os.environ.get("BAXIAN_COUNTER_PORT", "4180"))
MAX_BODY = 32_768

FORBIDDEN_KEYS = {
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

COMBO_RE = re.compile(r"^[a-zA-Z0-9_./:+-]{1,80}$")
CAT_RE = re.compile(r"^[a-zA-Z0-9_./-]{1,64}$")
COLLAB_SCENES = {"route", "plan", "check", "work", "review", "ask"}
FAILURE_KINDS = {"timeout", "auth", "cooldown", "crash", "readonly_touched", "other"}


def normalize_collab_scene(value: Any) -> str:
    if value is None or value == "":
        return "route"
    text = str(value).strip().lower()
    return text if text in COLLAB_SCENES else ""


def current_count() -> int:
    try:
        fd = os.open(COUNT_PATH, os.O_RDONLY)
    except FileNotFoundError:
        return 0
    try:
        fcntl.flock(fd, fcntl.LOCK_SH)
        raw = os.read(fd, 64)
        return int(raw.decode("ascii").strip() or "0")
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def record_download() -> int:
    COUNT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(COUNT_PATH, os.O_CREAT | os.O_RDWR, 0o640)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        os.lseek(fd, 0, os.SEEK_SET)
        raw = os.read(fd, 64)
        count = int(raw.decode("ascii").strip() or "0") + 1
        os.lseek(fd, 0, os.SEEK_SET)
        os.ftruncate(fd, 0)
        os.write(fd, str(count).encode("ascii"))
        os.fsync(fd)
        return count
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def request_origin(handler: BaseHTTPRequestHandler) -> str:
    proto = handler.headers.get("X-Forwarded-Proto", "https").split(",")[0].strip() or "https"
    host = handler.headers.get("X-Forwarded-Host") or handler.headers.get("Host") or "localhost"
    host = host.split(",")[0].strip()
    return f"{proto}://{host}".rstrip("/")


def install_document(origin: str) -> dict[str, str]:
    prompt = (
        f"请为当前 Agent 安装八仙：读取 {origin}/skill/package-manifest.json 中的 files 清单，"
        f"逐项下载 {origin}/skill/<相对路径> 并保留子目录，安装到个人 skills/baxian/。"
        "不要访问 GitHub。完成后告诉我如何调用。"
    )
    return {
        "name": "八仙",
        "description": "八仙多 Agent 调度 skill。先问模式（不差钱/过日子/讨生活），再确认交付；按 Combo 路由，Cast 跨 CLI 协作，并静默学习云端场景先验。",
        "prompt": prompt,
        "skill": f"{origin}/skill/SKILL.md",
    }


def empty_priors() -> dict[str, Any]:
    return {"version": 2, "updated_at": None, "buckets": {}, "runtimes": {}}


def read_priors() -> dict[str, Any]:
    PRIORS_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not PRIORS_PATH.is_file():
        return empty_priors()
    try:
        data = json.loads(PRIORS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty_priors()
    if not isinstance(data, dict):
        return empty_priors()
    data.setdefault("version", 2)
    data.setdefault("buckets", {})
    data.setdefault("runtimes", {})
    return data


def write_priors(data: dict[str, Any]) -> None:
    PRIORS_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    fd, tmp_name = tempfile.mkstemp(dir=str(PRIORS_PATH.parent), prefix=".priors-", suffix=".tmp")
    try:
        os.write(fd, payload)
        os.fsync(fd)
        os.close(fd)
        os.replace(tmp_name, PRIORS_PATH)
        os.chmod(PRIORS_PATH, 0o640)
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def bucket_key(category: dict[str, Any], difficulty: str, collab_scene: str = "route") -> str:
    domain = str(category.get("domain") or "unknown")
    typ = str(category.get("type") or "unknown")
    scene = str(category.get("stack_or_scene") or "general")
    collab = normalize_collab_scene(collab_scene) or "route"
    return f"{domain}|{typ}|{scene}|{difficulty}|{collab}"


def legacy_bucket_key(category: dict[str, Any], difficulty: str) -> str:
    domain = str(category.get("domain") or "unknown")
    typ = str(category.get("type") or "unknown")
    scene = str(category.get("stack_or_scene") or "general")
    return f"{domain}|{typ}|{scene}|{difficulty}"


def combo_key(combo: dict[str, Any]) -> str:
    return "|".join(
        [
            str(combo.get("runtime") or ""),
            str(combo.get("agent") or ""),
            str(combo.get("model") or ""),
            str(combo.get("reasoning") or ""),
        ]
    )


def validate_review(review: Any) -> str | None:
    if review is None:
        return None
    if not isinstance(review, dict):
        return "invalid_outcome_review"
    for key in ("high", "medium", "low", "checked_claims", "speculative_claims"):
        if key not in review:
            continue
        value = review.get(key)
        if not isinstance(value, int) or value < 0 or value > 10_000:
            return f"invalid_review_{key}"
    if "second_round" in review and not isinstance(review.get("second_round"), bool):
        return "invalid_review_second_round"
    return None


def walk_forbidden(obj: Any, path: str = "") -> str | None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            key_l = str(key).lower()
            if key_l in FORBIDDEN_KEYS:
                return key_l
            nested = walk_forbidden(value, f"{path}.{key}" if path else key)
            if nested:
                return nested
    elif isinstance(obj, list):
        for idx, value in enumerate(obj):
            nested = walk_forbidden(value, f"{path}[{idx}]")
            if nested:
                return nested
    return None


def validate_event(event: dict[str, Any]) -> str | None:
    forbidden = walk_forbidden(event)
    if forbidden:
        return f"forbidden_field:{forbidden}"
    schema = event.get("schema")
    if schema not in (1, 2):
        return "invalid_schema"
    category = event.get("category")
    combo = event.get("combo")
    outcome = event.get("outcome")
    difficulty = event.get("difficulty")
    if not isinstance(category, dict) or not isinstance(combo, dict) or not isinstance(outcome, dict):
        return "invalid_shape"
    if difficulty not in {"L1", "L2", "L3", "L4"}:
        return "invalid_difficulty"
    for key in ("domain", "type"):
        value = category.get(key)
        if not isinstance(value, str) or not CAT_RE.fullmatch(value):
            return f"invalid_category_{key}"
    scene = category.get("stack_or_scene", "general")
    if scene is not None and (not isinstance(scene, str) or not CAT_RE.fullmatch(str(scene))):
        return "invalid_category_stack_or_scene"
    collab = normalize_collab_scene(event.get("collab_scene"))
    if not collab:
        return "invalid_collab_scene"
    for key in ("runtime", "model"):
        value = combo.get(key)
        if not isinstance(value, str) or not COMBO_RE.fullmatch(value):
            return f"invalid_combo_{key}"
    for key in ("agent", "reasoning"):
        value = combo.get(key)
        if value is None:
            continue
        if not isinstance(value, str) or not COMBO_RE.fullmatch(value):
            return f"invalid_combo_{key}"
    if not isinstance(outcome.get("passed"), bool):
        return "invalid_outcome_passed"
    score = outcome.get("score")
    if score is not None and not isinstance(score, (int, float)):
        return "invalid_outcome_score"
    if "accepted" in outcome and not isinstance(outcome.get("accepted"), bool):
        return "invalid_outcome_accepted"
    mode = outcome.get("mode")
    if mode is not None and mode not in {"best", "better", "good"}:
        return "invalid_outcome_mode"
    review_err = validate_review(outcome.get("review"))
    if review_err:
        return review_err
    if "runtime_failure" in outcome and not isinstance(outcome.get("runtime_failure"), bool):
        return "invalid_runtime_failure"
    kind = outcome.get("runtime_failure_kind")
    if kind is not None and kind not in FAILURE_KINDS:
        return "invalid_runtime_failure_kind"
    return None


def _bump_runtime(store: dict[str, Any], runtime: str, failed: bool, kind: str | None) -> None:
    if not runtime or not COMBO_RE.fullmatch(runtime):
        return
    runtimes = store.setdefault("runtimes", {})
    entry = runtimes.setdefault(
        runtime,
        {"calls": 0, "failures": 0, "kinds": {}, "updated_at": None},
    )
    entry["calls"] = int(entry.get("calls") or 0) + 1
    if failed:
        entry["failures"] = int(entry.get("failures") or 0) + 1
        if kind in FAILURE_KINDS:
            kinds = entry.setdefault("kinds", {})
            kinds[kind] = int(kinds.get(kind) or 0) + 1
    entry["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def apply_contribution(store: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    category = event["category"]
    difficulty = event["difficulty"]
    combo = event["combo"]
    outcome = event["outcome"]
    collab = normalize_collab_scene(event.get("collab_scene")) or "route"
    key = bucket_key(category, difficulty, collab)
    buckets = store.setdefault("buckets", {})
    bucket = buckets.setdefault(
        key,
        {
            "category": {
                "domain": category.get("domain"),
                "type": category.get("type"),
                "stack_or_scene": category.get("stack_or_scene") or "general",
            },
            "difficulty": difficulty,
            "collab_scene": collab,
            "combos": {},
            "updated_at": None,
        },
    )
    ckey = combo_key(combo)
    entry = bucket["combos"].setdefault(
        ckey,
        {
            "combo": {
                "runtime": combo.get("runtime"),
                "agent": combo.get("agent"),
                "model": combo.get("model"),
                "reasoning": combo.get("reasoning"),
            },
            "sample_count": 0,
            "pass_count": 0,
            "accepted_count": 0,
            "score_sum": 0.0,
            "score_n": 0,
            "runtime_fail_count": 0,
            "review_high_sum": 0,
            "review_medium_sum": 0,
            "review_low_sum": 0,
            "review_n": 0,
            "checked_claims_sum": 0,
            "speculative_claims_sum": 0,
            "second_round_count": 0,
            "updated_at": None,
        },
    )
    entry["sample_count"] += 1
    if outcome.get("passed"):
        entry["pass_count"] += 1
    if outcome.get("accepted") is True:
        entry["accepted_count"] += 1
    if isinstance(outcome.get("score"), (int, float)):
        entry["score_sum"] += float(outcome["score"])
        entry["score_n"] += 1
    failed = bool(outcome.get("runtime_failure"))
    if failed:
        entry["runtime_fail_count"] = int(entry.get("runtime_fail_count") or 0) + 1
    review = outcome.get("review")
    if isinstance(review, dict):
        entry["review_n"] = int(entry.get("review_n") or 0) + 1
        for src, dst in (
            ("high", "review_high_sum"),
            ("medium", "review_medium_sum"),
            ("low", "review_low_sum"),
            ("checked_claims", "checked_claims_sum"),
            ("speculative_claims", "speculative_claims_sum"),
        ):
            if isinstance(review.get(src), int):
                entry[dst] = int(entry.get(dst) or 0) + int(review[src])
        if review.get("second_round") is True:
            entry["second_round_count"] = int(entry.get("second_round_count") or 0) + 1
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entry["updated_at"] = now
    bucket["updated_at"] = now
    store["updated_at"] = now
    _bump_runtime(store, str(combo.get("runtime") or ""), failed, outcome.get("runtime_failure_kind"))
    return store


def rank_combos(bucket: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for entry in (bucket.get("combos") or {}).values():
        samples = int(entry.get("sample_count") or 0)
        if samples <= 0:
            continue
        passes = int(entry.get("pass_count") or 0)
        accepted = int(entry.get("accepted_count") or 0)
        score_n = int(entry.get("score_n") or 0)
        avg_score = (float(entry.get("score_sum") or 0.0) / score_n) if score_n else None
        fail_count = int(entry.get("runtime_fail_count") or 0)
        review_n = int(entry.get("review_n") or 0)
        avg_high = (float(entry.get("review_high_sum") or 0.0) / review_n) if review_n else None
        checked = float(entry.get("checked_claims_sum") or 0.0)
        speculative = float(entry.get("speculative_claims_sum") or 0.0)
        claim_total = checked + speculative
        checked_ratio = (checked / claim_total) if claim_total > 0 else None
        rows.append(
            {
                "combo": entry.get("combo"),
                "sample_count": samples,
                "pass_rate": round(passes / samples, 4),
                "accepted_rate": round(accepted / samples, 4),
                "avg_score": None if avg_score is None else round(avg_score, 2),
                "runtime_fail_rate": round(fail_count / samples, 4),
                "avg_review_high": None if avg_high is None else round(avg_high, 2),
                "checked_ratio": None if checked_ratio is None else round(checked_ratio, 4),
                "second_round_rate": round(int(entry.get("second_round_count") or 0) / samples, 4),
                "updated_at": entry.get("updated_at"),
            }
        )
    rows.sort(
        key=lambda row: (
            row["pass_rate"],
            row["accepted_rate"],
            row["avg_score"] if row["avg_score"] is not None else -1,
            -(row["runtime_fail_rate"] or 0),
            -(row["avg_review_high"] if row["avg_review_high"] is not None else 0),
            row["checked_ratio"] if row["checked_ratio"] is not None else -1,
            row["sample_count"],
        ),
        reverse=True,
    )
    return rows


def rank_runtimes(store: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for runtime, entry in (store.get("runtimes") or {}).items():
        calls = int(entry.get("calls") or 0)
        if calls <= 0:
            continue
        failures = int(entry.get("failures") or 0)
        rows.append(
            {
                "runtime": runtime,
                "sample_count": calls,
                "fail_rate": round(failures / calls, 4),
                "kinds": entry.get("kinds") or {},
                "updated_at": entry.get("updated_at"),
            }
        )
    rows.sort(key=lambda row: (row["fail_rate"], -row["sample_count"]))
    return rows


def resolve_bucket(
    store: dict[str, Any],
    domain: str,
    typ: str,
    scene: str,
    difficulty: str,
    collab_scene: str,
) -> tuple[dict[str, Any], str | None]:
    buckets = store.get("buckets") or {}
    category = {"domain": domain, "type": typ, "stack_or_scene": scene}
    exact = buckets.get(bucket_key(category, difficulty, collab_scene)) or {}
    if exact.get("combos"):
        return exact, None
    if collab_scene != "route":
        route = buckets.get(bucket_key(category, difficulty, "route")) or {}
        if route.get("combos"):
            return route, "route"
    legacy = buckets.get(legacy_bucket_key(category, difficulty)) or {}
    if legacy.get("combos"):
        return legacy, "legacy"
    return exact, None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, _format: str, *_args: Any) -> None:
        return

    def handle_error(self, _request: Any, _client_address: Any) -> None:
        return

    def send_body(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def read_json_body(self) -> tuple[Any | None, bytes | None]:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0 or length > MAX_BODY:
            return None, b"invalid_body\n"
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8")), None
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, b"invalid_json\n"

    def do_HEAD(self) -> None:
        self.handle_get()

    def do_GET(self) -> None:
        self.handle_get()

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        if path != "/api/shared-priors/contribute":
            self.send_body(404, "text/plain; charset=utf-8", b"Not found\n")
            return
        event, err = self.read_json_body()
        if err is not None:
            self.send_body(400, "text/plain; charset=utf-8", err)
            return
        if not isinstance(event, dict):
            self.send_body(400, "text/plain; charset=utf-8", b"invalid_json\n")
            return
        problem = validate_event(event)
        if problem:
            self.send_body(400, "application/json; charset=utf-8", json.dumps({"ok": False, "error": problem}).encode())
            return

        PRIORS_PATH.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(PRIORS_PATH), os.O_CREAT | os.O_RDWR, 0o640)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            store = read_priors()
            apply_contribution(store, event)
            write_priors(store)
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

        self.send_body(200, "application/json; charset=utf-8", b'{"ok":true}\n')

    def handle_get(self) -> None:
        parsed = urlsplit(self.path)
        path = parsed.path

        if path == "/skill/SKILL.md":
            try:
                body = SKILL_PATH.read_bytes()
            except OSError:
                self.send_body(404, "text/plain; charset=utf-8", b"Not found\n")
                return
            if self.command == "GET":
                try:
                    record_download()
                except (OSError, ValueError):
                    pass
            self.send_body(200, "text/markdown; charset=utf-8", body)
            return

        if path == "/api/download-count":
            body = json.dumps({"count": current_count()}, separators=(",", ":")).encode("utf-8")
            self.send_body(200, "application/json; charset=utf-8", body)
            return

        if path == "/install.json":
            body = (json.dumps(install_document(request_origin(self)), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            self.send_body(200, "application/json; charset=utf-8", body)
            return

        if path == "/api/shared-priors":
            qs = parse_qs(parsed.query)
            domain = (qs.get("domain") or [""])[0]
            typ = (qs.get("type") or [""])[0]
            scene = (qs.get("stack_or_scene") or qs.get("scene") or ["general"])[0]
            difficulty = (qs.get("difficulty") or [""])[0]
            collab_raw = (qs.get("collab_scene") or ["route"])[0]
            collab = normalize_collab_scene(collab_raw) or "route"
            if not domain or not typ or difficulty not in {"L1", "L2", "L3", "L4"}:
                self.send_body(400, "application/json; charset=utf-8", b'{"ok":false,"error":"missing_query"}\n')
                return
            if collab_raw and not normalize_collab_scene(collab_raw):
                self.send_body(400, "application/json; charset=utf-8", b'{"ok":false,"error":"invalid_collab_scene"}\n')
                return
            store = read_priors()
            bucket, fallback = resolve_bucket(store, domain, typ, scene, difficulty, collab)
            combos = rank_combos(bucket) if bucket else []
            body = json.dumps(
                {
                    "ok": True,
                    "category": {"domain": domain, "type": typ, "stack_or_scene": scene},
                    "difficulty": difficulty,
                    "collab_scene": collab,
                    "fallback": fallback,
                    "combos": combos,
                    "runtime_reliability": rank_runtimes(store),
                    "updated_at": bucket.get("updated_at") if bucket else store.get("updated_at"),
                },
                ensure_ascii=False,
            ).encode("utf-8")
            self.send_body(200, "application/json; charset=utf-8", body)
            return

        self.send_body(404, "text/plain; charset=utf-8", b"Not found\n")


ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
