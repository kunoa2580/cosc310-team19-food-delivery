# Tests for JsonStore, the shared JSON-file helper used by the repositories.
# They cover: missing file returns an empty list, save/load round trip,
# creating the parent folder, and how the file path is chosen
from pathlib import Path

import pytest

from app.repositories.json_store import JsonStore


def test_load_returns_empty_list_when_file_is_missing(tmp_path):
    store = JsonStore("things.json", data_path=tmp_path / "things.json")
    assert store.load() == []


def test_save_then_load_round_trips_records(tmp_path):
    store = JsonStore("things.json", data_path=tmp_path / "things.json")
    store.save([{"id": 1, "name": "a"}, {"id": 2, "name": "b"}])
    assert store.load() == [{"id": 1, "name": "a"}, {"id": 2, "name": "b"}]


def test_save_creates_missing_parent_folder(tmp_path):
    store = JsonStore("things.json", data_path=tmp_path / "nested" / "things.json")
    store.save([{"id": 1}])
    assert store.load() == [{"id": 1}]


@pytest.mark.parametrize("variable", ["COSC310_DATA_DIR", "DATA_DIR"])
def test_path_uses_env_dir_and_filename_when_no_explicit_path(tmp_path, monkeypatch, variable):
    monkeypatch.delenv("COSC310_DATA_DIR", raising=False)
    monkeypatch.delenv("DATA_DIR", raising=False)
    monkeypatch.setenv(variable, str(tmp_path))
    assert JsonStore("things.json").path() == tmp_path / "things.json"


def test_explicit_path_wins_over_env_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("COSC310_DATA_DIR", str(tmp_path / "ignored"))
    explicit = tmp_path / "mine.json"
    assert JsonStore("things.json", data_path=str(explicit)).path() == explicit


def test_env_dir_is_read_on_every_call(tmp_path, monkeypatch):
    store = JsonStore("things.json")
    monkeypatch.setenv("COSC310_DATA_DIR", str(tmp_path / "a"))
    first = store.path()
    monkeypatch.setenv("COSC310_DATA_DIR", str(tmp_path / "b"))
    assert store.path() != first



# Regression: an empty (0-byte) data file used to raise JSONDecodeError,
# so order history and checkout returned 500. An empty file now means no records.
def test_load_returns_empty_list_when_file_is_empty(tmp_path):
    path = tmp_path / "things.json"
    path.write_text("", encoding="utf-8")
    assert JsonStore("things.json", data_path=path).load() == []


# Atomic save: the new content is written to a .tmp file first and then swapped in,
# so a failed save must never damage the old file or leave a .tmp file behind.
# Only *.tmp files are checked, because conftest copies other json files into tmp_path.
def test_save_leaves_no_tmp_file_behind(tmp_path):
    store = JsonStore("things.json", data_path=tmp_path / "things.json")
    store.save([{"id": 1}])
    assert store.load() == [{"id": 1}]
    assert list(tmp_path.glob("*.tmp")) == []


def test_save_with_unserializable_object_keeps_old_file(tmp_path):
    store = JsonStore("things.json", data_path=tmp_path / "things.json")
    store.save([{"id": 1}])
    with pytest.raises(TypeError):
        store.save([{"id": 2, "bad": object()}])
    assert store.load() == [{"id": 1}]
    assert list(tmp_path.glob("*.tmp")) == []


def test_save_keeps_old_file_when_replace_fails(tmp_path, monkeypatch):
    store = JsonStore("things.json", data_path=tmp_path / "things.json")
    store.save([{"id": 1}])

    def broken_replace(self, target):
        raise OSError("disk error")

    monkeypatch.setattr(Path, "replace", broken_replace)
    with pytest.raises(OSError):
        store.save([{"id": 2}])
    assert store.load() == [{"id": 1}]
    assert list(tmp_path.glob("*.tmp")) == []