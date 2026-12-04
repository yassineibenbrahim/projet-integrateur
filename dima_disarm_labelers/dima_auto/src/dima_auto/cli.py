from __future__ import annotations

import argparse
import json
from pathlib import Path

from dima_auto import __version__
from dima_auto.catalog import DIMA_COMMIT, load_catalog, project_root
from dima_auto.evaluate import render_markdown, run_gold
from dima_auto.featurize import featurize
from dima_auto.keywords import selection_ids
from dima_auto.pipeline import analyze


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="dima-auto",
        description="Analyse locale de messages de forum avec la matrice DIMA (M82 Project).",
    )
    parser.add_argument("--version", action="version", version=f"dima-auto {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    list_cmd = sub.add_parser("list", help="Affiche les techniques du snapshot DIMA.")
    list_cmd.add_argument("--selected", action="store_true", help="N'affiche que la sélection.")
    list_cmd.set_defaults(func=cmd_list)

    analyze_cmd = sub.add_parser("analyze", help="Analyse une URL, un HTML, un JSON ou un texte.")
    analyze_cmd.add_argument("source")
    analyze_cmd.add_argument("-o", "--output", required=True, help="Rapport JSON complet.")
    analyze_cmd.add_argument("--selection", type=Path, help="YAML de sélection (défaut : config/selection.yaml).")
    analyze_cmd.add_argument("--detector", choices=("keywords", "llm"), default="keywords")
    analyze_cmd.add_argument("--name", default="Analyse automatique DIMA", help="Nom de campagne Navigator.")
    analyze_cmd.add_argument("--period", default="", help="Période d'observation.")
    analyze_cmd.add_argument("--context", default="", help="Contexte général du rapport.")
    analyze_cmd.add_argument(
        "--ignore-robots",
        action="store_true",
        help="Ne pas consulter robots.txt. À n'utiliser que sur une source déjà autorisée.",
    )
    analyze_cmd.set_defaults(func=cmd_analyze)

    evaluate_cmd = sub.add_parser("evaluate", help="Précision, rappel et sondes sur le jeu fictif.")
    evaluate_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Fichier Markdown (défaut : outputs/evaluation.md).",
    )
    evaluate_cmd.set_defaults(func=cmd_evaluate)

    features_cmd = sub.add_parser(
        "featurize",
        help="Ajoute les colonnes DIMA, hors DIMA et DISARM à un CSV ou un JSON.",
    )
    features_cmd.add_argument("source", help="CSV ou JSON du jeu de données.")
    features_cmd.add_argument("-o", "--output", required=True, help="CSV ou JSON enrichi.")
    features_cmd.add_argument("--text-column", help="Colonne du texte. Défaut : text, texte, content, body, message.")
    features_cmd.add_argument("--author-column", help="Colonne auteur, si elle existe.")
    features_cmd.add_argument("--id-column", help="Colonne identifiant, si elle existe.")
    features_cmd.set_defaults(func=cmd_featurize)

    args = parser.parse_args(argv)
    args.func(args)


def cmd_list(args: argparse.Namespace) -> None:
    root = project_root()
    catalog = load_catalog(root)
    selected = {tech_id: why for tech_id, why in selection_ids(root)}
    print(f"DIMA snapshot {DIMA_COMMIT} — {len(catalog)} techniques")
    for tech_id in sorted(catalog):
        if args.selected and tech_id not in selected:
            continue
        technique = catalog[tech_id]
        mark = "sélection" if tech_id in selected else "hors sélection"
        print(f"{technique.phase}\t{technique.tactic_id}\t{technique.id}\t{technique.name}\t{mark}")
        if args.selected:
            print(f"    {selected[tech_id]}")


def cmd_analyze(args: argparse.Namespace) -> None:
    result = analyze(
        args.source,
        detector_name=args.detector,
        selection_path=args.selection,
        title=args.name,
        date=args.period,
        context=args.context,
        respect_robots=not args.ignore_robots,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    navigator_path = output.with_suffix(".navigator.json")
    navigator_path.write_text(
        json.dumps(result["navigator_report"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    summary_path = output.with_suffix(".md")
    summary_path.write_text(result["summary_markdown"], encoding="utf-8")
    flagged = sum(1 for post in result["posts"] if post["techniques"])
    print(
        f"{len(result['posts'])} message(s), {flagged} avec au moins une technique DIMA. "
        f"Rapport : {output} ; import Navigator : {navigator_path} ; résumé : {summary_path}"
    )


def cmd_featurize(args: argparse.Namespace) -> None:
    summary = featurize(
        args.source,
        args.output,
        text_column=args.text_column,
        author_column=args.author_column,
        id_column=args.id_column,
    )
    print(
        f"{summary['rows']} ligne(s), {summary['flagged_dima']} avec au moins une technique DIMA. "
        f"Colonne texte : {summary['text_column']}. Fichier : {summary['output']}"
    )


def cmd_evaluate(args: argparse.Namespace) -> None:
    evaluation = run_gold()
    text = render_markdown(evaluation)
    output = args.output or (project_root() / "outputs" / "evaluation.md")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    dima = evaluation["dima"]
    missed = sum(1 for probe in evaluation["probes"] if probe["missed_hope"])
    print(
        f"DIMA précision {dima['precision']:.3f}, rappel {dima['recall']:.3f}, "
        f"faux positifs {dima['fp']}, sondes non couvertes {missed}/{len(evaluation['probes'])}. "
        f"Tableau : {output}"
    )
    print(text)


if __name__ == "__main__":
    main()
