"""Systems a computer is given over to: media centres, retro gaming and
storage servers - and more tools. Several come compressed.

Lakka is missing on purpose: 6.1 does not start from Ventoy 1.1.19, which gives
its kernel a 32-bit program to run.
"""
import re
from urllib.parse import urljoin

from veim_definitions.common import (
    ANY_ARCH, DistroRecipe, FlavorInfo, DownloadInfo, ScrapeError, can, hrefs, log, published_sha256,
    sourceforge_rss, version_key, with_point, SOURCEFORGE_PATHS)


def _page(recipe: DistroRecipe, url: str, **kw):
    """The page, or a refusal: nothing here has a second place to look."""
    try:
        r = recipe.get_session().get(url, timeout=25, **kw)
        r.raise_for_status()
        return r
    except Exception as e:
        log.warning(f"[{recipe.name}] Could not read {url}: {e}")
        raise ScrapeError(recipe.name, f"could not read its download page ({e})")


def _digest(asset: dict) -> str:
    """The SHA-256 GitHub states for a release's file."""
    m = re.fullmatch(r"sha256:([0-9a-f]{64})", str(asset.get("digest") or ""))
    return m.group(1) if m else ""


class BatoceraRecipe(DistroRecipe):
    key = "batocera"
    name = "Batocera.linux"
    description = "Retro gaming system that turns a computer into a console, straight from the drive."
    FLAVORS = [FlavorInfo("standard", "x86-64")]
    NEEDS = "unpack"
    # The project's own address leads here, but lists nothing.
    LISTING = "https://mirrors.o2switch.fr/batocera/x86_64/stable/last/"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        found = [m for m in (re.fullmatch(r"(batocera-x86_64-(\d+(?:\.\d+)*)-(\d{8})\.img)\.gz", h.rsplit("/", 1)[-1])
                             for h in hrefs(_page(self, self.LISTING).text)) if m]
        if not found:
            raise ScrapeError(self.name, "no current image listed")
        newest = max(found, key=lambda m: (version_key(m.group(2)), m.group(3)))
        url = self.LISTING + newest.group(0)
        return DownloadInfo(version=with_point(newest.group(2), newest.group(3)), url=url,
                            filename=newest.group(1), archive="gz",
                            sha256=published_sha256(self.get_session(), url + ".sha256", newest.group(0), self.name))


class LibreELECRecipe(DistroRecipe):
    key = "libreelec"
    name = "LibreELEC"
    description = "Just enough system to run the Kodi media centre."
    FLAVORS = [FlavorInfo("generic", "Generic PC")]
    NEEDS = "unpack"
    FEED = "https://releases.libreelec.tv/releases.json"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        try:
            feed = _page(self, self.FEED).json()
            images = [r["image"] for series in feed.values()
                      for r in series.get("project", {}).get("Generic.x86_64", {}).get("releases", {}).values()
                      if "image" in r]
        except (ValueError, AttributeError, TypeError) as e:
            raise ScrapeError(self.name, f"its release feed makes no sense ({e})")
        found = []
        for image in images:
            # Ventoy needs the "x86_64" in the name to start it.
            m = re.fullmatch(r"(LibreELEC-Generic\.x86_64-(\d+\.\d+\.\d+)\.img)\.gz", str(image.get("name")))
            # 12.90 and up are the betas of 13.
            if m and version_key(m.group(2))[1] < 90:
                found.append((version_key(m.group(2)), m, image))
        if not found:
            raise ScrapeError(self.name, "no final release for PCs in its feed")
        _, m, image = max(found, key=lambda f: f[0])
        sha256 = str(image.get("sha256") or "").lower()
        return DownloadInfo(version=m.group(2), url=urljoin(self.FEED, m.group(0)), filename=m.group(1),
                            archive="gz", sha256=sha256 if re.fullmatch(r"[0-9a-f]{64}", sha256) else "")


class TrueNASRecipe(DistroRecipe):
    key = "truenas"
    name = "TrueNAS"
    description = "Storage server on ZFS, with apps and virtual machines. The Community Edition."
    FLAVORS = [FlavorInfo("community", "Community Edition")]
    PAGE = "https://www.truenas.com/download-truenas-community-edition/"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        found = re.findall(r"(https://[a-z.]+\.truenas\.net/[^\s\"'<>]+/(TrueNAS(?:-SCALE)?-(\d+(?:\.\d+)+)\.iso))"
                           r"(?=[\"'\s<])", _page(self, self.PAGE).text)
        if not found:
            raise ScrapeError(self.name, "no current image on its download page")
        url, fname, version = max(found, key=lambda f: version_key(f[2]))
        return DownloadInfo(version=version, url=url, filename=fname,
                            sha256=published_sha256(self.get_session(), url + ".sha256", fname, self.name))


class OpenMediaVaultRecipe(DistroRecipe):
    key = "openmediavault"
    name = "openmediavault"
    description = "Network storage on Debian, run from a web page."
    FLAVORS = [FlavorInfo("standard", "Installer")]

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        session = self.get_session()
        try:
            feed = sourceforge_rss(session, "openmediavault", "path=/iso")
        except Exception as e:
            log.warning(f"[{self.name}] SourceForge: {e}")
            raise ScrapeError(self.name, f"could not read its files on SourceForge ({e})")
        found = [m for m in (re.fullmatch(r"/iso/(\d+(?:\.\d+)+)/(openmediavault_\1-amd64\.iso)", p)
                             for p in re.findall(SOURCEFORGE_PATHS, feed)) if m]
        if not found:
            raise ScrapeError(self.name, "no current image on SourceForge")
        newest = max(found, key=lambda m: version_key(m.group(1)))
        url = f"https://downloads.sourceforge.net/project/openmediavault{newest.group(0)}"
        return DownloadInfo(version=newest.group(1), url=url, filename=newest.group(2),
                            sha256=published_sha256(session, url + ".sha256", newest.group(2), self.name,
                                                    headers={"User-Agent": "curl/8.4.0"}))


class GhostBSDRecipe(DistroRecipe):
    key = "ghostbsd"
    name = "GhostBSD"
    description = "FreeBSD with a desktop that is ready to use, live and to install. Needs 4 GB of memory."
    FLAVORS = [FlavorInfo("mate", "MATE"), FlavorInfo("xfce", "Xfce")]
    PAGE = "https://www.ghostbsd.org/download"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        if flavor_id not in ("mate", "xfce"):
            raise ScrapeError(self.name, f"unknown edition {flavor_id!r}")
        mark = "-XFCE" if flavor_id == "xfce" else ""
        found = [m for m in (re.fullmatch(
            rf"https://download\.ghostbsd\.org/releases/amd64/[^/]+/(GhostBSD-(\d[\w.-]*?){mark}\.iso)", h)
            for h in hrefs(_page(self, self.PAGE).text)) if m and not m.group(2).upper().endswith("-XFCE")
            and re.fullmatch(r"\d+\.\d+[.-]R\d+\.\d+p\d+", m.group(2))]
        if not found:
            raise ScrapeError(self.name, "no current image on its download page")
        newest = max(found, key=lambda m: version_key(m.group(2)))
        url = newest.group(0)
        return DownloadInfo(version=newest.group(2), url=url, filename=newest.group(1),
                            sha256=published_sha256(self.get_session(), url + ".sha256", newest.group(1), self.name))


class HirensRecipe(DistroRecipe):
    key = "hirens"
    name = "Hiren's BootCD PE"
    description = "Windows PE with tools for disks, passwords, drivers and recovery."
    FLAVORS = [FlavorInfo("pe", "PE x64")]
    PAGE = "https://www.hirensbootcd.org/download/"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        text = _page(self, self.PAGE).text
        found = [(m, urljoin(self.PAGE, h)) for h in hrefs(text) for m in
                 [re.fullmatch(r"HBCD_PE_x64_v(\d+(?:\.\d+)+)\.iso", h.rsplit("/", 1)[-1])] if m]
        if not found:
            raise ScrapeError(self.name, "no current image on its download page")
        newest, url = max(found, key=lambda f: version_key(f[0].group(1)))
        # One checksum, for the one image the page is about.
        sums = set(re.findall(r'id="sha256"[^>]*>\s*([0-9a-fA-F]{64})', text))
        alone = len({m.group(0) for m, _ in found}) == 1 and len(sums) == 1
        return DownloadInfo(version=newest.group(1), url=url, filename=newest.group(0),
                            sha256=sums.pop().lower() if alone else "")


class FinnixRecipe(DistroRecipe):
    key = "finnix"
    name = "Finnix"
    description = "Small live system for administrators, on the command line since 2000."
    FLAVORS = [FlavorInfo("standard", "Live")]
    PAGE = "https://www.finnix.org/Download"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        links = hrefs(_page(self, self.PAGE).text)
        found = [m for m in (re.fullmatch(r"(?:https://www\.finnix\.org)?/releases/(\d+)/(finnix-\1\.iso)", h)
                             for h in links) if m]
        if not found:
            raise ScrapeError(self.name, "no current image on its download page")
        newest = max(found, key=lambda m: int(m.group(1)))
        version = newest.group(1)
        # Only the announcement gives a SHA-256.
        sha256 = ""
        for link in links:
            if re.fullmatch(rf"https://blog\.finnix\.org/[\d/]+/finnix-{version}-released/?", link):
                try:
                    said = re.sub(r"<[^>]+>", " ", self.get_session().get(link, timeout=20).text)
                    m = re.search(r"SHA-?256(?: checksum)?:?\s*([0-9a-f]{64})\b", said, re.I)
                    sha256 = m.group(1).lower() if m else ""
                except Exception as e:
                    log.warning(f"[{self.name}] No checksum: {e}")
                break
        return DownloadInfo(version=version, url=urljoin(self.PAGE, newest.group(0)),
                            filename=newest.group(2), sha256=sha256)


class PassMarkMemTestRecipe(DistroRecipe):
    key = "memtest86"
    name = "MemTest86 (PassMark)"
    description = "Memory test for computers with UEFI. The Free edition."
    FLAVORS = [FlavorInfo("free", "Free", **ANY_ARCH)]
    PAGE = "https://www.memtest86.com/whats-new.html"
    # The one name there is for the current release.
    IMAGE = "https://www.memtest86.com/downloads/memtest86-iso.zip"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>|&nbsp;", " ", _page(self, self.PAGE).text))
        found = re.findall(r"Version (\d+\.\d+) \(Build (\d+)\)", said)
        if not found:
            raise ScrapeError(self.name, "its page names no release")
        version, build = max(found, key=lambda f: (version_key(f[0]), int(f[1])))
        return DownloadInfo(version=f"{version} (Build {build})", url=self.IMAGE, archive="zip",
                            filename=f"memtest86-{version}-build{build}.iso")


class OPNsenseRecipe(DistroRecipe):
    key = "opnsense"
    name = "OPNsense"
    description = "Firewall and router on FreeBSD, run from a web page."
    # Not its memory stick images: Ventoy does not start those.
    FLAVORS = [FlavorInfo("dvd", "Live and Installer")]
    NEEDS = "unpack"
    LISTING = "https://pkg.opnsense.org/releases/"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        folders = [m.group(1) for m in (re.fullmatch(r"(\d+\.\d+)/", h)
                                        for h in hrefs(_page(self, self.LISTING).text)) if m]
        if not folders:
            raise ScrapeError(self.name, "its listing shows no release")
        version = max(folders, key=version_key)
        folder, fname = f"{self.LISTING}{version}/", f"OPNsense-{version}-dvd-amd64.iso"
        if not any(h.rsplit("/", 1)[-1] == fname + ".bz2" for h in hrefs(_page(self, folder).text)):
            raise ScrapeError(self.name, f"{version} has no image yet")
        return DownloadInfo(version=version, url=f"{folder}{fname}.bz2", filename=fname, archive="bz2",
                            sha256=published_sha256(self.get_session(), f"{folder}OPNsense-{version}-checksums-amd64.sha256",
                                                    fname + ".bz2", self.name))


class FoxcloneRecipe(DistroRecipe):
    key = "foxclone"
    name = "Foxclone"
    description = "Images and clones disks and partitions, in a few clicks."
    FLAVORS = [FlavorInfo("standard", "Live")]
    PAGE = "https://foxclone.org/downloads.html"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        found = [(m, urljoin(self.PAGE, h)) for h in hrefs(_page(self, self.PAGE).text) for m in
                 [re.fullmatch(r"foxclone(\d+(?:-\d+)?)[a-z]?-[a-z]+\.iso", h.rsplit("/", 1)[-1])] if m]
        if not found:
            raise ScrapeError(self.name, "no current image on its download page")
        newest, url = max(found, key=lambda f: version_key(f[0].group(1)))
        return DownloadInfo(version=newest.group(1), url=url, filename=newest.group(0))


class FreeDOSRecipe(DistroRecipe):
    key = "freedos"
    name = "FreeDOS"
    description = "DOS for firmware updates and old programs. Starts on computers with a legacy BIOS only."
    FLAVORS = [FlavorInfo("live", "LiveCD (legacy BIOS)")]
    NEEDS = "unpack"
    PAGE = "https://www.freedos.org/download/"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        found = [m for m in (re.fullmatch(r"https://download\.freedos\.org/(\d+\.\d+)/(FD\d+-LiveCD\.zip)", h)
                             for h in hrefs(_page(self, self.PAGE).text)) if m]
        if not found:
            raise ScrapeError(self.name, "no current LiveCD on its download page")
        newest = max(found, key=lambda m: version_key(m.group(1)))
        version, packed = newest.groups()
        return DownloadInfo(version=version, url=newest.group(0), filename=f"FreeDOS-{version}-LiveCD.iso",
                            archive="zip",
                            sha256=published_sha256(self.get_session(),
                                                    f"https://download.freedos.org/{version}/verify.txt", packed, self.name),
                            # Beside it is the image of a boot floppy.
                            **({"member": r"(?:.*/)?FD\d+LIVE\.iso"} if can("unpack") else {}))


class UEFIShellRecipe(DistroRecipe):
    key = "uefi_shell"
    name = "UEFI Shell"
    description = "The command line of the firmware, for updates and repairs. Secure Boot has to be off."
    FLAVORS = [FlavorInfo("release", "Shell", **ANY_ARCH)]

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        tag, assets = self.github_latest("pbatard/UEFI-Shell")
        for asset in assets:
            m = re.fullmatch(r"UEFI-Shell-[\d.]+-(\d{2}H\d)-RELEASE\.iso", str(asset.get("name")))
            if m and m.group(1) == tag:
                return DownloadInfo(version=tag, url=asset["browser_download_url"], filename=m.group(0),
                                    sha256=_digest(asset))
        raise ScrapeError(self.name, "its latest release has no image")


class ChromeOSFlexRecipe(DistroRecipe):
    key = "chromeos_flex"
    name = "ChromeOS Flex"
    description = "Google's system for the web, for PCs and Macs with UEFI. Free, under Google's terms."
    FLAVORS = [FlavorInfo("stable", "Stable")]
    NEEDS = "unpack"
    FEED = "https://dl.google.com/dl/edgedl/chromeos/recovery/cloudready_recovery2.json"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        try:
            images = [i for i in _page(self, self.FEED).json() if i.get("channel") == "STABLE"]
        except (ValueError, AttributeError, TypeError) as e:
            raise ScrapeError(self.name, f"its release feed makes no sense ({e})")
        found = [(i, m) for i in images for m in [re.fullmatch(
            r"(chromeos_(\d+(?:\.\d+)+)_reven_recovery_stable-channel_\S+)\.bin", str(i.get("file")))] if m]
        if not found:
            raise ScrapeError(self.name, "no stable image in its release feed")
        image, m = max(found, key=lambda f: version_key(f[1].group(2)))
        url = str(image.get("url"))
        if not re.match(r"https://dl\.google\.com/\S+\.zip$", url):
            raise ScrapeError(self.name, "its release feed gives no address for the image")
        # The SHA-1 is that of the zip.
        sha1 = str(image.get("sha1") or "").lower()
        return DownloadInfo(version=m.group(2), url=url, archive="zip", filename=m.group(1) + ".img",
                            **({"member": r"(?:.*/)?[^/]+\.bin",
                                "sha1": sha1 if re.fullmatch(r"[0-9a-f]{40}", sha1) else ""} if can("unpack") else {}))


class SteamOSRecipe(DistroRecipe):
    key = "steamos"
    name = "SteamOS Recovery"
    description = "Repairs or reinstalls a Steam Deck. Needs Ventoy 1.1.18 or newer. Under Valve's terms."
    FLAVORS = [FlavorInfo("deck", "Steam Deck")]
    NEEDS = "unpack"
    # Leads to the current image. Another device's are in the same folder.
    LATEST = "https://steamdeck-images.steamos.cloud/recovery/steamdeck-repair-latest.img.zip"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        try:
            r = self.get_session().head(self.LATEST, timeout=20, allow_redirects=True)
            r.raise_for_status()
        except Exception as e:
            log.warning(f"[{self.name}] {e}")
            raise ScrapeError(self.name, f"could not follow Valve's link ({e})")
        m = re.fullmatch(r"https://[a-z0-9.-]+\.steamos\.cloud/\S*/"
                         r"(steamdeck-(?:oobe-)?repair-(\d{8}\.\d+)-(\d+(?:\.\d+)+)\.img)\.zip", r.url)
        if not m:
            raise ScrapeError(self.name, "Valve's link leads to something else than an image")
        return DownloadInfo(version=f"{m.group(3)} ({m.group(2)})", url=r.url, archive="zip", filename=m.group(1))
