from __future__ import annotations

import argparse
import sys

import yaml

from . import pipeline, registry
from .privacy import PrivacyConfigError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mars-collect", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="lancer la collecte décrite par un fichier YAML")
    run.add_argument("--config", required=True)
    run.add_argument("--force", action="store_true", help="ignorer le checkpoint (les doublons restent évités)")
    sub.add_parser("list-collectors", help="lister les collecteurs disponibles")
    args = parser.parse_args(argv)

    if args.cmd == "list-collectors":
        for name, cls in sorted(registry.available().items()):
            print(f"{name:20} plateforme={cls.platform:8} capacités={sorted(cls.capabilities)}")
        return 0

    with open(args.config, encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    try:
        log = pipeline.run(config, force=args.force)
    except (PrivacyConfigError, pipeline.ConfigError) as exc:
        print(f"Erreur de configuration : {exc}", file=sys.stderr)
        return 2

    print(f"Exécution {log['run_id']} en {log['duration_s']} s")
    print("Documents écrits :", log["documents_written"] or "aucun")
    for e in log["targets"]:
        w = sum(e.get("written", {}).values())
        print(f"  {e['collector']:18} {e['target'][:40]:40} {e['status']:18} {w} docs  {e.get('detail', '')}")
    if log["quota_used"]:
        print("Quota consommé :", log["quota_used"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
