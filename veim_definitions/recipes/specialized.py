import re
from veim_definitions.common import (
    SOURCEFORGE_PATHS, X86_64, DistroRecipe, DownloadInfo, FlavorInfo, ScrapeError, hrefs,
    published_sha256, sourceforge_rss, version_key, can)
from veim_definitions.common import log


class ArtixRecipe(DistroRecipe):
    key = "artix"
    name = "Artix Linux"
    description = "Rolling-release Arch derivative with OpenRC in place of systemd."

    FLAVORS = [
        FlavorInfo("plasma-openrc", "KDE Plasma (OpenRC)"),
        FlavorInfo("xfce-openrc", "Xfce Edition (OpenRC)"),
        FlavorInfo("base-openrc", "Base Edition (OpenRC)"),
        FlavorInfo("cinnamon-openrc", "Cinnamon Edition (OpenRC)"),
        FlavorInfo("mate-openrc", "MATE Edition (OpenRC)"),
        FlavorInfo("lxqt-openrc", "LXQt Edition (OpenRC)"),
        FlavorInfo("lxde-openrc", "LXDE Edition (OpenRC)"),
        FlavorInfo("community-gtk-openrc", "Community GTK (OpenRC)"),
        FlavorInfo("community-qt-openrc", "Community Qt (OpenRC)"),
    ]

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        # The two Artix entries read one listing; each serves only its own inits.
        if flavor_id not in {f.id for f in self.FLAVORS}:
            raise ScrapeError(self.name, f"no such edition: {flavor_id}")
        session = self.get_session()
        sub = flavor_id.lower()

        try:
            r = session.get("https://download.artixlinux.org/iso/", timeout=8)
            r.raise_for_status()
        except Exception as e:
            # Not an empty listing: Cloudflare in front of the mirror answers
            # 403 to some networks, and that has to say so.
            log.warning(f"[Artix] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not reach download.artixlinux.org ({e})")

        # Every image of this edition the directory holds, newest taken. The
        # first link found is only the newest for as long as the mirror keeps
        # nothing older beside it.
        found = {}
        for h in hrefs(r.text):
            parts = h.split("/")
            m = re.fullmatch(rf'artix-{re.escape(sub)}-(\d{{8}})-x86_64\.iso', parts[-1])
            # Only what sits in an /iso/ directory, whichever mirror. The page
            # also links weekly-iso/ and testing-iso/ builds, and those are
            # usually the newest thing on it; naming each one to skip lets the
            # next such directory through.
            if m and (len(parts) == 1 or parts[-2] == "iso"):
                found[m.group(1)] = h
        if not found:
            raise ScrapeError(self.name, f"no current {sub} ISO listed on download.artixlinux.org")
        ver = max(found, key=int)
        fname = found[ver].split("/")[-1]
        # The page links most release images on mirror3, which answered 403
        # to GitHub's runners; this host holds every /iso/ release image the
        # page links, and the checksums for them.
        url = f"https://download.artixlinux.org/iso/{fname}"
        sha256 = published_sha256(session, "https://download.artixlinux.org/iso/sha256sums", fname, self.name)
        return DownloadInfo(version=ver, url=url, filename=fname, sha256=sha256)


class ArtixOtherInitRecipe(ArtixRecipe):
    """The same release directory, the images built on Artix's other init systems."""
    key = "artix_other_init"
    name = "Artix Linux (dinit, runit, s6)"
    # "Artix Linux Base Edition (runit)", not the entry's name and the init twice.
    edition_prefix = "Artix Linux"
    description = "Rolling-release Arch derivative with dinit, runit or s6 in place of systemd."

    FLAVORS = [
        FlavorInfo("base-runit", "Base Edition (runit)"),
        FlavorInfo("base-dinit", "Base Edition (dinit)"),
        FlavorInfo("plasma-dinit", "KDE Plasma (dinit)"),
        FlavorInfo("xfce-dinit", "Xfce Edition (dinit)"),
        FlavorInfo("cinnamon-dinit", "Cinnamon Edition (dinit)"),
        FlavorInfo("mate-dinit", "MATE Edition (dinit)"),
        FlavorInfo("lxqt-dinit", "LXQt Edition (dinit)"),
        FlavorInfo("lxde-dinit", "LXDE Edition (dinit)"),
        FlavorInfo("base-s6", "Base Edition (s6)"),
    ]


class SparkyRecipe(DistroRecipe):
    key = "sparky"
    name = "SparkyLinux"
    description = "Fast, lightweight Debian-based operating system designed for old and modern hardware."

    FLAVORS = [
        FlavorInfo("xfce", "Xfce Edition"),
        FlavorInfo("kde", "KDE Plasma Edition"),
        FlavorInfo("lxqt", "LXQt Edition"),
        FlavorInfo("mate", "MATE Edition"),
        FlavorInfo("minimalgui", "MinimalGUI (Openbox)"),
        FlavorInfo("minimalcli", "MinimalCLI"),
    ]

    PAGE = "https://sparkylinux.org/download/stable/"
    # Each line has its own version shape (8.4 against 2026.09), so a page
    # that links the other line's image cannot pass it off as this one's.
    VERSION = r'\d{1,2}\.\d+'
    # What a flavor id carries in front of the edition's name in the image's.
    PREFIX = ""

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        if flavor_id not in {f.id for f in self.FLAVORS}:
            raise ScrapeError(self.name, f"unknown Sparky edition {flavor_id!r}")
        target = flavor_id[len(self.PREFIX):].lower()

        session = self.get_session()
        try:
            r = session.get(self.PAGE, timeout=15)
            r.raise_for_status()
        except Exception as e:
            log.warning(f"[Sparky] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not reach sparkylinux.org ({e})")

        # The pages link each image twice, the direct ISO on archive.org and
        # SourceForge's /download page, beside its .sig, .allsums.txt and
        # .torrent; only the ISO itself is a release.
        links = hrefs(r.text)
        found = {}
        for h in links:
            m = re.fullmatch(rf'sparkylinux-({self.VERSION})-x86_64-{re.escape(target)}\.iso',
                             h.removesuffix("/download").rsplit("/", 1)[-1])
            if m:
                found.setdefault(m.group(1), []).append(h)
        if not found:
            raise ScrapeError(self.name, f"no current {target} ISO listed on {self.PAGE}")

        # The newest by number, not the first listed: a page that keeps the
        # previous point release beside the new one lists either first. Of the
        # two links to one release, the direct ISO over SourceForge's
        # /download redirect.
        version = max(found, key=version_key)
        url = max(found[version], key=lambda h: not h.endswith("/download"))
        fname = url.removesuffix("/download").rsplit("/", 1)[-1]

        # SourceForge keeps each image's checksums beside it, in the edition's
        # folder (base, cli, kde, gameover...), which only the page's links
        # there name. A browser User-Agent gets a Cloudflare challenge there
        # instead of the file.
        sha256 = ""
        for h in links:
            m = re.fullmatch(rf'https://sourceforge\.net/projects/sparkylinux/files/([\w.-]+)/'
                             rf'{re.escape(fname)}(?:\.allsums\.txt)?/download', h)
            if m:
                sha256 = published_sha256(
                    session, f"https://downloads.sourceforge.net/project/sparkylinux/{m.group(1)}/"
                             f"{fname}.allsums.txt", fname, self.name, headers={"User-Agent": "curl/8.4.0"})
                break
        return DownloadInfo(version=version, url=url, filename=fname, sha256=sha256)


class SparkyRollingRecipe(SparkyRecipe):
    key = "sparky_rolling"
    name = "SparkyLinux Rolling"
    description = ("SparkyLinux's rolling line, built on Debian testing and released as "
                   "dated snapshots, with gaming, multimedia and rescue editions.")

    FLAVORS = [
        FlavorInfo("rolling-xfce", "Xfce"),
        FlavorInfo("rolling-kde", "KDE Plasma"),
        FlavorInfo("rolling-lxqt", "LXQt"),
        FlavorInfo("rolling-mate", "MATE"),
        FlavorInfo("rolling-minimalgui", "MinimalGUI (Openbox)"),
        FlavorInfo("rolling-minimalcli", "MinimalCLI"),
        FlavorInfo("rolling-gameover", "GameOver"),
        FlavorInfo("rolling-multimedia", "Multimedia"),
        FlavorInfo("rolling-rescue", "Rescue"),
        FlavorInfo("rolling-minimalgui-labwc", "MinimalGUI (Labwc)"),
    ]

    PAGE = "https://sparkylinux.org/download/rolling/"
    VERSION = r'\d{4}\.\d{2}'
    PREFIX = "rolling-"


class TailsRecipe(DistroRecipe):
    key = "tails"
    name = "Tails"
    description = "The Amnesic Incognito Live System — privacy-preserving OS routing all traffic through Tor."

    FLAVORS = [
        FlavorInfo("standard", "Standard ISO")
    ]

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        session = self.get_session()
        try:
            r = session.get("https://tails.net/install/download/", timeout=8)
            r.raise_for_status()
        except Exception as e:
            log.warning(f"[Tails] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not reach tails.net ({e})")

        # Every stable image the page links, newest by number: while a release
        # rolls out, or in an upgrade note, the previous one can be listed
        # first. The directory and the file have to name the same release.
        found = [m for m in re.findall(
            r'https://download\.tails\.net/tails/stable/tails-amd64-([\d.]+)/tails-amd64-([\d.]+)\.iso', r.text)
            if m[0] == m[1]]
        if not found:
            raise ScrapeError(self.name, "no current stable release listed on download.tails.net")
        ver = max((m[0] for m in found), key=version_key)
        fname = f"tails-amd64-{ver}.iso"
        url = f"https://download.tails.net/tails/stable/tails-amd64-{ver}/{fname}"
        return DownloadInfo(version=ver, url=url, filename=fname, sha256=self._sha256(session, url))

    LATEST = "https://tails.net/install/v2/Tails/amd64/stable/latest.json"

    def _sha256(self, session, url: str) -> str:
        """The hash Tails publishes for exactly `url`, or "".

        latest.json lists each image of the current release with its URL and
        hash. Matched on the whole URL, which carries the version: if it
        already describes a newer release than the download page, nothing
        matches and the image downloads unverified, as before - never checked
        against another release's hash, which would fail a good download.
        Any trouble reading it costs the check, never the release.
        """
        try:
            r = session.get(self.LATEST, timeout=8)
            r.raise_for_status()
            for inst in r.json().get("installations", []):
                for path in inst.get("installation-paths", []):
                    for target in path.get("target-files", []):
                        sha = str(target.get("sha256", "")).lower()
                        if target.get("url") == url and re.fullmatch(r"[0-9a-f]{64}", sha):
                            return sha
        except Exception as e:
            log.warning(f"[Tails] No checksum from latest.json: {e}")
        return ""


class FydeOSRecipe(DistroRecipe):
    key = "fydeos"
    name = "FydeOS"
    description = "Cloud-first ChromeOS fork with Android subsystem and Linux container support."

    FLAVORS = [
        FlavorInfo("iris", "Intel Modern (6th - 14th Gen)"),
        FlavorInfo("apu", "AMD Graphics & APUs"),
        FlavorInfo("slim", "Intel Slim (Celeron & Pentium)"),
        FlavorInfo("surface-go", "Surface Go"),
        FlavorInfo("surface-go2", "Surface Go 2"),
        FlavorInfo("surface-go3", "Surface Go 3"),
        FlavorInfo("surface-go4", "Surface Go 4"),
        FlavorInfo("surface-pro4", "Surface Pro 4"),
        FlavorInfo("surface-pro5", "Surface Pro 5"),
        FlavorInfo("surface-pro6", "Surface Pro 6"),
        FlavorInfo("surface-pro7", "Surface Pro 7"),
        FlavorInfo("surface-pro7plus", "Surface Pro 7+"),
        FlavorInfo("surface-pro8", "Surface Pro 8"),
    ]

    # Published as a disk image named .bin, in a zip. Ventoy lists only .img.
    NEEDS = "unpack"

    # flavor -> its download page: the PC editions under /download/pc/, the
    # "FydeOS for You" builds for one device under /download/device/.
    PAGES = {"iris": "pc/intel-iris", "apu": "pc/apu", "slim": "pc/intel-slim",
             "surface-go": "device/surface-go", "surface-go2": "device/surface-go2",
             "surface-go3": "device/surface-go3", "surface-go4": "device/surface-go4",
             "surface-pro4": "device/surface-pro4", "surface-pro5": "device/surface-pro5",
             "surface-pro6": "device/surface-pro6", "surface-pro7": "device/surface-pro7",
             "surface-pro7plus": "device/surface-pro7p", "surface-pro8": "device/surface-pro8"}

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        session = self.get_session()
        try:
            r = session.get(f"https://fydeos.io/download/{self.PAGES[flavor_id]}/", timeout=8)
            r.raise_for_status()
        except Exception as e:
            log.warning(f"[FydeOS] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not reach fydeos.io ({e})")

        # Every image the page links, by the version in its name. A link with
        # none ("/latest/FydeOS_for_PC_iris.zip") says nothing a later check
        # could compare, so it is never the answer; and the newest by number,
        # since the page may keep an earlier build for older hardware.
        found = []
        for h in hrefs(r.text):
            fname = h.split("/")[-1]
            # Only what follows the version in a final's name ("-io.bin.zip");
            # "_v24.0-beta-io.bin.zip" is not 24.0.
            m = re.search(r'_v(\d+(?:\.\d+)*(?:-SP\d+)?)(?=-io|\.bin|\.zip)', fname)
            if "download.fydeos.io" in h and fname.endswith(".zip") and m:
                found.append((m.group(1), h, fname))
        if not found:
            raise ScrapeError(self.name, f"fydeos.io listed no {flavor_id} image carrying a version")
        ver, url, fname = max(found, key=lambda f: version_key(f[0]))
        return DownloadInfo(version=ver, url=url, filename=re.sub(r"(?:\.bin)?\.zip$", ".img", fname),
                            archive="zip", sha256=self._sha256(r.text, fname),
                            # Named only for a VEIM that knows the field.
                            **({"member": r"(?:.*/)?[^/]+\.(?:bin|img)"} if can("unpack") else {}))

    @staticmethod
    def _sha256(html: str, fname: str) -> str:
        """The SHA-256 the page gives under this very file's name: it shows
        one, of the .bin.zip, beside the name it is of."""
        m = re.search(r'data-release-field="file-name"[^>]*>\s*' + re.escape(fname) + r'\s*<'
                      r'(?:(?!data-release-field="file-name").)*?'
                      r'data-release-field="checksum"[^>]*>\s*([0-9a-fA-F]{64})\s*<', html, re.S)
        return m.group(1).lower() if m else ""


class HackerOSRecipe(DistroRecipe):
    key = "hackeros"
    name = "HackerOS"
    description = "Comprehensive penetration testing and ethical hacking distribution built for cybersecurity professionals."

    FLAVORS = [
        FlavorInfo("lts", "LTS Edition"),
        FlavorInfo("official", "Official Edition"),
        FlavorInfo("cybersecurity", "Cybersecurity Edition"),
        FlavorInfo("gaming", "Gaming Edition"),
        FlavorInfo("gnome", "Official: GNOME"),
        FlavorInfo("xfce", "Official: Xfce"),
        FlavorInfo("nvidia", "NVIDIA"),
    ]

    # Folder and the filename marker that identifies each edition. The
    # "official" build carries no marker, so it is matched by elimination.
    #
    # Each edition keeps its own schedule (the project's README): LTS ships
    # with x.0 releases, GNOME and Xfce with x.0 and x.5, Gaming with x.3 and
    # x.7, and Cybersecurity follows Debian Stable rather than Testing. So an
    # edition's newest image is its current one even when Official has moved
    # on, and the next build is offered as an update when it lands. Hydra
    # (Official restyled) and Blue (a desktop the project calls beta) are not
    # offered.
    EDITIONS = {
        "official": ("OFFICIAL", ""),
        "cybersecurity": ("CYBERSECURITY", "-Cybersecurity"),
        "gaming": ("GAMING", "-Gaming"),
        "lts": ("LTS", "-LTS"),
        "gnome": ("OFFICIAL/GNOME", "-Gnome"),
        "xfce": ("OFFICIAL/XFCE", "-Xfce"),
        "nvidia": ("NVIDIA", "-NVIDIA"),
    }

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        if flavor_id not in self.EDITIONS:
            raise ScrapeError(self.name, f"unknown HackerOS edition {flavor_id!r}")
        folder, marker = self.EDITIONS[flavor_id]

        # The edition's own folder feed, which lists the whole folder. The
        # project-wide feed holds only the newest few dozen files, and an
        # edition rebuilt rarely (Gaming) drops out of it.
        session = self.get_session()
        try:
            feed = sourceforge_rss(session, "hackeros", f"path=/{folder}")
        except Exception as e:
            log.warning(f"[HackerOS] RSS error: {e}")
            raise ScrapeError(self.name, f"could not read the HackerOS release feed ({e})")

        # Every image directly in the folder; its subfolders (OFFICIAL/GNOME,
        # GAMING/DEV, OFFICIAL/ARCHIVED) are other editions, development or
        # retired builds. Upload names vary in case ("Gnome", "Xfce"), so match
        # without it, and refuse an image whose name does not parse rather than
        # skip it: a renamed newer build skipped leaves the previous one
        # reported as current.
        name = re.compile(rf'HackerOS-V(\d+(?:\.\d+)*){re.escape(marker)}\.iso', re.I)
        found = []
        for path in re.findall(SOURCEFORGE_PATHS, feed):
            where, _, fname = path.rpartition("/")
            if where.upper() != f"/{folder}" or not fname.lower().endswith(".iso"):
                continue
            m = name.fullmatch(fname)
            if not m:
                raise ScrapeError(self.name, f"cannot tell which release {path} is")
            found.append((m.group(1), fname))
        if not found:
            raise ScrapeError(self.name, f"release feed listed no {flavor_id} ISO")

        ver, fname = max(found, key=lambda f: version_key(f[0]))

        url = f"https://downloads.sourceforge.net/project/hackeros/{folder}/{fname}"
        return DownloadInfo(version=ver, url=url, filename=fname)


class AlmaLinuxRecipe(DistroRecipe):
    key = "almalinux"
    name = "AlmaLinux OS"
    description = "1:1 binary compatible Red Hat Enterprise Linux (RHEL) community enterprise operating system."

    FLAVORS = [
        FlavorInfo("minimal", "Minimal Install"),
        FlavorInfo("dvd", "Full DVD"),
        FlavorInfo("boot", "Boot (Net Install)"),
        FlavorInfo("live-gnome", "Live GNOME"),
        FlavorInfo("live-kde", "Live KDE"),
        FlavorInfo("dvd-v2", "DVD (x86_64_v2)"),
        FlavorInfo("minimal-v2", "Minimal (x86_64_v2)"),
        FlavorInfo("boot-v2", "Boot (x86_64_v2)"),
    ]
    ARM64_FLAVORS = ("minimal", "dvd", "boot", "live-gnome", "live-kde")

    ROOT = "https://repo.almalinux.org/almalinux/"

    # flavor id -> (directory under the major, what follows the version in
    # the image's name). The x86_64_v2 builds are for CPUs without x86-64-v3.
    IMAGES = {
        "minimal": ("isos/x86_64/", "x86_64-minimal"),
        "dvd": ("isos/x86_64/", "x86_64-dvd"),
        "boot": ("isos/x86_64/", "x86_64-boot"),
        "live-gnome": ("live/x86_64/", "x86_64-Live-GNOME"),
        "live-kde": ("live/x86_64/", "x86_64-Live-KDE"),
        "dvd-v2": ("isos/x86_64_v2/", "x86_64_v2-dvd"),
        "minimal-v2": ("isos/x86_64_v2/", "x86_64_v2-minimal"),
        "boot-v2": ("isos/x86_64_v2/", "x86_64_v2-boot"),
    }

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        edition, cpu = self.edition_for(flavor_id)
        if edition not in self.IMAGES:
            raise ScrapeError(self.name, f"unknown flavor {flavor_id}")
        subdir, suffix = (s.replace(X86_64.rpm, cpu.rpm) for s in self.IMAGES[edition])
        session = self.get_session()
        # The repo root lists every series (8, 9, 10, plus point releases);
        # discover the newest major rather than pinning one.
        try:
            r = session.get(self.ROOT, timeout=15)
            r.raise_for_status()
        except Exception as e:
            log.warning(f"[AlmaLinux] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not reach repo.almalinux.org ({e})")

        majors = {int(m) for m in re.findall(r'href="(\d+)/"', r.text)}
        if not majors:
            raise ScrapeError(self.name, "repository index advertised no release series")

        # Only the newest major: when its images are not up yet, an older
        # major's point release is not the current one.
        major = max(majors)
        iso_dir = f"{self.ROOT}{major}/{subdir}"
        try:
            listing = session.get(iso_dir, timeout=15)
            listing.raise_for_status()
        except Exception as e:
            log.warning(f"[AlmaLinux] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not list the AlmaLinux {major} images ({e})")

        # The point release by name, never the "-latest-" alias beside it:
        # that name and "10-latest" stay the same through every point release,
        # so an image downloaded at 10.2 would read as up to date for good.
        found = re.findall(rf'(AlmaLinux-({major}\.\d+)-{re.escape(suffix)}\.iso)', listing.text)
        if not found:
            raise ScrapeError(self.name, f"no AlmaLinux {major} {flavor_id} image listed")
        fname, ver = max(found, key=lambda pair: version_key(pair[1]))
        sha256 = published_sha256(session, iso_dir + "CHECKSUM", fname, self.name)
        return DownloadInfo(version=ver, url=iso_dir + fname, filename=fname, sha256=sha256)
