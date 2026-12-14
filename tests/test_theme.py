import tomllib
from pathlib import Path

import pytest

from src.ui.theme import PALETTES, apply_mode, current_mode, theme_options


CONFIG_PATH = Path(__file__).resolve().parent.parent / ".streamlit" / "config.toml"


def test_config_toml_matches_light_palette():
    theme = tomllib.loads(CONFIG_PATH.read_text(encoding="utf-8"))["theme"]
    for name, value in theme_options("light").items():
        assert theme[name] == value, name


def test_both_palettes_define_the_same_colors():
    assert PALETTES["light"].keys() == PALETTES["dark"].keys()


def test_apply_mode_switches_and_restores():
    original = current_mode()
    try:
        apply_mode("dark")
        assert current_mode() == "dark"
        apply_mode("light")
        assert current_mode() == "light"
    finally:
        apply_mode(original)


def test_apply_mode_rejects_unknown_mode():
    with pytest.raises(ValueError):
        apply_mode("sepia")
