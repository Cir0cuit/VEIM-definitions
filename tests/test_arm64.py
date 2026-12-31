"""Editions for ARM64: offered to a VEIM that can tell them apart, refused
where a project has none, and never mixed up with the x86-64 image."""
import pytest

from veim_definitions import common
from veim_definitions.common import ARM64_SUFFIX, FlavorInfo, ScrapeError
from veim_definitions.registry import registry

ALL = registry.get_all_recipes()


@pytest.mark.parametrize("recipe", ALL, ids=lambda r: r.key)
def test_an_arm64_edition_is_one_the_recipe_can_fetch(recipe):
    known = {f.id for f in recipe.x86_flavors()}
    for edition in recipe.ARM64_FLAVORS:
        assert edition in known or isinstance(recipe.ARM64_FLAVORS, dict), \
            f"{edition} has no name: give ARM64_FLAVORS as id -> name"
        assert recipe.edition_for(edition + ARM64_SUFFIX) == (edition, common.ARM64)


@pytest.mark.parametrize("recipe", [r for r in ALL if r.key != "netboot"], ids=lambda r: r.key)
def test_an_edition_without_an_arm64_image_is_refused(recipe, monkeypatch):
    """Without a request, and in every VEIM: a row for it would otherwise be
    offered the x86-64 image as an update."""
    monkeypatch.setattr(recipe, "get_session", lambda: pytest.fail("asked the network"))
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("no-such-edition" + ARM64_SUFFIX)


def test_a_veim_that_cannot_tell_them_apart_is_shown_none(monkeypatch):
    monkeypatch.setattr(common, "KNOWS_ARM64", False)
    for recipe in ALL:
        assert not any(f.id.endswith(ARM64_SUFFIX) for f in recipe.get_flavors()
                       if recipe.key != "netboot"), recipe.key


def test_names_do_not_repeat_the_processor():
    """VEIM says ARM64 itself, and an x86-64 name would be wrong."""
    for recipe in ALL:
        for flavor in recipe.arm64_flavors():
            name = flavor.name.lower()
            if common.KNOWS_ARM64:
                assert not any(w in name for w in ("arm64", "aarch64", "x86", "amd64", "64-bit")), \
                    f"{recipe.key}: {flavor.name}"


def test_flavors_are_marked_with_their_processor():
    if common.KNOWS_ARM64:
        for recipe in ALL:
            for flavor in recipe.get_flavors():
                arm = flavor.id.endswith(ARM64_SUFFIX) or (recipe.key, flavor.id) == ("netboot", "arm64")
                both = (recipe.key, flavor.id) in {("netboot", "multiarch"), ("uefi_shell", "release"), ("memtest86", "free")}
                assert flavor.arch == ("arm64" if arm else "any" if both else "x86_64"), (recipe.key, flavor.id)
        assert FlavorInfo("a", "A").arch == "x86_64"
