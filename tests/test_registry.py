"""Registry-wide invariants.

These run offline. The live-mirror sweep lives in test_recipes_live.py behind
the `network` marker.
"""
import inspect
import re

import pytest

from veim_definitions.registry import registry
from veim_definitions.common import DistroRecipe, FlavorInfo


ALL = registry.get_all_recipes()


def test_registry_is_not_empty():
    assert len(ALL) >= 30


def test_keys_are_unique():
    # Read the keys off CATALOG itself: the registry is a dict by key, so a
    # duplicate would already have replaced the other entry there.
    from veim_definitions.registry import CATALOG
    keys = [cls.key for cls in CATALOG]
    assert len(keys) == len(set(keys)), "duplicate recipe key would shadow an entry"


@pytest.mark.parametrize("recipe", ALL, ids=lambda r: r.key)
def test_recipe_declares_usable_metadata(recipe: DistroRecipe):
    assert recipe.key and recipe.key.strip()
    assert recipe.name and recipe.name.strip()
    assert recipe.category and recipe.category.strip()
    assert recipe.description, f"{recipe.key} has no catalog description"


@pytest.mark.parametrize("recipe", ALL, ids=lambda r: r.key)
def test_flavors_are_well_formed(recipe: DistroRecipe):
    flavors = recipe.get_flavors()
    assert flavors, f"{recipe.key} declares no flavors"
    assert all(isinstance(f, FlavorInfo) for f in flavors)

    ids = [f.id for f in flavors]
    assert len(ids) == len(set(ids)), f"{recipe.key} has duplicate flavor ids"
    assert all(i and i.strip() for i in ids)
    assert all(f.name and f.name.strip() for f in flavors)


@pytest.mark.parametrize("recipe", ALL, ids=lambda r: r.key)
def test_no_silent_stale_fallbacks(recipe: DistroRecipe):
    """Recipes must raise ScrapeError rather than return a pinned URL.

    A hardcoded fallback hands the user an outdated ISO that looks current, so
    every resolution path has to end in a raise rather than a DownloadInfo
    built from a baked-in version string.
    """
    # The recipe's own class and any shared base it resolves through: the four
    # Fedora entries are a table each, over one base that does the fetching.
    source = "\n".join(inspect.getsource(cls) for cls in type(recipe).__mro__
                       if cls.__module__.startswith("veim_definitions.recipes"))
    # And the module's own helpers it calls: Clonezilla and GParted share one
    # that reads a CHECKSUMS.TXT and raises for both.
    module = inspect.getmodule(type(recipe))
    source += "\n".join(
        inspect.getsource(fn) for name, fn in inspect.getmembers(module, inspect.isfunction)
        if fn.__module__ == module.__name__ and name in source)
    lowered = source.lower()

    assert "# fallback" not in lowered, (
        f"{recipe.key} still has a fallback block; it should raise ScrapeError instead"
    )

    assert "ScrapeError" in source, (
        f"{recipe.key} never raises ScrapeError - it cannot fail loudly."
    )


def test_categories_cover_every_recipe():
    cats = registry.get_categories()
    assert cats[0] == "All"
    covered = {r.key for r in ALL if r.category in cats[1:]}
    assert covered == {r.key for r in ALL}


def test_categories_have_no_near_duplicates():
    """Guard against typo'd category names splitting one group into two.

    "Lightweight" vs "Lightweight & Fast" and "Rolling Release" vs "Rolling
    Releases" each rendered as two separate filter chips for what is really one
    category.
    """
    cats = [c for c in registry.get_categories() if c != "All"]
    normalised = {}
    for c in cats:
        key = c.lower().replace("&", "and").replace(" ", "").rstrip("s")
        normalised.setdefault(key, []).append(c)
    dupes = {k: v for k, v in normalised.items() if len(v) > 1}
    assert not dupes, f"near-duplicate categories: {list(dupes.values())}"


def test_every_category_is_a_filter_chip():
    """The catalog table in registry.py is the single source of truth."""
    from veim_definitions.registry import CATALOG, CATEGORY_ORDER
    unknown = sorted(set(CATALOG.values()) - set(CATEGORY_ORDER))
    assert not unknown, f"categories missing from CATEGORY_ORDER: {unknown}"


def test_no_category_swallows_the_catalog():
    """A filter holding a third of the entries is not filtering anything.

    'Popular & Desktop' had grown to 18 of 50, which is what prompted the
    rebalance; this keeps any single bucket from drifting back there.
    """
    from collections import Counter
    counts = Counter(r.category for r in registry.get_all_recipes())
    total = sum(counts.values())
    worst, size = counts.most_common(1)[0]
    assert size <= total * 0.25, (
        f"{worst!r} holds {size} of {total} entries - split it up"
    )


def test_categories_are_listed_in_the_declared_order():
    from veim_definitions.registry import CATEGORY_ORDER
    listed = registry.get_categories()
    assert listed[0] == "All"
    assert listed[1:] == [c for c in CATEGORY_ORDER if c in listed]


def test_a_moved_flavor_is_offered_where_it_moved_to():
    """An inventory row recorded under the old key follows the flavor to an
    entry that offers it, and the old entry no longer offers it as well."""
    from veim_definitions.registry import MOVED_FLAVORS
    for (old_key, flavor), new_key in MOVED_FLAVORS.items():
        assert flavor in {f.id for f in registry.get_recipe(new_key).get_flavors()}, (old_key, flavor)
        assert flavor not in {f.id for f in registry.get_recipe(old_key).get_flavors()}, (old_key, flavor)


def _row_title(recipe, flavor):
    """The title VEIM gives a row and its Ventoy boot-menu entry, as
    catalog_name in VEIM's src/ui/dashboard.py builds it (1.3.0): the project
    name, then the edition's, unless the edition's already names the project;
    since VEIM knows ARM64 images, those say so at the end."""
    arch = getattr(flavor, "arch", "x86_64")
    label = " (ARM64)" if arch == "arm64" else ""
    same = [f for f in recipe.get_flavors() if "any" in (arch, getattr(f, "arch", "x86_64"))
            or getattr(f, "arch", "x86_64") == arch]
    if len(same) == 1:
        return recipe.name + label
    project = getattr(recipe, "edition_prefix", recipe.name)
    name = flavor.name
    if (project.replace(" ", "").lower() in name.replace(" ", "").lower()
            or name.split()[0].lower() == project.split()[0].lower()):
        return name + label
    return f"{project} {name}{label}"


# Upstream's own edition name: Tiny Core's smallest image is called "Core".
SAYS_A_WORD_TWICE = {"Tiny Core Linux Core (x86)"}


def test_every_row_title_names_one_edition_once():
    """A split entry ("openSUSE Leap") whose editions still carry the old
    entry's wording ("Leap (DVD)") titles its rows "openSUSE Leap Leap (DVD)";
    one whose editions share names with another entry's gives two rows, and
    two boot-menu entries, the same title. edition_prefix is the fix."""
    titles, problems = {}, []
    for recipe in ALL:
        for flavor in recipe.get_flavors():
            title = _row_title(recipe, flavor)
            words = re.findall(r"[a-z0-9]+", title.lower())
            if len(words) != len(set(words)) and title not in SAYS_A_WORD_TWICE:
                problems.append(f"{recipe.key}/{flavor.id}: {title!r} repeats a word")
            if title in titles:
                problems.append(f"{recipe.key}/{flavor.id}: {title!r} is also {titles[title]}")
            titles[title] = f"{recipe.key}/{flavor.id}"
    assert not problems, "; ".join(problems)
