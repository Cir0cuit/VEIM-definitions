"""Freshness Cases for veim_definitions/recipes/appliances.py. See
tests/freshness.py for what a Case must hold.
"""
import json

import pytest

from veim_definitions.common import ScrapeError, can
from veim_definitions.iso_identity import identify
from veim_definitions.recipes.appliances import (
    BatoceraRecipe, ChromeOSFlexRecipe, SteamOSRecipe, FinnixRecipe, FoxcloneRecipe, FreeDOSRecipe, OPNsenseRecipe, UEFIShellRecipe, GhostBSDRecipe, HirensRecipe, LibreELECRecipe,
    OpenMediaVaultRecipe, PassMarkMemTestRecipe, TrueNASRecipe)
from tests.freshness import Case, Resp, assert_newest, assert_no_fallback, identifies_as, use

A, B = "a" * 64, "b" * 64


def _links(*urls):
    return "<body>" + "".join(f'<a href="{u}">{u}</a>' for u in urls) + "</body>"


BATO = BatoceraRecipe.LISTING
BATO_PAGES = {
    BATO: _links("../", "batocera-x86_64-9-20201001.img.gz", "batocera-x86_64-44-20261116.img.gz",
                 "batocera-x86_64-44-20261101.img.gz", "batocera-x86_64-v3-45-20261201.img.gz",
                 "batocera-x86_64-44-20261116.img.gz.md5", "batocera-x86_64-43-20260801.img.gz"),
    BATO + "batocera-x86_64-44-20261116.img.gz.sha256": A + "\n"}

ELEC = LibreELECRecipe.FEED


def _series(*versions):
    return {"project": {"Generic.x86_64": {"releases": {str(i): {"image": {
        "name": f"LibreELEC-Generic.x86_64-{v}.img.gz", "sha256": A if v == "12.10.1" else B}}
        for i, v in enumerate(versions)}},
        "RPi5.aarch64": {"releases": {"0": {"image": {"name": "LibreELEC-RPi5.aarch64-12.11.0.img.gz"}}}}}}


# 12.9 is below 12.10, and 12.95 the beta of 13.
ELEC_PAGES = {ELEC: json.dumps({"LibreELEC-12.2": _series("12.9.1", "12.10.1", "12.10.0"),
                               "LibreELEC-13.0": _series("12.95.1"), "LibreELEC-11.0": _series("11.0.6")})}

NAS = TrueNASRecipe.PAGE
NAS_NEW = "https://iso.sys.truenas.net/TrueNAS-27/27.0.10/TrueNAS-27.0.10.iso"
NAS_PAGES = {
    NAS: _links("https://download.sys.truenas.net/TrueNAS-SCALE-Goldeye/25.10.10/TrueNAS-SCALE-25.10.10.iso",
                NAS_NEW, NAS_NEW + ".sha256", "https://iso.sys.truenas.net/TrueNAS-27/27.0.9/TrueNAS-27.0.9.iso",
                "https://iso.sys.truenas.net/TrueNAS-27/28.0.0-BETA.1/TrueNAS-28.0.0-BETA.1.iso"),
    NAS_NEW + ".sha256": A}

OMV = "https://sourceforge.net/projects/openmediavault/rss?path=/iso"
OMV_NEW = "https://downloads.sourceforge.net/project/openmediavault/iso/8.10.1/openmediavault_8.10.1-amd64.iso"
OMV_PAGES = {
    OMV: "<rss>" + "".join(f"<item><title><![CDATA[{p}]]></title></item>" for p in (
        "/iso/8.9.1/openmediavault_8.9.1-amd64.iso", "/iso/8.10.1/openmediavault_8.10.1-amd64.iso.sha256",
        "/iso/8.10.1/openmediavault_8.10.1-amd64.iso", "/iso/9.0-rc1/openmediavault_9.0-rc1-amd64.iso",
        "/iso/7.4.17/openmediavault_7.4.17-amd64.iso")) + "</rss>",
    OMV_NEW + ".sha256": f"{A}  openmediavault_8.10.1-amd64.iso\n"}

GHOST = GhostBSDRecipe.PAGE
GHOST_AT = "https://download.ghostbsd.org/releases/amd64/"


def _ghost(v):
    return [f"{GHOST_AT}{v}/GhostBSD-{v}{e}.iso{s}" for e in ("", "-XFCE") for s in ("", ".sha256", ".torrent")]


GHOST_LINKS = _links(*_ghost("26.3.R15.1p6"), *_ghost("26.10.R15.1p10"), *_ghost("26.10.R15.1p9"),
                     f"{GHOST_AT}27.1/GhostBSD-27.1-BETA1.iso")
GHOST_NEW = f"{GHOST_AT}26.10.R15.1p10/GhostBSD-26.10.R15.1p10"

HIREN = HirensRecipe.PAGE
HIREN_PAGES = {HIREN: _links("/files/HBCD_PE_x64_v2.0.9.iso", "/files/HBCD_PE_x64_v2.0.10.iso",
                             "/files/HBCD_PE_x64.iso", "/files/HBCD_PE_x64_v1.0.8.iso")
               + f'<code id="sha256">{A}</code>'}

FIN = FinnixRecipe.PAGE
FIN_NEWS = "https://blog.finnix.org/2027/12/22/finnix-1000-released/"
FIN_PAGES = {
    FIN: _links("https://www.finnix.org/releases/999/finnix-999.iso", FIN_NEWS,
                "https://www.finnix.org/releases/1000/finnix-1000.iso.torrent",
                "https://www.finnix.org/releases/1000/finnix-1000.iso",
                "https://www.finnix.org/releases/252/finnix-252.iso",
                "https://blog.finnix.org/2027/06/01/finnix-999-released/"),
    FIN_NEWS: f"<li><strong>SHA256 checksum:</strong> <code>{A}</code></li>"}

MEM = PassMarkMemTestRecipe.PAGE
MEM_PAGES = {MEM: "".join(f"<table><tr><td><b>Version {v}&nbsp;(Build {b})</b> 17/Dec/2026</td></tr></table>"
                          for v, b in (("9.4", 1000), ("12.0", 1010), ("12.0", 999), ("11.7", 2000)))}

OPN = OPNsenseRecipe.LISTING
OPN_PAGES = {
    OPN: _links("../", "26.1/", "9.7/", "26.10/", "mirror/", "26.7/"),
    OPN + "26.10/": _links("OPNsense-26.10-vga-amd64.img.bz2", "OPNsense-26.10-dvd-amd64.iso.bz2",
                           "OPNsense-26.10-dvd-amd64.iso.sig"),
    OPN + "26.10/OPNsense-26.10-checksums-amd64.sha256":
        f"SHA256 (OPNsense-26.10-vga-amd64.img.bz2) = {B}\nSHA256 (OPNsense-26.10-dvd-amd64.iso.bz2) = {A}\n"}

FOX = FoxcloneRecipe.PAGE
FOX_PAGES = {FOX: _links("/downloads/foxclone55-noble.iso", "/downloads/foxclone100-resolute.iso",
                         "/downloads/foxclone_100_amd64.deb", "/downloads/foxclone40-02-focal.iso")}

DOS = FreeDOSRecipe.PAGE
_DOS = "https://download.freedos.org/"
DOS_PAGES = {
    DOS: _links(_DOS + "1.9/FD19-LiveCD.zip", _DOS + "1.10/FD110-LiveCD.zip", _DOS + "1.10/FD110-FullUSB.zip",
                _DOS + "1.10/FD110-LegacyCD.zip", _DOS + "1.3/FD13-LiveCD.zip"),
    _DOS + "1.10/verify.txt": f"md5sum:\n{'c' * 32}  FD110-LiveCD.zip\n\nsha256sum:\n{B}  FD110-FullUSB.zip\n"
                              f"{A}  FD110-LiveCD.zip\n"}

SHELL = "https://api.github.com/repos/pbatard/UEFI-Shell/releases/latest"
SHELL_PAGES = {SHELL: json.dumps({"tag_name": "26H2", "assets": [
    {"name": f"UEFI-Shell-2.2-26H2-{n}", "browser_download_url": f"https://github.com/x/{n}", "digest": f"sha256:{d}"}
    for n, d in (("DEBUG.iso", B), ("RELEASE.iso", A), ("RELEASE.iso.sig", B))]})}

FLEX = ChromeOSFlexRecipe.FEED


def _flex(version, channel, name="stable", **kw):
    file = f"chromeos_{version}_reven_recovery_{name}-channel_RevenMPKeys-v11.bin"
    return {"channel": channel, "file": file, "sha1": "c" * 40,
            "url": f"https://dl.google.com/dl/edgedl/chromeos/recovery/{file}.zip", **kw}


FLEX_PAGES = {FLEX: json.dumps([_flex("16868.9.0", "STABLE"), _flex("16900.1.0", "BETA", "beta"),
                                _flex("16868.39.0", "STABLE"), _flex("16503.80.0", "LTC", "ltc")])}
DECK = SteamOSRecipe.LATEST
DECK_PAGES = {DECK: Resp(url="https://steamdeck-images.steamos.cloud/recovery/steamdeck-oobe-repair-20260707.10-3.8.14.img.zip")}

RECIPES = {"chromeos_flex": ChromeOSFlexRecipe, "steamos": SteamOSRecipe, "opnsense": OPNsenseRecipe, "foxclone": FoxcloneRecipe, "freedos": FreeDOSRecipe,
           "uefi_shell": UEFIShellRecipe, "batocera": BatoceraRecipe, "libreelec": LibreELECRecipe,
           "truenas": TrueNASRecipe, "openmediavault": OpenMediaVaultRecipe, "ghostbsd": GhostBSDRecipe,
           "hirens": HirensRecipe, "finnix": FinnixRecipe, "memtest86": PassMarkMemTestRecipe}
CASES = {
    "chromeos_flex": Case(FLEX_PAGES, "stable", "16868.39.0",
                          "chromeos_16868.39.0_reven_recovery_stable-channel_RevenMPKeys-v11.img", (FLEX,)),
    "steamos": Case(DECK_PAGES, "deck", "3.8.14 (20260707.10)", "steamdeck-oobe-repair-20260707.10-3.8.14.img", (DECK,)),
    "opnsense": Case(OPN_PAGES, "dvd", "26.10", "OPNsense-26.10-dvd-amd64.iso", (OPN, OPN + "26.10/")),
    "foxclone": Case(FOX_PAGES, "standard", "100", "foxclone100-resolute.iso", (FOX,)),
    "freedos": Case(DOS_PAGES, "live", "1.10", "FreeDOS-1.10-LiveCD.iso", (DOS,)),
    "uefi_shell": Case(SHELL_PAGES, "release", "26H2", "UEFI-Shell-2.2-26H2-RELEASE.iso", (SHELL,)),
    "batocera": Case(BATO_PAGES, "standard", "44.0 (20261116)", "batocera-x86_64-44-20261116.img", (BATO,)),
    "libreelec": Case(ELEC_PAGES, "generic", "12.10.1", "LibreELEC-Generic.x86_64-12.10.1.img", (ELEC,)),
    "truenas": Case(NAS_PAGES, "community", "27.0.10", "TrueNAS-27.0.10.iso", (NAS,)),
    "openmediavault": Case(OMV_PAGES, "standard", "8.10.1", "openmediavault_8.10.1-amd64.iso", (OMV,)),
    "ghostbsd": [
        Case({GHOST: GHOST_LINKS, GHOST_NEW + ".iso.sha256": f"SHA256 (GhostBSD-26.10.R15.1p10.iso) = {A}\n"},
             "mate", "26.10.R15.1p10", "GhostBSD-26.10.R15.1p10.iso", (GHOST,)),
        Case({GHOST: GHOST_LINKS,
              GHOST_NEW + "-XFCE.iso.sha256": f"SHA256 (GhostBSD-26.10.R15.1p10-XFCE.iso) = {A}\n"},
             "xfce", "26.10.R15.1p10", "GhostBSD-26.10.R15.1p10-XFCE.iso", (GHOST,))],
    "hirens": Case(HIREN_PAGES, "pe", "2.0.10", "HBCD_PE_x64_v2.0.10.iso", (HIREN,)),
    "finnix": Case(FIN_PAGES, "standard", "1000", "finnix-1000.iso", (FIN,)),
    "memtest86": Case(MEM_PAGES, "free", "12.0 (Build 1010)", "memtest86-12.0-build1010.iso", (MEM,)),
}
ALL = [pytest.param(key, case, id=f"{key}-{case.flavor}",
                    marks=pytest.mark.skipif(RECIPES[key].NEEDS == "unpack" and not can("unpack"),
                                             reason="this VEIM is not shown it"))
       for key, cases in CASES.items() for case in (cases if isinstance(cases, list) else [cases])]


@pytest.mark.parametrize("key,case", ALL)
def test_the_newest_release_and_nothing_in_its_place(monkeypatch, key, case):
    assert_newest(monkeypatch, RECIPES[key], case)
    assert_no_fallback(monkeypatch, RECIPES[key], case)
    assert identifies_as(identify(case.filename), key, case.flavor, case.newest)


@pytest.mark.parametrize("key,case", [p for p in ALL if p.values[0] not in (
    "hirens", "memtest86", "foxclone", "chromeos_flex", "steamos")])
def test_the_published_checksum_is_passed_on(monkeypatch, key, case):
    recipe, _ = use(monkeypatch, RECIPES[key](), case.pages)
    assert recipe.fetch_download_info(case.flavor).sha256 == A


def test_a_checksum_is_hirens_only_when_it_can_be_no_others(monkeypatch):
    recipe, _ = use(monkeypatch, HirensRecipe(), HIREN_PAGES)
    assert recipe.fetch_download_info("pe").sha256 == ""
    recipe, _ = use(monkeypatch, HirensRecipe(), {
        HIREN: _links("/files/HBCD_PE_x64_v2.0.3.iso", "/files/HBCD_PE_x64_v2.0.3.iso", "/files/HBCD_PE_x64.iso")
        + f'<code id="sha256">{A}</code>'})
    assert recipe.fetch_download_info("pe").sha256 == A


def test_a_beta_of_libreelec_is_not_adopted():
    assert identify("LibreELEC-Generic.x86_64-12.95.1.img") is None
    assert identify("TrueNAS-28.0.0-BETA.1.iso") is None


def test_libreelecs_feed_without_a_final_release_is_refused(monkeypatch):
    recipe, _ = use(monkeypatch, LibreELECRecipe(), {ELEC: json.dumps({"LibreELEC-13.0": _series("12.95.1")})})
    if can("unpack"):
        with pytest.raises(ScrapeError):
            recipe.fetch_download_info("generic")


@pytest.mark.skipif(not can("unpack"), reason="this VEIM is not shown it")
def test_googles_checksum_is_passed_on(monkeypatch):
    recipe, _ = use(monkeypatch, ChromeOSFlexRecipe(), FLEX_PAGES)
    info = recipe.fetch_download_info("stable")
    assert (info.sha1, info.sha256) == ("c" * 40, "")


@pytest.mark.skipif(not can("unpack"), reason="this VEIM is not shown it")
def test_another_devices_image_is_not_the_steam_decks(monkeypatch):
    recipe, _ = use(monkeypatch, SteamOSRecipe(), {
        DECK: Resp(url="https://steamdeck-images.steamos.cloud/recovery/steamframe-oobe-repair-20260707.10-3.8.14.img.zip")})
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("deck")
