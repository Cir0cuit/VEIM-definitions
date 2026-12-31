"""Freshness Cases for veim_definitions/recipes/more_desktops.py. See
tests/freshness.py for what a Case must hold.

Vanilla OS and MiniOS read GitHub's "latest" pointer, and Slax follows a link
to the image: what their Cases pin is what is made of the answer.
"""
import json

import pytest

from veim_definitions.common import ScrapeError
from veim_definitions.iso_identity import identify
from veim_definitions.recipes import more_desktops as d
from tests.freshness import Case, Resp, assert_newest, assert_no_fallback, identifies_as, use

A, B = "a" * 64, "b" * 64


def _links(*urls):
    return "<body>" + "".join(f'<a href="{u}">{u}</a>' for u in urls) + "</body>"


def _sums(*names):
    return "".join(f"{A}  {n}\n" for n in names)


SOLUS = d.SolusRecipe.LISTING
SOLUS_NEW = SOLUS + "2026-04-18/"
SOLUS_PAGES = {
    SOLUS: _links("../", "./2025-11-29/", "./2026-04-18/", "./2026-01-10/", "./beta/", "./latest/", "./4.7/"),
    SOLUS_NEW: _links(*(f"./Solus-{e}-Release-2026-04-18.iso{s}" for e in ("Plasma", "GNOME", "Budgie", "Xfce")
                        for s in ("", ".sha256sum", ".torrent"))),
    SOLUS_NEW + "Solus-GNOME-Release-2026-04-18.iso.sha256sum": _sums("Solus-GNOME-Release-2026-04-18.iso")}

ULTRA = d.UltramarineRecipe.PAGE
ULTRA_AT = d.UltramarineRecipe.LISTING + "100/"
ULTRA_PAGES = {
    # 101 is on the server, but not offered.
    ULTRA: _links(*(f"https://images.fyralabs.com/isos/ultramarine/{n}/x.iso" for n in (99, 100, 45))),
    ULTRA_AT: _links("../", *(f"ultramarine{e}-100-live-anaconda-x86_64.iso{s}" for e in ("", "-gnome", "-xfce")
                              for s in ("", ".sha256sum")), "ultramarine-surface-gnome-100-x86_64.iso"),
    ULTRA_AT + "ultramarine-gnome-100-live-anaconda-x86_64.iso.sha256sum":
        f"{A}  artifacts/x/ultramarine-gnome-100-live-anaconda-x86_64.iso\n",
    ULTRA_AT + "ultramarine-100-live-anaconda-x86_64.iso.sha256sum":
        _sums("ultramarine-100-live-anaconda-x86_64.iso")}

DEEP = d.DeepinRecipe.PAGE
DEEP_SUMS = d.DeepinRecipe.LISTING + "27.0.10/amd64/SHA256SUMS"
DEEP_PAGES = {
    DEEP: _links(*(f"https://storage.deepin.org/static/v27/deepin-desktop-community-{v}-amd64.iso"
                   for v in ("27.0.9", "27.0.10", "25.2.0", "28.0.0-beta"))),
    DEEP_SUMS: _sums("deepin-desktop-community-27.0.10-amd64.iso")}

PARDUS = d.PardusRecipe.LISTING
PARDUS_PAGES = {
    PARDUS: _links("../", "./Pardus9/", "./Pardus25/", "./Pardus23/", "./Alpha/", "./Beta/"),
    PARDUS + "Pardus25/": _links(*(f"./Pardus-{v}-{e}-amd64.iso" for v in ("25.9", "25.10", "25.2")
                                   for e in ("XFCE", "GNOME", "SERVER")), "SHA256SUMS"),
    PARDUS + "Pardus25/SHA256SUMS": _sums("Pardus-25.10-GNOME-amd64.iso", "Pardus-25.9-GNOME-amd64.iso")}

PURE = d.PureOSRecipe.LISTING
_PURE_AT = "https://storage.puri.sm/pureos/images/"
PURE_PAGES = {
    PURE: _links(_PURE_AT + "byzantium/10.3/gnome/pureos-10-gnome-live-20230614_amd64.iso",
                 _PURE_AT + "crimson/2026.05/gnome/pureos-11-gnome-live-20260515_amd64.iso",
                 _PURE_AT + "crimson/2026.05/plasma/pureos-11-plasma-live-20260515_amd64.iso",
                 _PURE_AT + "crimson/2026.01/gnome/pureos-11-gnome-live-20260101_amd64.iso"),
    _PURE_AT + "crimson/2026.05/gnome/pureos-11-gnome-live-20260515_amd64.checksums_sha256.txt":
        f"{A}  ./pureos-11-gnome-live-20260515_amd64.iso\n"}

BUNSEN = d.BunsenLabsRecipe.LISTING
_BL = "https://ddl.bunsenlabs.org/ddl/"
BUNSEN_PAGES = {
    BUNSEN: _links(_BL + "boron-1-240123-amd64.hybrid.iso", _BL + "carbon-2-261216-amd64.hybrid.iso",
                   _BL + "carbon-2-261216-amd64.hybrid.iso.torrent", _BL + "carbon-1-260301-amd64.hybrid.iso"),
    _BL + "release.sha256.txt": _sums("carbon-2-261216-amd64.hybrid.iso", "boron-1-240123-amd64.hybrid.iso")}

SLAX = d.SlaxRecipe.PAGE
_SLAX_AT = "https://ftp.fi.muni.cz/pub/linux/slax/Slax-2026/slax-2026.13-64bit-5.iso"
SLAX_PAGES = {SLAX: Resp(url=_SLAX_AT), _SLAX_AT + ".sha256sum.txt": _sums("slax-2026.13-64bit-5.iso")}

ANDUIN = d.AnduinOSRecipe.LISTING


def _anduin(lts, fast):
    return "".join(f'<a id="{dialog}-{cpu}-checksum-link" href="https://cf.anduinos.com/AnduinOS-{v}-{cpu}.sha256">x</a>'
                   for dialog, v in (("download-modal", lts), ("download-fast-track-modal", fast))
                   for cpu in ("amd64", "arm64"))


ANDUIN_PAGES = {ANDUIN: _anduin("2.0.10", "2.1.1"),
                "https://cf.anduinos.com/AnduinOS-2.0.10-amd64.sha256": _sums("AnduinOS-2.0.10-amd64.iso"),
                "https://cf.anduinos.com/AnduinOS-2.1.1-amd64.sha256": _sums("AnduinOS-2.1.1-amd64.iso")}

CHIM = d.ChimeraLinuxRecipe.LISTING
CHIM_PAGES = {
    CHIM: _links("../", *(f"chimera-linux-x86_64-LIVE-{v}-{e}.iso" for v in ("20260801", "20261103", "20260420")
                          for e in ("base", "gnome", "plasma")), "sha256sums.txt"),
    CHIM + "sha256sums.txt": _sums("chimera-linux-x86_64-LIVE-20261103-gnome.iso")}

GUIX = d.GuixRecipe.LISTING
GUIX_PAGES = {GUIX: _links(*(f"guix-system-install-{v}.x86_64-linux.iso{s}" for v in (
    "1.9.0", "1.10.0", "1.4.0", "2.0.0rc1") for s in ("", ".sig")), "guix-system-vm-image-1.10.0.x86_64-linux.qcow2")}

UCS = d.UniventionRecipe.LISTING
UCS_PAGES = {
    UCS: _links("../", "ucs5.2-9/", "ucs5.2-10/", "ucs5.0-9/", "ucs5.3-0-beta/", "ucs5.2-11-rc1/"),
    UCS + "ucs5.2-10/": _links("UCS_5.2-10-amd64.iso", "UCS_5.2-10-amd64.iso.sha256"),
    UCS + "ucs5.2-10/UCS_5.2-10-amd64.iso.sha256": f"{A}  ./UCS_5.2-10-amd64.iso\n"}


def _github(repo, tag, *names):
    return {f"https://api.github.com/repos/{repo}/releases/latest": json.dumps({"tag_name": tag, "assets": [
        {"name": n, "browser_download_url": f"https://github.com/{repo}/{n}",
         "digest": f"sha256:{B if n.endswith('.txt') else A}"} for n in names]})}


VANILLA_PAGES = _github("Vanilla-OS/live-iso", "3.0", "Vanilla-OS-3-stable-amd64.20261106.sha256.txt",
                        "Vanilla-OS-3-stable-amd64.20261106.iso")
MINI_PAGES = _github("minios-linux/minios-live", "v6.0.5", "minios-trixie-xfce-toolbox-i386-6.0.5.iso",
                     "minios-trixie-xfce-toolbox-amd64-6.0.5.iso", "minios-trixie-flux-minimum-amd64-6.0.5.iso",
                     "minios-trixie-xfce-toolbox-amd64-6.0.5.iso.sha256")

RECIPES = {"solus": d.SolusRecipe, "ultramarine": d.UltramarineRecipe, "deepin": d.DeepinRecipe,
           "pardus": d.PardusRecipe, "pureos": d.PureOSRecipe, "bunsenlabs": d.BunsenLabsRecipe,
           "slax": d.SlaxRecipe, "anduinos": d.AnduinOSRecipe, "chimera": d.ChimeraLinuxRecipe,
           "guix": d.GuixRecipe, "ucs": d.UniventionRecipe, "vanilla": d.VanillaOSRecipe, "minios": d.MiniOSRecipe}
CASES = {
    "solus": Case(SOLUS_PAGES, "gnome", "2026-04-18", "Solus-GNOME-Release-2026-04-18.iso", (SOLUS, SOLUS_NEW)),
    "ultramarine": [
        Case(ULTRA_PAGES, "gnome", "100", "ultramarine-gnome-100-live-anaconda-x86_64.iso", (ULTRA, ULTRA_AT)),
        Case(ULTRA_PAGES, "plasma", "100", "ultramarine-100-live-anaconda-x86_64.iso", (ULTRA, ULTRA_AT))],
    "deepin": Case(DEEP_PAGES, "desktop", "27.0.10", "deepin-desktop-community-27.0.10-amd64.iso", (DEEP, DEEP_SUMS)),
    "pardus": Case(PARDUS_PAGES, "gnome", "25.10", "Pardus-25.10-GNOME-amd64.iso", (PARDUS, PARDUS + "Pardus25/")),
    "pureos": Case(PURE_PAGES, "gnome", "11 (20260515)", "pureos-11-gnome-live-20260515_amd64.iso", (PURE,)),
    "bunsenlabs": Case(BUNSEN_PAGES, "standard", "261216", "carbon-2-261216-amd64.hybrid.iso", (BUNSEN,)),
    "slax": Case(SLAX_PAGES, "standard", "2026.13-5", "slax-2026.13-64bit-5.iso", (SLAX,)),
    "anduinos": [Case(ANDUIN_PAGES, "lts", "2.0.10", "AnduinOS-2.0.10-amd64.iso", (ANDUIN,)),
                 Case(ANDUIN_PAGES, "latest", "2.1.1", "AnduinOS-2.1.1-amd64.iso", (ANDUIN,))],
    "chimera": Case(CHIM_PAGES, "gnome", "20261103", "chimera-linux-x86_64-LIVE-20261103-gnome.iso", (CHIM,)),
    "guix": Case(GUIX_PAGES, "standard", "1.10.0", "guix-system-install-1.10.0.x86_64-linux.iso", (GUIX,)),
    "ucs": Case(UCS_PAGES, "standard", "5.2-10", "UCS_5.2-10-amd64.iso", (UCS, UCS + "ucs5.2-10/")),
    "vanilla": Case(VANILLA_PAGES, "stable", "3.0 (20261106)", "Vanilla-OS-3-stable-amd64.20261106.iso",
                    tuple(VANILLA_PAGES)),
    "minios": Case(MINI_PAGES, "toolbox", "6.0.5", "minios-trixie-xfce-toolbox-amd64-6.0.5.iso", tuple(MINI_PAGES)),
}
ALL = [pytest.param(key, case, id=f"{key}-{case.flavor}")
       for key, cases in CASES.items() for case in (cases if isinstance(cases, list) else [cases])]


@pytest.mark.parametrize("key,case", ALL)
def test_the_newest_release_and_nothing_in_its_place(monkeypatch, key, case):
    assert_newest(monkeypatch, RECIPES[key], case)
    assert_no_fallback(monkeypatch, RECIPES[key], case)
    assert identifies_as(identify(case.filename), key, case.flavor, case.newest)


@pytest.mark.parametrize("key,case", [p for p in ALL if p.values[0] != "guix"])
def test_the_published_checksum_is_passed_on(monkeypatch, key, case):
    recipe, _ = use(monkeypatch, RECIPES[key](), case.pages)
    assert recipe.fetch_download_info(case.flavor).sha256 == A


@pytest.mark.parametrize("key,case", ALL)
def test_an_edition_there_is_not_is_refused(monkeypatch, key, case):
    if len(RECIPES[key].FLAVORS) > 1:
        recipe, _ = use(monkeypatch, RECIPES[key](), case.pages)
        with pytest.raises(ScrapeError):
            recipe.fetch_download_info("no-such-edition")


def test_anduinos_lines_are_not_taken_for_each_other(monkeypatch):
    """Named by the page, and adopted by the number: both have to agree."""
    recipe, _ = use(monkeypatch, d.AnduinOSRecipe(), {ANDUIN: _anduin("2.0.7", "3.0.0")})
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("latest")


def test_slax_refuses_a_link_that_leads_elsewhere(monkeypatch):
    recipe, _ = use(monkeypatch, d.SlaxRecipe(), {SLAX: Resp(url="https://www.slax.org/sorry.html")})
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("standard")
