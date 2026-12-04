import httpx
import pytest
from conftest import (AUTHOR_RAW, did, CHANNEL_RAW, FakeYouTube, read_jsonl, reply_item, thread_item,
                      video_item)
from contract import assert_contract

from mars_collect import pipeline
from mars_collect.collectors.youtube_api import YouTubeApiCollector
from mars_collect.collectors.youtube_transcript import (TranscriptUnavailable,
                                                        YouTubeTranscriptCollector, default_fetcher)


def collector(fake, **kw):
    return YouTubeApiCollector(api_key="cle-factice", transport=httpx.MockTransport(fake),
                               sleep=lambda s: None, **kw)


def fake_site():
    return FakeYouTube(
        videos={"vid1": video_item("vid1"), "vid2": video_item("vid2")},
        threads={"vid1": [
            [thread_item("c1", "Premier [commentaire] 💊", replies=[reply_item("r1", "c1", "Réponse 1")]),
             thread_item("c2", "Deuxième", replies=[reply_item("r2", "c2", "Réponse 2")], total=2)],
            [thread_item("c3", "Troisième, page 2")],
        ]},
        replies={"c2": [reply_item("r2", "c2", "Réponse 2"), reply_item("r3", "c2", "Réponse 3")]},
        disabled={"vid2"},
    )


# -- API v3 -------------------------------------------------------------------------------------
def test_api_collects_post_threads_and_replies_with_pagination():
    fake = fake_site()
    c = collector(fake)
    kinds = [r.kind for r in c.collect("vid1")]
    assert kinds.count("video") == 1 and kinds.count("comment") == 3 and kinds.count("reply") == 3
    assert c.statuses["vid1"].code == "ok"
    assert fake.calls == ["videos", "commentThreads", "comments", "commentThreads"]
    assert c.quota_used == 4


def test_api_comments_disabled_still_yields_post():
    c = collector(fake_site())
    kinds = [r.kind for r in c.collect("vid2")]
    assert kinds == ["video"] and c.statuses["vid2"].code == "comments_disabled"


def test_api_video_not_found():
    c = collector(fake_site())
    assert list(c.collect("absente")) == [] and c.statuses["absente"].code == "not_found"


def test_api_retries_on_5xx_and_counts_quota():
    fake = fake_site()
    fake.flaky = 2
    c = collector(fake)
    list(c.collect("vid1"))
    assert c.statuses["vid1"].code == "ok" and c.quota_used == len(fake.calls)


def test_api_remote_quota_exceeded_marks_exhausted():
    c = collector(FakeYouTube(videos={"v": video_item("v")}, quota_after=1))
    assert [r.kind for r in c.collect("v")] == ["video"]
    assert c.statuses["v"].code == "quota_exceeded" and c.exhausted


def test_api_local_budget_stops_before_remote_limit():
    fake = fake_site()
    c = collector(fake, quota_budget=1)
    list(c.collect("vid1"))
    assert c.statuses["vid1"].code == "quota_exceeded" and c.exhausted and len(fake.calls) == 1


def test_api_max_comments():
    c = collector(fake_site(), max_comments=1, include_replies=False)
    kinds = [r.kind for r in c.collect("vid1")]
    assert kinds == ["video", "comment"] and "limite" in c.statuses["vid1"].detail


def test_api_key_never_in_errors():
    def boom(request):
        raise httpx.ConnectError("échec vers https://x?key=cle-factice")
    c = YouTubeApiCollector(api_key="cle-factice", transport=httpx.MockTransport(boom),
                            sleep=lambda s: None, max_retries=1)
    list(c.collect("v"))
    st = c.statuses["v"]
    assert st.code == "error" and "cle-factice" not in st.detail


# -- transcriptions -----------------------------------------------------------------------------
def good_fetcher(video_id, languages, allow_generated):
    return {"video_id": video_id, "language": "fr", "is_generated": True,
            "text": "Bonjour à tous, voici la vidéo.", "segments": 2, "duration_s": 12}


def test_transcript_ok_and_statuses():
    def fetcher(vid, langs, gen):
        if vid == "off":
            raise TranscriptUnavailable("captions_disabled", "désactivés")
        if vid == "blk":
            raise TranscriptUnavailable("blocked", "ip")
        return good_fetcher(vid, langs, gen)

    sleeps = []
    c = YouTubeTranscriptCollector(fetcher=fetcher, sleep=sleeps.append, delay_seconds=1.5)
    assert len(list(c.collect("a"))) == 1 and c.statuses["a"].code == "ok"
    assert list(c.collect("off")) == [] and c.statuses["off"].code == "captions_disabled"
    assert list(c.collect("blk")) == [] and c.statuses["blk"].code == "blocked"
    assert sleeps == [1.5, 1.5]  # pas de pause avant la 1re requête, puis entre les suivantes


def test_transcript_empty_text_is_no_captions():
    c = YouTubeTranscriptCollector(fetcher=lambda *a: {"text": "  "}, sleep=lambda s: None)
    assert list(c.collect("a")) == [] and c.statuses["a"].code == "no_captions"


@pytest.mark.parametrize("exc_name,args,code", [
    ("TranscriptsDisabled", ("v",), "captions_disabled"),
    ("VideoUnavailable", ("v",), "not_found"),
    ("IpBlocked", ("v",), "blocked"),
    ("RequestBlocked", ("v",), "blocked"),
])
def test_default_fetcher_maps_library_errors(monkeypatch, exc_name, args, code):
    pytest.importorskip("youtube_transcript_api")
    from youtube_transcript_api import YouTubeTranscriptApi, _errors

    def fake_list(self, video_id):
        raise getattr(_errors, exc_name)(*args)

    monkeypatch.setattr(YouTubeTranscriptApi, "list", fake_list)
    with pytest.raises(TranscriptUnavailable) as e:
        default_fetcher("v", ("fr",), True)
    assert e.value.code == code


# -- pipeline YouTube de bout en bout -----------------------------------------------------------
def yt_config(out):
    return {"output_dir": str(out), "sources": [{
        "platform": "youtube", "targets": ["vid1", "vid2", "vid3"],
        "collectors": {
            "youtube_api": {"api_key_env": "YOUTUBE_API_KEY"},
            "youtube_transcript": {},
        }}]}


def yt_overrides(fake):
    def fetcher(vid, langs, gen):
        if vid == "vid1":
            return good_fetcher(vid, langs, gen)
        raise TranscriptUnavailable("no_captions" if vid == "vid2" else "blocked", "")
    return {"youtube_api": {"transport": httpx.MockTransport(fake), "sleep": lambda s: None},
            "youtube_transcript": {"fetcher": fetcher, "sleep": lambda s: None}}


def test_youtube_pipeline_documents_coverage_and_privacy(tmp_path, env):
    log = pipeline.run(yt_config(tmp_path), env=env, overrides=yt_overrides(fake_site()))
    path = tmp_path / "corpus.jsonl"
    docs = read_jsonl(path)
    by_type = {}
    for d in docs:
        by_type[d["type"]] = by_type.get(d["type"], 0) + 1
    assert by_type == {"post": 2, "comment": 3, "reply": 3, "transcript": 1}
    assert log["documents_written"] == by_type

    cov = log["coverage"]
    assert cov["youtube_api:ok"] == 1 and cov["youtube_api:comments_disabled"] == 1
    assert cov["youtube_api:not_found"] == 1 and cov["youtube_transcript:ok"] == 1
    assert cov["youtube_transcript:no_captions"] == 1 and cov["youtube_transcript:blocked"] == 1
    assert log["quota_used"]["youtube_api"] > 0

    post = next(d for d in docs if d["doc_id"] == did("youtube", "post", "vid1"))
    assert post["text"] == "Titre & test\n\nContactez-moi : [EMAIL] [URL]"
    assert post["metadata"]["tags"] == ["test", "[USER]"]
    assert post["metadata"]["view_count"] == "1000+" and post["metadata"]["like_count"] == "21-100"
    assert post["metadata"]["comment_count"] == "2-5" and "video_id" not in post["metadata"]
    assert post["date"] == "2026-10-30T00:00:00Z"  # arrondi au jour
    tr = next(d for d in docs if d["type"] == "transcript")
    assert tr["parent_id"] == did("youtube", "post", "vid1") and tr["metadata"]["is_generated"] is True
    comment = next(d for d in docs if d["doc_id"] == did("youtube", "comment", "c1"))
    assert comment["parent_id"] == did("youtube", "post", "vid1") and "💊" in comment["text"]
    reply = next(d for d in docs if d["doc_id"] == did("youtube", "reply", "r1"))
    assert reply["parent_id"] == did("youtube", "comment", "c1")

    assert_contract(
        docs, path.read_text(encoding="utf-8"), closed_threads=True,
        raw_ids=("vid1", "vid2", "c1", "c2", "c3", "r1", "r2", "r3"),
        forbidden=(CHANNEL_RAW, AUTHOR_RAW, "UCrawAuthorIdBob", "createur@example.org",
                   "Nom Réel Du Créateur", "Alice Réelle", "@handle_tag", "cle-factice"),
    )


def test_youtube_rerun_skips_done_and_retries_blocked(tmp_path, env):
    pipeline.run(yt_config(tmp_path), env=env, overrides=yt_overrides(fake_site()))
    n = len(read_jsonl(tmp_path / "corpus.jsonl"))
    fake = fake_site()
    log = pipeline.run(yt_config(tmp_path), env=env, overrides=yt_overrides(fake))
    assert log["documents_written"] == {} and fake.calls == []  # aucun quota consommé
    assert log["coverage"]["youtube_transcript:blocked"] == 1  # le statut non terminal est rejoué
    assert log["coverage"]["youtube_api:skipped_done"] == 3
    pipeline.run(yt_config(tmp_path), env=env, overrides=yt_overrides(fake_site()), force=True)
    assert len(read_jsonl(tmp_path / "corpus.jsonl")) == n  # pas de doublons même en forçant


def test_quota_exhaustion_skips_remaining_targets(tmp_path, env):
    fake = FakeYouTube(videos={"vid1": video_item("vid1"), "vid2": video_item("vid2")}, quota_after=1)
    cfg = yt_config(tmp_path)
    cfg["sources"][0]["collectors"].pop("youtube_transcript")
    log = pipeline.run(cfg, env=env, overrides=yt_overrides(fake))
    statuses = [(e["target"], e["status"]) for e in log["targets"]]
    assert statuses == [("vid1", "quota_exceeded"), ("vid2", "skipped_quota"), ("vid3", "skipped_quota")]
    # non terminal : la relance du lendemain reprendra ces cibles
    log2 = pipeline.run(cfg, env=env, overrides=yt_overrides(fake_site()))
    assert log2["targets"][0]["status"] == "ok"


def test_disabled_collector_is_not_built(tmp_path, env):
    cfg = yt_config(tmp_path)
    cfg["sources"][0]["collectors"]["youtube_transcript"] = {"enabled": False}
    log = pipeline.run(cfg, env=env, overrides=yt_overrides(fake_site()))
    assert not any(k.startswith("youtube_transcript") for k in log["coverage"])
