from datetime import datetime
from hashlib import sha256
import json
from unittest.mock import Mock, call

import pytest

from tests.sim_capture import capture_pair


@pytest.mark.parametrize("save", [True, False])
def test_same_reads_for_lint_and_replay(tmp_path, save):
    path = tmp_path / "captured"
    pair = ("bit TRUE example ==> test.pin", "test bit IN FALSE test.pin <== example")
    read = Mock(side_effect=pair)
    assert capture_pair(read, str(path) if save else "") == pair
    assert read.call_args_list == [call("-s", "show", "sig"), call("-s", "show", "pin")]
    assert path.exists() == save
    if save:
        meta = json.loads((path / "pair.json").read_text())
        for name, text in zip(("signals.txt", "pins.txt"), pair):
            data = (path / name).read_bytes()
            assert data == text.encode()
            assert meta[name]["sha256"] == sha256(data).hexdigest()
            for key in ("start", "finish"):
                assert datetime.fromisoformat(meta[name][key]).utcoffset().total_seconds() == 0


def test_partial_capture_cannot_replace_or_complete_evidence(tmp_path):
    dest = tmp_path / "partial"
    with pytest.raises(ValueError, match="empty"):
        capture_pair(Mock(side_effect=["first", " "]), str(dest))
    assert not (dest / "pair.json").exists()
    read = Mock()
    with pytest.raises(FileExistsError):
        capture_pair(read, str(dest))
    with pytest.raises(ValueError, match="absolute"):
        capture_pair(read, "relative")
    read.assert_not_called()
    assert (dest / "signals.txt").read_bytes() == b"first"
