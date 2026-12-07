#!/usr/bin/env python3
"""Fetch official API list prices for inventory models. Never invents numbers."""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
FALLBACK_CATALOG_PATH = SKILL_DIR / "data" / "official_price_catalog.json"
UA = "Baxian-PriceBot/1 (+https://baxian.zhiwu.net.cn)"
TIMEOUT = 25
# Display/compare currency is always USD. Non-USD official prices are converted.
FX_CNY_USD_URL = "https://open.er-api.com/v6/latest/CNY"
FX_FALLBACK_CNY_PER_USD = 7.10
USD_ROUND = 4

SOURCES = {
    "openai": {
        "vendor": "OpenAI",
        "url": "https://developers.openai.com/api/docs/pricing",
        "fetch_url": "https://developers.openai.com/api/docs/pricing.md",
    },
    "anthropic": {
        "vendor": "Anthropic",
        "url": "https://platform.claude.com/docs/en/about-claude/pricing",
        "fetch_url": "https://platform.claude.com/docs/en/about-claude/pricing.md",
    },
    "xai": {
        "vendor": "xAI",
        "url": "https://docs.grok.com/developers/pricing",
        "fetch_url": "https://docs.grok.com/developers/pricing.md",
    },
    "google": {
        "vendor": "Google",
        "url": "https://aistudio.google.com/docs/pricing",
        "fetch_url": "https://aistudio.google.com/docs/pricing",
    },
    "moonshot": {
        "vendor": "Moonshot",
        "url": "https://platform.kimi.ai/docs/pricing/chat",
        "fetch_url": "https://platform.kimi.ai/",
    },
    "deepseek": {
        "vendor": "DeepSeek",
        "url": "https://api-docs.deepseek.com/quick_start/pricing",
        "fetch_url": "https://api-docs.deepseek.com/quick_start/pricing.md",
    },
    "zhipu": {
        "vendor": "Zhipu",
        "url": "https://docs.bigmodel.cn/cn/guide/start/pricing",
        "fetch_url": "https://docs.bigmodel.cn/cn/guide/start/pricing.md",
    },
}

# user / gateway id -> official key used on vendor pages
ALIASES = {
    "cursor-grok-4.6": "grok-4.6",
    "k3.1-pro": "kimi-k3.1-pro",
    "k3": "kimi-k3",
    "k3-256k": "kimi-k3",
    "deepseek-v4.1-flash": "deepseek-flash",
    "deepseek-v4-flash": "deepseek-flash",
    "claude-sonnet-5-5": "Claude Sonnet 5.5",
    "claude-opus-5-5": "Claude Opus 5.5",
    "claude-fable-5-2": "Claude Fable 5.2",
    "glm-5.4": "glm-5.4",
    "glm-5.3": "glm-5.3",
    "glm-5.3-flash": "glm-5.3-flash",
    "glm-5.3-flashx": "glm-5.3-flashx",
}

ANTHROPIC_ID = {
    "Claude Fable 5.2": "claude-fable-5-2",
    "Claude Opus 5.5": "claude-opus-5-5",
    "Claude Sonnet 5.5": "claude-sonnet-5-5",
    "Claude Sonnet 5": "claude-sonnet-5",
    "Claude Haiku 5.5": "claude-haiku-5-5",
}


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/*,application/json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return response.read().decode("utf-8", "ignore")


def load_cny_to_usd_rate() -> tuple[float, str]:
    """Return (USD per 1 CNY, source note)."""
    try:
        raw = fetch(FX_CNY_USD_URL)
        data = json.loads(raw)
        usd = float((data.get("rates") or {}).get("USD"))
        if usd <= 0:
            raise ValueError("invalid USD rate")
        when = data.get("time_last_update_utc") or "live"
        return usd, f"{FX_CNY_USD_URL} ({when})"
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError, TypeError, KeyError) as exc:
        usd = 1.0 / FX_FALLBACK_CNY_PER_USD
        print(f"# fx warning: live CNY→USD failed ({exc}); using fallback 1 USD={FX_FALLBACK_CNY_PER_USD} CNY", file=sys.stderr)
        return usd, f"fallback 1 USD = {FX_FALLBACK_CNY_PER_USD} CNY"


def to_usd(amount: float | None, currency: str | None, cny_to_usd: float) -> float | None:
    if amount is None:
        return None
    cur = (currency or "USD").upper()
    if cur == "USD":
        return round(float(amount), USD_ROUND)
    if cur == "CNY":
        return round(float(amount) * cny_to_usd, USD_ROUND)
    raise ValueError(f"unsupported currency for USD normalize: {cur}")


def normalize_hit_to_usd(hit: dict[str, Any], cny_to_usd: float, fx_source: str) -> dict[str, Any]:
    """Return a copy with USD list prices; keep original_* when converted."""
    out = dict(hit)
    native = (hit.get("currency") or "USD").upper()
    if native == "USD":
        out["currency"] = "USD"
        for key in ("input_per_mtok", "output_per_mtok", "cache_read_per_mtok", "cache_write_per_mtok"):
            if out.get(key) is not None:
                out[key] = round(float(out[key]), USD_ROUND)
        return out

    out["original_currency"] = native
    out["original_input_per_mtok"] = hit.get("input_per_mtok")
    out["original_output_per_mtok"] = hit.get("output_per_mtok")
    out["original_cache_read_per_mtok"] = hit.get("cache_read_per_mtok")
    out["original_cache_write_per_mtok"] = hit.get("cache_write_per_mtok")
    out["fx_rate_to_usd"] = cny_to_usd if native == "CNY" else None
    out["fx_source"] = fx_source
    out["currency"] = "USD"
    out["input_per_mtok"] = to_usd(hit.get("input_per_mtok"), native, cny_to_usd)
    out["output_per_mtok"] = to_usd(hit.get("output_per_mtok"), native, cny_to_usd)
    out["cache_read_per_mtok"] = to_usd(hit.get("cache_read_per_mtok"), native, cny_to_usd)
    out["cache_write_per_mtok"] = to_usd(hit.get("cache_write_per_mtok"), native, cny_to_usd)
    note = hit.get("notes") or ""
    conv = (
        f"Converted from {native} official list price to USD "
        f"(rate {cny_to_usd:.6f} USD/CNY via {fx_source}). "
        f"Original: in {hit.get('input_per_mtok')} / out {hit.get('output_per_mtok')} {native}/MTok."
    )
    out["notes"] = f"{conv} {note}".strip()
    return out


def money(cell: str) -> float | None:
    cell = cell.strip()
    if not cell or cell in {"-", "—", "N/A", "n/a", "不支持"}:
        return None
    if "免费" in cell:
        return 0.0
    match = re.search(r"\$?\s*([0-9]+(?:\.[0-9]+)?)", cell.replace(",", ""))
    return float(match.group(1)) if match else None


def zhipu_model_id(name: str) -> str:
    name = re.sub(r"<[^>]+>", "", name).strip()
    name = name.split()[0] if name else ""
    return name.lower().replace("_", "-")


def parse_md_tables(text: str) -> list[list[str]]:
    tables: list[list[str]] = []
    rows: list[list[str]] = []
    for line in text.splitlines():
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in cells):
                continue
            rows.append(cells)
        elif rows:
            tables.append(rows)
            rows = []
    if rows:
        tables.append(rows)
    return tables


def index_openai(text: str) -> dict[str, dict[str, Any]]:
    """Use Standard tier only. Batch/Fast/Ultrafast tables come later and must not overwrite."""
    out: dict[str, dict[str, Any]] = {}
    # Cut before non-standard processing tiers when headings exist.
    cut = len(text)
    for marker in ("### Batch pricing data", "\nBatch\n", "### Fast pricing data", "### Ultrafast"):
        idx = text.find(marker)
        if idx != -1:
            cut = min(cut, idx)
    standard = text[:cut]
    for table in parse_md_tables(standard):
        if not table:
            continue
        header = [h.lower() for h in table[0]]
        if "model" not in header:
            continue
        if "short context input" in header and "short context output" in header:
            i_in = header.index("short context input")
            i_out = header.index("short context output")
            i_cache = header.index("short context cached input") if "short context cached input" in header else None
            i_write = header.index("short context 30m write") if "short context 30m write" in header else None
            for row in table[1:]:
                if len(row) <= max(i_in, i_out):
                    continue
                model = row[0].split("(")[0].split()[0].strip("`")
                if not (model.startswith("gpt-") or model.startswith("o")):
                    continue
                if model in out:
                    continue
                out[model] = {
                    "maps_to_official_model": model,
                    "vendor": "OpenAI",
                    "input_per_mtok": money(row[i_in]),
                    "output_per_mtok": money(row[i_out]),
                    "cache_read_per_mtok": money(row[i_cache]) if i_cache is not None and i_cache < len(row) else None,
                    "cache_write_per_mtok": money(row[i_write]) if i_write is not None and i_write < len(row) else None,
                    "context_tier": "standard_short",
                    "source_url": SOURCES["openai"]["url"],
                }
        elif "input" in header and "output" in header and "short context input" not in header:
            i_in = next(i for i, h in enumerate(header) if h == "input" or h.startswith("input "))
            i_out = next(i for i, h in enumerate(header) if h == "output" or h.startswith("output "))
            i_cache = next((i for i, h in enumerate(header) if "cached" in h), None)
            for row in table[1:]:
                if len(row) <= max(i_in, i_out):
                    continue
                model = row[0].split("(")[0].split()[0].strip("`")
                if model in out:
                    continue
                if not (model.startswith("gpt-") or model.startswith("o")):
                    continue
                out[model] = {
                    "maps_to_official_model": model,
                    "vendor": "OpenAI",
                    "input_per_mtok": money(row[i_in]),
                    "output_per_mtok": money(row[i_out]),
                    "cache_read_per_mtok": money(row[i_cache]) if i_cache is not None and i_cache < len(row) else None,
                    "cache_write_per_mtok": None,
                    "context_tier": "standard",
                    "source_url": SOURCES["openai"]["url"],
                }
    return out


def index_anthropic(text: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for table in parse_md_tables(text):
        if not table:
            continue
        header = [h.lower() for h in table[0]]
        if "model" not in header or "base input tokens" not in header:
            continue
        i_in = header.index("base input tokens")
        i_out = header.index("output tokens")
        i_cache = header.index("cache hits and refreshes") if "cache hits and refreshes" in header else None
        i_write = header.index("5m cache writes") if "5m cache writes" in header else None
        for row in table[1:]:
            name = re.sub(r"<[^>]+>", "", row[0]).split("(")[0].strip()
            if not name.startswith("Claude "):
                continue
            model_id = ANTHROPIC_ID.get(name) or re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
            out[name] = {
                "maps_to_official_model": name,
                "vendor": "Anthropic",
                "input_per_mtok": money(row[i_in]),
                "output_per_mtok": money(row[i_out]),
                "cache_read_per_mtok": money(row[i_cache]) if i_cache is not None else None,
                "cache_write_per_mtok": money(row[i_write]) if i_write is not None else None,
                "context_tier": "standard",
                "source_url": SOURCES["anthropic"]["url"],
            }
            out[model_id] = out[name]
    return out


def index_xai(text: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for table in parse_md_tables(text):
        if not table:
            continue
        header = [h.lower() for h in table[0]]
        if "model" not in header:
            continue
        if "input / 1m tokens" not in header or "output / 1m tokens" not in header:
            continue
        i_in = header.index("input / 1m tokens")
        i_out = header.index("output / 1m tokens")
        i_cache = header.index("cached input / 1m tokens") if "cached input / 1m tokens" in header else None
        for row in table[1:]:
            raw = row[0]
            # Prefer the <200k / standard tier row
            if "≥" in raw or ">=" in raw:
                continue
            model = raw.split()[0].strip("`")
            if not model.startswith("grok-"):
                continue
            out[model] = {
                "maps_to_official_model": model,
                "vendor": "xAI",
                "input_per_mtok": money(row[i_in]),
                "output_per_mtok": money(row[i_out]),
                "cache_read_per_mtok": money(row[i_cache]) if i_cache is not None else None,
                "cache_write_per_mtok": None,
                "context_tier": "standard_lt_200k",
                "source_url": SOURCES["xai"]["url"],
            }
    return out


def index_deepseek(text: str) -> dict[str, dict[str, Any]]:
    # Transposed markdown table: first column is metric, later columns are models.
    rows = []
    for table in parse_md_tables(text):
        if table and any("deepseek" in c.lower() for c in table[0]):
            rows = table
            break
    if not rows:
        return {}
    header = rows[0]
    out: dict[str, dict[str, Any]] = {}
    for col, label in enumerate(header):
        if col == 0:
            continue
        key = label.strip().lower()
        key = re.sub(r"\(.*?\)", "", key).strip()
        if "flash" in key:
            official = "deepseek-flash"
        elif "pro" in key:
            official = "deepseek-v4-pro"
        else:
            continue
        metrics: dict[str, str] = {}
        for row in rows[1:]:
            if len(row) <= col:
                continue
            metric = " ".join(row[:3]).lower() if len(row) > 3 else row[0].lower()
            # DeepSeek table repeats MODEL/metric labels across first three cols
            left = [c.strip() for c in row[:-2]] if len(row) >= 4 else [row[0]]
            metric = " / ".join(left).lower()
            metrics[metric] = row[col]
        # Prefer PEAK cache-miss input / peak output
        inp = None
        outp = None
        cache = None
        for metric, value in metrics.items():
            if "cache miss" in metric and "peak" in metric and "input" in metric:
                inp = money(value)
            elif "output" in metric and "peak" in metric:
                outp = money(value)
            elif "cache hit" in metric and "peak" in metric and "input" in metric:
                cache = money(value)
        if inp is None or outp is None:
            # fallback scan
            for metric, value in metrics.items():
                if inp is None and "cache miss" in metric and "input" in metric:
                    inp = money(value)
                if outp is None and "output" in metric and "off-peak" not in metric:
                    outp = money(value)
        out[official] = {
            "maps_to_official_model": official,
            "vendor": "DeepSeek",
            "input_per_mtok": inp,
            "output_per_mtok": outp,
            "cache_read_per_mtok": cache,
            "cache_write_per_mtok": None,
            "context_tier": "peak",
            "source_url": SOURCES["deepseek"]["url"],
            "notes": "Official peak rates; off-peak is half. Use model id deepseek-flash on DeepSeek API.",
        }
        if official == "deepseek-flash":
            out["deepseek-v4.1-flash"] = out[official]
    return out


def index_moonshot(html: str) -> dict[str, dict[str, Any]]:
    plain = re.sub(r"<script[\s\S]*?</script>", " ", html, flags=re.I)
    plain = re.sub(r"<style[\s\S]*?</style>", " ", plain, flags=re.I)
    plain = html_lib.unescape(re.sub(r"<[^>]+>", "\n", plain))
    lines = [re.sub(r"\s+", " ", line).strip() for line in plain.splitlines()]
    lines = [line for line in lines if line]
    out: dict[str, dict[str, Any]] = {}

    def grab(start_idx: int) -> dict[str, float | None]:
        blob = "\n".join(lines[start_idx : start_idx + 20])
        def after(label: str) -> float | None:
            m = re.search(rf"{label}\s*\n?\s*\$([0-9.]+)\s*/\s*MTok", blob, re.I)
            return float(m.group(1)) if m else None
        return {
            "input_per_mtok": after("Input"),
            "output_per_mtok": after("Output"),
            "cache_write_per_mtok": after("Cache Write"),
            "cache_read_per_mtok": after("Cache Hit"),
        }

    for i, line in enumerate(lines):
        if line in {"K3.1 Pro", "Kimi K3.1 Pro"} or line == "K3.1 Pro Highspeed":
            rates = grab(i)
            if line.endswith("Highspeed"):
                key = "kimi-k3.1-pro-highspeed"
                name = "Kimi K3.1 Pro Highspeed"
            else:
                key = "kimi-k3.1-pro"
                name = "Kimi K3.1 Pro"
            if rates["input_per_mtok"] is None:
                continue
            out[key] = {
                "maps_to_official_model": name,
                "vendor": "Moonshot",
                "input_per_mtok": rates["input_per_mtok"],
                "output_per_mtok": rates["output_per_mtok"],
                "cache_read_per_mtok": rates["cache_read_per_mtok"],
                "cache_write_per_mtok": rates["cache_write_per_mtok"],
                "context_tier": "standard",
                "source_url": SOURCES["moonshot"]["url"],
            }
        if re.fullmatch(r"K3", line) or line == "Kimi K3":
            rates = grab(i)
            if rates["input_per_mtok"] is None:
                continue
            out["kimi-k3"] = {
                "maps_to_official_model": "Kimi K3",
                "vendor": "Moonshot",
                "input_per_mtok": rates["input_per_mtok"],
                "output_per_mtok": rates["output_per_mtok"],
                "cache_read_per_mtok": rates["cache_read_per_mtok"],
                "cache_write_per_mtok": rates["cache_write_per_mtok"],
                "context_tier": "standard",
                "source_url": SOURCES["moonshot"]["url"],
            }
    # common aliases
    if "kimi-k3.1-pro" in out:
        out["k3.1-pro"] = out["kimi-k3.1-pro"]
    if "kimi-k3" in out:
        out["k3"] = out["kimi-k3"]
        out["k3-256k"] = out["kimi-k3"]
    return out


def index_google(html: str) -> dict[str, dict[str, Any]]:
    text = html_lib.unescape(html)
    out: dict[str, dict[str, Any]] = {}
    for model in ("gemini-4-neon", "gemini-4-carbon", "gemini-4-hydrogen", "gemini-3.5-flash-lite"):
        marker = f"`{model}`"
        idx = text.find(marker)
        if idx < 0:
            continue
        chunk = text[idx : idx + 2500]
        prices = re.findall(r"\$([0-9]+(?:\.[0-9]+)?)", chunk)
        if len(prices) < 2:
            continue
        out[model] = {
            "maps_to_official_model": model,
            "vendor": "Google",
            "input_per_mtok": float(prices[0]),
            "output_per_mtok": float(prices[1]),
            "cache_read_per_mtok": float(prices[2]) if len(prices) > 2 else None,
            "cache_write_per_mtok": None,
            "context_tier": "paid_standard",
            "source_url": SOURCES["google"]["url"],
        }
    return out


def index_zhipu(text: str) -> dict[str, dict[str, Any]]:
    """Zhipu/BigModel official prices are CNY per million tokens."""
    out: dict[str, dict[str, Any]] = {}
    for table in parse_md_tables(text):
        if not table:
            continue
        header = [h.lower() for h in table[0]]
        if "模型名称" not in header and "model" not in header:
            # Chinese headers
            joined = " ".join(header)
            if "输入单价" not in joined or "输出单价" not in joined:
                continue
        try:
            i_name = next(i for i, h in enumerate(header) if "模型" in h or h == "model")
            i_in = next(i for i, h in enumerate(header) if "输入单价" in h or h == "input")
            i_out = next(i for i, h in enumerate(header) if "输出单价" in h or h == "output")
        except StopIteration:
            continue
        i_cache = next((i for i, h in enumerate(header) if "缓存命中" in h), None)
        for row in table[1:]:
            if len(row) <= max(i_in, i_out, i_name):
                continue
            raw_name = re.sub(r"<[^>]+>", "", row[i_name]).strip()
            # Prefer base tier rows; skip explicit long-context-only variants if base exists later.
            if "输入长度" in raw_name and "≥" in raw_name:
                continue
            if "输入长度" in raw_name and "[0" not in raw_name and "0," not in raw_name:
                # keep first tier only when name embeds length; normalize display name
                pass
            display = raw_name.split("输入")[0].strip() or raw_name
            mid = zhipu_model_id(display)
            if not mid.startswith("glm-") and not mid.startswith("cog"):
                continue
            inp = money(row[i_in])
            outp = money(row[i_out])
            if inp is None or outp is None:
                continue
            if mid in out:
                continue
            entry = {
                "maps_to_official_model": display.split()[0],
                "vendor": "Zhipu",
                "currency": "CNY",
                "input_per_mtok": inp,
                "output_per_mtok": outp,
                "cache_read_per_mtok": money(row[i_cache]) if i_cache is not None and i_cache < len(row) else None,
                "cache_write_per_mtok": None,
                "context_tier": "standard",
                "source_url": SOURCES["zhipu"]["url"],
                "notes": "Official BigModel list price in CNY/MTok (access channel ignored for acquisition).",
            }
            out[mid] = entry
            out[display.split()[0]] = entry
    return out


def load_live_catalog(cny_to_usd: float, fx_source: str) -> dict[str, dict[str, Any]]:
    catalog: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    loaders = {
        "openai": index_openai,
        "anthropic": index_anthropic,
        "xai": index_xai,
        "deepseek": index_deepseek,
        "moonshot": index_moonshot,
        "google": index_google,
        "zhipu": index_zhipu,
    }
    for key, loader in loaders.items():
        try:
            body = fetch(SOURCES[key]["fetch_url"])
            for model_key, hit in loader(body).items():
                catalog[model_key] = normalize_hit_to_usd(hit, cny_to_usd, fx_source)
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            errors.append(f"{key}: {exc}")
    if errors:
        print("# fetch warnings:", "; ".join(errors), file=sys.stderr)
    return catalog


def load_fallback_catalog(cny_to_usd: float, fx_source: str) -> tuple[dict[str, dict[str, Any]], str | None]:
    """Bundled official list-price snapshot shipped with the skill."""
    if not FALLBACK_CATALOG_PATH.is_file():
        return {}, None
    try:
        data = json.loads(FALLBACK_CATALOG_PATH.read_text())
    except json.JSONDecodeError:
        return {}, None
    snapshot_at = data.get("snapshot_at")
    prices = data.get("prices") or {}
    out: dict[str, dict[str, Any]] = {}
    if isinstance(prices, dict):
        for key, hit in prices.items():
            if not isinstance(hit, dict):
                continue
            if hit.get("input_per_mtok") is None or hit.get("output_per_mtok") is None:
                continue
            # Snapshot may still store native CNY; normalize at read time.
            out[key] = normalize_hit_to_usd(dict(hit), cny_to_usd, fx_source)
    return out, snapshot_at


def resolve_official_key(model_id: str) -> str:
    return ALIASES.get(model_id, model_id)


def lookup_price(
    model_id: str,
    live: dict[str, dict[str, Any]],
    fallback: dict[str, dict[str, Any]],
) -> tuple[dict[str, Any] | None, str]:
    official = resolve_official_key(model_id)
    for key in (official, model_id):
        hit = live.get(key)
        if hit and hit.get("input_per_mtok") is not None and hit.get("output_per_mtok") is not None:
            return hit, "official"
    for key in (official, model_id):
        hit = fallback.get(key)
        if hit and hit.get("input_per_mtok") is not None and hit.get("output_per_mtok") is not None:
            return hit, "official_fallback"
    return None, "missing"


def build_entry(
    model_id: str,
    live: dict[str, dict[str, Any]],
    fallback: dict[str, dict[str, Any]],
    today: str,
    fallback_snapshot_at: str | None,
) -> dict[str, Any]:
    official = resolve_official_key(model_id)
    hit, source_type = lookup_price(model_id, live, fallback)
    base = {
        "price_id": f"price_{model_id}_{today.replace('-', '')}",
        "model_id": model_id,
        "maps_to_official_model": official,
        "currency": "USD",
        "verified_at": today if source_type == "official" else (fallback_snapshot_at or today),
    }
    if not hit or source_type == "missing":
        return {
            **base,
            "vendor": None,
            "input_per_mtok": None,
            "output_per_mtok": None,
            "cache_read_per_mtok": None,
            "cache_write_per_mtok": None,
            "context_tier": None,
            "source_type": "missing",
            "source_url": None,
            "missing_price": True,
            "notes": "Live fetch and bundled official catalog both missed this model; await user fill. Do not invent.",
        }
    notes = hit.get("notes") or "Official list price (access channel ignored for acquisition)."
    if source_type == "official_fallback":
        notes = (
            f"Bundled official snapshot fallback"
            f"{f' (snapshot {fallback_snapshot_at})' if fallback_snapshot_at else ''}; "
            "live page did not yield a price. " + notes
        )
    entry = {
        **base,
        "vendor": hit.get("vendor"),
        "currency": "USD",
        "maps_to_official_model": hit.get("maps_to_official_model", official),
        "input_per_mtok": hit["input_per_mtok"],
        "output_per_mtok": hit["output_per_mtok"],
        "cache_read_per_mtok": hit.get("cache_read_per_mtok"),
        "cache_write_per_mtok": hit.get("cache_write_per_mtok"),
        "context_tier": hit.get("context_tier"),
        "source_type": source_type,
        "source_url": hit.get("source_url"),
        "missing_price": False,
        "notes": notes,
    }
    for key in (
        "original_currency",
        "original_input_per_mtok",
        "original_output_per_mtok",
        "original_cache_read_per_mtok",
        "original_cache_write_per_mtok",
        "fx_rate_to_usd",
        "fx_source",
    ):
        if hit.get(key) is not None:
            entry[key] = hit[key]
    return entry


def read_model_ids(models_json: Path | None, cli_ids: list[str]) -> list[str]:
    """Prefer explicit CLI ids; otherwise read the user's discovered inventory."""
    ids: list[str] = []
    if cli_ids:
        ids.extend(cli_ids)
        return ids
    if models_json and models_json.is_file() and models_json.name != "null":
        try:
            data = json.loads(models_json.read_text())
        except json.JSONDecodeError:
            return ids
        for item in data.get("models", []):
            mid = item.get("id")
            # Prefer currently available / known models; still include others so draft is complete.
            if mid and mid not in ids:
                ids.append(mid)
    return ids


def merge_preserve_manual(existing: dict[str, Any] | None, fresh: list[dict[str, Any]]) -> dict[str, Any]:
    by_id = {p["model_id"]: p for p in (existing or {}).get("prices", []) if isinstance(p, dict) and "model_id" in p}
    merged = []
    seen = set()
    for item in fresh:
        mid = item["model_id"]
        old = by_id.get(mid)
        if old and old.get("user_overridden") and old.get("source_type") == "manual":
            merged.append(old)
        else:
            merged.append(item)
        seen.add(mid)
    for mid, old in by_id.items():
        if mid not in seen:
            merged.append(old)
    return {
        "version": 1,
        "currency": "USD",
        "update_policy": "daily",
        "source_priority": ["official", "official_fallback", "manual"],
        "verified_batch_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "notes": "All list prices normalized to USD/MTok. Live fetch first, then bundled official_price_catalog.json fallback. Non-USD official pages keep original_* + fx_*. Host/channel billing may differ.",
        "prices": merged,
        "acquisition_policy": "official_live_then_bundled_fallback_then_user_override",
        "currency": "USD",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch official model list prices")
    parser.add_argument("models", nargs="*", help="model ids; default: ~/.baxian/models.json")
    parser.add_argument("--models-json", type=Path, default=Path.home() / ".baxian" / "models.json")
    parser.add_argument("--existing", type=Path, default=Path.home() / ".baxian" / "pricing.json")
    parser.add_argument("--out", type=Path, help="write pricing.json draft here")
    parser.add_argument("--table", action="store_true", help="also print markdown table to stdout")
    args = parser.parse_args()

    model_ids = read_model_ids(args.models_json, args.models)
    if not model_ids:
        print("no models to price", file=sys.stderr)
        return 2

    cny_to_usd, fx_source = load_cny_to_usd_rate()
    print(f"# fx CNY→USD = {cny_to_usd:.6f} via {fx_source}", file=sys.stderr)
    live = load_live_catalog(cny_to_usd, fx_source)
    fallback, fallback_snapshot_at = load_fallback_catalog(cny_to_usd, fx_source)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    prices = [build_entry(mid, live, fallback, today, fallback_snapshot_at) for mid in model_ids]

    existing = None
    if args.existing.is_file():
        existing = json.loads(args.existing.read_text())
    draft = merge_preserve_manual(existing, prices)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n")

    if args.table or not args.out:
        print("| model | official | input | output | source |")
        print("| --- | --- | ---: | ---: | --- |")
        for item in prices:
            print(
                f"| {item['model_id']} | {item.get('maps_to_official_model')} | "
                f"{item.get('input_per_mtok') if item.get('input_per_mtok') is not None else '—'} | "
                f"{item.get('output_per_mtok') if item.get('output_per_mtok') is not None else '—'} | "
                f"{item.get('source_type')} |"
            )

    found = sum(1 for p in prices if not p.get("missing_price"))
    live_hits = sum(1 for p in prices if p.get("source_type") == "official")
    fallback_hits = sum(1 for p in prices if p.get("source_type") == "official_fallback")
    print(
        f"# priced {found}/{len(prices)} models "
        f"(live={live_hits}, fallback={fallback_hits}, "
        f"live_keys={len(live)}, fallback_keys={len(fallback)})",
        file=sys.stderr,
    )
    return 0 if found else 1


if __name__ == "__main__":
    raise SystemExit(main())
