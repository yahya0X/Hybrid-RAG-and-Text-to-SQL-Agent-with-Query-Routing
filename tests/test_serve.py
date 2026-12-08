"""Tests for the one-command launcher (src/serve.py). No Node.js or model needed."""
import os

import src.serve as serve


def make_ui(folder):
    """A made-up ui folder with one source file."""
    (folder / "src").mkdir()
    (folder / "src" / "App.tsx").write_text("export default 1")
    return folder


def set_time(path, seconds):
    os.utime(path, (seconds, seconds))   # sets the file's "last modified" time


def test_ui_needs_a_build_when_it_was_never_built(tmp_path):
    assert serve.ui_is_stale(make_ui(tmp_path))


def test_ui_is_rebuilt_only_after_a_source_changes(tmp_path):
    ui = make_ui(tmp_path)
    (ui / "dist").mkdir()
    built = ui / "dist" / "index.html"
    built.write_text("<div></div>")

    set_time(ui / "src" / "App.tsx", 1000)
    set_time(built, 2000)                    # built after the last edit
    assert not serve.ui_is_stale(ui)

    set_time(ui / "src" / "App.tsx", 3000)   # edited after the build
    assert serve.ui_is_stale(ui)


def test_build_is_skipped_without_node(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(serve.shutil, "which", lambda name: None)   # pretend npm is not installed
    assert serve.build_ui(make_ui(tmp_path)) is False
    assert "Node.js" in capsys.readouterr().out
