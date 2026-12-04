from pathlib import Path

from contract import assert_contract
from conftest import did, read_jsonl
from mars_collect import pipeline

SAMPLE = str(Path(__file__).parent.parent / "data" / "samples" / "toy_corpus_test.csv")


def csv_config(out, target=SAMPLE):
    return {"output_dir": str(out), "sources": [
        {"platform": "csv", "targets": [target], "collectors": {"csv_import": {}}}]}


def test_csv_end_to_end(tmp_path, env):
    log = pipeline.run(csv_config(tmp_path), env=env)
    docs = {d["doc_id"]: d for d in read_jsonl(tmp_path / "corpus.jsonl")}
    entry = log["targets"][0]

    assert sum(entry["written"].values()) == 18 == len(docs)
    assert entry["duplicates"] == 1
    assert entry["status"] == "invalid_rows"
    assert len(entry["errors"]) == 5 and entry["errors"][0].startswith("ligne ")
    assert any("date invalide" in e for e in entry["errors"])
    assert any("type invalide" in e for e in entry["errors"])
    assert any("id manquant" in e for e in entry["errors"])

    # signaux faibles et typographie conservés
    assert docs[did("youtube", "comment", "c17")]["text"] == "💊🧱📈"
    assert "👩‍💻" in docs[did("youtube", "comment", "c20")]["text"]
    assert "*astérisques*" in docs[did("youtube", "comment", "c7")]["text"]  # l'export IRaMuteQ gère les *
    assert "’apostrophe’" in docs[did("youtube", "comment", "c9")]["text"]
    assert docs[did("youtube", "comment", "c18")]["text"] == "Ligne 1\nLigne 2\n\nLigne 3"
    # PII masquées
    assert docs[did("youtube", "comment", "c1")]["text"].endswith("[EMAIL]")
    assert docs[did("youtube", "reply", "c3")]["text"] == "[USER] tu as raison, voir [URL]"
    assert "[PHONE]" in docs[did("youtube", "comment", "c4")]["text"]
    assert docs[did("youtube", "comment", "c21")]["text"] == "[USER]"
    # dates : absente -> None ; sans fuseau -> UTC
    assert docs[did("youtube", "comment", "c12")]["date"] is None
    assert docs[did("youtube", "post", "p1")]["date"].endswith("Z")
    # pseudonymes : stables, sensibles à la casse
    assert docs[did("youtube", "comment", "c2")]["author_pseudo"] == docs[did("youtube", "reply", "c3")]["author_pseudo"]
    assert docs[did("youtube", "comment", "c1")]["author_pseudo"] != docs[did("youtube", "comment", "c22")]["author_pseudo"]

    raw = (tmp_path / "corpus.jsonl").read_text(encoding="utf-8")
    assert_contract(list(docs.values()), raw, forbidden=("user_alice", "chaine_alpha", "jean.dupont"),
                    closed_threads=True, raw_ids=("p1", "c1", "c2", "c3", "c17", "t1"))


def test_csv_errors_do_not_crash(tmp_path, env):
    bad_cols = tmp_path / "bad.csv"
    bad_cols.write_text("a,b\n1,2\n", encoding="utf-8")
    bad_enc = tmp_path / "latin.csv"
    bad_enc.write_bytes("id,text\n1,caf\xe9\n".encode("latin-1"))
    for target, status in ((str(bad_cols), "error"), (str(bad_enc), "error"), ("nope.csv", "not_found")):
        log = pipeline.run(csv_config(tmp_path / "o", target), env=env, force=True)
        assert log["targets"][0]["status"] == status


def test_rerun_is_idempotent(tmp_path, env):
    pipeline.run(csv_config(tmp_path), env=env)
    n = len(read_jsonl(tmp_path / "corpus.jsonl"))
    log = pipeline.run(csv_config(tmp_path), env=env)
    assert log["targets"][0]["status"] == "skipped_done"
    pipeline.run(csv_config(tmp_path), env=env, force=True)
    assert len(read_jsonl(tmp_path / "corpus.jsonl")) == n


def test_missing_key_fails_fast(tmp_path):
    import pytest
    from mars_collect.privacy import PrivacyConfigError
    with pytest.raises(PrivacyConfigError):
        pipeline.run(csv_config(tmp_path), env={})


def test_config_validation(tmp_path, env):
    import pytest
    with pytest.raises(pipeline.ConfigError):
        pipeline.run({"sources": []}, env=env)
    with pytest.raises(pipeline.ConfigError):
        pipeline.run({"sources": [{"platform": "csv", "targets": []}]}, env=env)


def test_truncated_last_line_is_recovered(tmp_path, env):
    pipeline.run(csv_config(tmp_path), env=env)
    path = tmp_path / "corpus.jsonl"
    path.write_text(path.read_text(encoding="utf-8") + '{"doc_id": "tronq', encoding="utf-8")
    (tmp_path / "checkpoint.json").unlink()
    pipeline.run(csv_config(tmp_path), env=env)
    assert len(read_jsonl_tolerant(path)) == 18


def read_jsonl_tolerant(path):
    import json
    out = []
    for line in open(path, encoding="utf-8"):
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out
