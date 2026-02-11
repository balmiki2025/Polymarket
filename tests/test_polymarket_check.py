from polymarket_bot.tools.polymarket_check import _normalize_private_key, _shorten


def test_normalize_private_key_adds_prefix() -> None:
    assert _normalize_private_key("abcd") == "0xabcd"
    assert _normalize_private_key("0x1234") == "0x1234"


def test_shorten_truncates_long_strings() -> None:
    text = "x" * 200
    out = _shorten(text, max_len=20)
    assert len(out) == 20
    assert out.endswith("...")
