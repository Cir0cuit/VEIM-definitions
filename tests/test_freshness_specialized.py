"""Freshness Cases for veim_definitions/recipes/specialized.py: both Artix entries,
Sparky (stable and rolling), Tails, FydeOS, HackerOS and AlmaLinux. See tests/freshness.py for what a
Case must hold.

Until 2026-10 four of these took the first link on the page (Sparky, Tails,
FydeOS) or let a testing build through (Artix), and were right only because
each page then listed a single release.
"""
import re
import hashlib
import json

import pytest

from veim_definitions import common
from veim_definitions.iso_identity import identify
from veim_definitions.common import ScrapeError
from veim_definitions.recipes.specialized import (
    AlmaLinuxRecipe, ArtixOtherInitRecipe, ArtixRecipe, FydeOSRecipe, HackerOSRecipe, SparkyRecipe,
    SparkyRollingRecipe, TailsRecipe)
from tests.freshness import Case, Resp, assert_newest, assert_no_fallback, use


def _links(*urls):
    return "<html><body>" + "".join(f'<a href="{u}">{u.split("/")[-1]}</a>\n' for u in urls) + "</body></html>"


def _rss(*paths):
    return "<rss><channel>" + "".join(
        f"<item><title><![CDATA[{p}]]></title>"
        f"<link>https://sourceforge.net/projects/hackeros/files{p}/download</link></item>"
        for p in paths) + "</channel></rss>"


# ------------------------------------------------------------------- Artix

ARTIX = "https://download.artixlinux.org/iso/"
_A = "https://download.artixlinux.org"
_M3 = "https://mirror3.artixlinux.org"

# Every edition of both entries, in the recipes' FLAVORS order.
ARTIX_EDITIONS = {
    "artix": ("plasma-openrc", "xfce-openrc", "base-openrc", "cinnamon-openrc", "mate-openrc",
              "lxqt-openrc", "lxde-openrc", "community-gtk-openrc", "community-qt-openrc"),
    "artix_other_init": ("base-runit", "base-dinit", "plasma-dinit", "xfce-dinit", "cinnamon-dinit",
                         "mate-dinit", "lxqt-dinit", "lxde-dinit", "base-s6"),
}
# The newest release differs by init system, so the image of an edition on
# another init system is never taken for this one.
ARTIX_NEWEST = {"openrc": "20260813", "dinit": "20260814", "runit": "20260815", "s6": "20260816"}


def _artix_newest(edition):
    return ARTIX_NEWEST[edition.rsplit("-", 1)[1]]


def _artix_images(edition):
    return (
        f"{_A}/iso/artix-{edition}-20260407-x86_64.iso",
        f"{_M3}/iso/artix-{edition}-20251230-x86_64.iso",
        # The page links most release images on mirror3; the recipe downloads
        # them and reads their checksums from download.artixlinux.org.
        f"{_M3}/iso/artix-{edition}-{_artix_newest(edition)}-x86_64.iso",
        # Test builds, newer than the release and in other directories.
        f"{_A}/weekly-iso/artix-{edition}-20261001-x86_64.iso",
        f"https://iso.artixlinux.org/testing-iso/artix-{edition}-20261002-x86_64.iso",
    )


ARTIX_LINKS = tuple(url for editions in ARTIX_EDITIONS.values() for edition in editions
                    for url in _artix_images(edition)) + (
    # Builds whose names hold an edition's name, newer than it.
    f"{_A}/iso/artix-base-lowmem-openrc-20260901-x86_64.iso",
    f"{_A}/iso/artix-gaming-base-runit-20260901-x86_64.iso",
    f"{_A}/iso/artix-gaming-plasma-dinit-20260901-x86_64.iso",
)


def _artix_sum(filename):
    return hashlib.sha256(filename.encode()).hexdigest()


# One list for the directory; the .sig beside each image is listed too.
ARTIX_SUMS = "".join(f"{_artix_sum(name)}  {name}\n"
                     for url in ARTIX_LINKS if "/iso/" in url
                     for name in (url.split("/")[-1], url.split("/")[-1] + ".sig"))


def _artix_case(edition):
    filename = f"artix-{edition}-{_artix_newest(edition)}-x86_64.iso"
    return Case(pages={ARTIX: _links(*ARTIX_LINKS), ARTIX + "sha256sums": ARTIX_SUMS}, flavor=edition,
                newest=_artix_newest(edition), filename=filename, newest_urls=(ARTIX,),
                extra={"sha256": _artix_sum(filename),
                       "newer": ({ARTIX: _links(*ARTIX_LINKS, f"{_A}/iso/artix-{edition}-20261105-x86_64.iso")},
                                 "20261105")})


# ------------------------------------------------------------------ Sparky

SPARKY_STABLE = SparkyRecipe.PAGE
SPARKY_ROLLING = SparkyRollingRecipe.PAGE
_IA, _SF = "https://archive.org/download/sparkylinux", "https://sourceforge.net/projects/sparkylinux/files"


def _allsums(folder, fname, sha256):
    """An image's .allsums.txt as SourceForge serves it, one section per hash."""
    return {f"https://downloads.sourceforge.net/project/sparkylinux/{folder}/{fname}.allsums.txt":
            f"# md5sum:\n{'0d' * 16}  {fname}\n\n# sha1sum:\n{'1e' * 20}  {fname}\n\n"
            f"# sha256sum:\n{sha256}  {fname}\n\n# sha512sum:\n{'2f' * 64}  {fname}\n"}


SPARKY_STABLE_SUM, SPARKY_MINIMALGUI_SUM, SPARKY_GAMEOVER_SUM = "7a" * 32, "3b" * 32, "c4" * 32
SPARKY_LABWC_SUM = "5d" * 32

SPARKY_STABLE_LINKS = (
    f"{_IA}/sparkylinux-8.9-x86_64-xfce.iso",
    f"{_SF}/xfce/sparkylinux-8.9-x86_64-xfce.iso/download",
    f"{_SF}/xfce/sparkylinux-8.9-x86_64-xfce.iso.allsums.txt/download",
    f"{_IA}/sparkylinux-8.10-x86_64-xfce.iso",
    f"{_SF}/xfce/sparkylinux-8.10-x86_64-xfce.iso.sig/download",
    f"{_SF}/xfce/sparkylinux-8.10-x86_64-xfce.iso/download",
    f"{_SF}/xfce/sparkylinux-8.10-x86_64-xfce.iso.allsums.txt/download",
    f"{_SF}/torrents/sparkylinux-8.10-x86_64-xfce.iso.torrent/download",
    f"{_IA}/sparkylinux-7.8-x86_64-xfce.iso",
    # The rolling line's image, linked from the stable page: numbered above
    # every stable release, and not one.
    "https://archive.org/download/sparkylinux-testing/sparkylinux-2026.09-x86_64-xfce.iso",
    f"{_IA}/sparkylinux-8.10-x86_64-kde.iso",
)

SPARKY_ROLLING_LINKS = (
    f"{_IA}-testing/sparkylinux-2026.06-x86_64-minimalgui.iso",
    f"{_IA}-testing/sparkylinux-2026.09-x86_64-minimalgui.iso",
    # Its checksums sit in SourceForge's base/ folder, which only this link names.
    f"{_SF}/base/sparkylinux-2026.09-x86_64-minimalgui.iso.allsums.txt/download",
    # Another desktop on the same base; its name only starts like this one's.
    f"{_IA}-testing/sparkylinux-2026.06-x86_64-minimalgui-labwc.iso",
    f"{_IA}-testing/sparkylinux-2026.12-x86_64-minimalgui-labwc.iso",
    f"{_SF}/base/sparkylinux-2026.12-x86_64-minimalgui-labwc.iso.sig/download",
    f"{_SF}/base/sparkylinux-2026.12-x86_64-minimalgui-labwc.iso/download",
    f"{_SF}/base/sparkylinux-2026.12-x86_64-minimalgui-labwc.iso.allsums.txt/download",
    # A development build, numbered above every release. YYYY.MM is padded,
    # so no two rolling releases sort differently as text and as numbers.
    f"{_SF}/dev/sparkylinux-2027.03~dev1-x86_64-minimalgui-labwc.iso/download",
    f"{_IA}-testing/sparkylinux-2025.12-x86_64-minimalgui.iso",
    f"{_IA}/sparkylinux-8.10-x86_64-minimalgui.iso",
    # Special editions: SourceForge only, a quarter behind the base images.
    f"{_SF}/gameover/sparkylinux-2026.03-x86_64-gameover.iso/download",
    f"{_SF}/gameover/sparkylinux-2026.06-x86_64-gameover.iso/download",
    f"{_SF}/gameover/sparkylinux-2026.06-x86_64-gameover.iso.sig/download",
    f"{_SF}/gameover/sparkylinux-2026.06-x86_64-gameover.iso.allsums.txt/download",
    f"{_SF}/gameover/sparkylinux-2025.12-x86_64-gameover.iso/download",
    f"{_SF}/torrents/sparkylinux-2026.09-x86_64-gameover.iso.torrent",
)

# ------------------------------------------------------------------- Tails

TAILS = "https://tails.net/install/download/"
_T = "https://download.tails.net/tails"


def _tails(*versions, extra=()):
    return _links(*[f"{_T}/stable/tails-amd64-{v}/tails-amd64-{v}.iso" for v in versions], *extra)


TAILS_LATEST = "https://tails.net/install/v2/Tails/amd64/stable/latest.json"
TAILS_SHA = "a49ab6a8" + "0" * 56


def _tails_latest(version, sha=TAILS_SHA):
    """latest.json as Tails publishes it: each image of one release, with its hash."""
    base = f"{_T}/stable/tails-amd64-{version}/tails-amd64-{version}"
    return json.dumps({"installations": [{"version": version, "installation-paths": [
        {"type": "img", "target-files": [{"url": base + ".img", "sha256": "1" * 64}]},
        {"type": "iso", "target-files": [{"url": base + ".iso", "sha256": sha}]}]}]})


TAILS_PAGE = _tails("7.9", "7.14", "7.10", extra=(
    f"{_T}/stable/tails-amd64-7.14/tails-amd64-7.14.img",
    f"{_T}/alpha/tails-amd64-8.0~rc1/tails-amd64-8.0~rc1.iso",
))

# ------------------------------------------------------------------ FydeOS

FYDEOS = "https://fydeos.io/download/pc/intel-iris/"
_F = "https://download.fydeos.io"

FYDEOS_LINKS = (
    f"{_F}/v22.1/FydeOS_for_PC_iris_v22.1-io.bin.zip",
    f"{_F}/v23.0-SP1/FydeOS_for_PC_iris_v23.0-SP1-io.bin.zip",
    f"{_F}/v24.0-beta/FydeOS_for_PC_iris_v24.0-beta-io.bin.zip",
    f"{_F}/latest/FydeOS_for_PC_iris.zip",
    f"{_F}/v23.0/FydeOS_for_PC_iris_v23.0-io.bin.zip",
    f"{_F}/v9.2/FydeOS_for_PC_iris_v9.2-io.bin.zip",
)
FYDEOS_SHA = "7a218259" + "0" * 56


def _fydeos(*urls, shown="", sha=FYDEOS_SHA):
    """A download page: its links, and the SHA-256 it shows for the file `shown`."""
    block = (f'<h3>SHA-256 (<span data-release-field="file-name">{shown}</span>)</h3>'
             f'<code id="hash" data-release-field="checksum" class="text-xs"> {sha} </code>')
    return _links(*urls).replace("</body>", block + "</body>")


FYDEOS_PAGE = _fydeos(*FYDEOS_LINKS, shown="FydeOS_for_PC_iris_v23.0-SP1-io.bin.zip")

# "FydeOS for You" Surface builds: flavor -> (page under /download/device/,
# model as the filename spells it).
SURFACE = {
    "surface-go": ("surface-go", "Go"), "surface-go2": ("surface-go2", "Go2"),
    "surface-go3": ("surface-go3", "Go3"), "surface-go4": ("surface-go4", "Go4"),
    "surface-pro4": ("surface-pro4", "Pro_4"), "surface-pro5": ("surface-pro5", "Pro_5"),
    "surface-pro6": ("surface-pro6", "Pro_6"), "surface-pro7": ("surface-pro7", "Pro_7"),
    "surface-pro7plus": ("surface-pro7p", "Pro_7_Plus"), "surface-pro8": ("surface-pro8", "Pro_8"),
}


def _surface_links(model, *versions):
    return tuple(f"{_F}/v{v}/FydeOS_for_You_Surface_{model}_v{v}-io.bin.zip" for v in versions)


def _surface_case(flavor):
    page, model = SURFACE[flavor]
    url = f"https://fydeos.io/download/device/{page}/"
    links = _surface_links(model, "22.1", "23.1", "24.0-beta") + (
        f"{_F}/latest/FydeOS_for_You_Surface_{model}.zip",) + _surface_links(model, "23.0", "9.2")
    name = f"FydeOS_for_You_Surface_{model}_v23.1-io.bin.zip"
    return Case(pages={url: _fydeos(*links, shown=name)}, flavor=flavor, newest="23.1",
                filename=name.replace(".bin.zip", ".img"), newest_urls=(url,),
                extra={"sha256": FYDEOS_SHA,
                       "newer": ({url: _fydeos(*links, *_surface_links(model, "23.2"), shown=name)}, "23.2"),
                       "pre_only": ({url: _fydeos(*_surface_links(model, "23.1", "24.0-beta"),
                                                  shown=name)}, "23.1")})

# ---------------------------------------------------------------- HackerOS

HACKEROS_GAMING = "https://sourceforge.net/projects/hackeros/rss?path=/GAMING"
HACKEROS_OFFICIAL = "https://sourceforge.net/projects/hackeros/rss?path=/OFFICIAL"

HACKEROS_GAMING_PATHS = (
    "/GAMING/HackerOS-V4.7-Gaming.iso",
    "/GAMING/HackerOS-V4.10-Gaming.iso",
    "/GAMING/DEV/HackerOS-V5.1-Gaming.iso",
    "/GAMING/HackerOS-v4.8-Gaming.iso",
    "/GAMING/README.md",
    "/GAMING/HackerOS-V4.9-Gaming.iso",
)

HACKEROS_OFFICIAL_PATHS = (
    "/OFFICIAL/HackerOS-V4.9.iso",
    "/OFFICIAL/GNOME/HackerOS-V5.1-Gnome.iso",
    "/OFFICIAL/HackerOS-V5.0.iso",
    "/OFFICIAL/ARCHIVED/HackerOS-V.0.9.iso",
    "/OFFICIAL/HackerOS-V4.8.iso",
)

HACKEROS_GNOME = "https://sourceforge.net/projects/hackeros/rss?path=/OFFICIAL/GNOME"
HACKEROS_XFCE = "https://sourceforge.net/projects/hackeros/rss?path=/OFFICIAL/XFCE"
HACKEROS_NVIDIA = "https://sourceforge.net/projects/hackeros/rss?path=/NVIDIA"

# GNOME and Xfce ship at x.0 and x.5 only.
HACKEROS_GNOME_PATHS = (
    "/OFFICIAL/GNOME/HackerOS-V9.0-Gnome.iso",
    "/OFFICIAL/GNOME/HackerOS-V10.0-Gnome.iso",
    "/OFFICIAL/GNOME/DEV/HackerOS-V10.5-Gnome.iso",
    "/OFFICIAL/GNOME/HackerOS-V9.5-GNOME.iso",
    "/OFFICIAL/GNOME/README.md",
)

HACKEROS_XFCE_PATHS = (
    "/OFFICIAL/XFCE/HackerOS-V9.5-Xfce.iso",
    "/OFFICIAL/XFCE/DEV/HackerOS-V10.5-Xfce.iso",
    "/OFFICIAL/XFCE/HackerOS-V10.0-Xfce.iso",
    "/OFFICIAL/XFCE/HackerOS-V9.0-xfce.iso",
)

HACKEROS_NVIDIA_PATHS = (
    "/NVIDIA/HackerOS-V4.5-NVIDIA.iso",
    "/NVIDIA/HackerOS-V4.10-NVIDIA.iso",
    "/NVIDIA/DEV/HackerOS-V5.1-NVIDIA.iso",
    "/NVIDIA/HackerOS-V4.9-NVIDIA.iso",
    "/NVIDIA/HackerOS-V4.4-NVIDIA.iso",
)

# LTS, Cybersecurity and Gaming as SourceForge listed them on 2026-10-06:
# LTS is at 5.0, Cybersecurity at 4.9 and Gaming, on its x.3/x.7 schedule,
# at 4.7. Official, GNOME, Xfce and NVIDIA as listed on 2026-12-04: Official
# is at 5.1, GNOME and Xfce, on their x.0/x.5 schedule, at 5.0, and NVIDIA
# at 5.1. The OFFICIAL feed lists its subfolders' images too.
HACKEROS_TODAY = {
    HACKEROS_OFFICIAL: _rss(
        "/OFFICIAL/HackerOS-V5.1.iso", "/OFFICIAL/BLUE/HackerOS-V5.1-Blue.iso", "/OFFICIAL/BLUE/README.md",
        "/OFFICIAL/GNOME/HackerOS-V5.0-Gnome.iso", "/OFFICIAL/HYDRA/HackerOS-V5.0-Hydra.iso",
        "/OFFICIAL/HackerOS-V5.0.iso", "/OFFICIAL/XFCE/HackerOS-V5.0-Xfce.iso", "/OFFICIAL/HackerOS-V4.9.iso",
        "/OFFICIAL/ARCHIVED/HackerOS-V.0.9.iso", "/OFFICIAL/HackerOS-V4.7.iso"),
    HACKEROS_GAMING: _rss("/GAMING/HackerOS-V4.7-Gaming.iso"),
    "https://sourceforge.net/projects/hackeros/rss?path=/LTS": _rss(
        "/LTS/HackerOS-V5.0-LTS.iso", "/LTS/HackerOS-V4.1-LTS.iso"),
    "https://sourceforge.net/projects/hackeros/rss?path=/CYBERSECURITY": _rss(
        "/CYBERSECURITY/HackerOS-V4.9-Cybersecurity.iso", "/CYBERSECURITY/HackerOS-V4.8-Cybersecurity.iso",
        "/CYBERSECURITY/HackerOS-V4.7-Cybersecurity.iso"),
    HACKEROS_GNOME: _rss(
        "/OFFICIAL/GNOME/HackerOS-V5.0-Gnome.iso", "/OFFICIAL/GNOME/HackerOS-V4.5-Gnome.iso",
        "/OFFICIAL/GNOME/HackerOS-V4.0-Gnome.iso"),
    HACKEROS_XFCE: _rss(
        "/OFFICIAL/XFCE/HackerOS-V5.0-Xfce.iso", "/OFFICIAL/XFCE/HackerOS-V4.5-Xfce.iso",
        "/OFFICIAL/XFCE/HackerOS-V4.0-Xfce.iso"),
    HACKEROS_NVIDIA: _rss(
        "/NVIDIA/HackerOS-V5.1-NVIDIA.iso", "/NVIDIA/HackerOS-V4.9-NVIDIA.iso",
        "/NVIDIA/HackerOS-V4.5-NVIDIA.iso", "/NVIDIA/HackerOS-V4.4-NVIDIA.iso",
        "/NVIDIA/HackerOS-V4.3-NVIDIA.iso"),
}

# --------------------------------------------------------------- AlmaLinux

ALMA = AlmaLinuxRecipe.ROOT
ALMA_10 = f"{ALMA}10/isos/x86_64/"
ALMA_9 = f"{ALMA}9/isos/x86_64/"


def _dirs(*names):
    return "<html><body><pre>" + "".join(f'<a href="{n}/">{n}/</a>\n' for n in names) + "</pre></body></html>"


ALMA_ROOT_PAGE = _dirs("8", "9", "9.6", "10", "10.10", "11-beta", "8.10")
ALMA_10_LINKS = (
    "AlmaLinux-10.9-x86_64-minimal.iso",
    "AlmaLinux-10.10-x86_64-minimal.iso",
    "AlmaLinux-10.11-beta-1-x86_64-minimal.iso",
    "AlmaLinux-10-latest-x86_64-minimal.iso",
    "AlmaLinux-10.10-x86_64-dvd.iso",
    "AlmaLinux-10.2-x86_64-minimal.iso",
)
ALMA_9_PAGE = _links("AlmaLinux-9.6-x86_64-minimal.iso", "AlmaLinux-9-latest-x86_64-minimal.iso")
ALMA_10_SUM = "a1" * 32
ALMA_10_SUMS = (f"SHA256 (AlmaLinux-10.9-x86_64-minimal.iso) = {'0a' * 32}\n"
                f"SHA256 (AlmaLinux-10.10-x86_64-minimal.iso) = {ALMA_10_SUM}\n"
                f"SHA256 (AlmaLinux-10-latest-x86_64-minimal.iso) = {ALMA_10_SUM}\n")

# The live images, one directory over; GNOME-Mini only shares GNOME's name.
ALMA_LIVE = f"{ALMA}10/live/x86_64/"
ALMA_9_LIVE = f"{ALMA}9/live/x86_64/"
ALMA_LIVE_LINKS = (
    "AlmaLinux-10.9-x86_64-Live-GNOME.iso",
    "AlmaLinux-10.9-x86_64-Live-KDE.iso",
    "AlmaLinux-10.10-x86_64-Live-KDE.iso",
    "AlmaLinux-10.10-x86_64-Live-GNOME.iso",
    "AlmaLinux-10.11-beta-1-x86_64-Live-GNOME.iso",
    "AlmaLinux-10.11-beta-1-x86_64-Live-KDE.iso",
    "AlmaLinux-10-latest-x86_64-Live-GNOME.iso",
    "AlmaLinux-10-latest-x86_64-Live-KDE.iso",
    "AlmaLinux-10.11-x86_64-Live-GNOME-Mini.iso",
    "AlmaLinux-10.2-x86_64-Live-GNOME.iso",
    "AlmaLinux-10.2-x86_64-Live-KDE.iso",
    "CHECKSUM",
)
ALMA_GNOME_SUM, ALMA_KDE_SUM = "b2" * 32, "c3" * 32
ALMA_LIVE_SUMS = (f"{'0b' * 32}  AlmaLinux-10.9-x86_64-Live-GNOME.iso\n"
                  f"{ALMA_GNOME_SUM}  AlmaLinux-10.10-x86_64-Live-GNOME.iso\n"
                  f"{ALMA_KDE_SUM}  AlmaLinux-10.10-x86_64-Live-KDE.iso\n"
                  f"{ALMA_GNOME_SUM}  AlmaLinux-10-latest-x86_64-Live-GNOME.iso\n")
ALMA_9_LIVE_PAGE = _links("AlmaLinux-9.6-x86_64-Live-GNOME.iso", "AlmaLinux-9.6-x86_64-Live-KDE.iso")
ALMA_LIVE_PAGES = {ALMA: ALMA_ROOT_PAGE, ALMA_LIVE: _links(*ALMA_LIVE_LINKS),
                   ALMA_LIVE + "CHECKSUM": ALMA_LIVE_SUMS, ALMA_9_LIVE: ALMA_9_LIVE_PAGE}

# The x86_64_v2 builds, for CPUs without x86-64-v3.
ALMA_V2 = f"{ALMA}10/isos/x86_64_v2/"
ALMA_V2_LINKS = tuple(
    f"AlmaLinux-{v}-x86_64_v2-{f}.iso"
    for v in ("10.9", "10.10", "10.11-beta-1", "10-latest", "10.2") for f in ("dvd", "minimal", "boot"))
ALMA_V2_SUMS = {f: (f"SHA256 (AlmaLinux-10.9-x86_64_v2-{f}.iso) = {'0c' * 32}\n"
                    f"SHA256 (AlmaLinux-10.10-x86_64_v2-{f}.iso) = {h * 32}\n")
                for f, h in (("dvd", "d4"), ("minimal", "e5"), ("boot", "f6"))}
ALMA_V2_PAGES = {ALMA: ALMA_ROOT_PAGE, ALMA_V2: _links(*ALMA_V2_LINKS),
                 ALMA_V2 + "CHECKSUM": "".join(ALMA_V2_SUMS.values()), ALMA_9: ALMA_9_PAGE}


CASES = {
    "artix": [_artix_case(edition) for edition in ARTIX_EDITIONS["artix"]],
    "artix_other_init": [_artix_case(edition) for edition in ARTIX_EDITIONS["artix_other_init"]],
    "sparky": [
        Case(pages={SPARKY_STABLE: _links(*SPARKY_STABLE_LINKS),
                    **_allsums("xfce", "sparkylinux-8.10-x86_64-xfce.iso", SPARKY_STABLE_SUM)},
             flavor="xfce", newest="8.10",
             filename="sparkylinux-8.10-x86_64-xfce.iso", newest_urls=(SPARKY_STABLE,),
             extra={"sha256": SPARKY_STABLE_SUM,
                    "newer": ({SPARKY_STABLE: _links(*SPARKY_STABLE_LINKS, f"{_SF}/xfce/sparkylinux-9.0-x86_64-xfce.iso/download"),
                               **_allsums("xfce", "sparkylinux-9.0-x86_64-xfce.iso", "9e" * 32)}, "9.0")}),
    ],
    "sparky_rolling": [
        Case(pages={SPARKY_ROLLING: _links(*SPARKY_ROLLING_LINKS),
                    **_allsums("base", "sparkylinux-2026.09-x86_64-minimalgui.iso", SPARKY_MINIMALGUI_SUM)},
             flavor="rolling-minimalgui", newest="2026.09",
             filename="sparkylinux-2026.09-x86_64-minimalgui.iso", newest_urls=(SPARKY_ROLLING,),
             extra={"sha256": SPARKY_MINIMALGUI_SUM}),
        Case(pages={SPARKY_ROLLING: _links(*SPARKY_ROLLING_LINKS),
                    **_allsums("gameover", "sparkylinux-2026.06-x86_64-gameover.iso", SPARKY_GAMEOVER_SUM)},
             flavor="rolling-gameover", newest="2026.06",
             filename="sparkylinux-2026.06-x86_64-gameover.iso", newest_urls=(SPARKY_ROLLING,),
             extra={"sha256": SPARKY_GAMEOVER_SUM,
                    "newer": ({SPARKY_ROLLING: _links(*SPARKY_ROLLING_LINKS, f"{_SF}/gameover/sparkylinux-2026.09-x86_64-gameover.iso/download"),
                               **_allsums("gameover", "sparkylinux-2026.09-x86_64-gameover.iso", "9e" * 32)}, "2026.09")}),
        Case(pages={SPARKY_ROLLING: _links(*SPARKY_ROLLING_LINKS),
                    **_allsums("base", "sparkylinux-2026.12-x86_64-minimalgui-labwc.iso", SPARKY_LABWC_SUM)},
             flavor="rolling-minimalgui-labwc", newest="2026.12",
             filename="sparkylinux-2026.12-x86_64-minimalgui-labwc.iso", newest_urls=(SPARKY_ROLLING,),
             extra={"sha256": SPARKY_LABWC_SUM,
                    "newer": ({SPARKY_ROLLING: _links(*SPARKY_ROLLING_LINKS, f"{_IA}-testing/sparkylinux-2027.03-x86_64-minimalgui-labwc.iso")}, "2027.03")}),
    ],
    "tails": [
        Case(pages={TAILS: TAILS_PAGE, TAILS_LATEST: _tails_latest("7.14")},
             flavor="standard", newest="7.14",
             filename="tails-amd64-7.14.iso", newest_urls=(TAILS,),
             extra={"newer": ({TAILS: _tails("7.9", "7.14", "7.10", "7.15")}, "7.15"),
                    "pre_only": ({TAILS: _tails("7.13", extra=(
                        f"{_T}/alpha/tails-amd64-8.0~rc1/tails-amd64-8.0~rc1.iso",))}, "7.13")}),
    ],
    "fydeos": [
        Case(pages={FYDEOS: FYDEOS_PAGE}, flavor="iris", newest="23.0-SP1",
             filename="FydeOS_for_PC_iris_v23.0-SP1-io.img", newest_urls=(FYDEOS,),
             extra={"sha256": FYDEOS_SHA,
                    "newer": ({FYDEOS: _links(*FYDEOS_LINKS, f"{_F}/v23.1/FydeOS_for_PC_iris_v23.1-io.bin.zip")}, "23.1"),
                    "pre_only": ({FYDEOS: _links(
                        f"{_F}/v23.0/FydeOS_for_PC_iris_v23.0-io.bin.zip",
                        f"{_F}/v24.0-beta/FydeOS_for_PC_iris_v24.0-beta-io.bin.zip")}, "23.0")}),
        *(_surface_case(flavor) for flavor in SURFACE),
    ],
    "hackeros": [
        Case(pages={HACKEROS_GAMING: _rss(*HACKEROS_GAMING_PATHS)},
             flavor="gaming", newest="4.10", filename="HackerOS-V4.10-Gaming.iso",
             newest_urls=(HACKEROS_GAMING,),
             extra={"newer": ({HACKEROS_GAMING: _rss(*HACKEROS_GAMING_PATHS, "/GAMING/HackerOS-v5.0-Gaming.iso")}, "5.0")}),
        Case(pages={HACKEROS_OFFICIAL: _rss(*HACKEROS_OFFICIAL_PATHS)},
             flavor="official", newest="5.0", filename="HackerOS-V5.0.iso",
             newest_urls=(HACKEROS_OFFICIAL,)),
        Case(pages={HACKEROS_GNOME: _rss(*HACKEROS_GNOME_PATHS)},
             flavor="gnome", newest="10.0", filename="HackerOS-V10.0-Gnome.iso",
             newest_urls=(HACKEROS_GNOME,),
             extra={"newer": ({HACKEROS_GNOME: _rss(*HACKEROS_GNOME_PATHS, "/OFFICIAL/GNOME/HackerOS-V10.5-Gnome.iso")}, "10.5")}),
        Case(pages={HACKEROS_XFCE: _rss(*HACKEROS_XFCE_PATHS)},
             flavor="xfce", newest="10.0", filename="HackerOS-V10.0-Xfce.iso",
             newest_urls=(HACKEROS_XFCE,),
             extra={"newer": ({HACKEROS_XFCE: _rss(*HACKEROS_XFCE_PATHS, "/OFFICIAL/XFCE/HackerOS-V10.5-Xfce.iso")}, "10.5")}),
        Case(pages={HACKEROS_NVIDIA: _rss(*HACKEROS_NVIDIA_PATHS)},
             flavor="nvidia", newest="4.10", filename="HackerOS-V4.10-NVIDIA.iso",
             newest_urls=(HACKEROS_NVIDIA,),
             extra={"newer": ({HACKEROS_NVIDIA: _rss(*HACKEROS_NVIDIA_PATHS, "/NVIDIA/HackerOS-V5.1-NVIDIA.iso")}, "5.1")}),
    ],
    "almalinux": [
        Case(pages={ALMA: ALMA_ROOT_PAGE, ALMA_10: _links(*ALMA_10_LINKS), ALMA_10 + "CHECKSUM": ALMA_10_SUMS,
                    ALMA_9: ALMA_9_PAGE},
             flavor="minimal", newest="10.10", filename="AlmaLinux-10.10-x86_64-minimal.iso",
             newest_urls=(ALMA, ALMA_10),
             extra={"sha256": ALMA_10_SUM,
                    "newer": ({ALMA_10: _links(*ALMA_10_LINKS, "AlmaLinux-10.11-x86_64-minimal.iso")}, "10.11")}),
        *[Case(pages=ALMA_LIVE_PAGES, flavor=f"live-{d.lower()}", newest="10.10",
               filename=f"AlmaLinux-10.10-x86_64-Live-{d}.iso", newest_urls=(ALMA, ALMA_LIVE),
               extra={"sha256": h,
                      "newer": ({ALMA_LIVE: _links(*ALMA_LIVE_LINKS, f"AlmaLinux-10.11-x86_64-Live-{d}.iso")},
                                "10.11")})
          for d, h in (("GNOME", ALMA_GNOME_SUM), ("KDE", ALMA_KDE_SUM))],
        *[Case(pages=ALMA_V2_PAGES, flavor=f"{f}-v2", newest="10.10",
               filename=f"AlmaLinux-10.10-x86_64_v2-{f}.iso", newest_urls=(ALMA, ALMA_V2),
               extra={"sha256": h * 32,
                      "newer": ({ALMA_V2: _links(*ALMA_V2_LINKS, f"AlmaLinux-10.11-x86_64_v2-{f}.iso")}, "10.11")})
          for f, h in (("dvd", "d4"), ("minimal", "e5"), ("boot", "f6"))],
    ],
}

EXEMPT = {}

RECIPES = {cls.key: cls for cls in (
    ArtixRecipe, ArtixOtherInitRecipe, SparkyRecipe, SparkyRollingRecipe, TailsRecipe, FydeOSRecipe,
    HackerOSRecipe, AlmaLinuxRecipe)}


def _cases():
    for key, cases in CASES.items():
        for i, case in enumerate(cases if isinstance(cases, list) else [cases]):
            yield pytest.param(key, case, id=f"{key}-{case.flavor}-{i}")


@pytest.mark.parametrize("key,case", list(_cases()))
def test_reports_the_newest_release_in_any_page_order(monkeypatch, key, case):
    assert_newest(monkeypatch, RECIPES[key], case)


@pytest.mark.parametrize("key,case", list(_cases()))
def test_refuses_rather_than_falling_back(monkeypatch, key, case):
    assert_no_fallback(monkeypatch, RECIPES[key], case)


@pytest.mark.parametrize("key,case", [p for p in _cases() if p.values[1].extra.get("newer")])
def test_a_newer_release_is_reported_once_it_appears(monkeypatch, key, case):
    patch, version = case.extra["newer"]
    recipe, _ = use(monkeypatch, RECIPES[key](), {**case.pages, **patch})
    assert recipe.fetch_download_info(case.flavor).version == version


@pytest.mark.parametrize("key,case", [p for p in _cases() if p.values[1].extra.get("pre_only")])
def test_a_pre_release_alone_above_the_final_is_not_taken(monkeypatch, key, case):
    patch, version = case.extra["pre_only"]
    recipe, _ = use(monkeypatch, RECIPES[key](), {**case.pages, **patch})
    assert recipe.fetch_download_info(case.flavor).version == version


@pytest.mark.parametrize("key,case", [p for p in _cases() if p.values[1].extra.get("sha256")])
def test_the_published_checksum_comes_with_it(monkeypatch, key, case):
    recipe, _ = use(monkeypatch, RECIPES[key](), case.pages)
    assert recipe.fetch_download_info(case.flavor).sha256 == case.extra["sha256"]


@pytest.mark.parametrize("key,case", [p for p in _cases() if p.values[1].filename
                                      and not p.values[1].filename.endswith(".zip")])
def test_iso_identity_reads_the_filename_back(key, case):
    if RECIPES[key].NEEDS and "member" not in common.DownloadInfo.__dataclass_fields__:
        pytest.skip("this VEIM is not shown it")
    found = identify(case.filename)
    assert found is not None, case.filename
    assert (found.key, found.flavor_id, found.version) == (key, case.flavor, case.newest)


@pytest.mark.parametrize("key", ARTIX_EDITIONS)
def test_every_artix_edition_has_a_case(key):
    assert ARTIX_EDITIONS[key] == tuple(f.id for f in RECIPES[key].FLAVORS)


@pytest.fixture(autouse=True)
def as_a_veim_that_unpacks(monkeypatch):
    """FydeOS is hidden from any other."""
    monkeypatch.setattr(common, "can", lambda feature: True)


def test_fydeos_is_unpacked_and_named_as_what_ventoy_lists(monkeypatch):
    recipe, _ = use(monkeypatch, FydeOSRecipe(), {FYDEOS: FYDEOS_PAGE})
    info = recipe.fetch_download_info("iris")
    assert (info.archive, info.filename) == ("zip", "FydeOS_for_PC_iris_v23.0-SP1-io.img")
    assert info.url.endswith("_v23.0-SP1-io.bin.zip")
    if "member" in common.DownloadInfo.__dataclass_fields__:
        assert re.fullmatch(info.member, "FydeOS_for_PC_iris_v23.0-SP1-io.bin")
        assert not re.fullmatch(info.member, "readme.txt")


# ------------------------------------------------------------- refusals

def test_fydeos_refuses_a_page_that_links_only_an_unversioned_image(monkeypatch):
    """It used to report "Latest", a label no later check can compare."""
    recipe, _ = use(monkeypatch, FydeOSRecipe(), {FYDEOS: _links(f"{_F}/latest/FydeOS_for_PC_iris.zip")})
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("iris")


def test_every_fydeos_surface_edition_has_a_case():
    assert {f.id for f in FydeOSRecipe().get_flavors() if f.id.startswith("surface-")} == set(SURFACE)


def test_fydeos_never_checks_an_image_against_another_files_hash(monkeypatch):
    """The page's hash is of the 23.0 build while it links 23.0-SP1 too."""
    page = _fydeos(*FYDEOS_LINKS, shown="FydeOS_for_PC_iris_v23.0-io.bin.zip")
    recipe, _ = use(monkeypatch, FydeOSRecipe(), {FYDEOS: page})
    info = recipe.fetch_download_info("iris")
    assert (info.version, info.sha256) == ("23.0-SP1", "")


def test_hackeros_refuses_an_image_whose_name_it_cannot_read(monkeypatch):
    """A renamed newer build skipped would leave 4.10 reported as current."""
    feed = _rss(*HACKEROS_GAMING_PATHS, "/GAMING/HackerOS-V5.0-Gaming-Edition.iso")
    recipe, _ = use(monkeypatch, HackerOSRecipe(), {HACKEROS_GAMING: feed})
    with pytest.raises(ScrapeError) as err:
        recipe.fetch_download_info("gaming")
    assert "Gaming-Edition" in err.value.reason


@pytest.mark.parametrize("flavor,version", [
    ("official", "5.1"), ("lts", "5.0"), ("cybersecurity", "4.9"), ("gaming", "4.7"),
    ("gnome", "5.0"), ("xfce", "5.0"), ("nvidia", "5.1")])
def test_hackeros_editions_keep_their_own_schedules(monkeypatch, flavor, version):
    """Gaming ships with x.3 and x.7, GNOME and Xfce with x.0 and x.5, and
    Cybersecurity follows Debian Stable: each edition's newest build is its
    current one, not a lapsed release, and its next build is offered as an
    update when it lands."""
    recipe, session = use(monkeypatch, HackerOSRecipe(), HACKEROS_TODAY)
    assert recipe.fetch_download_info(flavor).version == version
    assert not session.missing


def test_hackeros_downloads_a_side_edition_from_its_own_folder(monkeypatch):
    recipe, _ = use(monkeypatch, HackerOSRecipe(), HACKEROS_TODAY)
    info = recipe.fetch_download_info("gnome")
    assert info.url == "https://downloads.sourceforge.net/project/hackeros/OFFICIAL/GNOME/HackerOS-V5.0-Gnome.iso"


@pytest.mark.parametrize("key,url,flavor", [
    ("tails", TAILS, "standard"), ("fydeos", FYDEOS, "iris"), ("artix", ARTIX, "plasma-openrc"),
    ("artix_other_init", ARTIX, "base-runit")])
def test_a_refused_page_is_named_not_called_empty(monkeypatch, key, url, flavor):
    recipe, _ = use(monkeypatch, RECIPES[key](), {url: Resp("Just a moment...", 403)})
    with pytest.raises(ScrapeError) as err:
        recipe.fetch_download_info(flavor)
    assert "403" in err.value.reason


def test_tails_supplies_the_hash_published_for_that_very_image(monkeypatch):
    recipe, _ = use(monkeypatch, TailsRecipe(), {TAILS: TAILS_PAGE, TAILS_LATEST: _tails_latest("7.14")})
    assert recipe.fetch_download_info("standard").sha256 == TAILS_SHA


def test_tails_never_checks_an_image_against_another_releases_hash(monkeypatch):
    """latest.json already on 7.15 while the page still links 7.14: no hash,
    rather than one that would fail the good 7.14 download."""
    recipe, _ = use(monkeypatch, TailsRecipe(), {TAILS: TAILS_PAGE, TAILS_LATEST: _tails_latest("7.15")})
    info = recipe.fetch_download_info("standard")
    assert (info.version, info.sha256) == ("7.14", "")


@pytest.mark.parametrize("failure", [TimeoutError("timed out"), Resp("", 503), Resp("not json")])
def test_tails_without_its_latest_json_still_resolves(monkeypatch, failure):
    recipe, _ = use(monkeypatch, TailsRecipe(), {TAILS: TAILS_PAGE, TAILS_LATEST: failure})
    info = recipe.fetch_download_info("standard")
    assert (info.version, info.sha256) == ("7.14", "")
