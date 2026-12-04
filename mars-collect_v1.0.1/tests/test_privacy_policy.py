import pytest
from conftest import ENV, read_jsonl, video_item, FakeYouTube, thread_item
import httpx
from datetime import datetime, timezone

from mars_collect import pipeline
from mars_collect.privacy import PrivacyGuard, PrivacyPolicy, bucket_count

KEY = ENV["MARS_ANONYMIZATION_SALT"]


def test_item_ref_deterministic_namespaced_and_distinct_from_author_hash():
    g = PrivacyGuard(KEY)
    r = g.item_ref("youtube", "abc123")
    assert r == g.item_ref("youtube", "abc123") and r.startswith("ref_") and "abc123" not in r
    assert r != g.item_ref("reddit", "abc123")
    assert r.removeprefix("ref_") != g.pseudonymize("youtube", "abc123").removeprefix("actor_")


@pytest.mark.parametrize("n,label", [(None, None), (0, "0"), (1, "1"), (3, "2-5"), (20, "6-20"),
                                     (21, "21-100"), (1000, "101-1000"), (5000, "1000+")])
def test_bucket_count(n, label):
    assert bucket_count(n) == label


def test_policy_validation():
    for bad in ({"id_policy": "x"}, {"date_precision": "heure"}, {"inconnue": 1}):
        with pytest.raises(ValueError):
            PrivacyPolicy.from_config(bad)


def test_policy_date_and_metadata():
    p = PrivacyPolicy()
    dt = datetime(2026, 11, 1, 17, 45, 12, tzinfo=timezone.utc)
    assert p.apply_date(dt) == datetime(2026, 11, 1, tzinfo=timezone.utc)
    assert PrivacyPolicy(date_precision="exact").apply_date(dt) == dt
    md = p.apply_metadata({"video_id": "v", "like_count": 50, "duration_s": 190, "language": "fr"})
    assert md == {"like_count": "21-100", "duration_s": 180, "language": "fr"}


def test_clear_policy_keeps_raw_ids_and_exact_dates(tmp_path):
    fake = FakeYouTube(videos={"vid1": video_item("vid1")}, threads={"vid1": [[thread_item("c1", "salut")]]})
    cfg = {"output_dir": str(tmp_path), "privacy": {"id_policy": "clear", "date_precision": "exact",
                                                     "coarse_counts": False},
           "sources": [{"platform": "youtube", "targets": ["vid1"],
                        "collectors": {"youtube_api": {"api_key_env": "YOUTUBE_API_KEY"}}}]}
    pipeline.run(cfg, env=ENV, overrides={"youtube_api": {"transport": httpx.MockTransport(fake),
                                                          "sleep": lambda s: None}})
    docs = {d["doc_id"]: d for d in read_jsonl(tmp_path / "corpus.jsonl")}
    assert "youtube:comment:c1" in docs and docs["youtube:post:vid1"]["metadata"]["view_count"] == 1200
    assert docs["youtube:post:vid1"]["date"] == "2026-10-30T08:00:00Z"


def test_invalid_privacy_config_is_a_config_error(tmp_path):
    cfg = {"output_dir": str(tmp_path), "privacy": {"id_policy": "oups"},
           "sources": [{"platform": "csv", "targets": ["x"], "collectors": {"csv_import": {}}}]}
    with pytest.raises(pipeline.ConfigError):
        pipeline.run(cfg, env=ENV)
