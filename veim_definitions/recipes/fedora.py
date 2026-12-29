"""Fedora, as four catalog entries.

Fedora publishes some forty x86_64 images, and about half of them for ARM64. One selector holding all of them
would not fit on a screen, and the project does not present them as one list
either: fedoraproject.org sorts them into Editions, Atomic Desktops, Spins and
Labs, and that is the split used here.

All four read the same index, releases.json, which names every image by a
`variant` and `subvariant` and carries its SHA-256. IoT is the exception: it
is released on its own, and the index went on listing only "45 Beta" for days
after IoT 45 was out, so it is read from the IoT tree on the mirror instead.
"""
import re
from typing import Dict, List, NamedTuple

from veim_definitions.common import DistroRecipe, FlavorInfo, DownloadInfo, ScrapeError
from veim_definitions.common import hrefs, log, published_sha256

RELEASES_INDEX = "https://fedoraproject.org/releases.json"
# One folder per final release; pre-releases are in test/, branched/ and rawhide/.
IOT_TREE = "https://dl.fedoraproject.org/pub/alt/iot/"
IOT_DOWNLOAD = "https://download.fedoraproject.org/pub/alt/iot/"
# dl.fedoraproject.org answers a browser User-Agent with a bot check (Anubis).
IOT_HEADERS = {"User-Agent": "curl/8.4.0"}
# Flavor id -> the image's kind, as its filename spells it.
IOT_IMAGES = {"iot": "ostree", "iot-provisioner": "provisioner"}
# CoreOS updates every two weeks, on its own. This names its current release.
COREOS_STREAM = "https://builds.coreos.fedoraproject.org/streams/stable.json"


class _Image(NamedTuple):
    subvariant: str         # as releases.json spells it
    name: str
    # Part of the filename, where one subvariant publishes several images
    # (Server ships a DVD and a network installer).
    filename_part: str = ""
    # The subvariant's earlier names: older releases stay in the index under them.
    formerly: tuple = ()


class _FedoraFamily(DistroRecipe):
    """One group of Fedora images. Subclasses supply IMAGES: flavor id -> _Image."""

    IMAGES: Dict[str, _Image] = {}

    def x86_flavors(self) -> List[FlavorInfo]:
        return [FlavorInfo(fid, image.name) for fid, image in self.IMAGES.items()]

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        edition, cpu = self.edition_for(flavor_id.lower())
        image = self.IMAGES.get(edition)
        if image is None:
            raise ScrapeError(self.name, f"unknown image {flavor_id!r}")

        names = {n.lower() for n in (image.subvariant, *image.formerly)}
        session = self.get_session()
        try:
            r = session.get(RELEASES_INDEX, timeout=15)
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            log.warning(f"[{self.name}] Failed fetching releases.json: {e}")
            raise ScrapeError(self.name, f"could not read Fedora's release index ({e})")

        candidates = []
        for entry in data:
            link = entry.get("link", "")
            raw_version = str(entry.get("version", ""))
            if entry.get("arch") != cpu.rpm or not link.endswith(".iso") or not raw_version.isdigit():
                # Rawhide and branched pre-releases ("45 Beta") are not releases.
                continue
            if str(entry.get("subvariant", "")).lower() not in names:
                continue
            if image.filename_part and image.filename_part not in link.rsplit("/", 1)[-1]:
                continue
            candidates.append((int(raw_version), entry))

        if not candidates:
            raise ScrapeError(self.name, f"release index lists no {cpu.rpm} {image.name} image")

        # The newest release that built this image, even when that is not the
        # newest Fedora: Sway and Budgie Atomic were left out of 45 Beta while
        # Fedora still ships them, and their 44 images are current until they
        # are rebuilt - the next one is offered as an update. One retired for
        # good leaves the index when its last release reaches end of life.
        version, entry = max(candidates, key=lambda c: c[0])
        url = entry["link"]
        return DownloadInfo(version=str(version), url=url, sha256=entry.get("sha256", ""),
                            filename=url.split("/")[-1])


class FedoraRecipe(_FedoraFamily):
    key = "fedora"
    name = "Fedora"
    description = "Innovative, cutting-edge RPM distribution backed by Red Hat. The official editions."

    IMAGES = {
        "workstation": _Image("Workstation", "Workstation (GNOME)"),
        "kde": _Image("KDE", "KDE Plasma Desktop"),
        "server": _Image("Server", "Server (DVD)", "-dvd-"),
        "server-netinst": _Image("Server", "Server (Net Install)", "-netinst-"),
        "iot": _Image("IoT", "IoT"),
        "everything": _Image("Everything", "Everything (Net Install)"),
        "iot-provisioner": _Image("IoT", "IoT Simplified Provisioner"),
        "coreos": _Image("CoreOS", "CoreOS"),
    }
    ARM64_FLAVORS = tuple(IMAGES)

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        edition, cpu = self.edition_for(flavor_id.lower())
        kind = IOT_IMAGES.get(edition)
        if kind:
            return self._iot(kind, cpu.rpm)
        if edition == "coreos":
            return self._coreos(cpu.rpm)
        return super().fetch_download_info(flavor_id)

    def _coreos(self, arch: str) -> DownloadInfo:
        try:
            r = self.get_session().get(COREOS_STREAM, timeout=15)
            r.raise_for_status()
            metal = r.json()["architectures"][arch]["artifacts"]["metal"]
            version, disk = metal["release"], metal["formats"]["iso"]["disk"]
            url, sha256 = disk["location"], disk["sha256"]
        except Exception as e:
            log.warning(f"[{self.name}] Failed reading the CoreOS stream: {e!r}")
            raise ScrapeError(self.name, f"could not read the CoreOS release ({e!r})")
        filename = url.split("/")[-1]
        if filename != f"fedora-coreos-{version}-live-iso.{arch}.iso":
            raise ScrapeError(self.name, f"CoreOS {version} names an unexpected image ({filename})")
        return DownloadInfo(version=version, url=url, filename=filename, sha256=sha256)

    def _iot(self, kind: str, arch: str) -> DownloadInfo:
        session = self.get_session()
        try:
            r = session.get(IOT_TREE, timeout=15, headers=IOT_HEADERS)
            r.raise_for_status()
            releases = [int(h[:-1]) for h in hrefs(r.text) if re.fullmatch(r"\d+/", h)]
            if not releases:
                raise ScrapeError(self.name, "Fedora's IoT tree lists no release")
            version = max(releases)
            folder = f"{version}/IoT/{arch}/iso/"
            r = session.get(IOT_TREE + folder, timeout=15, headers=IOT_HEADERS)
            r.raise_for_status()
        except ScrapeError:
            raise
        except Exception as e:
            log.warning(f"[{self.name}] Failed reading the IoT tree: {e}")
            raise ScrapeError(self.name, f"could not read Fedora's IoT tree ({e})")

        # IoT is rebuilt within a release and says so in its name
        # ("Fedora-IoT-ostree-45-20261031.0"); the newest compose is current.
        pattern = re.compile(rf"Fedora-IoT-{kind}-{version}-(\d{{8}})\.(\d+)\.{arch}\.iso")
        builds = [m for m in (pattern.fullmatch(h.rsplit("/", 1)[-1]) for h in hrefs(r.text)) if m]
        if not builds:
            raise ScrapeError(self.name, f"Fedora IoT {version} has no {arch} {kind} image")
        build = max(builds, key=lambda m: (int(m.group(1)), int(m.group(2))))
        filename, compose = build.group(0), f"{build.group(1)}.{build.group(2)}"
        sha256 = published_sha256(session, f"{IOT_TREE}{folder}Fedora-IoT-{version}-{arch}-{compose}-CHECKSUM",
                                  filename, self.name, headers=IOT_HEADERS)
        return DownloadInfo(version=f"{version} ({compose})", url=IOT_DOWNLOAD + folder + filename,
                            sha256=sha256, filename=filename)


class FedoraAtomicRecipe(_FedoraFamily):
    key = "fedora_atomic"
    name = "Fedora Atomic Desktops"
    # Fedora names these "Fedora Sway Atomic", "Fedora Xfce", "Fedora Astronomy":
    # the catalog groups them, but an edition is not called by the group.
    edition_prefix = "Fedora"
    description = "Image-based Fedora desktops: updated as a whole, rolled back as a whole."

    IMAGES = {
        "silverblue": _Image("Silverblue", "Silverblue (GNOME)"),
        "kinoite": _Image("Kinoite", "Kinoite (KDE Plasma)"),
        # Sericea and Onyx until 44.
        "sway-atomic": _Image("Sway-Atomic", "Sway Atomic", formerly=("Sericea",)),
        "budgie-atomic": _Image("Budgie-Atomic", "Budgie Atomic", formerly=("Onyx",)),
        "cosmic-atomic": _Image("COSMIC-Atomic", "COSMIC Atomic"),
    }
    ARM64_FLAVORS = ("silverblue", "kinoite", "cosmic-atomic")


class FedoraSpinsRecipe(_FedoraFamily):
    key = "fedora_spins"
    name = "Fedora Spins"
    # Fedora names these "Fedora Sway Atomic", "Fedora Xfce", "Fedora Astronomy":
    # the catalog groups them, but an edition is not called by the group.
    edition_prefix = "Fedora"
    description = "Fedora with an alternative desktop environment."

    IMAGES = {
        "xfce": _Image("Xfce", "Xfce"),
        "cinnamon": _Image("Cinnamon", "Cinnamon"),
        "budgie": _Image("Budgie", "Budgie"),
        "cosmic": _Image("COSMIC", "COSMIC"),
        "mate": _Image("Mate", "MATE-Compiz"),
        "lxqt": _Image("LXQt", "LXQt"),
        "lxde": _Image("LXDE", "LXDE"),
        "i3": _Image("i3", "i3"),
        "sway": _Image("Sway", "Sway"),
        "miraclewm": _Image("MiracleWM", "Miracle"),
        "kde-mobile": _Image("KDE_Mobile", "KDE Plasma Mobile"),
        "soas": _Image("SoaS", "Sugar on a Stick"),
    }
    ARM64_FLAVORS = ("xfce", "cosmic", "lxqt", "i3", "miraclewm", "kde-mobile", "soas")


class FedoraLabsRecipe(_FedoraFamily):
    key = "fedora_labs"
    name = "Fedora Labs"
    # Fedora names these "Fedora Sway Atomic", "Fedora Xfce", "Fedora Astronomy":
    # the catalog groups them, but an edition is not called by the group.
    edition_prefix = "Fedora"
    description = "Fedora with a curated set of software for one purpose."

    IMAGES = {
        "astronomy": _Image("Astronomy_KDE", "Astronomy"),
        "design-suite": _Image("Design_suite", "Design Suite"),
        "games": _Image("Games", "Games"),
        "jam": _Image("Jam_KDE", "Jam"),
        "python-classroom": _Image("Python_Classroom", "Python Classroom"),
        "robotics": _Image("Robotics", "Robotics Suite"),
        "scientific": _Image("Scientific_KDE", "Scientific"),
        "security": _Image("Security", "Security Lab"),
    }
    ARM64_FLAVORS = ("python-classroom", "scientific")
