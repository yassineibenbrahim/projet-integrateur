import yaml

from mars_collect.cli import main


def test_list_collectors(capsys):
    assert main(["list-collectors"]) == 0
    out = capsys.readouterr().out
    assert "youtube_api" in out and "youtube_transcript" in out and "csv_import" in out


def test_run_cli_and_missing_key(tmp_path, monkeypatch, capsys):
    sample = tmp_path / "s.csv"
    sample.write_text("id,text\n1,bonjour 💊\n", encoding="utf-8")
    cfg = tmp_path / "c.yaml"
    cfg.write_text(yaml.safe_dump({"output_dir": str(tmp_path / "out"), "sources": [
        {"platform": "csv", "targets": [str(sample)], "collectors": {"csv_import": {}}}]}))
    monkeypatch.delenv("MARS_ANONYMIZATION_SALT", raising=False)
    assert main(["run", "--config", str(cfg)]) == 2
    assert "MARS_ANONYMIZATION_SALT" in capsys.readouterr().err
    monkeypatch.setenv("MARS_ANONYMIZATION_SALT", "sel-de-test-0123456789abcdef")
    assert main(["run", "--config", str(cfg)]) == 0
    assert "csv_import" in capsys.readouterr().out
