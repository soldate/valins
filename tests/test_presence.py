import json
import pytest
from valins import presence


def test_signed_presence(tmp_path):
    state, public = tmp_path / "state", tmp_path / "public"
    state.mkdir()
    public.mkdir()
    pin = presence.initialize(state)
    assert presence.initialize(state) == pin
    host = "exemplo.com.br"
    presence.publish(state, public, host, pin, 1000)
    assert [p.name for p in public.iterdir()] == ["status.json"]
    record = json.loads((public / "status.json").read_text())
    assert "secret" not in record
    presence.verify(record, host, pin, 1050)
    for change in (
        dict(unix=1001),
        dict(domain="outro.com.br"),
        dict(signature=""),
        dict(version="0"),
    ):
        with pytest.raises(ValueError):
            presence.verify({**record, **change}, host, pin, 1050)
    for t in (939, 1601):
        with pytest.raises(ValueError):
            presence.verify(record, host, pin, t)
    with pytest.raises(ValueError):
        presence.publish(state, public, host, "0" * 96, 1010)
    (state / "identity.json").unlink()
    with pytest.raises(FileNotFoundError):
        presence.publish(state, public, host, pin, 1010)


@pytest.mark.parametrize(
    "host",
    [
        "localhost",
        "exemplo.com:80",
        "https://exemplo.com",
        "a..br",
        "-a.com.br",
        "x.com/path",
        "x.com\n",
    ],
)
def test_domain(host):
    with pytest.raises(ValueError):
        presence.domain(host)
