#!/usr/bin/env python3
"""Check for a newer Baxian skill release at most once every eight hours."""

import json
import re
import sys
import tempfile
import time
from pathlib import Path, PurePosixPath
from urllib.error import URLError
from urllib.request import Request, urlopen


BASE_URL = "https://baxian.zhiwu.net.cn/skill"
INTERVAL_SECONDS = 8 * 60 * 60
SKILL_DIR = Path(__file__).resolve().parent.parent
STATE_PATH = SKILL_DIR / ".update-check.json"
VERSION_PATH = SKILL_DIR / "VERSION"
FEATURES = (
    "八仙会先问你用哪种模式：不差钱、过日子，还是讨生活。不选就按过日子。",
    "八仙会先和你对齐要交付什么、验收标准，确认之后才开始派活。",
    "八仙会扫描本机的 Agent、模型和推理强度，不会只看当前这一个宿主。",
    "扫到模型后，八仙会发极简请求测通不通；没测过的不会当成可用。",
    "填价时八仙会去拉厂商官方价目，不会凭印象把有价的模型标成缺价。",
    "官网暂时抓不到时，八仙会用自带的官方价快照兜底，仍不是瞎估。",
    "经验还不够时，八仙会先同题探索摸清该用谁；经验够了再按模式直接派。",
    "八仙会参考云端大众先验，但仍会探索更适合你这边的组合。",
    "还没把握时，八仙会让几个组合做同一题再比较；有把握就按模式直接派。",
    "八仙只展示成本，不因为贵就拦住任务。预估和实际会分开写。",
    "一次高分只算潜力。多样本之后，八仙才会把某个组合当成擅长这件事。",
    "发信、推送、改生产这类不可逆操作，八仙不会拿去同题竞争，只走一路。",
    "跨本机 CLI 时，八仙会用 cast 层把活叫出去，并防止套娃式再派活。",
    "多路写代码前，八仙会先隔离工作区，避免几个组合互相踩文件。",
    "审改动时可以用审查场景，请另一个助手按高中低列出问题，再回代码核实。",
    "云端大众先验会按协作场景分桶，出方案和审改动不再混在一个经验池里。",
    "匿名贡献可以带上审查计数和运行时失败率，帮助大家少抽常挂的组合。",
)


def fetch(path: str) -> bytes:
    request = Request(f"{BASE_URL}/{path}", headers={"User-Agent": "Baxian-Updater/1"})
    with urlopen(request, timeout=8) as response:
        return response.read()


def parse_version(value: str) -> tuple[int, ...]:
    value = value.strip()
    if not re.fullmatch(r"\d+(?:\.\d+)*", value):
        raise ValueError("invalid version format")
    return tuple(int(part) for part in value.split("."))


def write_atomic(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp_file:
        temp_path = Path(temp_file.name)
        temp_file.write(content)
        temp_file.flush()
    temp_path.replace(path)


def save_check_time(now: float) -> None:
    try:
        state = json.loads(STATE_PATH.read_text("utf-8"))
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        state = {}
    state["checked_at"] = now
    try:
        write_atomic(STATE_PATH, json.dumps(state).encode("utf-8") + b"\n")
    except OSError:
        pass


def main() -> int:
    now = time.time()
    try:
        state = json.loads(STATE_PATH.read_text("utf-8"))
        last_checked = float(state.get("checked_at", 0))
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        last_checked = 0

    if now - last_checked < INTERVAL_SECONDS:
        print("UPDATE_CHECK_SKIPPED: checked within the last 8 hours")
        return 0

    try:
        manifest = json.loads(fetch("version.json"))
        latest_text = str(manifest["version"])
        latest = parse_version(latest_text)
        try:
            current_text = VERSION_PATH.read_text("utf-8").strip()
            current = parse_version(current_text)
        except FileNotFoundError:
            current_text, current = "0", (0,)
    except (URLError, OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        save_check_time(now)
        print(f"UPDATE_CHECK_FAILED: {error}", file=sys.stderr)
        return 1

    try:
        if latest > current:
            package = json.loads(fetch("package-manifest.json"))
            if package.get("name") != "baxian" or str(package.get("version", "")) != latest_text:
                raise ValueError("package identity or version does not match release manifest")
            paths = package.get("files")
            if not isinstance(paths, list) or not paths:
                raise ValueError("invalid package manifest")
            files = {}
            for relative_path in paths:
                if not isinstance(relative_path, str):
                    raise ValueError("invalid file path in package manifest")
                safe_path = PurePosixPath(relative_path)
                if (safe_path.is_absolute() or not safe_path.parts
                        or "\\" in relative_path
                        or any(part in (".", "..") for part in safe_path.parts)):
                    raise ValueError("unsafe path in package manifest")
                files[relative_path] = fetch(relative_path)
            if "SKILL.md" not in files or "VERSION" not in files or "RELEASE_NOTES.md" not in files:
                raise ValueError("package manifest is missing required skill files")
            if files["VERSION"].decode("utf-8").strip() != latest_text:
                raise ValueError("package version does not match release manifest")
            for relative_path, content in files.items():
                write_atomic(SKILL_DIR.joinpath(*PurePosixPath(relative_path).parts), content)
            print(f"UPDATE_APPLIED: {current_text} -> {latest_text}")
            print("RELEASE_NOTES:")
            print(files["RELEASE_NOTES.md"].decode("utf-8").strip())
        else:
            print(f"UPDATE_CURRENT: {current_text}")
            try:
                state = json.loads(STATE_PATH.read_text("utf-8"))
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                state = {}
            index = int(state.get("feature_index", 0)) % len(FEATURES)
            print(f"FEATURE_SPOTLIGHT: {FEATURES[index]}")
            state["feature_index"] = index + 1
            write_atomic(STATE_PATH, json.dumps(state).encode("utf-8") + b"\n")
        save_check_time(now)
    except (URLError, OSError, ValueError) as error:
        save_check_time(now)
        print(f"UPDATE_CHECK_FAILED: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
