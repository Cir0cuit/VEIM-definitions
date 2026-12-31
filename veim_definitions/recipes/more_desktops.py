"""More desktop systems, each read from one listing the project keeps itself.

KaOS is missing on purpose: its release notes say that its images do not
support Ventoy.
"""
import re
from typing import Dict, List, NamedTuple
from urllib.parse import urljoin

from veim_definitions.common import (
    DistroRecipe, FlavorInfo, DownloadInfo, ScrapeError, hrefs, log, published_sha256, sha256_in,
    version_key, with_point)


class Image(NamedTuple):
    name: str
    version: str
    url: str


class _ListedRecipe(DistroRecipe):
    """The newest image of an edition among the links of one page.

    PATTERN is the whole filename: `v` in it is the version, and "{f}" and
    "{cpu}" stand for the edition's and the processor's part of the name.
    """
    LISTING = ""
    PATTERN = ""
    IMAGES: Dict[str, str] = {}         # flavor id -> its part of the name
    SUMS = "{url}.sha256"               # {url}, {folder} and {name} of the image

    def listing(self) -> str:
        """Where the current release's images are linked."""
        return self.LISTING

    def read(self, url: str) -> str:
        try:
            r = self.get_session().get(url, timeout=25)
            r.raise_for_status()
            return r.text
        except Exception as e:
            log.warning(f"[{self.name}] Could not read {url}: {e}")
            raise ScrapeError(self.name, f"could not read its download page ({e})")

    def newest_folder(self, url: str, pattern: str) -> str:
        """The folder at `url` with the highest number, `pattern` naming a
        final release's."""
        found = [m for m in (re.fullmatch(pattern, re.sub(r"^\./", "", h)) for h in hrefs(self.read(url))) if m]
        if not found:
            raise ScrapeError(self.name, "its listing shows no release")
        return urljoin(url, max(found, key=lambda m: version_key(m.group(1))).group(0))

    def images(self, text: str, at: str, flavor: str, cpu) -> List[Image]:
        pattern = self.PATTERN.replace("{f}", re.escape(self.IMAGES[flavor])).replace("{cpu}", self.cpu_name(cpu))
        out = []
        for h in hrefs(text):
            name = h.split("?")[0].rstrip("/").rsplit("/", 1)[-1]
            m = re.fullmatch(pattern, name)
            if m:
                out.append(Image(name, self.version_of(m), urljoin(at, h)))
        return out

    def cpu_name(self, cpu) -> str:
        return cpu.deb

    def version_of(self, m: re.Match) -> str:
        return m.group("v")

    def checksum(self, session, image: Image) -> str:
        if not self.SUMS:
            return ""
        return published_sha256(session, self.SUMS.format(
            url=image.url, folder=image.url.rsplit("/", 1)[0], name=image.name), image.name, self.name)

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        flavor, cpu = self.edition_for(flavor_id)
        if flavor not in self.IMAGES:
            raise ScrapeError(self.name, f"unknown edition {flavor_id!r}")
        at = self.listing()
        found = self.images(self.read(at), at, flavor, cpu)
        if not found:
            raise ScrapeError(self.name, f"no current {flavor} image listed")
        image = max(found, key=lambda i: version_key(i.version))
        return DownloadInfo(version=image.version, url=image.url, filename=image.name,
                            sha256=self.checksum(self.get_session(), image))


class SolusRecipe(_ListedRecipe):
    key = "solus"
    name = "Solus"
    description = "Independent rolling desktop with a curated set of applications."
    FLAVORS = [FlavorInfo("budgie", "Budgie"), FlavorInfo("gnome", "GNOME"),
               FlavorInfo("plasma", "Plasma"), FlavorInfo("xfce", "Xfce")]
    IMAGES = {"budgie": "Budgie", "gnome": "GNOME", "plasma": "Plasma", "xfce": "Xfce"}
    LISTING = "https://downloads.getsol.us/isos/"
    PATTERN = r"Solus-{f}-Release-(?P<v>\d{4}-\d{2}-\d{2})\.iso"
    SUMS = "{url}.sha256sum"

    def listing(self) -> str:
        return self.newest_folder(self.LISTING, r"(\d{4}-\d{2}-\d{2})/")


class UltramarineRecipe(_ListedRecipe):
    key = "ultramarine"
    name = "Ultramarine Linux"
    description = "Fedora made ready to use, with codecs and drivers set up."
    FLAVORS = [FlavorInfo("plasma", "Plasma"), FlavorInfo("gnome", "GNOME"), FlavorInfo("xfce", "Xfce"),
               FlavorInfo("niri", "Niri")]
    ARM64_FLAVORS = ("plasma", "gnome", "xfce", "niri")
    IMAGES = {"plasma": "", "gnome": "-gnome", "xfce": "-xfce", "niri": "-niri"}
    PAGE = "https://ultramarine-linux.org/download/"
    LISTING = "https://images.fyralabs.com/isos/ultramarine/"
    PATTERN = r"ultramarine{f}-(?P<v>\d+)-live-anaconda-{cpu}\.iso"
    SUMS = "{url}.sha256sum"

    def cpu_name(self, cpu) -> str:
        return cpu.rpm

    def listing(self) -> str:
        # The page says which release is final; the server has betas as well.
        found = re.findall(r"/isos/ultramarine/(\d+)/", self.read(self.PAGE))
        if not found:
            raise ScrapeError(self.name, "its download page names no release")
        return f"{self.LISTING}{max(found, key=int)}/"


class DeepinRecipe(_ListedRecipe):
    key = "deepin"
    name = "deepin"
    description = "Debian relative with a desktop of its own."
    FLAVORS = [FlavorInfo("desktop", "Desktop")]
    ARM64_FLAVORS = ("desktop",)
    IMAGES = {"desktop": ""}
    PAGE = "https://www.deepin.org/en/download/"
    LISTING = "https://cdimage.deepin.com/releases/"
    PATTERN = r"deepin-desktop-community-(?P<v>\d+(?:\.\d+)+)-{cpu}\.iso"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        _flavor, cpu = self.edition_for(flavor_id)
        # The page names final releases only, and links them to a host that
        # does not have them.
        found = re.findall(rf"deepin-desktop-community-(\d+(?:\.\d+)+)-{cpu.deb}\.iso", self.read(self.PAGE))
        if not found:
            raise ScrapeError(self.name, "its download page names no release")
        version = max(found, key=version_key)
        folder = f"{self.LISTING}{version}/{cpu.deb}/"
        fname = f"deepin-desktop-community-{version}-{cpu.deb}.iso"
        sums = self.read(folder + "SHA256SUMS")
        sha256 = sha256_in(sums, fname)
        if not sha256:
            raise ScrapeError(self.name, f"{version} is not on its server yet")
        return DownloadInfo(version=version, url=folder + fname, filename=fname, sha256=sha256)


class PardusRecipe(_ListedRecipe):
    key = "pardus"
    name = "Pardus"
    description = "Debian for homes, schools and offices, made in Turkey."
    FLAVORS = [FlavorInfo("xfce", "Xfce"), FlavorInfo("gnome", "GNOME"), FlavorInfo("server", "Server")]
    IMAGES = {"xfce": "XFCE", "gnome": "GNOME", "server": "SERVER"}
    LISTING = "https://indir.pardus.org.tr/ISO/"
    PATTERN = r"Pardus-(?P<v>\d+\.\d+)-{f}-{cpu}\.iso"
    SUMS = "{folder}/SHA256SUMS"

    def listing(self) -> str:
        return self.newest_folder(self.LISTING, r"Pardus(\d+)/")


class PureOSRecipe(_ListedRecipe):
    key = "pureos"
    name = "PureOS"
    description = "Debian relative of free software only, by the makers of the Librem computers."
    FLAVORS = [FlavorInfo("gnome", "GNOME"), FlavorInfo("plasma", "Plasma")]
    IMAGES = {"gnome": "gnome", "plasma": "plasma"}
    LISTING = "https://pureos.net/download/"
    PATTERN = r"pureos-(?P<r>\d+)-{f}-live-(?P<v>\d{8})_{cpu}\.iso"

    def version_of(self, m: re.Match) -> str:
        return f"{m.group('r')} ({m.group('v')})"

    def checksum(self, session, image: Image) -> str:
        return published_sha256(session, image.url[:-len(".iso")] + ".checksums_sha256.txt", image.name, self.name)


# Its codenames so far, and those that follow in the periodic table.
BUNSENLABS = "(?:hydrogen|helium|lithium|beryllium|boron|carbon|nitrogen|oxygen|fluorine|neon|sodium)"


class BunsenLabsRecipe(_ListedRecipe):
    key = "bunsenlabs"
    name = "BunsenLabs Linux"
    description = "Debian with the Openbox window manager, carrying on CrunchBang."
    FLAVORS = [FlavorInfo("standard", "Openbox")]
    IMAGES = {"standard": ""}
    LISTING = "https://www.bunsenlabs.org/installation.html"
    # Told by its date: each release has a codename, and starts at 1.
    PATTERN = BUNSENLABS + r"-\d+-(?P<v>\d{6})-{cpu}\.hybrid\.iso"
    SUMS = "{folder}/release.sha256.txt"


class SlaxRecipe(DistroRecipe):
    key = "slax"
    name = "Slax"
    description = "Pocket-sized live system on Debian that runs from memory."
    FLAVORS = [FlavorInfo("standard", "64-bit")]
    PAGE = "https://www.slax.org/download.php"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        session = self.get_session()
        try:
            # Leads to the image itself, of which nothing is read here.
            r = session.get(self.PAGE, timeout=25, stream=True)
            url = r.url
            getattr(r, "close", lambda: None)()
            r.raise_for_status()
        except Exception as e:
            log.warning(f"[{self.name}] {e}")
            raise ScrapeError(self.name, f"could not follow its download link ({e})")
        m = re.fullmatch(r"slax-(\d{4}\.\d+)-64bit-(\d+)\.iso", url.split("?")[0].rsplit("/", 1)[-1])
        if not m:
            raise ScrapeError(self.name, "its download link leads to something else than the image")
        return DownloadInfo(version=f"{m.group(1)}-{m.group(2)}", url=url, filename=m.group(0),
                            sha256=published_sha256(session, url + ".sha256sum.txt", m.group(0), self.name))


class AnduinOSRecipe(_ListedRecipe):
    key = "anduinos"
    name = "AnduinOS"
    description = "Ubuntu that looks and works like Windows 11."
    FLAVORS = [FlavorInfo("lts", "LTS"), FlavorInfo("latest", "Latest")]
    ARM64_FLAVORS = ("lts", "latest")
    LISTING = "https://www.anduinos.com/"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        flavor, cpu = self.edition_for(flavor_id)
        if flavor not in ("lts", "latest"):
            raise ScrapeError(self.name, f"unknown edition {flavor_id!r}")
        # The page has a dialog for each line, with its checksum. A release's
        # own number tells them apart too: x.0 is the long-term line.
        dialog = "download-modal" if flavor == "lts" else "download-fast-track-modal"
        found = {v for v in re.findall(
            rf'id="{dialog}-{cpu.deb}-checksum-link"\s[^>]*AnduinOS-(\d+\.\d+\.\d+)-{cpu.deb}\.sha256',
            self.read(self.LISTING)) if (version_key(v)[1] == 0) == (flavor == "lts")}
        if not found:
            raise ScrapeError(self.name, f"its page offers no {flavor} image")
        version = max(found, key=version_key)
        fname = f"AnduinOS-{version}-{cpu.deb}.iso"
        base = "https://cf.anduinos.com/" + fname[:-4]
        return DownloadInfo(version=version, url=base + ".iso", filename=fname,
                            sha256=published_sha256(self.get_session(), base + ".sha256", fname, self.name))


class ChimeraLinuxRecipe(_ListedRecipe):
    key = "chimera"
    name = "Chimera Linux"
    description = "Linux with FreeBSD's tools, musl and dinit."
    FLAVORS = [FlavorInfo("gnome", "GNOME"), FlavorInfo("plasma", "Plasma"), FlavorInfo("base", "Base")]
    ARM64_FLAVORS = ("gnome", "plasma", "base")
    IMAGES = {"gnome": "gnome", "plasma": "plasma", "base": "base"}
    LISTING = "https://repo.chimera-linux.org/live/latest/"
    PATTERN = r"chimera-linux-{cpu}-LIVE-(?P<v>\d{8})-{f}\.iso"
    SUMS = "{folder}/sha256sums.txt"

    def cpu_name(self, cpu) -> str:
        return cpu.rpm


class GuixRecipe(_ListedRecipe):
    key = "guix"
    name = "GNU Guix System"
    description = "System declared in Scheme, with upgrades that can be undone."
    # Its image for ARM64 is called experimental.
    FLAVORS = [FlavorInfo("standard", "Installer")]
    IMAGES = {"standard": ""}
    # The download page has answered 403 to a browser's User-Agent.
    LISTING = "https://ftp.gnu.org/gnu/guix/"
    PATTERN = r"guix-system-install-(?P<v>\d+\.\d+\.\d+)\.{cpu}-linux\.iso"
    SUMS = ""                           # signed, but no checksum

    def cpu_name(self, cpu) -> str:
        return cpu.rpm


class UniventionRecipe(_ListedRecipe):
    key = "ucs"
    name = "Univention Corporate Server"
    description = "Domain controller and app server for companies and schools, on Debian."
    FLAVORS = [FlavorInfo("standard", "Installer")]
    IMAGES = {"standard": ""}
    LISTING = "https://updates.software-univention.de/download/ucs-cds/"
    PATTERN = r"UCS_(?P<v>\d+\.\d+-\d+)-{cpu}\.iso"

    def listing(self) -> str:
        return self.newest_folder(self.LISTING, r"ucs(\d+\.\d+-\d+)/")


class VanillaOSRecipe(DistroRecipe):
    key = "vanilla"
    name = "Vanilla OS"
    description = "Immutable desktop that takes packages from any distribution."
    FLAVORS = [FlavorInfo("stable", "Stable")]
    ARM64_FLAVORS = ("stable",)

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        _flavor, cpu = self.edition_for(flavor_id)
        _tag, assets = self.github_latest("Vanilla-OS/live-iso")
        named = {str(a.get("name")): a for a in assets}
        for name, asset in named.items():
            m = re.fullmatch(rf"Vanilla-OS-(\d+(?:\.\d+)*)-stable-{cpu.deb}\.(\d{{8}})\.iso", name)
            if m:
                sha256 = re.sub(r"^sha256:", "", str(asset.get("digest") or ""))
                return DownloadInfo(version=with_point(m.group(1), m.group(2)), url=asset["browser_download_url"],
                                    filename=name, sha256=sha256 if re.fullmatch(r"[0-9a-f]{64}", sha256) else "")
        raise ScrapeError(self.name, "its latest release has no image for this processor")


class MiniOSRecipe(DistroRecipe):
    key = "minios"
    name = "MiniOS"
    description = "Small live system on Debian that keeps changes on the drive."
    FLAVORS = [FlavorInfo("standard", "Standard"), FlavorInfo("toolbox", "Toolbox"),
               FlavorInfo("ultra", "Ultra"), FlavorInfo("minimum", "Minimum")]

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        if flavor_id not in {f.id for f in self.FLAVORS}:
            raise ScrapeError(self.name, f"unknown edition {flavor_id!r}")
        _tag, assets = self.github_latest("minios-linux/minios-live")
        for asset in assets:
            m = re.fullmatch(rf"minios-[a-z]+-[a-z]+-{flavor_id}-amd64-(\d+\.\d+\.\d+)\.iso", str(asset.get("name")))
            if m:
                sha256 = re.sub(r"^sha256:", "", str(asset.get("digest") or ""))
                return DownloadInfo(version=m.group(1), url=asset["browser_download_url"], filename=m.group(0),
                                    sha256=sha256 if re.fullmatch(r"[0-9a-f]{64}", sha256) else "")
        raise ScrapeError(self.name, f"its latest release has no {flavor_id} image")
