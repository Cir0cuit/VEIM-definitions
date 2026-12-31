"""Warnings about images that can erase a disk."""
import pytest

from veim_definitions.common import can
from veim_definitions.registry import CATALOG, registry
from veim_definitions.cautions import CAREFUL, ERASES, WARNINGS

RECIPES = {recipe.key: recipe for recipe in (cls() for cls in CATALOG)}


@pytest.mark.parametrize("key,edition", WARNINGS)
def test_a_warning_is_about_an_edition_there_is(key, edition):
    recipe = RECIPES[key]
    if edition and not (recipe.needs(edition) and not can(recipe.needs(edition))):
        assert edition in {f.id for f in recipe.get_flavors()}


@pytest.mark.parametrize("level,text", WARNINGS.values())
def test_a_warning_can_be_shown(level, text):
    assert level in (ERASES, CAREFUL)
    assert text.endswith(".") and "\n" not in text and len(text) < 330


def test_an_edition_gets_its_own_warning():
    assert registry.warning("openmediavault", "standard")[0] == ERASES
    assert registry.warning("q4os", "instcd")[0] == CAREFUL
    assert registry.warning("q4os", "plasma") is None
    assert registry.warning("opensuse_leap", "leap-immutable-arm64")[0] == ERASES
    assert registry.warning("opensuse_leap", "leap-dvd") is None
    assert registry.warning("windows_server", "2025") is None
    assert registry.warning("debian", "netinst") is None
