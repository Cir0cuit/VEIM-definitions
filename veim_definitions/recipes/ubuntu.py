import re
from veim_definitions.common import (
    ARM64, DistroRecipe, FlavorInfo, DownloadInfo, ScrapeError, hrefs, published_sha256, version_key)
from veim_definitions.common import log

PRERELEASE = re.compile(r"[-_.](?:alpha|beta|rc|snapshot|daily)", re.IGNORECASE)
META_RELEASE = "https://changelogs.ubuntu.com/meta-release"


def _end_of_life(text):
    """The X.Y of each series meta-release marks "Supported: 0": past end of life.

    A flavour keeps the directory of a series it built after Canonical stops
    supporting it (Ubuntu MATE's newest is 25.10, past end of life), so the
    newest directory is not the current release by itself. A series missing
    from the file is not passed over: one is added on its release day, and
    until then it is the newest there is.
    """
    eol, stanzas = set(), 0
    for stanza in re.split(r"\n\s*\n", text):
        version = re.search(r"(?m)^Version: (\d+\.\d+)", stanza)
        supported = re.search(r"(?m)^Supported: ([01])\s*$", stanza)
        if version and supported:
            stanzas += 1
            if supported.group(1) == "0":
                eol.add(version.group(1))
    return eol if stanzas else None


class UbuntuRecipe(DistroRecipe):
    key = "ubuntu"
    name = "Ubuntu"
    description = "The world's most widely used desktop Linux distribution."
    # The series this entry offers, by X.Y: every one.
    SERIES = re.compile(r"\d+\.\d+")

    FLAVORS = [
        FlavorInfo("desktop", "Ubuntu Desktop"),
        FlavorInfo("server", "Ubuntu Server"),
        FlavorInfo("kubuntu", "Kubuntu"),
        FlavorInfo("xubuntu", "Xubuntu"),
        FlavorInfo("lubuntu", "Lubuntu"),
        FlavorInfo("mate", "Ubuntu MATE"),
        FlavorInfo("budgie", "Ubuntu Budgie"),
        FlavorInfo("cinnamon", "Ubuntu Cinnamon"),
        FlavorInfo("unity", "Ubuntu Unity"),
        FlavorInfo("studio", "Ubuntu Studio"),
        FlavorInfo("edubuntu", "Edubuntu"),
        FlavorInfo("kylin", "Ubuntu Kylin"),
        FlavorInfo("xubuntu-minimal", "Xubuntu Minimal"),
    ]
    # The flavours build none, or only images for the Raspberry Pi.
    ARM64_FLAVORS = ("desktop", "server")

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        # Ubuntu LTS shares this code and has no MATE edition.
        if self.edition_for(flavor_id)[0] not in {f.id for f in self.FLAVORS}:
            raise ScrapeError(self.name, f"no such edition: {flavor_id}")
        session = self.get_session()
        target, cpu = self.edition_for(flavor_id.lower())

        if cpu is ARM64:
            # releases.ubuntu.com holds amd64 images only.
            base_url = "https://cdimage.ubuntu.com/releases/"
        elif target in ("desktop", "server"):
            base_url = "https://releases.ubuntu.com/"
        else:
            slug_map = {
                "kubuntu": "kubuntu",
                "xubuntu": "xubuntu",
                "xubuntu-minimal": "xubuntu",
                "lubuntu": "lubuntu",
                "mate": "ubuntu-mate",
                "budgie": "ubuntu-budgie",
                "cinnamon": "ubuntucinnamon",
                "unity": "ubuntu-unity",
                "studio": "ubuntustudio",
                "edubuntu": "edubuntu",
                "kylin": "ubuntukylin",
            }
            slug = slug_map.get(target, "ubuntu")
            base_url = f"https://cdimage.ubuntu.com/{slug}/releases/"

        prefix = "ubuntu" if target in ("desktop", "server") else slug
        kind = {"server": "live-server", "xubuntu-minimal": "minimal"}.get(target, "desktop")
        # The exact name, so a series directory that carries the .0 image beside
        # its point release (26.04.1/ holds both) yields the newer of the two.
        image = re.compile(rf"{re.escape(prefix)}-(\d+(?:\.\d+)*)-{kind}-{cpu.deb}\.iso")

        try:
            meta = session.get(META_RELEASE, timeout=10)
            meta.raise_for_status()
        except Exception as e:
            raise ScrapeError(self.name, f"could not read {META_RELEASE} ({e})")
        eol = _end_of_life(meta.text)
        if eol is None:
            # Without it a series past end of life would be served as current.
            raise ScrapeError(self.name, f"{META_RELEASE} lists no series with its support status")

        try:
            r = session.get(base_url, timeout=10)
            r.raise_for_status()
        except Exception as e:
            log.warning(f"[{self.name}] Error scraping {base_url}: {e}")
            raise ScrapeError(self.name, f"could not read the {target} release index ({e})")

        # Four-part directories are respins: 24.04.5.1/.
        # A series past end of life is passed over by its X.Y, respins too.
        versions = [v for v in (h.strip("/") for h in hrefs(r.text) if re.fullmatch(r"\d+(?:\.\d+)+/?", h))
                    for series in [".".join(v.split(".")[:2])]
                    if series not in eol and self.SERIES.fullmatch(series)]
        versions.sort(key=version_key, reverse=True)

        for ver in versions[:8]:
            for p in (f"{base_url}{ver}/", f"{base_url}{ver}/release/"):
                try:
                    r2 = session.get(p, timeout=6)
                except Exception as e:
                    # Not an answer. Moving on to the next-older release
                    # here would serve it as current because of one timeout.
                    raise ScrapeError(self.name, f"could not read {p} ({e})")
                # releases.ubuntu.com has no release/ below a version, and a
                # flavour may skip a series; anything else is a refusal, and
                # the next-older release is not the answer to it.
                if r2.status_code == 404:
                    continue
                if r2.status_code != 200:
                    raise ScrapeError(self.name, f"{p} answered HTTP {r2.status_code}")

                isos = [h for h in hrefs(r2.text) if h.endswith(".iso")]
                found = [(version_key(m.group(1)), m.group(1), h)
                         for h in isos for m in [image.fullmatch(h)] if m]
                if found:
                    _, version, filename = max(found)
                    return DownloadInfo(version=version, url=p + filename, filename=filename,
                                        sha256=published_sha256(session, p + "SHA256SUMS", filename, self.name))
                # A series that so far has only betas and snapshots is not out
                # yet. One with a final image under a name this does not
                # know has been released, and the previous one is not current.
                finals = [h for h in isos if cpu.deb in h.lower() and "+" not in h and not PRERELEASE.search(h)]
                if finals:
                    raise ScrapeError(self.name, f"{p} holds {finals[0]}, not an image named "
                                                 f"{prefix}-<version>-{kind}-{cpu.deb}.iso")

        raise ScrapeError(self.name, f"no current {cpu.deb} {target} ISO found under {base_url}")


def _lts(*ids):
    """Ubuntu's editions under the same ids, named "... LTS". VEIM titles a row
    and its boot-menu entry by the edition's name alone when it names its
    project, so "Ubuntu Desktop" would read the same in both entries."""
    by_id = {f.id: f for f in UbuntuRecipe.FLAVORS}
    return [FlavorInfo(i, f"{by_id[i].name} LTS") for i in ids]


class UbuntuLTSRecipe(UbuntuRecipe):
    """Ubuntu's long-term support line, beside the Ubuntu entry's newest
    release, which half the time is an interim one with nine months of support."""
    key = "ubuntu_lts"
    name = "Ubuntu LTS"
    # "Xubuntu Minimal LTS", not "Ubuntu LTS Xubuntu Minimal LTS".
    edition_prefix = "Ubuntu"
    description = "Ubuntu's long-term support releases, updated for years after each release."
    # April of an even year: 24.04, 26.04.
    SERIES = re.compile(r"\d[02468]\.04")

    # Ubuntu MATE built no 26.04, so it has no current long-term release.
    FLAVORS = _lts("desktop", "server", "kubuntu", "xubuntu", "xubuntu-minimal", "lubuntu", "budgie",
                  "cinnamon", "unity", "studio", "edubuntu", "kylin")
