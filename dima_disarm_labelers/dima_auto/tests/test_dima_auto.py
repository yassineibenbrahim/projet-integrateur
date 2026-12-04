import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dima_auto.catalog import load_catalog  # noqa: E402
from dima_auto.disarm import disarm_from_posts  # noqa: E402
from dima_auto.evaluate import run_gold  # noqa: E402
from dima_auto.extract import posts_from_html  # noqa: E402
from dima_auto.keywords import selection_ids  # noqa: E402
from dima_auto.pipeline import analyze  # noqa: E402


class CatalogTest(unittest.TestCase):
    def test_snapshot_names(self):
        catalog = load_catalog(ROOT)
        self.assertEqual(len(catalog), 44)
        self.assertEqual(catalog["TE0424"].name, "Biais de rareté")
        self.assertEqual(catalog["TE0422"].name, "biais d'autorité")
        self.assertEqual(catalog["TE0314"].name, "Effet de suggestion")
        self.assertEqual(catalog["TE0314"].description, "")
        self.assertEqual(catalog["TE0211"].name, "Biais de corrélation illusoire")
        self.assertEqual(catalog["TE0251"].name, "Effet de faux consensus")
        for tech_id, _why in selection_ids(ROOT):
            self.assertIn(tech_id, catalog)


class ExtractTest(unittest.TestCase):
    def test_forum_html(self):
        html = (ROOT / "tests" / "fixtures" / "forum.html").read_text(encoding="utf-8")
        posts = posts_from_html(html, source="forum.html")
        self.assertEqual([post.id for post in posts], ["p1", "p2", "p3", "p4"])
        self.assertEqual(posts[0].author, "user_a")
        self.assertNotIn("user_a", posts[0].text)
        self.assertIn("ratatouille", posts[2].text)


class AnalyzeTest(unittest.TestCase):
    def test_html_expectations(self):
        result = analyze(str(ROOT / "tests" / "fixtures" / "forum.html"), root=ROOT)
        by_id = {post["id"]: post for post in result["posts"]}
        self.assertEqual(list(by_id), ["p1", "p2", "p3", "p4"])
        self.assertIn("TE0424", {hit["id"] for hit in by_id["p1"]["techniques"]})
        self.assertTrue(by_id["p1"]["techniques"][0]["evidence"])
        self.assertIn("TE0251", {hit["id"] for hit in by_id["p2"]["techniques"]})
        self.assertEqual(by_id["p3"]["techniques"], [])
        self.assertEqual(by_id["p3"]["extra_labels"], [])
        p4_ids = {hit["id"] for hit in by_id["p4"]["techniques"]} | {
            hit["id"] for hit in by_id["p4"]["extra_labels"]
        }
        self.assertIn("TE0321", p4_ids)
        self.assertIn("HIER_ALPHA_BETA", p4_ids)
        for post in result["posts"]:
            for hit in post["techniques"] + post["extra_labels"]:
                self.assertIn(hit["evidence"], post["text"])
                self.assertGreater(hit["confidence"], 0)
                self.assertLessEqual(hit["confidence"], 0.9)

    def test_navigator_shape(self):
        result = analyze(str(ROOT / "tests" / "fixtures" / "gold.json"), root=ROOT)
        report = result["navigator_report"]
        for key in ("title", "date", "notes", "generated_at", "techniques"):
            self.assertIn(key, report)
        catalog = load_catalog(ROOT)
        for technique in report["techniques"]:
            self.assertIn(technique["id"], catalog)
            self.assertEqual(technique["name"], catalog[technique["id"]].name)
            self.assertTrue(technique["observation"])

    def test_gold_metrics_and_controls(self):
        evaluation = run_gold(ROOT)
        self.assertEqual(evaluation["dima"]["fp"], 0)
        self.assertEqual(evaluation["dima"]["fn"], 0)
        self.assertEqual(evaluation["extra"]["fp"], 0)
        self.assertEqual(evaluation["extra"]["fn"], 0)
        by_id = {row["id"]: row for row in evaluation["result"]["posts"]}
        self.assertEqual(by_id["7"]["techniques"], [])
        self.assertEqual(by_id["8"]["techniques"], [])
        self.assertEqual(by_id["9"]["techniques"], [])
        self.assertEqual(by_id["9"]["extra_labels"], [])
        self.assertIsNotNone(by_id["9"]["review_note"])
        self.assertTrue(all(probe["missed_hope"] for probe in evaluation["probes"]))

    def test_disarm_hint_is_weak_and_forum_is_quiet(self):
        forum = analyze(str(ROOT / "tests" / "fixtures" / "forum.html"), root=ROOT)
        self.assertEqual(forum["disarm"]["signals"], [])
        copies = analyze(str(ROOT / "tests" / "fixtures" / "copies.json"), root=ROOT)
        signals = copies["disarm"]["signals"]
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals[0]["id"], "T0049")
        self.assertLess(signals[0]["confidence"], 0.5)
        self.assertTrue(copies["disarm"]["not_observable_from_text"])

    def test_unknown_selection_fails(self):
        bad = ROOT / "tests" / "fixtures" / "bad_selection.yaml"
        bad.write_text("techniques:\n  - id: TE9999\n    why: inventé\n", encoding="utf-8")
        try:
            with self.assertRaises(SystemExit):
                analyze(
                    str(ROOT / "tests" / "fixtures" / "forum.html"),
                    selection_path=bad,
                    root=ROOT,
                )
        finally:
            bad.unlink(missing_ok=True)


class FeaturizeTest(unittest.TestCase):
    def test_csv_keeps_rows_and_adds_labels(self):
        import csv

        from dima_auto.featurize import featurize

        source = ROOT / "tests" / "fixtures" / "sample_dataset.csv"
        output = ROOT / "outputs" / "sample_features.csv"
        summary = featurize(str(source), str(output), root=ROOT)
        self.assertEqual(summary["rows"], 4)
        with output.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual([row["id"] for row in rows], ["1", "2", "7", "9"])
        self.assertEqual(rows[0]["keep_me"], "oui")
        self.assertGreater(float(rows[0]["dima_TE0424"]), 0)
        self.assertIn("TE0424", rows[0]["dima_labels"])
        self.assertIn("Plus que 3 places", rows[0]["dima_evidence"])
        self.assertGreater(float(rows[1]["dima_TE0422"]), 0)
        self.assertGreater(float(rows[1]["disarm_T0045"]), 0)
        self.assertEqual(float(rows[2]["dima_TE0424"]), 0)
        self.assertEqual(rows[2]["dima_labels"], "")
        self.assertEqual(rows[3]["dima_labels"], "")
        self.assertEqual(rows[3]["extra_labels"], "")
        self.assertIn("Cet article", rows[3]["review_note"])


class RobotsParseTest(unittest.TestCase):
    def test_parser_denies_listed_path(self):
        from urllib.robotparser import RobotFileParser

        parser = RobotFileParser()
        parser.parse(["User-agent: *", "Disallow: /private"])
        self.assertFalse(parser.can_fetch("dima-auto/0.1", "https://example.test/private/thread"))
        self.assertTrue(parser.can_fetch("dima-auto/0.1", "https://example.test/public"))


if __name__ == "__main__":
    unittest.main()
