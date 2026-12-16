from __future__ import annotations

import json
from pathlib import Path

from dima_auto.catalog import load_catalog, project_root
from dima_auto.keywords import KeywordDetector, selection_ids
from dima_auto.models import Post
from dima_auto.pipeline import analyze_posts


def _load_rows(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_gold(root: Path | None = None) -> dict:
    root = root or project_root()
    rows = _load_rows(root / "tests" / "fixtures" / "gold.json")
    posts = [Post(id=str(row["id"]), text=row["text"]) for row in rows]
    catalog = load_catalog(root)
    selected = [tech_id for tech_id, _why in selection_ids(root)]
    detector = KeywordDetector(root)
    result = analyze_posts(
        posts,
        catalog=catalog,
        selected=selected,
        detector=detector,
        title="Jeu de test DIMA",
        date="jeu de test",
        context="Messages fictifs rédigés pour le projet, pas un forum réel.",
        source="tests/fixtures/gold.json",
    )
    predicted = {row["id"]: {hit["id"] for hit in row["techniques"]} for row in result["posts"]}
    predicted_extra = {row["id"]: {hit["id"] for hit in row["extra_labels"]} for row in result["posts"]}
    dima_score = _score(rows, predicted, "gold", "plausible")
    extra_score = _score(rows, predicted_extra, "extra_gold", "extra_plausible")
    probes = _probes(root, catalog, selected, detector)
    return {
        "result": result,
        "dima": dima_score,
        "extra": extra_score,
        "probes": probes,
        "rows": rows,
    }


def _score(rows: list[dict], predicted: dict[str, set[str]], gold_key: str, plausible_key: str) -> dict:
    tp = fp = fn = 0
    false_positives = []
    false_negatives = []
    plausible_hits = []
    per_label: dict[str, dict[str, int]] = {}

    def bucket_for(label: str) -> dict[str, int]:
        return per_label.setdefault(label, {"tp": 0, "fp": 0, "fn": 0, "plausible": 0})
    post_rows = []
    for row in rows:
        post_id = str(row["id"])
        gold = set(row.get(gold_key) or [])
        plausible = set(row.get(plausible_key) or [])
        pred = predicted.get(post_id, set())
        post_fp = sorted(pred - gold - plausible)
        post_fn = sorted(gold - pred)
        post_pl = sorted((pred & plausible) - gold)
        post_tp = sorted(gold & pred)
        tp += len(post_tp)
        fp += len(post_fp)
        fn += len(post_fn)
        for label in post_tp:
            bucket_for(label)["tp"] += 1
        for label in post_fp:
            bucket_for(label)["fp"] += 1
            false_positives.append({"post": post_id, "id": label, "text": row["text"]})
        for label in post_fn:
            bucket_for(label)["fn"] += 1
            false_negatives.append({"post": post_id, "id": label, "text": row["text"]})
        for label in post_pl:
            bucket_for(label)["plausible"] += 1
            plausible_hits.append({"post": post_id, "id": label})
        post_rows.append(
            {
                "id": post_id,
                "gold": sorted(gold),
                "predicted": sorted(pred),
                "tp": post_tp,
                "fp": post_fp,
                "fn": post_fn,
                "plausible": post_pl,
            }
        )
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "per_label": per_label,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "plausible_hits": plausible_hits,
        "posts": post_rows,
    }


def _probes(root: Path, catalog, selected, detector) -> list[dict]:
    path = root / "tests" / "fixtures" / "probes.json"
    rows = _load_rows(path)
    report = []
    for row in rows:
        post = Post(id=row["id"], text=row["text"])
        hits, extras, note = detector.detect(post, catalog, selected)
        found = {hit.id for hit in hits}
        hope = row["hope"]
        report.append(
            {
                "id": row["id"],
                "text": row["text"],
                "hope": hope,
                "why": row["why"],
                "detected": sorted(found),
                "extra": [hit.id for hit in extras],
                "missed_hope": hope not in found,
                "note": note,
            }
        )
    return report


def render_markdown(evaluation: dict) -> str:
    dima = evaluation["dima"]
    extra = evaluation["extra"]
    lines = [
        "# Évaluation du détecteur lexical",
        "",
        "Jeu de 9 messages fictifs. Les règles ont été écrites en connaissant ces phrases : "
        "le score mesure la cohérence du jeu, pas la performance sur un forum réel.",
        "",
        "Un résultat marqué « plausible » est un procédé défendable au regard de la matrice, "
        "absent de l'or de référence. Il n'entre ni dans les faux positifs ni dans les vrais positifs.",
        "",
        "## DIMA",
        "",
        f"- Précision : {dima['precision']:.3f} ({dima['tp']} vrais positifs, {dima['fp']} faux positifs)",
        f"- Rappel : {dima['recall']:.3f} ({dima['fn']} faux négatifs)",
        "",
        "| Message | Or | Détecté | Faux positifs | Manques | Plausibles |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in dima["posts"]:
        lines.append(
            "| {id} | {gold} | {pred} | {fp} | {fn} | {pl} |".format(
                id=row["id"],
                gold=_cell(row["gold"]),
                pred=_cell(row["predicted"]),
                fp=_cell(row["fp"]),
                fn=_cell(row["fn"]),
                pl=_cell(row["plausible"]),
            )
        )
    lines.extend(
        [
            "",
            "### Par technique",
            "",
            "La précision et le rappel ignorent la colonne « plausibles ».",
            "",
            "| Technique | VP | FP | FN | Plausibles | Précision | Rappel |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for label, bucket in sorted(dima["per_label"].items()):
        precision = _ratio(bucket["tp"], bucket["fp"])
        recall = _ratio(bucket["tp"], bucket["fn"])
        lines.append(
            f"| {label} | {bucket['tp']} | {bucket['fp']} | {bucket['fn']} | "
            f"{bucket['plausible']} | {precision} | {recall} |"
        )
    silent = [
        tech_id
        for tech_id in evaluation["result"]["selection"]
        if tech_id not in dima["per_label"]
    ]
    lines.extend(["", "Techniques de la sélection sans aucun déclenchement sur ce jeu : " + ", ".join(silent) + ".", ""])
    lines.extend(["", "### Faux positifs DIMA", ""])
    lines.extend(_bullet_errors(dima["false_positives"]) or ["- aucun", ""])
    lines.extend(["", "### Faux négatifs DIMA", ""])
    lines.extend(_bullet_errors(dima["false_negatives"]) or ["- aucun", ""])
    lines.extend(
        [
            "",
            "## Étiquettes hors DIMA",
            "",
            f"- Précision : {extra['precision']:.3f} ({extra['tp']} vrais positifs, {extra['fp']} faux positifs)",
            f"- Rappel : {extra['recall']:.3f} ({extra['fn']} faux négatifs)",
            "",
            "| Message | Or | Détecté | Faux positifs | Manques | Plausibles |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for row in extra["posts"]:
        lines.append(
            "| {id} | {gold} | {pred} | {fp} | {fn} | {pl} |".format(
                id=row["id"],
                gold=_cell(row["gold"]),
                pred=_cell(row["predicted"]),
                fp=_cell(row["fp"]),
                fn=_cell(row["fn"]),
                pl=_cell(row["plausible"]),
            )
        )
    lines.extend(["", "### Faux positifs hors DIMA", ""])
    lines.extend(_bullet_errors(extra["false_positives"]) or ["- aucun", ""])
    lines.extend(["", "## Phrases proches non couvertes", ""])
    lines.append(
        "Ces quatre phrases visent le même procédé que le jeu principal, avec d'autres mots. "
        "Elles ne comptent pas dans la précision ni le rappel."
    )
    lines.append("")
    for probe in evaluation["probes"]:
        state = "non détecté" if probe["missed_hope"] else "détecté"
        lines.append(
            f"- {probe['id']} ({state}, espoir {probe['hope']}) : {probe['why']} "
            f"Détecté : {_cell(probe['detected'])}."
        )
    lines.append("")
    return "\n".join(lines)


def _cell(values: list[str]) -> str:
    return ", ".join(values) if values else "—"


def _ratio(numerator: int, other: int) -> str:
    total = numerator + other
    if total == 0:
        return "—"
    return f"{numerator / total:.2f}"


def _bullet_errors(rows: list[dict]) -> list[str]:
    if not rows:
        return []
    return [f"- message {row['post']} : {row['id']}" for row in rows] + [""]
