"""Recipes that reported a release, or a label, that had stopped being current.

Runs offline, against captured shapes of what each project publishes. Every
case here is a way a recipe kept working while telling the user something
stale, found on 2026-09-21 by comparing all fifty recipes with DistroWatch and
endoflife.date:

- Pop!_OS read System76's download page, whose markup still carried 22.04
  links after 24.04 shipped, and took the first one. Then it read the build
  API's "intel" channel, which the page had replaced with "generic".
- openSUSE Leap knew only the 15.x file layout, took 16.0 for a release with
  no images, and went on serving 15.6.
- Tumbleweed, NixOS, AlmaLinux, Rocky and Bazzite reported a label that never
  changes ("Tumbleweed", "26.05", "10-latest", "10", "Stable"), so an image
  downloaded once read as up to date for good.
- Artix and TUXEDO took the first image in a directory listing.
"""
import json

import pytest

from veim_definitions.common import ScrapeError
from veim_definitions.recipes.community_desktop import (
    NixOSRecipe, OpenSUSELeapRecipe, OpenSUSERecipe, TuxedoRecipe)
from veim_definitions.recipes.enterprise import RockyLinuxRecipe
from veim_definitions.recipes.gaming import BazziteRecipe, NobaraRecipe
from veim_definitions.recipes.modern_desktop import PopOSRecipe
from veim_definitions.recipes.specialized import AlmaLinuxRecipe, ArtixOtherInitRecipe, ArtixRecipe
from veim_definitions.recipes.ubuntu import UbuntuLTSRecipe, UbuntuRecipe


def _listing(*names):
    return "<html><body>" + "".join(f'<a href="{n}">{n}</a>' for n in names) + "</body></html>"


def _jsontable(*names):
    return json.dumps({"data": [{"name": n} for n in names]})


class _Resp:
    def __init__(self, text="", status_code=200, url="", headers=None):
        self.text, self.status_code, self.url, self.headers = text, status_code, url, headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return json.loads(self.text)


class _Session:
    """Serves `pages` by URL; anything else is a 404. A page may be a ready
    _Resp, for the cases where headers or a redirect target matter."""
    headers = {}

    def __init__(self, pages):
        self.pages = dict(pages)
        self.asked = []

    def get(self, url, **kw):
        self.asked.append(url)
        page = self.pages.get(url)
        if isinstance(page, Exception):
            raise page
        if isinstance(page, _Resp):
            return page
        return _Resp(page, url=url) if page is not None else _Resp("", 404, url=url)

    head = get


def _with(monkeypatch, recipe, pages):
    session = _Session(pages)
    monkeypatch.setattr(recipe, "get_session", lambda: session)
    return recipe, session


# ------------------------------------------------------------------ Pop!_OS

def _pop_build(release, channel, build):
    url = f"https://iso.pop-os.org/{release}/amd64/{channel}/{build}/pop-os_{release}_amd64_{channel}_{build}.iso"
    return json.dumps({"version": release, "url": url, "build": str(build), "sha_sum": "a" * 64})


POP_PAGE = "https://system76.com/pop/download/"


def test_popos_serves_the_release_the_download_page_fetches(monkeypatch):
    """The API still answers for the "intel" channel the page dropped, with a
    build a year old, and for a release the page does not offer yet."""
    api = "https://api.pop-os.org/builds/{}/{}"
    recipe, session = _with(monkeypatch, PopOSRecipe(), {
        POP_PAGE: ("<a href=\"https://iso.pop-os.org/22.04/amd64/intel/58/pop-os_22.04_amd64_intel_58.iso\">"
                   "<script>fetchRelease('24.04', 'generic', 'amd64'); fetchRelease('24.04', 'nvidia', 'amd64');"
                   "fetchRelease('24.04', 'generic', 'arm64')</script>"),
        api.format("24.04", "intel"): _pop_build("24.04", "intel", 20),
        api.format("24.04", "generic"): _pop_build("24.04", "generic", 28),
        api.format("26.04", "generic"): _pop_build("26.04", "generic", 3),
    })

    info = recipe.fetch_download_info("intel")

    assert info.version == "24.04 (Build 28)"
    assert info.filename == "pop-os_24.04_amd64_generic_28.iso"
    assert info.sha256 == "a" * 64


def test_popos_refuses_when_the_api_is_silent(monkeypatch):
    recipe, _ = _with(monkeypatch, PopOSRecipe(), {POP_PAGE: "fetchRelease('24.04', 'nvidia', 'amd64')"})
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("nvidia")


# ----------------------------------------------------------------- openSUSE

SUSE = "https://download.opensuse.org/"
OPENSUSE = {
    # The page is a redirect to the current release; 16.1 is linked too, as
    # the beta it is.
    "https://get.opensuse.org/leap/": ('<meta http-equiv="refresh" content="0; url=/leap/16.0/" />'
                                       + _listing("/leap/16.0/", "/leap/16.1/", "/leap/16.1/")),
    SUSE + "distribution/leap/16.0/offline/?jsontable": _jsontable(
        "Leap-16.0-offline-installer-x86_64-Build178.9.install.iso",
        "Leap-16.0-offline-installer-x86_64-Build178.27.install.iso",
        "Leap-16.0-offline-installer-x86_64.install.iso",
        "Leap-16.0-online-installer-x86_64-Build178.27.install.iso"),
    # Already on the mirror while still in beta.
    SUSE + "distribution/leap/16.1/offline/?jsontable": _jsontable(
        "Leap-16.1-offline-installer-x86_64-Build44.3.install.iso"),
    SUSE + "distribution/leap/15.6/iso/?jsontable": _jsontable("openSUSE-Leap-15.6-DVD-x86_64-Current.iso"),
    SUSE + "tumbleweed/iso/?jsontable": _jsontable(
        "openSUSE-Tumbleweed-DVD-x86_64-Current.iso",
        "openSUSE-Tumbleweed-DVD-x86_64-Snapshot20260912-Media.iso",
        "openSUSE-Tumbleweed-DVD-x86_64-Snapshot20260919-Media.iso",
        "openSUSE-MicroOS-DVD-x86_64-Snapshot20260920-Media.iso",
        "openSUSE-Tumbleweed-KDE-Live-x86_64-Snapshot20260919-Media.iso"),
}


def test_leap_is_the_release_opensuse_calls_current(monkeypatch):
    recipe, _ = _with(monkeypatch, OpenSUSELeapRecipe(), OPENSUSE)

    dvd = recipe.fetch_download_info("leap-dvd")
    assert dvd.version == "16.0 (Build 178.27)", "178.9 sorts above 178.27 as text"
    assert dvd.filename == "Leap-16.0-offline-installer-x86_64-Build178.27.install.iso"
    assert dvd.url == SUSE + "distribution/leap/16.0/offline/" + dvd.filename

    assert recipe.fetch_download_info("leap-net").filename == \
        "Leap-16.0-online-installer-x86_64-Build178.27.install.iso"


def test_leap_does_not_fall_back_to_an_older_release(monkeypatch):
    pages = dict(OPENSUSE)
    pages[SUSE + "distribution/leap/16.0/offline/?jsontable"] = _jsontable("README")
    recipe, _ = _with(monkeypatch, OpenSUSELeapRecipe(), pages)

    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("leap-dvd")


def test_tumbleweed_reports_the_snapshot_not_a_label(monkeypatch):
    recipe, _ = _with(monkeypatch, OpenSUSERecipe(), OPENSUSE)
    info = recipe.fetch_download_info("tumbleweed-dvd")

    assert info.version == "20260919"
    assert info.filename == "openSUSE-Tumbleweed-DVD-x86_64-Snapshot20260919-Media.iso"


@pytest.mark.parametrize("recipe, flavor", [(OpenSUSERecipe(), "leap-dvd"),
                                            (OpenSUSELeapRecipe(), "tumbleweed-dvd")])
def test_opensuse_refuses_the_other_entrys_flavor_without_asking(monkeypatch, recipe, flavor):
    """A flavor that moved, or was never here, is no edition of this entry.
    Before the split anything not Tumbleweed was served as Leap DVD."""
    recipe, session = _with(monkeypatch, recipe, OPENSUSE)

    with pytest.raises(ScrapeError, match="no such edition"):
        recipe.fetch_download_info(flavor)
    assert session.asked == []


@pytest.mark.parametrize("recipe, flavor", [(ArtixRecipe(), "base-runit"),
                                            (ArtixOtherInitRecipe(), "plasma-openrc"),
                                            (UbuntuLTSRecipe(), "mate"),
                                            (UbuntuRecipe(), "no-such-flavor")])
def test_a_split_entry_refuses_an_edition_it_does_not_offer(monkeypatch, recipe, flavor):
    """Two entries that share a recipe's code serve only their own editions:
    Artix's runit image is no longer an Artix (OpenRC) edition, and Ubuntu MATE
    built no LTS release to offer."""
    recipe, session = _with(monkeypatch, recipe, {})

    with pytest.raises(ScrapeError, match="no such edition"):
        recipe.fetch_download_info(flavor)
    assert session.asked == []


# -------------------------------------------------------------------- NixOS

def _nixos(monkeypatch, pages):
    recipe, session = _with(monkeypatch, NixOSRecipe(), pages)
    monkeypatch.setattr(NixOSRecipe, "_candidate_channels", staticmethod(lambda today=None: ["26.11", "26.05"]))
    return recipe, session


NIX_ALIAS = "https://channels.nixos.org/nixos-{}/latest-nixos-minimal-x86_64-linux.iso"
NIX_REAL = ("https://releases.nixos.org/nixos/26.05/nixos-26.05.10304.6d663c0533ff/"
            "nixos-minimal-26.05.10304.6d663c0533ff-x86_64-linux.iso")


def test_nixos_reports_the_build_the_alias_stands_for(monkeypatch):
    recipe, _ = _nixos(monkeypatch, {NIX_ALIAS.format("26.05"): _Resp(url=NIX_REAL)})
    info = recipe.fetch_download_info("minimal")

    assert info.version == "26.05.10304"
    assert info.filename == "nixos-minimal-26.05.10304.6d663c0533ff-x86_64-linux.iso"
    assert info.url == NIX_REAL


def test_nixos_does_not_serve_the_previous_release_because_of_a_timeout(monkeypatch):
    """A channel that does not exist answers 404, and the next one is tried.
    One that cannot be reached is not an answer at all."""
    recipe, _ = _nixos(monkeypatch, {
        NIX_ALIAS.format("26.11"): TimeoutError("timed out"),
        NIX_ALIAS.format("26.05"): _Resp(url=NIX_REAL),
    })
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("minimal")


# ------------------------------------------------------ Rocky and AlmaLinux

def test_rocky_names_the_point_release(monkeypatch):
    root = "https://download.rockylinux.org/pub/rocky/"
    recipe, _ = _with(monkeypatch, RockyLinuxRecipe(), {
        root: _listing("8/", "9/", "9.8/", "10/", "10.2/"),
        root + "10/isos/x86_64/": _listing(
            "Rocky-10-latest-x86_64-dvd.iso", "Rocky-10.1-x86_64-dvd1.iso", "Rocky-10.2-x86_64-dvd1.iso",
            "Rocky-10-latest-x86_64-boot.iso", "Rocky-10.2-x86_64-boot.iso"),
    })

    dvd = recipe.fetch_download_info("dvd")
    assert (dvd.version, dvd.filename) == ("10.2", "Rocky-10.2-x86_64-dvd1.iso")
    assert recipe.fetch_download_info("boot").filename == "Rocky-10.2-x86_64-boot.iso"


def test_almalinux_names_the_point_release(monkeypatch):
    root = AlmaLinuxRecipe.ROOT
    recipe, _ = _with(monkeypatch, AlmaLinuxRecipe(), {
        root: _listing("8/", "9/", "10/", "10.2/"),
        f"{root}10/isos/x86_64/": _listing(
            "AlmaLinux-10-latest-x86_64-minimal.iso", "AlmaLinux-10.1-x86_64-minimal.iso",
            "AlmaLinux-10.2-x86_64-minimal.iso"),
    })
    info = recipe.fetch_download_info("minimal")

    assert (info.version, info.filename) == ("10.2", "AlmaLinux-10.2-x86_64-minimal.iso")


@pytest.mark.parametrize("new_major", [None, _listing("CHECKSUM")], ids=["404", "no-image"])
def test_almalinux_does_not_fall_back_to_an_older_major(monkeypatch, new_major):
    root = AlmaLinuxRecipe.ROOT
    pages = {
        root: _listing("9/", "10/", "11/"),
        f"{root}10/isos/x86_64/": _listing("AlmaLinux-10.2-x86_64-dvd.iso"),
    }
    if new_major is not None:
        pages[f"{root}11/isos/x86_64/"] = new_major
    recipe, _ = _with(monkeypatch, AlmaLinuxRecipe(), pages)

    with pytest.raises(ScrapeError) as err:
        recipe.fetch_download_info("dvd")
    assert "AlmaLinux 11" in err.value.reason


# ------------------------------------------------------------------ Bazzite

def test_bazzite_is_versioned_by_the_date_its_image_was_built(monkeypatch):
    url = "https://download.bazzite.gg/bazzite-stable-live-amd64.iso"
    recipe, _ = _with(monkeypatch, BazziteRecipe(), {
        url: _Resp(url=url, headers={"Last-Modified": "Tue, 06 Oct 2026 07:01:26 GMT"}),
        url + "-CHECKSUM": "59b39a8dde73842c6f4fd6f52c875019da0d02d7524e297ff25be3a94f030808  bazzite-stable-live-amd64.iso\n",
    })
    info = recipe.fetch_download_info("desktop-kde")

    assert info.version == "20261006"
    assert info.filename == "bazzite-stable-live-20261006-amd64.iso"
    assert info.sha256.startswith("59b39a8d")


def test_bazzite_refuses_rather_than_report_a_label(monkeypatch):
    recipe, _ = _with(monkeypatch, BazziteRecipe(), {})
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("desktop-kde")


# ------------------------------------------------------------------- Nobara

_NOBARA_PAGE = "https://nobaraproject.org/download.html"
_NOBARA_IMG = "https://nobara-images.nobaraproject.org/"


def _nobara_44():
    """download.html as Nobara 44 shipped it: one Desktop image where the
    Official, KDE and GNOME images were."""
    names = [f"Nobara-44-{e}-2026-12-11.iso" for e in ("Desktop", "Steam-HTPC", "Steam-Handheld")]
    links = [_NOBARA_IMG + n + tail for n in names for tail in ("", ".sha256sum")]
    sums = {_NOBARA_IMG + n + ".sha256sum": f"{'a' * 64}  ./{n}\n" for n in names}
    return {_NOBARA_PAGE: _listing(*links), **sums}


@pytest.mark.parametrize("flavor", ["desktop", "official", "kde", "gnome"])
def test_nobara_offers_the_desktop_image_that_replaced_official_kde_and_gnome(monkeypatch, flavor):
    """A drive holding an Official, KDE or GNOME image is offered the Desktop
    image as its update, not "no current image"."""
    recipe, _ = _with(monkeypatch, NobaraRecipe(), _nobara_44())

    info = recipe.fetch_download_info(flavor)
    assert (info.version, info.filename) == ("44 (2026-12-11)", "Nobara-44-Desktop-2026-12-11.iso")
    assert info.url == _NOBARA_IMG + "Nobara-44-Desktop-2026-12-11.iso"
    assert info.sha256 == "a" * 64


def test_nobara_lists_only_the_editions_it_still_builds():
    assert [f.id for f in NobaraRecipe().get_flavors()] == ["desktop", "steam-htpc", "steam-handheld"]


# --------------------------------------------------------- Artix and TUXEDO

def test_artix_takes_the_newest_stable_image_not_the_first_or_a_weekly(monkeypatch):
    recipe, _ = _with(monkeypatch, ArtixOtherInitRecipe(), {
        "https://download.artixlinux.org/iso/": _listing(
            "https://download.artixlinux.org/iso/artix-base-runit-20260407-x86_64.iso",
            "https://download.artixlinux.org/iso/artix-base-runit-20260813-x86_64.iso",
            "https://download.artixlinux.org/weekly-iso/artix-base-runit-20260920-x86_64.iso",
            "https://download.artixlinux.org/iso/artix-base-openrc-20260901-x86_64.iso"),
    })
    info = recipe.fetch_download_info("base-runit")

    assert info.version == "20260813"
    assert "weekly" not in info.url


def test_artix_downloads_from_its_own_host_not_the_linked_mirror(monkeypatch):
    """Regression: mirror3, which the page links, answered the mirror sweep's
    runner 403 for the image and its checksums."""
    recipe, session = _with(monkeypatch, ArtixRecipe(), {
        "https://download.artixlinux.org/iso/": _listing(
            "https://mirror3.artixlinux.org/iso/artix-plasma-openrc-20261104-x86_64.iso"),
        "https://download.artixlinux.org/iso/sha256sums":
            f"{'ab' * 32}  artix-plasma-openrc-20261104-x86_64.iso\n",
    })
    info = recipe.fetch_download_info("plasma-openrc")

    assert info.url == "https://download.artixlinux.org/iso/artix-plasma-openrc-20261104-x86_64.iso"
    assert info.sha256 == "ab" * 32
    assert not any("mirror3" in u for u in session.asked)


def test_artix_names_a_refused_listing_rather_than_calling_it_empty(monkeypatch):
    """Regression: Cloudflare answered the mirror sweep's runner 403, and the
    row read "no current ISO listed" as though the directory were empty."""
    recipe, _ = _with(monkeypatch, ArtixRecipe(), {
        "https://download.artixlinux.org/iso/": _Resp("Just a moment...", 403),
    })
    with pytest.raises(ScrapeError) as err:
        recipe.fetch_download_info("plasma-openrc")
    assert "HTTP 403" in str(err.value)
    assert "no current" not in str(err.value)


def test_tuxedo_takes_the_newest_image_not_the_first(monkeypatch):
    recipe, _ = _with(monkeypatch, TuxedoRecipe(), {
        "https://os.tuxedocomputers.com/": _listing(
            "TUXEDO-OS-202512181030.iso", "TUXEDO-OS-202609161651.iso", "TUXEDO-OS-current.iso"),
    })
    assert recipe.fetch_download_info("standard").version == "202609161651"


# ------------------------------------------------------------------ Debian

def _debian_pages(cd_status=200, get_status=200):
    from veim_definitions.recipes.debian import TREES, NETINST_DIR, LIVE_DIR
    cd, get = TREES
    listing = _listing("debian-13.6.0-amd64-netinst.iso", "debian-13.7.0-amd64-netinst.iso",
                       "debian-13.7.0-amd64-netinst.iso.torrent", "SHA256SUMS")
    live = _listing("debian-live-13.7.0-amd64-kde.iso", "debian-live-13.7.0-amd64-kde-lite.iso",
                    "debian-live-13.7.0-amd64-gnome.iso")
    sums = (f"{'a' * 64}  debian-13.6.0-amd64-netinst.iso\n"
            f"{'d' * 64}  debian-13.7.0-amd64-netinst.iso\n")
    return {
        cd + NETINST_DIR: _Resp(listing, cd_status, url=cd + NETINST_DIR),
        cd + NETINST_DIR + "SHA256SUMS": _Resp(sums, cd_status),
        cd + LIVE_DIR: _Resp(live, cd_status),
        get + NETINST_DIR: _Resp(listing, get_status, url=get + NETINST_DIR),
        get + NETINST_DIR + "SHA256SUMS": _Resp(sums, get_status),
        get + LIVE_DIR: _Resp(live, get_status),
    }


def test_debian_takes_the_newest_image_and_its_checksum(monkeypatch):
    from veim_definitions.recipes.debian import DebianRecipe, TREES, NETINST_DIR
    recipe, session = _with(monkeypatch, DebianRecipe(), _debian_pages())
    info = recipe.fetch_download_info("netinst")
    assert info.version == "13.7.0"
    assert info.filename == "debian-13.7.0-amd64-netinst.iso"
    assert info.url == TREES[0] + NETINST_DIR + info.filename
    assert info.sha256 == "d" * 64


def test_debian_live_matches_the_whole_name(monkeypatch):
    """"kde" must not serve kde-lite, nor "standard" anything else."""
    from veim_definitions.recipes.debian import DebianRecipe
    recipe, _ = _with(monkeypatch, DebianRecipe(), _debian_pages())
    assert recipe.fetch_download_info("kde").filename == "debian-live-13.7.0-amd64-kde.iso"
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("standard")


def test_debian_asks_get_debian_org_when_cdimage_answers_500(monkeypatch):
    """Regression: cdimage.debian.org answers HTTP 500 now and then, and the
    row read "No current release" for a release that was right there."""
    from veim_definitions.recipes.debian import DebianRecipe, TREES, NETINST_DIR
    recipe, session = _with(monkeypatch, DebianRecipe(), _debian_pages(cd_status=500))
    info = recipe.fetch_download_info("netinst")
    assert info.version == "13.7.0"
    assert info.url == TREES[1] + NETINST_DIR + "debian-13.7.0-amd64-netinst.iso"
    assert info.sha256 == "d" * 64
    assert session.asked[0] == TREES[0] + NETINST_DIR


def test_debian_names_what_went_wrong_when_both_hosts_fail(monkeypatch):
    from veim_definitions.recipes.debian import DebianRecipe
    recipe, _ = _with(monkeypatch, DebianRecipe(), _debian_pages(cd_status=500, get_status=503))
    with pytest.raises(ScrapeError) as err:
        recipe.fetch_download_info("netinst")
    assert "HTTP 500" in str(err.value) and "HTTP 503" in str(err.value)
    assert "no netinst image" not in str(err.value), "a server error is not an empty listing"
