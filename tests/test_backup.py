import zipfile
from datetime import datetime, timedelta

import pytest

from folder_backup import core
from folder_backup.cli import main

T0 = datetime(2026, 12, 16, 9, 0)


@pytest.fixture
def src(tmp_path):
    root = tmp_path / "project"
    for name, text in {"a.txt": "one", "sub/b.txt": "two", "node_modules/x/i.js": "junk", "c.pyc": "junk"}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


def test_round_trip_without_the_junk(src, tmp_path):
    made = core.create(src, tmp_path / "out")
    assert core.restore(made, tmp_path / "back") == 2
    assert (tmp_path / "back/sub/b.txt").read_text() == "two"
    assert not (tmp_path / "back/node_modules").exists()


def test_unchanged_folder_makes_no_new_file(src, tmp_path):
    out = tmp_path / "out"
    assert core.create(src, out, now=T0)
    assert core.create(src, out, now=T0 + timedelta(hours=1)) is None
    (src / "a.txt").write_text("changed")
    assert core.create(src, out, now=T0 + timedelta(hours=2))
    assert len(core.list_backups("project", out)) == 2


def test_backup_folder_inside_source_is_not_swallowed(src):
    out = src / "backups"
    core.create(src, out, now=T0)
    (src / "a.txt").write_text("v2")
    second = core.create(src, out, now=T0 + timedelta(hours=1))
    assert not any("backups" in n for n in core.read_manifest(second))


def test_prune_keeps_the_newest_and_ignores_strangers(src, tmp_path):
    out = tmp_path / "out"
    for h in range(4):
        (src / "a.txt").write_text(str(h))
        core.create(src, out, now=T0 + timedelta(hours=h))
    (out / "project_holiday.zip").write_text("mine")
    core.prune("project", out, keep=2)
    assert [b.taken.hour for b in core.list_backups("project", out)] == [11, 12]
    assert (out / "project_holiday.zip").exists()


def test_damage_is_detected(src, tmp_path):
    made = core.create(src, tmp_path / "out")
    manifest = zipfile.ZipFile(made).read(core.MANIFEST)
    with zipfile.ZipFile(made, "w") as z:
        z.writestr("a.txt", "tampered")
        z.writestr(core.MANIFEST, manifest)
    assert core.verify(made) == ["a.txt", "sub/b.txt"]
    with pytest.raises(core.BackupError, match="damaged"):
        core.restore(made, tmp_path / "back")


def test_restore_never_writes_over_files(src, tmp_path):
    made = core.create(src, tmp_path / "out")
    with pytest.raises(core.BackupError, match="not empty"):
        core.restore(made, src)


def test_restore_rejects_paths_that_escape(tmp_path):
    evil = tmp_path / "evil.zip"
    import hashlib, json
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr("../oops.txt", "x")
        z.writestr(core.MANIFEST, json.dumps({"../oops.txt": hashlib.sha256(b"x").hexdigest()}))
    with pytest.raises(core.BackupError, match="unsafe"):
        core.restore(evil, tmp_path / "t")


def test_cli(src, tmp_path, capsys):
    out = str(tmp_path / "out")
    assert main(["run", str(src), out, "--keep", "3"]) == 0
    assert main(["run", str(src), out]) == 0
    assert main(["run", str(src), out, "--keep", "0"]) == 1
    text = capsys.readouterr()
    assert "2 files" in text.out and "No changes" in text.out and "at least 1" in text.err


def test_folder_names_with_brackets_are_found_again(tmp_path):
    root = tmp_path / "photos [2026]"
    root.mkdir()
    (root / "a").write_text("one")
    assert core.create(root, tmp_path / "out", now=T0)
    assert core.create(root, tmp_path / "out") is None
    assert len(core.list_backups(root.name, tmp_path / "out")) == 1
