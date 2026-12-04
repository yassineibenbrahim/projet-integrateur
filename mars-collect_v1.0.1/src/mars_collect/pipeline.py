"""Pipeline : Collector -> Normalizer -> PrivacyGuard -> Validator -> Writer, avec journal.

Une cible (ex. une vidéo) est traitée par tous les collecteurs de sa source : le rapport de
couverture dit ensuite, cible par cible, ce qui a été obtenu et ce qui manque.
"""
from __future__ import annotations

import json
import os
import time
from collections import Counter
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from .base import TERMINAL_STATUSES
from .normalizers import NormalizeError, clean_text, normalize
from .privacy import PrivacyGuard, PrivacyPolicy
from .registry import build_collector
from .schema import Document
from .writer import Checkpoint, CorpusWriter

MAX_LOGGED_ERRORS = 20


class ConfigError(ValueError):
    pass


def validate_config(config: dict) -> None:
    if not isinstance(config.get("sources"), list) or not config["sources"]:
        raise ConfigError("`sources` doit être une liste non vide")
    for i, src in enumerate(config["sources"]):
        for key in ("platform", "targets", "collectors"):
            if key not in src:
                raise ConfigError(f"sources[{i}]: clé `{key}` manquante")
        if not src["targets"]:
            raise ConfigError(f"sources[{i}]: `targets` est vide")


def _build_collectors(source: dict, env: Mapping[str, str], overrides: dict):
    built = []
    for name, opts in source["collectors"].items():
        opts = dict(opts or {})
        if opts.pop("enabled", True) is False:
            continue
        if "api_key_env" in opts:
            opts["api_key"] = env.get(opts.pop("api_key_env"), "")
        opts.update(overrides.get(name, {}))
        try:
            built.append((name, build_collector(name, opts)))
        except (KeyError, TypeError, ValueError) as exc:
            raise ConfigError(f"collecteur `{name}` : {exc}") from None
    return built


def run(
    config: dict,
    *,
    env: Mapping[str, str] | None = None,
    overrides: dict | None = None,
    force: bool = False,
) -> dict:
    """Exécute la collecte décrite par `config`. Renvoie le journal d'exécution (aussi écrit en JSON)."""
    validate_config(config)
    env = os.environ if env is None else env
    overrides = overrides or {}
    out_dir = Path(config.get("output_dir", "data/out"))
    guard = PrivacyGuard.from_env(env, config.get("salt_env", "MARS_ANONYMIZATION_SALT"))
    try:
        policy = PrivacyPolicy.from_config(config.get("privacy"))
    except (ValueError, TypeError) as exc:
        raise ConfigError(str(exc)) from None
    checkpoint = Checkpoint(out_dir / "checkpoint.json")

    started = datetime.now(timezone.utc)
    t_start = time.perf_counter()
    run_id = started.strftime("%Y%m%dT%H%M%SZ")
    entries: list[dict] = []
    totals: Counter = Counter()
    quota: dict[str, int] = {}

    with CorpusWriter(out_dir / "corpus.jsonl") as writer:
        for source in config["sources"]:
            collectors = _build_collectors(source, env, overrides)
            for target in source["targets"]:
                for cname, collector in collectors:
                    key = f"{cname}|{target}"
                    entry = {"platform": source["platform"], "target": target, "collector": cname}
                    if not force and checkpoint.is_done(key):
                        entries.append({**entry, "status": "skipped_done"})
                        continue
                    if collector.exhausted:
                        entries.append({**entry, "status": "skipped_quota"})
                        continue
                    entry.update(_run_target(collector, target, guard, policy, writer, started))
                    entries.append(entry)
                    totals.update(entry["written"])
                    if entry["status"] in TERMINAL_STATUSES:
                        checkpoint.mark_done(key)
            for cname, collector in collectors:
                quota[cname] = quota.get(cname, 0) + collector.quota_used

    coverage = Counter(f"{e['collector']}:{e['status']}" for e in entries)
    log = {
        "run_id": run_id,
        "started_at": started.isoformat(),
        "duration_s": round(time.perf_counter() - t_start, 3),
        "documents_written": dict(totals),
        "quota_used": quota,
        "coverage": dict(coverage),
        "targets": entries,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"run_{run_id}.json").write_text(
        json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return log


def _run_target(collector, target, guard, policy, writer, now) -> dict:
    t0 = time.perf_counter()
    written: Counter = Counter()
    counts: Counter = Counter()
    errors: list[str] = []

    def reject(reason: str) -> None:
        counts["rejected"] += 1
        if len(errors) < MAX_LOGGED_ERRORS:
            errors.append(reason)

    try:
        for raw in collector.collect(target):
            try:
                cand = normalize(raw)
                text = clean_text(cand.text)
                if not text:
                    counts["skipped_empty"] += 1
                    continue
                doc = Document(
                    doc_id=policy.doc_id(guard, cand.source, cand.type.value, cand.ext_id),
                    source=cand.source,
                    type=cand.type,
                    text=guard.scrub_text(text),
                    author_pseudo=guard.pseudonymize(cand.source, cand.author_raw),
                    date=policy.apply_date(cand.date),
                    parent_id=(
                        policy.doc_id(guard, cand.source, cand.parent[0].value, cand.parent[1])
                        if cand.parent
                        else None
                    ),
                    collected_at=now,
                    tool=raw.tool,
                    tool_version=raw.tool_version,
                    metadata=guard.scrub_value(policy.apply_metadata(cand.metadata)),
                )
            except (NormalizeError, ValidationError, KeyError) as exc:
                reject(f"{raw.kind}: {type(exc).__name__}")
                continue
            if writer.write(doc):
                written[doc.type.value] += 1
            else:
                counts["duplicates"] += 1
    except Exception as exc:  # un collecteur défaillant ne doit pas arrêter les autres cibles
        collector.set_status(target, "error", f"{type(exc).__name__}")

    status = collector.statuses.get(target)
    code, detail, status_errors = (status.code, status.detail, status.errors) if status else ("ok", "", [])
    return {
        "status": code,
        "detail": detail,
        "errors": (status_errors + errors)[:MAX_LOGGED_ERRORS],
        "written": dict(written),
        "duplicates": counts["duplicates"],
        "rejected": counts["rejected"],
        "skipped_empty": counts["skipped_empty"],
        "seconds": round(time.perf_counter() - t0, 3),
    }
