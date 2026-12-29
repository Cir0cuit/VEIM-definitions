import re
from urllib.parse import urljoin
from veim_definitions.common import (
    ANY_ARCH, ARM64, KNOWS_ARM64, SOURCEFORGE_PATHS, X86_64, DistroRecipe, DownloadInfo, FlavorInfo, ScrapeError, hrefs,
    published_sha256, sha256_in, sourceforge_rss, version_key)
from veim_definitions.common import log


# SourceForge answers a browser's user agent with a 403 page, so checksums
# are asked for as curl, as sourceforge_rss does.
_CURL = {"User-Agent": "curl/8.4.0"}


def _github_sha256(asset: dict) -> str:
    """The SHA-256 GitHub records for a release asset; "" for one uploaded
    before GitHub kept a digest."""
    digest = asset.get("digest") or ""
    return digest[len("sha256:"):] if digest.startswith("sha256:") else ""


def _checksums_release(session, distro: str, url: str, pattern: str, filename: str):
    """(version, filename, sha256) of the newest image a CHECKSUMS.TXT names.

    Clonezilla and GParted Live publish one per branch, naming the branch's
    current build under MD5SUMS, SHA1SUMS, SHA256SUMS, SHA512SUMS, B2SUMS and
    B3SUMS headings. It names one build today; every match is still compared
    by number, so a file that lists two gives the newer rather than the first.
    """
    try:
        resp = session.get(url, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        log.warning(f"[{distro}] Scrape error: {e}")
        raise ScrapeError(distro, f"could not read {url} ({e})")
    versions = set(re.findall(pattern, resp.text))
    if not versions:
        raise ScrapeError(distro, f"{url} names no image")
    ver = max(versions, key=version_key)
    fname = filename.format(ver)
    # A BLAKE3 sum is 64 hex digits as well, so only the SHA256SUMS block will do.
    block = resp.text.partition("### SHA256SUMS:")[2].partition("###")[0]
    return ver, fname, sha256_in(block, fname)


class ClonezillaRecipe(DistroRecipe):
    key = "clonezilla"
    name = "Clonezilla"
    description = "Bare-metal partition and disk imaging / cloning tool."

    FLAVORS = [
        FlavorInfo("alternative", "Alternative Stable (Ubuntu Base)"),
        FlavorInfo("stable", "Standard Stable (Debian Base)")
    ]

    SOURCEFORGE = "https://downloads.sourceforge.net/project/clonezilla/clonezilla_live_{}/{}/{}"
    # The project's own host, at Taiwan's National Center for High-performance
    # Computing: a folder per branch, holding that branch's current build.
    NCHC = {"alternative": "https://free.nchc.org.tw/clonezilla-live/alternative/stable/",
            "stable": "https://free.nchc.org.tw/clonezilla-live/stable/"}

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        if flavor_id not in ("alternative", "stable"):
            raise ScrapeError(self.name, f"unknown Clonezilla image {flavor_id!r}")
        # The branch's own CHECKSUMS.TXT is what clonezilla.org links as that
        # branch's current build; the testing branches have their own.
        session = self.get_session()
        ver, fname, sha256 = _checksums_release(
            session, self.name,
            f"https://clonezilla.org/downloads/{flavor_id}/data/CHECKSUMS.TXT",
            r'clonezilla-live-(\S+?)-amd64\.iso', "clonezilla-live-{}-amd64.iso")
        # clonezilla.org sends every download to SourceForge, which can be
        # days behind a release: 3.3.5-11 and 20261214-stonking were announced
        # and still answered 404 there. Then the build is on the project's own
        # host only. SourceForge redirects to a mirror for a file it has.
        url = self.SOURCEFORGE.format(flavor_id, ver, fname)
        try:
            missing = session.head(url, timeout=15, headers=_CURL, allow_redirects=False).status_code == 404
        except Exception as e:
            log.warning(f"[Clonezilla] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not ask SourceForge for {fname} ({e})")
        if missing:
            url = self.NCHC[flavor_id] + fname
        return DownloadInfo(version=ver, filename=fname, sha256=sha256, url=url)


class GPartedRecipe(DistroRecipe):
    key = "gparted"
    name = "GParted Live"
    description = "Complete partition manager for resizing, copying, and creating partitions."

    FLAVORS = [
        FlavorInfo("standard", "Live AMD64")
    ]

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        # The CHECKSUMS.TXT gparted.org/download.php links for the stable
        # branch, rather than the first ISO named anywhere on that page.
        ver, fname, sha256 = _checksums_release(
            self.get_session(), self.name, "https://gparted.org/gparted-live/stable/CHECKSUMS.TXT",
            r'gparted-live-(\d+(?:\.\d+)*-\d+)-amd64\.iso', "gparted-live-{}-amd64.iso")
        return DownloadInfo(
            version=ver, filename=fname, sha256=sha256,
            url=f"https://downloads.sourceforge.net/project/gparted/gparted-live-stable/{ver}/{fname}")


class RescuezillaRecipe(DistroRecipe):
    key = "rescuezilla"
    name = "Rescuezilla"
    description = "The Swiss Army knife of system recovery with a friendly point-and-click GUI."

    FLAVORS = [
        FlavorInfo("standard", "Standard 64-bit")
    ]

    API = "https://api.github.com/repos/rescuezilla/rescuezilla/releases/latest"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        # Each release is built on several Ubuntu bases, one ISO apiece
        # (rescuezilla-2.6.2-64bit.noble.iso ... .resolute.iso), and GitHub
        # lists them alphabetically: the first 64-bit ISO is whichever codename
        # sorts first - noble for 2.6.2, focal for 2.6.1 - not the newest base
        # nor the one upstream recommends. The release notes open by naming
        # that one, which github_latest does not return, hence the API here.
        try:
            r = self.get_session().get(self.API, timeout=15)
            r.raise_for_status()
            release = r.json()
        except Exception as e:
            log.warning(f"[Rescuezilla] GitHub API error: {e}")
            raise ScrapeError(self.name, f"could not read the Rescuezilla release feed ({e})")
        tag = str(release.get("tag_name", ""))
        m = re.search(rf'rescuezilla-{re.escape(tag)}-64bit\.[a-z]+\.iso', release.get("body") or "")
        assets = {a.get("name"): a for a in release.get("assets", [])}
        if not tag or not m or m.group(0) not in assets:
            raise ScrapeError(self.name, f"the Rescuezilla {tag} release notes name no 64-bit ISO it carries")
        asset = assets[m.group(0)]
        return DownloadInfo(version=tag, url=asset.get("browser_download_url"),
                            filename=m.group(0), sha256=_github_sha256(asset))


class ShredOSRecipe(DistroRecipe):
    key = "shredos"
    name = "ShredOS"
    description = "Fast, autonomous disk wiping utility supporting DoD 5220.22-M, Gutmann, and Blancco."

    FLAVORS = [
        FlavorInfo("standard", "Standard x86-64"),
        FlavorInfo("lite", "Lite x86-64"),
    ]

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        tag, assets = self.github_latest("PartialVolume/shredos.x86_64")
        # A release carries i686 and x86-64 builds, each as .img and .iso, in
        # full, _lite and _plus-partition editions. The whole name pins the
        # x86-64 .img of the flavor's edition, which a substring test only
        # found because GitHub happens to list it first. 0.37 and 0.38 had no
        # "v" before their number, and 0.37 a Buildroot point release
        # (2024.02.2_26.0).
        edition = "_lite" if flavor_id == "lite" else ""
        pattern = (r'shredos-\d{4}\.\d+(?:\.\d+)?_\d+(?:\.\d+)?_x86-64_v?\d+(?:\.\d+)*_\d{8}'
                   + edition + r'\.img')
        for asset in assets:
            aname = asset.get("name", "")
            if re.fullmatch(pattern, aname):
                return DownloadInfo(version=tag, url=asset.get("browser_download_url"), filename=aname,
                                    sha256=_github_sha256(asset))
        raise ScrapeError(self.name, f"the ShredOS release feed listed no x86-64{edition} image")


class NetbootRecipe(DistroRecipe):
    key = "netboot"
    name = "netboot.xyz"
    description = ("Boot almost any operating system directly over the network via iPXE; "
                   "the .efi editions start in UEFI mode only.")

    FLAVORS = [
        FlavorInfo("standard", "Standard ISO"),
        FlavorInfo("sb", "Secure Boot ISO"),
        FlavorInfo("efi", "UEFI (.efi)"),
        FlavorInfo("snp", "UEFI SNP (.efi)"),
        FlavorInfo("legacy", "Legacy ISO (no USB NIC drivers)"),
        FlavorInfo("multiarch", "Multiarch ISO (x86-64 and ARM64)", **ANY_ARCH),
    ]

    def arm64_flavors(self):
        """Two were in the catalog before VEIM told processors apart, under
        these ids, and are shown to every VEIM."""
        if not KNOWS_ARM64:
            return [FlavorInfo("arm64", "ARM64 UEFI (.efi)"),
                    FlavorInfo("sb-arm64", "Secure Boot ARM64 ISO")]
        return [FlavorInfo("standard-arm64", "Standard ISO", arch="arm64"),
                FlavorInfo("sb-arm64", "Secure Boot ISO", arch="arm64"),
                FlavorInfo("arm64", "UEFI (.efi)", arch="arm64"),
                FlavorInfo("snp-arm64", "UEFI SNP (.efi)", arch="arm64")]

    def edition_for(self, flavor_id: str):
        return flavor_id, X86_64        # _ASSET below names them all

    # flavor -> the part of upstream's name between "netboot.xyz" and the extension
    _ASSET = {"standard": ("", ".iso"), "sb": ("-sb", ".iso"), "efi": ("", ".efi"),
              "snp": ("-snp", ".efi"), "arm64": ("-arm64", ".efi"),
              "sb-arm64": ("-sb-arm64", ".iso"), "legacy": ("-legacy", ".iso"),
              "standard-arm64": ("-arm64", ".iso"), "snp-arm64": ("-arm64-snp", ".efi"),
              "multiarch": ("-multiarch", ".iso")}

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        if flavor_id not in self._ASSET:
            raise ScrapeError(self.name, f"unknown netboot.xyz image {flavor_id!r}")
        edition, ext = self._ASSET[flavor_id]
        aname = f"netboot.xyz{edition}{ext}"
        tag, assets = self.github_latest("netbootxyz/netboot.xyz")
        if not re.fullmatch(r'v?\d+(\.\d+)+', tag):
            raise ScrapeError(self.name, f"the latest netboot.xyz release is tagged {tag!r}, not a version")
        urls = {a.get("name"): a.get("browser_download_url") for a in assets}
        if aname not in urls:
            raise ScrapeError(self.name, f"the latest netboot.xyz release carries no {aname}")

        # A checksum the release does not list is a download left unverified,
        # not a release refused - as for Bazzite.
        sums_url = urls.get("netboot.xyz-sha256-checksums.txt")
        sha256 = published_sha256(self.get_session(), sums_url, aname, self.name) if sums_url else ""

        # Upstream's names are the same for every release; saved as they are,
        # nothing on the drive would say which one it holds.
        version = tag.lstrip("v")
        return DownloadInfo(version=version, url=urls[aname], sha256=sha256,
                            filename=f"netboot.xyz{edition}-{version}{ext}")


class SystemRescueRecipe(DistroRecipe):
    key = "systemrescue"
    name = "SystemRescue"
    description = "Arch-based rescue toolkit for repairing and administering a broken system."

    FLAVORS = [
        FlavorInfo("standard", "Live AMD64"),
    ]

    # The project's own page. Its SourceForge mirror gets a release days
    # later: 13.04 was here on 2026-12-19 and SourceForge still ended at 13.03.
    PAGE = "https://www.system-rescue.org/Download/"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        session = self.get_session()
        try:
            r = session.get(self.PAGE, timeout=20)
            r.raise_for_status()
        except Exception as e:
            log.warning(f"[SystemRescue] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not read system-rescue.org ({e})")

        # The newest release folder first, then its image. The newest image
        # under today's name is the newest release only while the name holds:
        # a next release named differently would leave an older one that the
        # page still links offering the previous one. A folder that is not a
        # plain version would be a pre-release.
        links = [urljoin(self.PAGE, h) for h in hrefs(r.text)]
        folders = {m.group(1) for u in links if (m := re.search(r'/releases/(\d+(?:\.\d+)+)/[^/]+$', u))}
        if not folders:
            raise ScrapeError(self.name, "no release listed on system-rescue.org")
        ver = max(folders, key=version_key)
        fname = f"systemrescue-{ver}-amd64.iso"
        urls = sorted(u for u in links if u.endswith(f"/releases/{ver}/{fname}"))
        if not urls:
            raise ScrapeError(self.name, f"SystemRescue {ver} lists no {fname} on system-rescue.org")
        return DownloadInfo(version=ver, url=urls[0], filename=fname, sha256=published_sha256(
            session, f"https://www.system-rescue.org/releases/{ver}/{fname}.sha256", fname, self.name))


class MemtestRecipe(DistroRecipe):
    key = "memtest"
    name = "Memtest86+"
    description = "Stand-alone memory tester that boots before any operating system."

    FLAVORS = [
        FlavorInfo("x86_64", "64-bit"),
        FlavorInfo("grub", "64-bit (GRUB)"),
    ]
    ARM64_FLAVORS = {"standard": "Standard", "grub": "GRUB"}

    _SUFFIX = {"x86_64": "x86_64", "grub": "x86_64.grub"}
    _ARM64_SUFFIX = {"standard": "arm64", "grub": "arm64.grub"}

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        edition, cpu = self.edition_for(flavor_id)
        suffix = (self._ARM64_SUFFIX if cpu is ARM64 else self._SUFFIX).get(edition)
        if not suffix:
            raise ScrapeError(self.name, f"unknown Memtest86+ image {flavor_id!r}")
        # The page links the x86 images only; the ARM64 ones lie beside them.
        linked = "x86_64" if cpu is ARM64 else suffix

        session = self.get_session()
        try:
            page = session.get("https://www.memtest.org/", timeout=25)
            page.raise_for_status()
            versions = set(re.findall(rf'mt86plus_(\d+(?:\.\d+)*)_{re.escape(linked)}\.iso\.zip',
                                      page.text))
        except Exception as e:
            log.warning(f"[Memtest86+] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not read memtest.org ({e})")
        if not versions:
            raise ScrapeError(self.name, "no current release listed on memtest.org")

        ver = max(versions, key=version_key)
        zip_name = f"mt86plus_{ver}_{suffix}.iso.zip"
        sha256 = published_sha256(session, f"https://www.memtest.org/download/v{ver}/sha256sum.txt", zip_name,
                                  self.name, headers=_CURL)
        if cpu is ARM64 and not sha256:
            # Nothing else says that this release has one.
            raise ScrapeError(self.name, f"the checksums of {ver} name no {zip_name}")
        # Upstream publishes no plain .iso, and Ventoy cannot boot a .zip, so
        # the downloader unpacks this one - after checking the .zip, which is
        # what upstream's sum is of.
        return DownloadInfo(
            version=ver,
            url=f"https://www.memtest.org/download/v{ver}/{zip_name}",
            filename=f"memtest86plus-{ver}-{suffix}.iso",
            archive="zip",
            sha256=sha256,
        )


class SuperGrub2Recipe(DistroRecipe):
    key = "supergrub2"
    name = "Super GRUB2 Disk"
    description = "Boots an installed system whose own bootloader is broken or missing."

    # flavor -> its image in a release folder, by version. The Secure Boot
    # build (shim and signed GRUB) is published only as a zipped USB image,
    # which the downloader unpacks; the "classic" builds are plain ISOs.
    IMAGES = {
        "multiarch": "supergrub2-classic-{}-multiarch-CD.iso",
        "x86_64-efi": "supergrub2-classic-{}-x86_64_efi-CD.iso",
        "i386-pc": "supergrub2-classic-{}-i386_pc-CD.iso",
        "i386-efi": "supergrub2-classic-{}-i386_efi-CD.iso",
        "usb": "supergrub2-{}-multiarch-USB.img.zip",
    }

    FLAVORS = [
        FlavorInfo("multiarch", "Hybrid (BIOS and UEFI)"),
        FlavorInfo("x86_64-efi", "64-bit UEFI"),
        FlavorInfo("i386-pc", "Legacy BIOS"),
        FlavorInfo("i386-efi", "32-bit UEFI"),
        FlavorInfo("usb", "Multiarch USB image (Secure Boot)"),
    ]

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        image = self.IMAGES.get(flavor_id)
        if image is None:
            raise ScrapeError(self.name, f"unknown Super GRUB2 Disk image {flavor_id!r}")
        session = self.get_session()
        try:
            paths = re.findall(SOURCEFORGE_PATHS, sourceforge_rss(session, "supergrub2", "limit=100"))
        except Exception as e:
            log.warning(f"[Super GRUB2 Disk] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not read the SourceForge file list ({e})")

        # The newest release folder first, then its image for the flavor.
        # The newest image under today's name is the newest release only
        # while the name holds: a next release named differently would leave
        # this one's files, still in the feed, offering this one.
        # Finals only: betas are published as "2.06s5-beta1" in the same tree.
        finals = {m.group(1) for path in paths if (m := re.fullmatch(r'/(\d+\.\d+s\d+)/.+', path))}
        if not finals:
            raise ScrapeError(self.name, "no released Super GRUB2 Disk listed on SourceForge")
        ver = max(finals, key=version_key)
        fname = image.format(ver)
        path = next((p for p in paths if p.startswith(f"/{ver}/") and p.endswith("/" + fname)), None)
        if path is None:
            raise ScrapeError(self.name, f"Super GRUB2 Disk {ver} lists no {fname} on SourceForge")
        zipped = fname.endswith(".zip")
        return DownloadInfo(
            version=ver, filename=fname[:-len(".zip")] if zipped else fname,
            url=f"https://downloads.sourceforge.net/project/supergrub2{path}",
            archive="zip" if zipped else "",
            sha256=published_sha256(
                session, f"https://downloads.sourceforge.net/project/supergrub2/{ver}/SHA256SUMS", fname,
                self.name, headers=_CURL))


class HrmpfRecipe(DistroRecipe):
    key = "hrmpf"
    name = "hrmpf"
    description = "Void Linux-based rescue system: a console packed with repair and recovery tools."

    FLAVORS = [FlavorInfo("standard", "x86_64")]
    ARM64_FLAVORS = {"standard": "Standard"}

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        _, cpu = self.edition_for(flavor_id)
        _, assets = self.github_latest("leahneukirchen/hrmpf")
        for asset in assets:
            m = re.fullmatch(rf'hrmpf-{cpu.rpm}-(\d{{8}})\.iso', asset.get("name", ""))
            if m:
                return DownloadInfo(version=m.group(1), url=asset.get("browser_download_url"),
                                    filename=asset["name"], sha256=_github_sha256(asset))
        raise ScrapeError(self.name, f"the latest hrmpf release carries no {cpu.rpm} ISO")
