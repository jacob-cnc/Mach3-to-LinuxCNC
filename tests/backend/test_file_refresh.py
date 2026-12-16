"""Offline cache behavior when editors preserve modification times."""
import os

import pytest

from tests.backend.test_tool_file_guard import table  # noqa: F401


@pytest.mark.parametrize("change", ["replace", "resize", "disappear"])
def test_poll_refreshes_tool_comment(table, change):
    backend, path, calls = table
    stamp = path.stat().st_mtime_ns
    updated = path.read_bytes().replace(b"original", b"modified")
    if change == "resize":
        updated = updated.replace(b"modified", b"modified note")
    if change == "disappear":
        path.rename(path.with_suffix(".old"))
        assert backend.poll().tools[0].comment == ""
        assert str(path) not in backend._file_cache
    target = path.with_suffix(".new") if change == "replace" else path
    target.write_bytes(updated)
    os.utime(target, ns=(stamp, stamp))
    if target != path:
        os.replace(target, path)
    assert path.stat().st_mtime_ns == stamp
    assert backend.poll().tools[0].comment == ("modified note" if change == "resize" else "modified")
    assert not calls


def test_replace_during_parse_is_not_cached(table):
    backend, path, calls = table
    sample = path.with_suffix(".var")
    sample.write_text("first")
    reads = []

    def parse(text):
        reads.append(text)
        if text == "first":
            other = sample.with_suffix(".tmp")
            other.write_text("second")
            os.replace(other, sample)
        return text

    assert backend._cached(str(sample), parse) is None
    assert backend._cached(str(sample), parse) == "second"
    assert backend._cached(str(sample), parse) == "second"
    assert reads == ["first", "second"]
    assert not calls
