"""Freshness Cases for Fedora's four entries, Arch, and the Arch-based rolling
releases (Manjaro, EndeavourOS, Omarchy).

Fedora's index keeps every release until it is end of life, so an image the
current release dropped would still be found one release down. Arch's index
summarises itself in a field that can lag its own list. Manjaro files other
editions' images in an edition's folder. EndeavourOS has named its images
four different ways. Each Case below carries the shape that would mislead.
"""
import json

import pytest

from veim_definitions.iso_identity import identify
from veim_definitions.common import ScrapeError
from veim_definitions.recipes.arch import ArchRecipe
from veim_definitions.recipes.fedora import (COREOS_STREAM, IOT_TREE, RELEASES_INDEX, FedoraAtomicRecipe,
                                FedoraLabsRecipe, FedoraRecipe, FedoraSpinsRecipe)
from veim_definitions.recipes.rolling import EndeavourRecipe, ManjaroRecipe, OmarchyRecipe
from tests.freshness import Case, Resp, assert_newest, assert_no_fallback, use


# ------------------------------------------------------------------ Fedora

def _fe(version, subvariant, fname, arch="x86_64"):
    return {"version": version, "arch": arch, "variant": subvariant, "subvariant": subvariant,
            "link": f"https://download.fedoraproject.org/pub/fedora/linux/releases/{version}/{fname}",
            "sha256": f"{version}{subvariant}".ljust(64, "0")[:64]}


def _fedora_images(version, tag):
    """One release's worth of the images the Cases ask for; `tag` is how its
    filenames spell the release ("44-1.7", "45_Beta-1.3")."""
    return [
        _fe(version, "Server", f"Fedora-Server-dvd-x86_64-{tag}.iso"),
        _fe(version, "Server", f"Fedora-Server-netinst-x86_64-{tag}.iso"),
        _fe(version, "Silverblue", f"Fedora-Silverblue-ostree-x86_64-{tag}.iso"),
        _fe(version, "Mate", f"Fedora-MATE_Compiz-Live-{tag}.x86_64.iso"),
        _fe(version, "Python_Classroom", f"Fedora-Python-Classroom-Live-{tag}.x86_64.iso"),
    ]


FEDORA_ENTRIES = (
    _fedora_images("43", "43-1.6")
    + _fedora_images("44", "44-1.7")
    + [_fe("44", "Server", "Fedora-Server-dvd-aarch64-44-1.7.iso", arch="aarch64")]
    # A release text order puts above 44.
    + _fedora_images("9", "9-1.1")
    # Pre-releases above it: the index lists the branched Beta and Rawhide.
    + _fedora_images("45 Beta", "45_Beta-1.3")
    + _fedora_images("Rawhide", "Rawhide-20261006.n.0")
    # Sway Atomic was Sericea until 44; the index keeps both names.
    + [_fe("9", "Sericea", "Fedora-Sericea-ostree-x86_64-9-1.1.iso"),
       _fe("43", "Sericea", "Fedora-Sericea-ostree-x86_64-43-1.6.iso"),
       _fe("44", "Sericea", "Fedora-Sericea-ostree-x86_64-44-1.7.iso"),
       _fe("45", "Sway-Atomic", "Fedora-SwayAtomic-Installer-45-1.4.x86_64.iso"),
       _fe("46 Beta", "Sway-Atomic", "Fedora-SwayAtomic-Installer-46_Beta-1.2.x86_64.iso"),
       _fe("Rawhide", "Sway-Atomic", "Fedora-SwayAtomic-Installer-Rawhide-20261101.n.0.x86_64.iso")]
)
FEDORA_INDEX = json.dumps(FEDORA_ENTRIES)


def _fedora_case(flavor, newest, filename):
    return Case(pages={RELEASES_INDEX: FEDORA_INDEX}, flavor=flavor, newest=newest,
                filename=filename, newest_urls=(RELEASES_INDEX,))



# ------------------------------------------------------------------ Arch

ARCH_INDEX = "https://archlinux.org/releng/releases/json/"


def _arch_release(version, available=True):
    return {"version": version, "available": available,
            "iso_url": f"/iso/{version}/archlinux-{version}-x86_64.iso",
            "sha256_sum": version.replace(".", "").ljust(64, "a")}


def _arch_index(*releases, latest="2026.10.01"):
    data = {"version": 1, "releases": list(releases)}
    if latest is not None:
        data["latest_version"] = latest
    return json.dumps(data)


# Arch versions are zero-padded dates, so text and number order agree, and it
# publishes no pre-release images: neither trap applies.
ARCH_RELEASES = (_arch_release("2026.08.01"), _arch_release("2026.10.01"),
                 _arch_release("2026.09.01"), _arch_release("2026.07.01", available=False))

# The iPXE image is one file under a name that never changes, and it fetches
# the newest release at boot: there is no listing, so nothing to order and no
# older build or pre-release to pass over. Its Last-Modified is its version;
# the Case proves that is what is reported, and that a HEAD which fails or
# carries no date is refused rather than answered with a guess.
ARCH_IPXE = ArchRecipe.IPXE_EFI
ARCH_IPXE_PAGES = {ARCH_IPXE: Resp(headers={"Last-Modified": "Sat, 24 Jul 2021 15:13:23 GMT"})}


# ------------------------------------------------------------------ Manjaro

def _sf(edition):
    return f"https://sourceforge.net/projects/manjarolinux/files/{edition}/"


SF = _sf("kde")


def _sf_folders(*names, edition="kde"):
    return "<table>" + "".join(
        f'<tr><th><a href="/projects/manjarolinux/files/{edition}/{n}/">{n}</a></th>'
        f'<td><a href="/projects/manjarolinux/files/{edition}/{n}/stats/timeline">stats</a></td></tr>'
        for n in names) + "</table>"


def _sf_files(folder, *names, edition="kde"):
    return "<table>" + "".join(
        f'<tr><th><a href="https://sourceforge.net/projects/manjarolinux/files/{edition}/{folder}/{n}/download">'
        f'{n}</a></th></tr>' for n in names) + "</table>"


def _manjaro_images(version, built, edition="kde", kernel="linux618"):
    """(full, minimal) image names of an edition's release on one kernel."""
    return (f"manjaro-{edition}-{version}-{built}-{kernel}.iso",
            f"manjaro-{edition}-{version}-minimal-{built}-{kernel}.iso")


def _manjaro_folder(version, built, edition="kde", kernels=("linux618", "linux73")):
    # Every image, full and minimal, in two kernel builds, as 27.0 has them:
    # LTS 6.18 and 7.3, which sort the other way as numbers.
    names = []
    for kernel in kernels:
        for image in _manjaro_images(version, built, edition, kernel):
            names += [image + ".sig", image + ".sha256", image, image + ".pkgs"]
    # Filed under this edition, but another's, on an older kernel still.
    other = "gnome" if edition == "kde" else "kde"
    return _sf_files(version, *names, *_manjaro_images(version, built, other, "linux612"), edition=edition)


def _manjaro_sum(name, edition="kde", sha="e" * 64):
    version = name.split("-")[2]
    url = f"https://downloads.sourceforge.net/project/manjarolinux/{edition}/{version}/{name}.sha256"
    return {url: f"{sha}  {name}\n"}


MANJARO_SUM = ("https://downloads.sourceforge.net/project/manjarolinux/kde/26.1.10/"
               "manjaro-kde-26.1.10-261020-linux618.iso.sha256")


def _manjaro_pages(edition):
    full, minimal = _manjaro_images("26.1.10", "261020", edition)
    return {
        # 26.1.10 against 26.1.9 is the text-order trap; 26.2.0-rc1 and -pre are
        # the pre-releases above it.
        _sf(edition): _sf_folders("26.1.9", "26.2.0-rc1", "26.1.10", "26.2.0-pre", "26.1.2", "25.0.10",
                                  edition=edition),
        _sf(edition) + "26.1.10/": _manjaro_folder("26.1.10", "261020", edition),
        _sf(edition) + "26.1.9/": _manjaro_folder("26.1.9", "260930", edition),
        **_manjaro_sum(full, edition),
        **_manjaro_sum(minimal, edition, sha="a" * 64),
    }


MANJARO_PAGES = _manjaro_pages("kde")


def _manjaro_case(flavor, edition, minimal):
    full, small = _manjaro_images("26.1.10", "261020", edition)
    return Case(pages=_manjaro_pages(edition), flavor=flavor, newest="26.1.10",
                filename=small if minimal else full,
                newest_urls=(_sf(edition), _sf(edition) + "26.1.10/"))


# ------------------------------------------------------------------ EndeavourOS

EOS = "https://mirror.alpix.eu/endeavouros/iso/"


def _autoindex(*names):
    return "<html><body><pre>" + "".join(
        f'<a href="{n}">{n}</a>    01-Jan-2026 00:00    1\n' for n in names) + "</pre></body></html>"


# The names as the mirror has them, in its (alphabetical) order, which puts
# the lower-case 2021 image last and the newest in the middle. EndeavourOS
# publishes no pre-releases or aliases there.
EOS_NAMES = (
    "EndeavourOS_Apollo_22_1.iso", "EndeavourOS_Cassini_Nova-03-2023.iso",
    "EndeavourOS_Cassini_Nova-03-2023_R1.iso", "EndeavourOS_Galileo-Neo-2024.01.25.iso",
    "EndeavourOS_Titan-2026.03.06.iso", "EndeavourOS_Titan-Nova-2026.08.15.iso",
    "EndeavourOS_Titan-Nova-2026.08.15.iso.sha512sum", "EndeavourOS_Titan-Nova-2026.08.15.iso.sig",
    "Endeavouros-Galileo-11-2023.iso", "Endeavouros_Cassini_Nova-03-2023_R3.iso",
    "endeavouros-2021.08.27-x86_64.iso",
)


# ------------------------------------------------------------------ Fedora IoT

# IoT, from its tree on the mirror. Pre-releases are kept in test/, branched/
# and rawhide/; 46_Beta/ stands for one numbered above the newest release.
# 9/ against 45/ is the text-order trap, and a release is rebuilt within its
# folder: compose 20261031.10 against 20261031.9 is the same trap again.
IOT_45 = IOT_TREE + "45/IoT/x86_64/iso/"
IOT_44 = IOT_TREE + "44/IoT/x86_64/iso/"


def _iot_folder(version, *composes):
    names = []
    for c in composes:
        names += [f"Fedora-IoT-{version}-x86_64-{c}-CHECKSUM", f"Fedora-IoT-ostree-{version}-{c}.x86_64.iso",
                  f"Fedora-IoT-provisioner-{version}-{c}.x86_64.iso"]
    return _autoindex(*names)


def _iot_sums(version, compose, sha, provisioner_sha):
    """One compose's CHECKSUM, listing both of its images."""
    lines = ["-----BEGIN PGP SIGNED MESSAGE-----\n\n"]
    for kind, s in (("ostree", sha), ("provisioner", provisioner_sha)):
        name = f"Fedora-IoT-{kind}-{version}-{compose}.x86_64.iso"
        lines.append(f"# {name}: 1 bytes\nSHA256 ({name}) = {s}\n")
    return "".join(lines)


# One release, named by the project itself: no list to order, and no older one
# to fall back on. The other architectures' images are in the same file.
COREOS = {"stream": "stable", "architectures": {
    arch: {"artifacts": {"metal": {"release": "45.20261201.3.2", "formats": {
        kind: {"disk": {"location": "https://builds.coreos.fedoraproject.org/prod/streams/stable/builds/"
                                    f"45.20261201.3.2/{arch}/fedora-coreos-45.20261201.3.2-{name}",
                        "sha256": sha * 64}}
        for kind, name, sha in (("raw.xz", f"metal.{arch}.raw.xz", "a"), ("iso", f"live-iso.{arch}.iso", "b"))}}}}
    for arch in ("ppc64le", "x86_64", "s390x")}}

IOT_PAGES = {
    IOT_TREE: _autoindex("43/", "45/", "44/", "46_Beta/", "9/", "branched/", "rawhide/", "test/"),
    IOT_45: _iot_folder("45", "20261009.0", "20261031.10", "20261031.9"),
    IOT_45 + "Fedora-IoT-45-x86_64-20261031.10-CHECKSUM": _iot_sums("45", "20261031.10", "f" * 64, "e" * 64),
    IOT_44: _iot_folder("44", "20260427.0"),
    IOT_44 + "Fedora-IoT-44-x86_64-20260427.0-CHECKSUM": _iot_sums("44", "20260427.0", "4" * 64, "3" * 64),
}


# ------------------------------------------------------------------ Omarchy

OMARCHY = "https://omarchy.org/"
OMARCHY_SUM = "https://iso.omarchy.org/omarchy-4.0.10-x86.iso.sha256"
OMARCHY_PAGE = "<html><body>" + "".join(
    f'<a href="https://iso.omarchy.org/{n}">{n}</a>'
    # 4.0.10 against 4.0.9 is the text-order trap; the rc is not a release and
    # the aarch64 build is not offered. 4.0.9 keeps the name used before 4.5.
    for n in ("omarchy-4.0.9.iso", "omarchy-4.0.10-x86.iso", "omarchy-4.0.10-x86.iso.sha256",
              "omarchy-4.0.11-aarch64.iso", "omarchy-4.1.0-rc1-x86.iso",
              "omarchy-3.2.0-x86.iso")) + "</body></html>"


CASES = {
    "fedora": [
        _fedora_case("server-netinst", "44", "Fedora-Server-netinst-x86_64-44-1.7.iso"),
        Case(pages={COREOS_STREAM: json.dumps(COREOS)}, flavor="coreos", newest="45.20261201.3.2",
             filename="fedora-coreos-45.20261201.3.2-live-iso.x86_64.iso", newest_urls=(COREOS_STREAM,),
             extra={"sha256": "b" * 64}),
        Case(pages=IOT_PAGES, flavor="iot", newest="45 (20261031.10)",
             filename="Fedora-IoT-ostree-45-20261031.10.x86_64.iso", newest_urls=(IOT_TREE, IOT_45)),
        Case(pages=IOT_PAGES, flavor="iot-provisioner", newest="45 (20261031.10)",
             filename="Fedora-IoT-provisioner-45-20261031.10.x86_64.iso", newest_urls=(IOT_TREE, IOT_45)),
    ],
    "fedora_atomic": [
        _fedora_case("silverblue", "44", "Fedora-Silverblue-ostree-x86_64-44-1.7.iso"),
        _fedora_case("sway-atomic", "45", "Fedora-SwayAtomic-Installer-45-1.4.x86_64.iso"),
    ],
    "fedora_spins": _fedora_case("mate", "44", "Fedora-MATE_Compiz-Live-44-1.7.x86_64.iso"),
    "fedora_labs": _fedora_case("python-classroom", "44", "Fedora-Python-Classroom-Live-44-1.7.x86_64.iso"),
    "arch": [
        Case(pages={ARCH_INDEX: _arch_index(*ARCH_RELEASES)}, flavor="standard",
             newest="2026.10.01", filename="archlinux-2026.10.01-x86_64.iso",
             newest_urls=(ARCH_INDEX,)),
        Case(pages=ARCH_IPXE_PAGES, flavor="ipxe-efi", newest="2021.07.24",
             filename="ipxe-arch-2021.07.24.efi", newest_urls=(ARCH_IPXE,)),
    ],
    "manjaro": [
        _manjaro_case("plasma", "kde", minimal=False),
        _manjaro_case("gnome", "gnome", minimal=False),
        _manjaro_case("xfce", "xfce", minimal=False),
        _manjaro_case("plasma-minimal", "kde", minimal=True),
        _manjaro_case("gnome-minimal", "gnome", minimal=True),
        _manjaro_case("xfce-minimal", "xfce", minimal=True),
    ],
    "endeavour": Case(pages={EOS: _autoindex(*EOS_NAMES)}, flavor="standard", newest="2026.08.15",
                      filename="EndeavourOS_Titan-Nova-2026.08.15.iso", newest_urls=(EOS,)),
    "omarchy": Case(pages={OMARCHY: OMARCHY_PAGE, OMARCHY_SUM: "d" * 64 + "  omarchy-4.0.10-x86.iso\n"},
                    flavor="standard", newest="4.0.10", filename="omarchy-4.0.10-x86.iso",
                    newest_urls=(OMARCHY,)),
}
EXEMPT = {}

RECIPES = {cls.key: cls for cls in (FedoraRecipe, FedoraAtomicRecipe, FedoraSpinsRecipe,
                                    FedoraLabsRecipe, ArchRecipe, ManjaroRecipe,
                                    EndeavourRecipe, OmarchyRecipe)}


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


@pytest.mark.parametrize("key,case", [p for p in _cases() if p.values[1].filename])
def test_iso_identity_reads_the_filename_back(key, case):
    found = identify(case.filename)
    assert found is not None, f"{case.filename} is not recognised"
    assert (found.key, found.flavor_id, found.version) == (key, case.flavor, case.newest)


def _fetch(monkeypatch, cls, pages, flavor):
    return use(monkeypatch, cls(), pages)[0].fetch_download_info(flavor)


# ------------------------------------------------------------------ Fedora

FEDORA_45 = {"server-netinst": (FedoraRecipe, "45"),
             "silverblue": (FedoraAtomicRecipe, "45"), "mate": (FedoraSpinsRecipe, "45"),
             "python-classroom": (FedoraLabsRecipe, "45")}


@pytest.mark.parametrize("flavor", FEDORA_45)
def test_fedora_newer_release_appears(monkeypatch, flavor):
    cls, newest = FEDORA_45[flavor]
    index = FEDORA_ENTRIES + _fedora_images("45", "45-1.5")
    assert _fetch(monkeypatch, cls, {RELEASES_INDEX: json.dumps(index)}, flavor).version == newest


@pytest.mark.parametrize("flavor,sha256", [("iot", "6" * 64), ("iot-provisioner", "5" * 64)])
def test_fedora_iot_newer_release_appears(monkeypatch, flavor, sha256):
    iot_46 = IOT_TREE + "46/IoT/x86_64/iso/"
    pages = {**IOT_PAGES, IOT_TREE: _autoindex("43/", "46/", "45/", "44/", "9/", "test/"),
             iot_46: _iot_folder("46", "20270420.0"),
             iot_46 + "Fedora-IoT-46-x86_64-20270420.0-CHECKSUM": _iot_sums("46", "20270420.0",
                                                                            "6" * 64, "5" * 64)}
    info = _fetch(monkeypatch, FedoraRecipe, pages, flavor)
    assert (info.version, info.sha256) == ("46 (20270420.0)", sha256)
    assert info.url == "https://download.fedoraproject.org/pub/alt/iot/46/IoT/x86_64/iso/" + info.filename


@pytest.mark.parametrize("flavor", ["iot", "iot-provisioner"])
def test_fedora_iot_newest_folder_without_an_image_is_refused(monkeypatch, flavor):
    """Not answered with 45: the newest release's image is missing, not older."""
    iot_46 = IOT_TREE + "46/IoT/x86_64/iso/"
    pages = {**IOT_PAGES, IOT_TREE: _autoindex("45/", "46/"), iot_46: _autoindex()}
    with pytest.raises(ScrapeError):
        _fetch(monkeypatch, FedoraRecipe, pages, flavor)


def test_fedora_beta_alone_above_is_not_a_release(monkeypatch):
    index = _fedora_images("44", "44-1.7") + _fedora_images("45 Beta", "45_Beta-1.3")
    assert _fetch(monkeypatch, FedoraRecipe, {RELEASES_INDEX: json.dumps(index)}, "server").version == "44"


def test_fedora_image_the_newest_release_has_not_rebuilt_stays_current(monkeypatch):
    """Sway Atomic was left out of 45 Beta while Fedora still ships it: its 44
    image is its current one, and a 45 build is offered as an update when it
    lands. One retired for good goes when 44 leaves the index at end of life."""
    index = json.dumps([
        _fe("44", "Sericea", "Fedora-Sericea-ostree-x86_64-44-1.7.iso"),
        _fe("44", "Silverblue", "Fedora-Silverblue-ostree-x86_64-44-1.7.iso"),
        _fe("45", "Silverblue", "Fedora-Silverblue-Installer-45-1.5.x86_64.iso"),
    ])
    pages = {RELEASES_INDEX: index}
    assert _fetch(monkeypatch, FedoraAtomicRecipe, pages, "silverblue").version == "45"
    assert _fetch(monkeypatch, FedoraAtomicRecipe, pages, "sway-atomic").version == "44"


# ------------------------------------------------------------------ Arch

def test_arch_newer_release_appears(monkeypatch):
    pages = {ARCH_INDEX: _arch_index(*ARCH_RELEASES, _arch_release("2026.11.01"), latest="2026.11.01")}
    info = _fetch(monkeypatch, ArchRecipe, pages, "standard")
    assert (info.version, info.filename) == ("2026.11.01", "archlinux-2026.11.01-x86_64.iso")
    assert info.sha256 == "20261101".ljust(64, "a")


@pytest.mark.parametrize("latest", [None, "2026.09.01"], ids=["missing", "lagging"])
def test_arch_reads_the_list_not_its_summary(monkeypatch, latest):
    """Without latest_version the old code reported the schema "version": 1."""
    pages = {ARCH_INDEX: _arch_index(*ARCH_RELEASES, latest=latest)}
    assert _fetch(monkeypatch, ArchRecipe, pages, "standard").version == "2026.10.01"


def test_arch_withdrawn_release_is_not_offered(monkeypatch):
    pages = {ARCH_INDEX: _arch_index(*ARCH_RELEASES, _arch_release("2026.11.01", available=False))}
    assert _fetch(monkeypatch, ArchRecipe, pages, "standard").version == "2026.10.01"


def test_arch_ipxe_rebuilt_image_is_a_newer_version(monkeypatch):
    pages = {ARCH_IPXE: Resp(headers={"Last-Modified": "Mon, 02 Nov 2026 09:00:00 GMT"})}
    info = _fetch(monkeypatch, ArchRecipe, pages, "ipxe-efi")
    assert (info.version, info.filename, info.url) == ("2026.11.02", "ipxe-arch-2026.11.02.efi", ARCH_IPXE)
    assert info.sha256 == ""            # Arch signs it, but publishes no SHA-256


def test_arch_ipxe_without_a_date_is_refused(monkeypatch):
    with pytest.raises(ScrapeError):
        _fetch(monkeypatch, ArchRecipe, {ARCH_IPXE: Resp()}, "ipxe-efi")


# ------------------------------------------------------------------ Manjaro

def test_manjaro_newer_release_appears(monkeypatch):
    pages = {**MANJARO_PAGES,
             SF: _sf_folders("26.1.9", "26.1.11", "26.1.10"),
             SF + "26.1.11/": _manjaro_folder("26.1.11", "261101"),
             MANJARO_SUM.replace("26.1.10-261020", "26.1.11-261101").replace("/26.1.10/", "/26.1.11/"): ""}
    assert _fetch(monkeypatch, ManjaroRecipe, pages, "plasma").version == "26.1.11"


def test_manjaro_prerelease_alone_above_is_not_a_release(monkeypatch):
    pages = {**MANJARO_PAGES, SF: _sf_folders("26.2.0-rc1", "26.1.10", "26.2.0-pre")}
    assert _fetch(monkeypatch, ManjaroRecipe, pages, "plasma").version == "26.1.10"


def test_manjaro_carries_the_published_checksum(monkeypatch):
    assert _fetch(monkeypatch, ManjaroRecipe, MANJARO_PAGES, "plasma").sha256 == "e" * 64


def test_manjaro_takes_the_lts_kernel_build_of_two(monkeypatch):
    info = _fetch(monkeypatch, ManjaroRecipe, MANJARO_PAGES, "plasma")
    assert info.filename == "manjaro-kde-26.1.10-261020-linux618.iso"


def test_manjaro_takes_the_only_kernel_build(monkeypatch):
    pages = {**MANJARO_PAGES, SF + "26.1.10/": _manjaro_folder("26.1.10", "261020", kernels=("linux73",)),
             MANJARO_SUM.replace("linux618", "linux73"): ""}
    assert _fetch(monkeypatch, ManjaroRecipe, pages, "plasma").filename == "manjaro-kde-26.1.10-261020-linux73.iso"


def test_manjaro_refuses_another_editions_image_filed_in_its_folder(monkeypatch):
    pages = {**MANJARO_PAGES, SF + "26.1.10/": _sf_files(
        "26.1.10", "manjaro-gnome-26.1.10-261020-linux71.iso",
        "manjaro-kde-26.1.10-minimal-261020-linux618.iso")}
    with pytest.raises(ScrapeError):
        _fetch(monkeypatch, ManjaroRecipe, pages, "plasma")



def test_manjaro_minimal_carries_its_own_checksum(monkeypatch):
    assert _fetch(monkeypatch, ManjaroRecipe, MANJARO_PAGES, "plasma-minimal").sha256 == "a" * 64


def test_manjaro_minimal_refuses_the_full_image_and_another_editions(monkeypatch):
    pages = {**MANJARO_PAGES, SF + "26.1.10/": _sf_files(
        "26.1.10", "manjaro-kde-26.1.10-261020-linux618.iso",
        "manjaro-gnome-26.1.10-minimal-261020-linux618.iso")}
    with pytest.raises(ScrapeError):
        _fetch(monkeypatch, ManjaroRecipe, pages, "plasma-minimal")

# ------------------------------------------------------------------ EndeavourOS

def test_endeavour_newer_release_appears(monkeypatch):
    pages = {EOS: _autoindex(*EOS_NAMES, "EndeavourOS_Vega-2026.11.02.iso")}
    assert _fetch(monkeypatch, EndeavourRecipe, pages, "standard").version == "2026.11.02"


def test_endeavour_respin_is_newer_than_the_image_it_replaces(monkeypatch):
    pages = {EOS: _autoindex("EndeavourOS_Titan-Nova-2026.08.15_R1.iso", *EOS_NAMES)}
    info = _fetch(monkeypatch, EndeavourRecipe, pages, "standard")
    assert (info.version, info.filename) == ("2026.08.15 R1", "EndeavourOS_Titan-Nova-2026.08.15_R1.iso")


@pytest.mark.parametrize("name", ["EndeavourOS_Vega-11-2026.iso", "EndeavourOS_Vega-2026-11-02.iso",
                                  "EndeavourOS_Vega.iso"])
def test_endeavour_refuses_a_newest_image_it_cannot_version(monkeypatch, name):
    """A release under another naming scheme is refused, not ranked below
    2026.08.15 or reported as "Latest"."""
    with pytest.raises(ScrapeError):
        _fetch(monkeypatch, EndeavourRecipe, {EOS: _autoindex(*EOS_NAMES, name)}, "standard")


# ------------------------------------------------------------------ Omarchy

def test_omarchy_newer_release_appears(monkeypatch):
    sum_url = "https://iso.omarchy.org/omarchy-4.1.0-x86.iso.sha256"
    pages = {OMARCHY: OMARCHY_PAGE.replace("omarchy-3.2.0-x86.iso", "omarchy-4.1.0-x86.iso"), sum_url: ""}
    assert _fetch(monkeypatch, OmarchyRecipe, pages, "standard").version == "4.1.0"


def test_omarchy_carries_the_published_checksum(monkeypatch):
    assert _fetch(monkeypatch, OmarchyRecipe, CASES["omarchy"].pages, "standard").sha256 == "d" * 64
