import json

import pytest

from valins import lab, pilot


def test_independent_voters(tmp_path):
    cards = tmp_path / "cards"
    cards.mkdir()
    for name in lab.NAMES:
        root = tmp_path / name
        (root / name).mkdir(parents=True)
        (root / "genesis").mkdir()
        card = pilot.identity(root, name)
        assert card == pilot.identity(root, name)
        assert set(card) <= {"name", "node", "owner", "cert", "signature"}
        (cards / f"{name}.json").write_text(json.dumps(card))
    _, pin = pilot.group(cards)
    with pytest.raises(ValueError, match="fingerprint"):
        pilot.configure(tmp_path / "n1", "n1", cards, "wrong")
    for name in lab.NAMES:
        root = tmp_path / name
        pilot.configure(root, name, cards, pin)
        assert lab.genesis(root).checkpoint == lab.genesis(tmp_path / "n1").checkpoint
    (cards / "n2.json").write_bytes((cards / "n1.json").read_bytes())
    with pytest.raises(ValueError, match="name"):
        pilot.group(cards)
