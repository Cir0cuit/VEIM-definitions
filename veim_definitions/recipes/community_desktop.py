import re
from typing import List
from veim_definitions.common import (
    ARM64, X86_64, DistroRecipe, FlavorInfo, DownloadInfo, ScrapeError, hrefs, published_sha256, version_key)
from veim_definitions.common import log

class OpenSUSERecipe(DistroRecipe):
    """openSUSE Tumbleweed. Leap is OpenSUSELeapRecipe, which reads the same
    mirror the same way."""
    key = "opensuse"
    name = "openSUSE Tumbleweed"
    # Its editions say which openSUSE they are: "openSUSE Tumbleweed (DVD)".
    edition_prefix = "openSUSE"
    description = "openSUSE's rolling release, every snapshot tested with openQA, with YaST and Snapper Btrfs rollback."

    FLAVORS = [
        FlavorInfo("tumbleweed-dvd", "Tumbleweed (DVD)"),
        FlavorInfo("tumbleweed-kde", "Tumbleweed Live (KDE Plasma)"),
        FlavorInfo("tumbleweed-gnome", "Tumbleweed Live (GNOME)"),
        FlavorInfo("tumbleweed-net", "Tumbleweed (Net Install)"),
        FlavorInfo("tumbleweed-xfce", "Tumbleweed Live (Xfce)"),
        FlavorInfo("tumbleweed-rescue", "Tumbleweed Rescue CD"),
        FlavorInfo("microos", "MicroOS"),
        FlavorInfo("tumbleweed-oem-kde", "Tumbleweed OEM self-install (KDE)"),
        FlavorInfo("tumbleweed-oem-gnome", "Tumbleweed OEM self-install (GNOME)"),
    ]
    ARM64_FLAVORS = ("tumbleweed-dvd", "tumbleweed-kde", "tumbleweed-gnome", "tumbleweed-net",
                     "tumbleweed-xfce", "tumbleweed-rescue", "microos")
    # Tumbleweed for ARM64 is a port, with a tree and snapshots of its own.
    PORTS = "ports/aarch64/"

    MIRROR = "https://download.opensuse.org/"

    # flavor -> (mirror directory, the image's whole name, its snapshot as "v").
    # Reported by that snapshot: the "-Current.iso" alias this used to hand
    # out, under the version "Tumbleweed", both stay the same for ever, so a
    # snapshot downloaded a year ago still read as up to date.
    TUMBLEWEED = {
        "tumbleweed-dvd": ("tumbleweed/iso/", r"openSUSE-Tumbleweed-DVD-x86_64-Snapshot(?P<v>\d{8})-Media\.iso"),
        "tumbleweed-kde": ("tumbleweed/iso/",
                           r"openSUSE-Tumbleweed-KDE-Live-x86_64-Snapshot(?P<v>\d{8})-Media\.iso"),
        "tumbleweed-gnome": ("tumbleweed/iso/",
                             r"openSUSE-Tumbleweed-GNOME-Live-x86_64-Snapshot(?P<v>\d{8})-Media\.iso"),
        "tumbleweed-net": ("tumbleweed/iso/", r"openSUSE-Tumbleweed-NET-x86_64-Snapshot(?P<v>\d{8})-Media\.iso"),
        "tumbleweed-xfce": ("tumbleweed/iso/",
                            r"openSUSE-Tumbleweed-XFCE-Live-x86_64-Snapshot(?P<v>\d{8})-Media\.iso"),
        "tumbleweed-rescue": ("tumbleweed/iso/",
                              r"openSUSE-Tumbleweed-Rescue-CD-x86_64-Snapshot(?P<v>\d{8})-Media\.iso"),
        "microos": ("tumbleweed/iso/", r"openSUSE-MicroOS-DVD-x86_64-Snapshot(?P<v>\d{8})-Media\.iso"),
        # Self-installing: they write a preconfigured system to the disk.
        # "n" is the image's own version, the same from one snapshot to the next.
        "tumbleweed-oem-kde": ("tumbleweed/appliances/iso/",
                               r"Tumbleweed-OEM\.x86_64-(?P<n>\d+(?:\.\d+)*)-KDE-Snapshot(?P<v>\d{8})\.install\.iso"),
        "tumbleweed-oem-gnome": ("tumbleweed/appliances/iso/",
                                 r"Tumbleweed-OEM\.x86_64-(?P<n>\d+(?:\.\d+)*)-GNOME-Snapshot(?P<v>\d{8})"
                                 r"\.install\.iso"),
    }

    def _listing(self, session, path: str) -> List[str]:
        """File names in a mirror directory, from its JSON index."""
        r = session.get(f"{self.MIRROR}{path}?jsontable", timeout=15)
        r.raise_for_status()
        return [entry["name"] for entry in r.json().get("data", [])]

    def _newest(self, session, path: str, pattern: str, sort, version) -> DownloadInfo:
        """The image in a mirror directory whose whole name is `pattern`, the
        highest by `sort` of its match, reported as `version` of it. With the
        SHA-256 beside it when the directory lists one; Leap's installers have
        only a SHA-512."""
        names = self._listing(session, path)
        found = [m for m in (re.fullmatch(pattern, n) for n in names) if m]
        if not found:
            raise ScrapeError(self.name, f"the mirror lists no image in {path} named like {pattern}")
        best = max(found, key=sort)
        name = best.group(0)
        url = f"{self.MIRROR}{path}{name}"
        sha256 = published_sha256(session, url + ".sha256", name, self.name) if name + ".sha256" in names else ""
        return DownloadInfo(version=version(best), url=url, filename=name, sha256=sha256)

    def _resolve(self, session, target: str, cpu) -> DownloadInfo:
        if target not in self.TUMBLEWEED:
            raise ScrapeError(self.name, f"no such edition: {target}")
        path, pattern = self.TUMBLEWEED[target]
        if cpu is ARM64:
            path, pattern = self.PORTS + path, pattern.replace(X86_64.rpm, cpu.rpm)
        # "n" is the image's own build number, where it has one; the snapshot
        # comes first.
        return self._newest(session, path, pattern,
                            sort=lambda m: (m["v"], version_key(m.groupdict().get("n") or "")),
                            version=lambda m: m["v"])

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        session = self.get_session()
        try:
            return self._resolve(session, *self.edition_for(flavor_id.lower()))
        except ScrapeError:
            raise
        except Exception as e:
            log.warning(f"[{self.name}] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not read the openSUSE mirror ({e})")


class OpenSUSELeapRecipe(OpenSUSERecipe):
    key = "opensuse_leap"
    name = "openSUSE Leap"
    description = "openSUSE's regular release, built from SUSE Linux Enterprise, with YaST and Snapper Btrfs integration."

    FLAVORS = [
        FlavorInfo("leap-dvd", "Leap (DVD)"),
        FlavorInfo("leap-net", "Leap (Net Install)"),
        FlavorInfo("leap-oem-kde", "Leap OEM self-install (KDE)"),
        FlavorInfo("leap-oem-gnome", "Leap OEM self-install (GNOME)"),
        FlavorInfo("leap-immutable", "Leap Immutable (self-install)"),
    ]
    ARM64_FLAVORS = ("leap-dvd", "leap-net", "leap-immutable")

    # Where openSUSE itself says which Leap is current. The mirror cannot: it
    # already carries images for the next release while that is still a beta.
    LEAP_PAGE = "https://get.opensuse.org/leap/"

    # Leap 16 and later: flavor -> (directory under distribution/leap/<v>/,
    # the image's whole name with {v} for the release and "b" for its build).
    # Leap 16 replaced "iso/openSUSE-Leap-15.6-DVD-..." with
    # "offline/Leap-16.0-offline-installer-...". The old code knew only the
    # first, took 16.0 for a release with no images, and went on serving 15.6.
    LEAP16 = {
        "leap-dvd": ("offline/", r"Leap-{v}-offline-installer-x86_64-Build(?P<b>\d+(?:\.\d+)*)\.install\.iso"),
        "leap-net": ("offline/", r"Leap-{v}-online-installer-x86_64-Build(?P<b>\d+(?:\.\d+)*)\.install\.iso"),
        # Self-installing images, from 16.0 (OEM) and 16.1 (Immutable). The
        # OEM ones carry the release again as "16.1.0".
        "leap-oem-kde": ("appliances/iso/",
                         r"Leap-{v}-OEM\.x86_64-{v}\.\d+-KDE-Build(?P<b>\d+(?:\.\d+)*)\.install\.iso"),
        "leap-oem-gnome": ("appliances/iso/",
                           r"Leap-{v}-OEM\.x86_64-{v}\.\d+-GNOME-Build(?P<b>\d+(?:\.\d+)*)\.install\.iso"),
        "leap-immutable": ("appliances/iso/",
                           r"Leap-{v}-Immutable\.x86_64-Base-SelfInstall-Build(?P<b>\d+(?:\.\d+)*)\.iso"),
    }
    # Leap 15 and earlier, one image per release under a fixed name.
    LEAP15 = {
        "leap-dvd": ("iso/", r"openSUSE-Leap-{v}-DVD-x86_64-Current\.iso"),
        "leap-net": ("iso/", r"openSUSE-Leap-{v}-NET-x86_64-Current\.iso"),
    }

    def _current_leap(self, session) -> str:
        """The release get.opensuse.org/leap/ redirects to.

        The page is nothing but that redirect. This used to count which
        "leap/X.Y/" it mentioned most, which on a tie came out differently from
        one run to the next, and would have taken a beta mentioned more often
        for the release.
        """
        r = session.get(self.LEAP_PAGE, timeout=15)
        r.raise_for_status()
        m = re.search(r'http-equiv="refresh"[^>]*url=/leap/(\d+\.\d+)/', r.text, re.I)
        if not m:
            raise ScrapeError(self.name, "get.opensuse.org no longer redirects to a Leap release")
        return m.group(1)

    def _resolve(self, session, target: str, cpu) -> DownloadInfo:
        if target not in self.LEAP16:
            raise ScrapeError(self.name, f"no such edition: {target}")
        version = self._current_leap(session)
        layout = self.LEAP16 if int(version.split(".")[0]) >= 16 else self.LEAP15
        if target not in layout:
            raise ScrapeError(self.name, f"Leap {version} is current, and it has no {target} image")
        subdir, pattern = layout[target]
        pattern = pattern.replace(X86_64.rpm, cpu.rpm)
        try:
            return self._newest(
                session, f"distribution/leap/{version}/{subdir}", pattern.format(v=re.escape(version)),
                sort=lambda m: version_key(m.groupdict().get("b") or ""),
                version=lambda m: f"{version} (Build {m['b']})" if m.groupdict().get("b") else version)
        except ScrapeError:
            raise ScrapeError(self.name, f"Leap {version} is current, but the mirror lists no image for it")


class NixOSRecipe(DistroRecipe):
    key = "nixos"
    name = "NixOS"
    description = "Declarative, purely functional operating system built upon the Nix package manager."

    FLAVORS = [
        FlavorInfo("graphical", "Graphical Live Installer (GNOME)"),
        FlavorInfo("minimal", "Minimal Console Edition")
    ]
    ARM64_FLAVORS = ("graphical", "minimal")

    CHANNEL_ROOT = "https://channels.nixos.org/nixos-{channel}/"

    @staticmethod
    def _candidate_channels(today=None):
        """Plausible channel names, newest first.

        NixOS ships two releases a year, YY.05 and YY.11, and channels.nixos.org
        publishes no machine-readable index (the listing is client-side JS).
        Deriving candidates from the calendar keeps this current without pinning
        a release the way the old code pinned 26.05 forever.
        """
        from datetime import date
        today = today or date.today()
        # Count in half-years, from the release that would be current today.
        half = 2 * today.year + (today.month >= 11)
        return [f"{n // 2 % 100:02d}.{'11' if n % 2 else '05'}" for n in range(half, half - 4, -1)]

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        edition, cpu = self.edition_for(flavor_id.lower())
        variant = "minimal" if "minimal" in edition else "graphical"
        fname = f"latest-nixos-{variant}-{cpu.rpm}-linux.iso"

        session = self.get_session()
        tried = []
        for channel in self._candidate_channels():
            url = self.CHANNEL_ROOT.format(channel=channel) + fname
            tried.append(channel)
            try:
                resp = session.head(url, allow_redirects=True, timeout=12)
            except Exception as e:
                # Not an answer. Moving on to an older channel here would serve
                # the previous release as current because of one timeout.
                raise ScrapeError(self.name, f"could not reach the {channel} channel ({e})")
            if resp.status_code not in (200, 404):
                raise ScrapeError(self.name, f"the {channel} channel answered HTTP {resp.status_code}")
            if resp.status_code == 404:
                continue                      # that release does not exist yet

            # "latest-..." redirects to the build it stands for, e.g.
            # nixos-minimal-26.05.10304.6d663c0533ff-x86_64-linux.iso.
            # Report that build: the alias and the bare "26.05" stay the same
            # for six months of rebuilt images, so one downloaded in May still
            # read as up to date in October.
            real = resp.url.split("/")[-1]
            if re.fullmatch(rf'nixos-{variant}-\d+\.\d+beta\d+\.[0-9a-f]+-{cpu.rpm}-linux\.iso', real):
                # From branch-off until release the new channel serves betas
                # ("26.11beta186"); the release before it is still the current one.
                continue
            m = re.fullmatch(rf'nixos-{variant}-(\d+\.\d+\.\d+)\.[0-9a-f]+-{cpu.rpm}-linux\.iso', real)
            if not m:
                raise ScrapeError(self.name, f"the {channel} channel resolved to an unexpected file ({real})")
            return DownloadInfo(version=m.group(1), url=resp.url, filename=real,
                                sha256=published_sha256(session, resp.url + ".sha256", real, self.name))

        raise ScrapeError(self.name, f"no published channel served {fname} (tried {', '.join(tried)})")


class ElementaryRecipe(DistroRecipe):
    key = "elementary"
    name = "elementary OS"
    description = "Thoughtfully crafted, privacy-respecting OS with the custom Pantheon desktop environment."

    FLAVORS = [
        FlavorInfo("stable", "Standard 64-bit Edition")
    ]
    ARM64_FLAVORS = {"stable": "Standard Edition"}

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        _, cpu = self.edition_for(flavor_id)
        session = self.get_session()
        try:
            r = session.get("https://elementary.io/", timeout=8)
            r.raise_for_status()
        except Exception as e:
            log.warning(f"[elementary OS] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not reach elementary.io ({e})")

        # Matched by the image's own name rather than its host or path: the
        # mirror moved from ams3.dl.elementary.io/download/ to
        # dl.elementaryos.org/ without the file changing. No version in the
        # name means the page has changed, and a number written in here would
        # go on being reported long after it stopped being the latest release.
        found = {}
        for m in re.finditer(r'//([\w.\-]+/[^"\'<>\s]*?'
                             rf'(elementaryos-(\d+(?:\.\d+)*)-stable-{cpu.deb}\.(\d+)\.iso))', r.text):
            found.setdefault((version_key(m.group(3)), m.group(4)), m)
        if not found:
            raise ScrapeError(self.name, "elementary.io did not hand out a current download link")
        m = found[max(found)]
        # The build date goes into the version: point releases keep the
        # series, so 8.1.1 is "elementaryos-8.1-stable-amd64.20260219.iso" and
        # "8.1" alone told a drive holding January's 8.1 that it was current.
        return DownloadInfo(version=f"{m.group(3)} ({m.group(4)})", url=f"https://{m.group(1)}",
                            filename=m.group(2))


class TuxedoRecipe(DistroRecipe):
    key = "tuxedo"
    name = "TUXEDO OS"
    description = "Optimized Ubuntu-based distribution with KDE Plasma, PipeWire, and hardware tuning."

    FLAVORS = [
        FlavorInfo("standard", "Standard Edition (KDE Plasma)")
    ]

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        session = self.get_session()
        try:
            r = session.get("https://os.tuxedocomputers.com/", timeout=8)
            if r.status_code == 200:
                # Every dated image listed, newest taken - not the first link,
                # which is the newest only while the listing is sorted that way.
                found = {}
                for h in hrefs(r.text):
                    m = re.fullmatch(r'TUXEDO-OS-(\d{12})\.iso', h.split("/")[-1])
                    if m:
                        found[m.group(1)] = h
                if found:
                    ver = max(found)
                    return DownloadInfo(version=ver, filename=found[ver].split("/")[-1],
                                        url=f"https://os.tuxedocomputers.com/{found[ver]}")
        except Exception as e:
            log.warning(f"[TUXEDO OS] Scrape error: {e}")

        raise ScrapeError(self.name, "os.tuxedocomputers.com listed no dated ISO")


class MageiaRecipe(DistroRecipe):
    key = "mageia"
    name = "Mageia"
    description = "Community-driven fork of Mandriva featuring the powerful Mageia Control Center."

    FLAVORS = [
        FlavorInfo("classic-dvd", "Classic Installer (DVD)"),
        FlavorInfo("live-plasma", "Live Edition (KDE Plasma)"),
        FlavorInfo("live-gnome", "Live Edition (GNOME)"),
        FlavorInfo("live-xfce", "Live Edition (Xfce)"),
        FlavorInfo("netinstall", "Network installer")
    ]

    MIRROR = "https://distrib-coffee.ipsl.jussieu.fr/pub/linux/Mageia/iso/"
    # The network installer is not in iso/: it sits in the package tree.
    DISTRIB = "https://distrib-coffee.ipsl.jussieu.fr/pub/linux/Mageia/distrib/"

    def _newest_series(self, session, root: str) -> str:
        # The mirror lists one directory per release series. Never pin one.
        try:
            r = session.get(root, timeout=15)
            r.raise_for_status()
        except Exception as e:
            log.warning(f"[Mageia] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not reach the Mageia mirror ({e})")

        # Point releases get a directory of their own (4.1/ ... 7.1/), so a
        # whole number alone would have gone on reporting 10 after 10.1.
        majors = re.findall(r'href="(\d+(?:\.\d+)?)/"', r.text)
        if not majors:
            raise ScrapeError(self.name, "Mageia mirror listed no release series")
        return max(majors, key=version_key)

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        target = flavor_id.lower()
        session = self.get_session()

        if target == "netinstall":
            major = self._newest_series(session, self.DISTRIB)
            folder = f"{self.DISTRIB}{major}/x86_64/install/images/"
            try:
                r = session.get(folder, timeout=15)
                r.raise_for_status()
            except Exception as e:
                log.warning(f"[Mageia] Scrape error: {e}")
                raise ScrapeError(self.name, f"could not read Mageia {major} on the mirror ({e})")
            # The -nonfree twin differs only by the firmware it carries.
            fname = f"Mageia-{major}-netinstall-x86_64.iso"
            if fname not in hrefs(r.text):
                raise ScrapeError(self.name, f"Mageia {major} is the newest release, but has no {fname}")
            return DownloadInfo(version=major, url=folder + fname, filename=fname)

        major = self._newest_series(session, self.MIRROR)

        suffix = {
            "live-plasma": f"Mageia-{major}-Live-Plasma-x86_64",
            "live-gnome": f"Mageia-{major}-Live-GNOME-x86_64",
            "live-xfce": f"Mageia-{major}-Live-Xfce-x86_64",
        }.get(target, f"Mageia-{major}-x86_64")

        # The release directory can appear before its images do.
        try:
            r = session.get(f"{self.MIRROR}{major}/", timeout=15)
            r.raise_for_status()
        except Exception as e:
            log.warning(f"[Mageia] Scrape error: {e}")
            raise ScrapeError(self.name, f"could not read Mageia {major} on the mirror ({e})")
        if f"{suffix}/" not in hrefs(r.text):
            raise ScrapeError(self.name, f"Mageia {major} is the newest release, but has no {suffix} image")

        fname = f"{suffix}.iso"
        url = f"{self.MIRROR}{major}/{suffix}/{fname}"
        return DownloadInfo(version=major, url=url, filename=fname)
