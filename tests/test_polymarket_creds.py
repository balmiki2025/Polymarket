from pathlib import Path

from polymarket_bot.tools.polymarket_creds import upsert_env_vars


def test_upsert_env_vars_updates_existing_and_appends_new(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        "# comment\nPOLY_API_KEY=old\nUNCHANGED=ok\n",
        encoding="utf-8",
    )

    upsert_env_vars(
        env_path,
        {
            "POLY_API_KEY": "new_key",
            "POLY_API_SECRET": "new_secret",
        },
    )

    text = env_path.read_text(encoding="utf-8")
    assert "POLY_API_KEY=new_key" in text
    assert "POLY_API_SECRET=new_secret" in text
    assert "UNCHANGED=ok" in text
