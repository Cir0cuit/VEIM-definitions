"""Debian, from the release image tree.

cdimage.debian.org answers HTTP 500 now and then, for a request or two at a
time. Read as an empty listing, that was reported as "no current image", so
the same tree is asked for again on get.debian.org - Debian's own download
redirector, which serves it too - before giving up. Whatever goes wrong is
named in the error, not dressed up as a missing image.

The newest release in the listing is taken by version number; a directory
that is mid-update can carry two.
"""
import re
from typing import Optional, Tuple

from veim_definitions.common import (
    X86_64, DistroRecipe, FlavorInfo, DownloadInfo, ScrapeError, hrefs, published_sha256, version_key)
from veim_definitions.common import log

# The same tree, at Debian's two official front doors.
TREES = (
    "https://cdimage.debian.org/debian-cd/",
    "https://get.debian.org/images/release/",
)
# "amd64" in a folder or a name stands for "arm64" as well: see fetch_download_info.
NETINST_DIR = "current/amd64/iso-cd/"
DVD_DIR = "current/amd64/iso-dvd/"
LIVE_DIR = "current-live/amd64/iso-hybrid/"

VERSION = r"(\d+(?:\.\d+)*)"
# Flavors whose image is not "debian-live-<version>-amd64-<flavor>.iso".
IMAGES = {
    "netinst": (NETINST_DIR, rf"debian-{VERSION}-amd64-netinst\.iso"),
    "dvd": (DVD_DIR, rf"debian-{VERSION}-amd64-DVD-1\.iso"),
    "edu-netinst": (NETINST_DIR, rf"debian-edu-{VERSION}-amd64-netinst\.iso"),
    "junior": (LIVE_DIR, rf"debian-live-{VERSION}-amd64-debian-junior\.iso"),
}


class DebianRecipe(DistroRecipe):
    key = "debian"
    name = "Debian"
    description = "The Universal Operating System: legendary rock-solid stability."

    FLAVORS = [
        FlavorInfo("netinst", "Net Install"),
        FlavorInfo("gnome", "Live GNOME"),
        FlavorInfo("kde", "Live KDE Plasma"),
        FlavorInfo("xfce", "Live Xfce"),
        FlavorInfo("cinnamon", "Live Cinnamon"),
        FlavorInfo("mate", "Live MATE"),
        FlavorInfo("lxqt", "Live LXQt"),
        FlavorInfo("lxde", "Live LXDE"),
        FlavorInfo("standard", "Live Standard (Console)"),
        FlavorInfo("dvd", "DVD-1 (offline installer)"),
        FlavorInfo("edu-netinst", "Debian Edu netinst"),
        FlavorInfo("junior", "Live Debian Junior"),
    ]
    # Debian builds its live images for amd64 only.
    ARM64_FLAVORS = ("netinst", "dvd")

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        target, cpu = self.edition_for(flavor_id.lower())
        subdir, pattern = IMAGES.get(
            target, (LIVE_DIR, rf"debian-live-{VERSION}-amd64-{re.escape(target)}\.iso"))
        subdir, pattern = (s.replace(X86_64.deb, cpu.deb) for s in (subdir, pattern))
        pattern = re.compile(pattern)

        session = self.get_session()
        reasons = []
        for tree in TREES:
            base_url = tree + subdir
            try:
                resp = session.get(base_url, timeout=20)
                resp.raise_for_status()
            except Exception as e:
                reasons.append(f"{base_url}: {e}")
                log.warning(f"[Debian] Listing not served by {base_url}: {e}")
                continue

            newest: Optional[Tuple[Tuple[int, ...], str, str]] = None
            for href in hrefs(resp.text):
                m = pattern.fullmatch(href)
                if m and (newest is None or version_key(m.group(1)) > newest[0]):
                    newest = (version_key(m.group(1)), m.group(1), href)
            if newest is None:
                reasons.append(f"{base_url}: no {target} image in the listing")
                continue

            _, version, filename = newest
            return DownloadInfo(version=version, url=base_url + filename, filename=filename,
                                sha256=published_sha256(session, base_url + "SHA256SUMS", filename, self.name))

        raise ScrapeError(self.name, "; ".join(reasons))
