"""Every ARM64 edition, held to what its x86-64 twin is held to.

A project publishes both the same way, so the Cases of the freshness modules
are read again with the processor's name exchanged in every page, URL and
filename. What a project does differently for ARM64 is in ELSEWHERE.
"""
import dataclasses
import importlib
from pathlib import Path

import pytest

from veim_definitions.common import ARM64, ARM64_SUFFIX, KNOWS_ARM64, X86_64, ScrapeError
from veim_definitions.iso_identity import identify
from tests.freshness import Case, Resp, assert_newest, assert_no_fallback, identifies_as, use

# Entry -> (what comes of an x86-64 URL or name when only the processor in it
# is exchanged, what the project has there).
ELSEWHERE = {
    "ubuntu": [("https://releases.ubuntu.com/", "https://cdimage.ubuntu.com/releases/")],
    "ubuntu_lts": [("https://releases.ubuntu.com/", "https://cdimage.ubuntu.com/releases/")],
    "omarchy": [("-x86.iso", "-aarch64.iso"), ("omarchy-4.0.9.iso", "omarchy-4.0.9-aarch64.iso")],
    # Its x86-64 images do not name a processor.
    "proxmox": [(f"proxmox-ve_{v}-1.iso", f"proxmox-ve_{v}-1-arm64.iso") for v in ("8.4", "9.9", "9.10")],
    "freebsd": [("releases/arm64/arm64/", "releases/arm64/aarch64/"),
                ("-RELEASE-arm64", "-RELEASE-arm64-aarch64")],
    "oracle": [("-aarch64-boot.iso", "-aarch64-boot-uek.iso")],
    "opensuse": [("opensuse.org/tumbleweed/", "opensuse.org/ports/aarch64/tumbleweed/")],
}
# Entry -> what an ARM64 URL has at its end, for those with the first part.
QUERY = {"popos": ("https://api.pop-os.org/", "?arch=arm64")}


def _swap(text, one, other):
    """`text` with `other` for `one`; an `other` it had becomes a third one's."""
    for a, b in zip(one, other):
        text = text.replace(b, "riscv64").replace(a, b)
    return text


def _url(key, url):
    for x86, arm in ELSEWHERE.get(key, ()):
        url = url.replace(x86, arm)
    start, query = QUERY.get(key, ("", ""))
    return url + query if query and url.startswith(start) else url


def _page(page, change):
    if isinstance(page, str):
        return change(page)
    if isinstance(page, Resp):
        return Resp(change(page.text), page.status_code, change(page.url), page.headers)
    return page


def _for_arm64(key, case):
    def change(text):
        text = _swap(text, X86_64, ARM64)
        for x86, arm in ELSEWHERE.get(key, ()):
            text = text.replace(x86, arm)
        return text

    def url(x86):
        return _url(key, _swap(x86, X86_64, ARM64))
    extra = dict(case.extra)
    if "keep_order" in extra:
        extra["keep_order"] = tuple(url(u) for u in extra["keep_order"])
    return dataclasses.replace(
        case, flavor=case.flavor + ARM64_SUFFIX, filename=change(case.filename or ""),
        pages={url(u): _page(p, change) for u, p in case.pages.items()},
        newest_urls=tuple(url(u) for u in case.newest_urls), extra=extra)


# Entries whose ARM64 images are found another way, with Cases of their own below.
OWN_CASES = {"memtest", "windows11", "windows10"}


def _twins():
    """(key, recipe class, x86-64 Case, ARM64 Case) wherever both exist."""
    for path in sorted(Path(__file__).parent.glob("test_freshness_*.py")):
        module = importlib.import_module(f"tests.{path.stem}")
        for key, cases in getattr(module, "CASES", {}).items():
            if key in OWN_CASES:
                continue
            cls = module.RECIPES[key]
            for i, case in enumerate(cases if isinstance(cases, list) else [cases]):
                if case.flavor in cls.ARM64_FLAVORS:
                    yield pytest.param(key, cls, case, _for_arm64(key, case), id=f"{key}-{case.flavor}-{i}")


TWINS = list(_twins())


@pytest.fixture(autouse=True)
def patched(request, monkeypatch):
    values = getattr(request.node, "callspec", None)
    if values is not None and "case" in values.params:
        for name, value in values.params["case"].extra.get("patch", {}).items():
            monkeypatch.setattr(values.params["cls"], name, value)


@pytest.mark.parametrize("key,cls,case,arm", TWINS)
def test_reports_the_newest_release_in_any_page_order(monkeypatch, key, cls, case, arm):
    assert_newest(monkeypatch, cls, arm)


@pytest.mark.parametrize("key,cls,case,arm", TWINS)
def test_refuses_rather_than_falling_back(monkeypatch, key, cls, case, arm):
    assert_no_fallback(monkeypatch, cls, arm)


@pytest.mark.skipif(not KNOWS_ARM64, reason="this VEIM is shown no ARM64 editions")
@pytest.mark.parametrize("key,cls,case,arm", TWINS)
def test_iso_identity_reads_the_filename_back(key, cls, case, arm):
    if identify(case.filename) is not None:
        assert identifies_as(identify(arm.filename), key, arm.flavor, arm.newest)


@pytest.mark.parametrize("key,cls,case,arm", TWINS)
def test_one_processors_image_is_never_given_for_the_other(monkeypatch, key, cls, case, arm):
    """Pages that hold only the one, asked for the other."""
    for asked, there, its in ((arm, case, ARM64), (case, arm, X86_64)):
        # A few fixtures list some images for both: those are taken out.
        pages = {url: _page(page, lambda text: _swap(text, its, ("s390x", "s390x")))
                 for url, page in zip(asked.pages, there.pages.values())}
        recipe, _ = use(monkeypatch, cls(), pages)
        with pytest.raises(ScrapeError):
            recipe.fetch_download_info(asked.flavor)


# ------------------------------------------------------------------ Devuan

DEV_TREE = "https://pkgmaster.devuan.org/devuan/dists/excalibur/main/installer-arm64/"
DEV_BUILD = DEV_TREE + "20260110%2Bdeb13u10devuan1/images/"


def _devuan():
    from tests.test_freshness_ubuntu import DEV, DEV_PAGES, _listing
    pages = {**DEV_PAGES,
             # u9 is a later letter than u10; "current" is a label.
             DEV_TREE: _listing("../", "20250803%2Bdeb13u9devuan1/", "20260110%2Bdeb13u10devuan1/",
                                "20250803%2Bdeb13u8devuan1/", "current/"),
             DEV_BUILD + "netboot/": _listing("../", "gtk/", "mini.iso", "netboot.tar.gz"),
             DEV_BUILD + "SHA256SUMS": f"{'b' * 64}  ./netboot/gtk/mini.iso\n{'a' * 64}  ./netboot/mini.iso\n"}
    return Case(pages, "netboot-arm64", "20260110-deb13u10devuan1",
                "devuan_excalibur_20260110-deb13u10devuan1_arm64_netboot.iso",
                newest_urls=(DEV, DEV_TREE, DEV_BUILD + "netboot/"))


def test_devuans_installer_is_the_newest_build_of_the_current_release(monkeypatch):
    from veim_definitions.recipes.debian_family import DevuanRecipe
    case = _devuan()
    assert_newest(monkeypatch, DevuanRecipe, case)
    assert_no_fallback(monkeypatch, DevuanRecipe, case)
    recipe, _ = use(monkeypatch, DevuanRecipe(), case.pages)
    info = recipe.fetch_download_info(case.flavor)
    assert info.sha256 == "a" * 64, "not the graphical image's"
    assert info.url == DEV_BUILD + "netboot/mini.iso"
    if KNOWS_ARM64:
        assert identifies_as(identify(info.filename), "devuan", case.flavor, case.newest)


# --------------------------------------------------------------- Memtest86+

@pytest.mark.parametrize("flavor,name", [("standard-arm64", "arm64"), ("grub-arm64", "arm64.grub")])
def test_memtest_takes_the_release_from_the_page_and_the_image_from_its_checksums(monkeypatch, flavor, name):
    from tests.test_freshness_rescue import MEMTEST, MEMTEST_PAGE, MEMTEST_SUMS, MEMTEST_SUMS_TXT
    from veim_definitions.recipes.rescue import MemtestRecipe
    sums = MEMTEST_SUMS_TXT + f"{'a' * 64}  v8.10/mt86plus_8.10_{name}.iso.zip\n"
    case = Case({MEMTEST: MEMTEST_PAGE, MEMTEST_SUMS: sums}, flavor, "8.10",
                f"memtest86plus-8.10-{name}.iso", newest_urls=(MEMTEST, MEMTEST_SUMS))
    assert_newest(monkeypatch, MemtestRecipe, case)
    assert_no_fallback(monkeypatch, MemtestRecipe, case)
    # A release without an image for ARM64.
    recipe, _ = use(monkeypatch, MemtestRecipe(), {MEMTEST: MEMTEST_PAGE, MEMTEST_SUMS: MEMTEST_SUMS_TXT})
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info(flavor)


# -------------------------------------------------------------- netboot.xyz

@pytest.mark.parametrize("flavor,asset,saved", [
    ("standard-arm64", "netboot.xyz-arm64.iso", "netboot.xyz-arm64-3.0.3.iso"),
    ("snp-arm64", "netboot.xyz-arm64-snp.efi", "netboot.xyz-arm64-snp-3.0.3.efi")])
def test_netboots_images_for_arm64(monkeypatch, flavor, asset, saved):
    from veim_definitions.recipes.rescue import NetbootRecipe
    recipe = NetbootRecipe()
    names = ("netboot.xyz.iso", "netboot.xyz-snp.efi", "netboot.xyz-arm64.efi", asset)
    monkeypatch.setattr(recipe, "github_latest", lambda repo: (
        "3.0.3", [{"name": n, "browser_download_url": f"https://example.invalid/{n}"} for n in names]))
    info = recipe.fetch_download_info(flavor)
    assert (info.version, info.filename, info.url) == ("3.0.3", saved, f"https://example.invalid/{asset}")
    monkeypatch.setattr(recipe, "github_latest", lambda repo: ("3.0.3", []))
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info(flavor)
