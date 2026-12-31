"""Recognise an image the catalog can keep up to date, from its filename alone.

VEIM used to take in every ISO it found and guess what it was from a word in
the name. "clonezilla-live-galaxybook-20260808.iso" - someone's customised
image - became the official Clonezilla with the version "Live", was offered an
update, and would have been overwritten by it. Anything unrecognised became a
row that could never be checked at all.

So this is strict on purpose. A name has to match, in full, the way the project
itself names that download, and it has to carry a version that compares equal
to the one the recipe reports. A renamed, remastered or otherwise unfamiliar
ISO matches nothing and is left alone - never adopted on a guess.

Names that stay the same from one release to the next (the "-Current" and
"-latest-" aliases, Bazzite's "-stable", upstream's own netboot.xyz.iso) are
deliberately absent: there is no telling which release such a file holds.
Where VEIM renames such a download so that it does say (Bazzite, Talos,
netboot.xyz, Arch's iPXE image), the rule reads VEIM's name instead.

Not every image is an ISO - netboot.xyz and Arch also ship bare .efi files,
which Ventoy boots too - so each rule spells out its own extension.

An image for ARM64 is named as its x86-64 one with "arm64" for "amd64", or
"aarch64" for "x86_64", so the rules are written for x86-64 only and read both
ways. One that is named differently has a rule of its own.
"""
import re
from typing import Callable, Dict, List, Optional, Union

from veim_definitions.common import ARM64, ARM64_SUFFIX, X86_64, IsoIdentity, clean_version, with_point
from veim_definitions.recipes import more_desktops, windows
from veim_definitions.registry import CATALOG, registry


Flavor = Union[str, Dict[str, str], Callable[[re.Match], str]]


class _Rule:
    def __init__(self, key: str, pattern: str, flavor: Flavor,
                 version: Union[str, Callable[[re.Match], str]] = "{v}"):
        self.key = key
        self.regex = re.compile(pattern, re.IGNORECASE)
        self.flavor = flavor
        self.version = version

    def match(self, filename: str) -> Optional[IsoIdentity]:
        m = self.regex.fullmatch(filename)
        if not m:
            return None
        if callable(self.flavor):
            flavor = self.flavor(m)
        elif isinstance(self.flavor, dict):
            flavor = self.flavor.get((m.group("f") or "").lower(), "")
        else:
            flavor = self.flavor
        if not flavor:
            return None
        version = clean_version(self.version(m) if callable(self.version)
                                else self.version.format(**m.groupdict()))
        return IsoIdentity(self.key, flavor, version)


def _same(*names: str) -> Dict[str, str]:
    """Flavor ids that are spelled the way the filename spells them."""
    return {n: n for n in names}


V = r"(?P<v>\d+(?:\.\d+)*)"          # 44, 22.3, 13.7.0
DATE8 = r"(?P<v>\d{8})"              # 20260813
LTS = r"(?P<v>\d[02468]\.04(?:\.\d+)*)"  # Ubuntu's April of an even year: 26.04, 24.04.5.1


def _ubuntu(key: str, v: str, lacks: tuple = ()) -> List[_Rule]:
    """Ubuntu's image names, read as `key`'s. A flavor in `lacks` matches
    nothing here and is left to a later rule: Ubuntu LTS has no Ubuntu MATE."""
    def offered(flavors: Dict[str, str]) -> Dict[str, str]:
        return {name: f for name, f in flavors.items() if f not in lacks}
    return [
        _Rule(key, rf"ubuntu-{v}-desktop-amd64\.iso", "desktop"),
        _Rule(key, rf"ubuntu-{v}-live-server-amd64\.iso", "server"),
        _Rule(key, rf"(?P<f>kubuntu|xubuntu|lubuntu)-{v}-desktop-amd64\.iso",
              offered(_same("kubuntu", "xubuntu", "lubuntu"))),
        _Rule(key, rf"xubuntu-{v}-minimal-amd64\.iso", "xubuntu-minimal"),
        _Rule(key, rf"ubuntu-(?P<f>mate|budgie|unity)-{v}-desktop-amd64\.iso",
              offered(_same("mate", "budgie", "unity"))),
        _Rule(key, rf"(?P<f>ubuntucinnamon|ubuntustudio|edubuntu|ubuntukylin)-{v}-desktop-amd64\.iso",
              offered({"ubuntucinnamon": "cinnamon", "ubuntustudio": "studio", "edubuntu": "edubuntu",
                       "ubuntukylin": "kylin"})),
    ]


_RULES: List[_Rule] = [
    # Fedora is four catalog entries (see recipes/fedora.py); the name says
    # which one an image belongs to.
    _Rule("fedora", r"Fedora-(?P<f>Workstation|KDE-Desktop|KDE)-Live-(?P<v>\d+)-[\d.]+\.x86_64\.iso",
          {"workstation": "workstation", "kde-desktop": "kde", "kde": "kde"}),
    # Fedora put the architecture before the version until release 42.
    _Rule("fedora", r"Fedora-(?P<f>Workstation|KDE)-Live-x86_64-(?P<v>\d+)-[\d.]+\.iso",
          _same("workstation", "kde")),
    _Rule("fedora", r"Fedora-Server-(?P<f>dvd|netinst)-x86_64-(?P<v>\d+)-[\d.]+\.iso",
          {"dvd": "server", "netinst": "server-netinst"}),
    _Rule("fedora", r"Fedora-Everything-netinst-x86_64-(?P<v>\d+)-[\d.]+\.iso", "everything"),
    _Rule("fedora", r"Fedora-IoT-ostree-(?P<v>\d+)-(?P<d>\d{8}\.\d+)\.x86_64\.iso", "iot",
          version="{v} ({d})"),
    _Rule("fedora", r"fedora-coreos-(?P<v>\d+\.\d{8}\.\d+\.\d+)-live-iso\.x86_64\.iso", "coreos"),
    _Rule("fedora_atomic", r"Fedora-(?P<f>Silverblue|Kinoite|Sericea|Onyx|COSMIC-Atomic)-ostree-x86_64"
                           r"-(?P<v>\d+)-[\d.]+\.iso",
          {"silverblue": "silverblue", "kinoite": "kinoite", "sericea": "sway-atomic",
           "onyx": "budgie-atomic", "cosmic-atomic": "cosmic-atomic"}),
    # From 45 (seen in its Beta): "Fedora-Silverblue-Installer-45-1.3.x86_64.iso".
    _Rule("fedora_atomic", r"Fedora-(?P<f>Silverblue|Kinoite|SwayAtomic|BudgieAtomic|CosmicAtomic)-Installer"
                           r"-(?P<v>\d+)-[\d.]+\.x86_64\.iso",
          {"silverblue": "silverblue", "kinoite": "kinoite", "swayatomic": "sway-atomic",
           "budgieatomic": "budgie-atomic", "cosmicatomic": "cosmic-atomic"}),
    _Rule("fedora_spins", r"Fedora-(?P<f>Xfce|Cinnamon|Budgie|COSMIC|MATE_Compiz|LXQt|LXDE|i3|Sway"
                          r"|MiracleWM|KDE-Mobile|SoaS)-Live-(?P<v>\d+)-[\d.]+\.x86_64\.iso",
          {"xfce": "xfce", "cinnamon": "cinnamon", "budgie": "budgie", "cosmic": "cosmic",
           "mate_compiz": "mate", "lxqt": "lxqt", "lxde": "lxde", "i3": "i3", "sway": "sway",
           "miraclewm": "miraclewm", "kde-mobile": "kde-mobile", "soas": "soas"}),
    _Rule("fedora_spins", r"Fedora-(?P<f>Xfce|Cinnamon|Budgie|MATE_Compiz|LXQt|LXDE|i3|Sway|SoaS)"
                          r"-Live-x86_64-(?P<v>\d+)-[\d.]+\.iso",
          {"xfce": "xfce", "cinnamon": "cinnamon", "budgie": "budgie", "mate_compiz": "mate",
           "lxqt": "lxqt", "lxde": "lxde", "i3": "i3", "sway": "sway", "soas": "soas"}),
    _Rule("fedora_labs", r"Fedora-(?P<f>Astronomy_KDE|Design_suite|Games|Jam_KDE|Python-Classroom|Robotics"
                         r"|Scientific_KDE|Security)-Live-(?P<v>\d+)-[\d.]+\.x86_64\.iso",
          {"astronomy_kde": "astronomy", "design_suite": "design-suite", "games": "games",
           "jam_kde": "jam", "python-classroom": "python-classroom", "robotics": "robotics",
           "scientific_kde": "scientific", "security": "security"}),

    # Ubuntu is two catalog entries (see recipes/ubuntu.py): a long-term
    # support image is Ubuntu LTS's, any other Ubuntu's.
    *_ubuntu("ubuntu_lts", LTS, lacks=("mate",)),
    *_ubuntu("ubuntu", V),

    _Rule("mint", rf"linuxmint-{V}-(?P<f>cinnamon|mate|xfce)-64bit\.iso",
          _same("cinnamon", "mate", "xfce")),
    _Rule("mint", rf"lmde-{V}-cinnamon-64bit\.iso", "lmde"),

    _Rule("debian", rf"debian-{V}-amd64-netinst\.iso", "netinst"),
    _Rule("debian", rf"debian-live-{V}-amd64-(?P<f>gnome|kde|xfce|cinnamon|mate|lxqt|lxde|standard)\.iso",
          _same("gnome", "kde", "xfce", "cinnamon", "mate", "lxqt", "lxde", "standard")),
    _Rule("debian", rf"debian-{V}-amd64-DVD-1\.iso", "dvd"),
    _Rule("debian", rf"debian-edu-{V}-amd64-netinst\.iso", "edu-netinst"),
    _Rule("debian", rf"debian-live-{V}-amd64-debian-junior\.iso", "junior"),

    # The Intel/AMD image's channel was "intel" until 24.04's release, "generic" since.
    _Rule("popos", rf"pop-os_{V}_amd64_(?P<f>intel|generic|nvidia)_(?P<b>\d+)\.iso",
          {"intel": "intel", "generic": "intel", "nvidia": "nvidia"}, version="{v} (Build {b})"),
    # "-r3" is a respin of the same release, and newer than it. A bare major
    # gains ".0" so that "18.0 r3" still sorts below "18.1".
    _Rule("zorin", r"Zorin-OS-(?P<v>\d+(?:\.\d+)+)-(?P<f>Core|Education|Lite)-64-bit-r(?P<r>\d+)\.iso",
          _same("core", "education", "lite"), version="{v} r{r}"),
    _Rule("zorin", r"Zorin-OS-(?P<v>\d+)-(?P<f>Core|Education|Lite)-64-bit-r(?P<r>\d+)\.iso",
          _same("core", "education", "lite"), version="{v}.0 r{r}"),
    _Rule("zorin", rf"Zorin-OS-{V}-(?P<f>Core|Education|Lite)-64-bit\.iso",
          _same("core", "education", "lite")),
    _Rule("kde_neon", r"neon-user-desk(?:top)?-(?P<v>\d{8}-\d{4})\.iso", "user"),
    _Rule("kde_neon", r"neon-user-mobile-(?P<v>\d{8}-\d{4})\.iso", "mobile"),
    _Rule("opensuse_leap", r"Leap-(?P<v>\d+\.\d+)-(?P<f>offline|online)-installer-x86_64"
                           r"-Build(?P<b>[\d.]+)\.install\.iso",
          {"offline": "leap-dvd", "online": "leap-net"}, version="{v} (Build {b})"),
    _Rule("opensuse_leap", r"Leap-(?P<v>\d+\.\d+)-OEM\.x86_64-(?P=v)\.\d+-(?P<f>KDE|GNOME)"
                           r"-Build(?P<b>\d+(?:\.\d+)*)\.install\.iso",
          {"kde": "leap-oem-kde", "gnome": "leap-oem-gnome"}, version="{v} (Build {b})"),
    _Rule("opensuse_leap", r"Leap-(?P<v>\d+\.\d+)-Immutable\.x86_64-Base-SelfInstall"
                           r"-Build(?P<b>\d+(?:\.\d+)*)\.iso",
          "leap-immutable", version="{v} (Build {b})"),
    # Leap 15 and earlier. Still recognised, so that one left on a drive is
    # offered its update to the current release.
    _Rule("opensuse_leap", rf"openSUSE-Leap-{V}-(?P<f>DVD|NET)-x86_64-Current\.iso",
          {"dvd": "leap-dvd", "net": "leap-net"}),
    _Rule("opensuse", r"openSUSE-Tumbleweed-(?P<f>DVD|KDE-Live|GNOME-Live|XFCE-Live|Rescue-CD|NET)-x86_64"
                      r"-Snapshot(?P<v>\d{8})-Media\.iso",
          {"dvd": "tumbleweed-dvd", "kde-live": "tumbleweed-kde",
           "gnome-live": "tumbleweed-gnome", "xfce-live": "tumbleweed-xfce",
           "rescue-cd": "tumbleweed-rescue", "net": "tumbleweed-net"}),
    _Rule("opensuse", r"openSUSE-MicroOS-DVD-x86_64-Snapshot(?P<v>\d{8})-Media\.iso", "microos"),
    _Rule("opensuse", r"Tumbleweed-OEM\.x86_64-\d+(?:\.\d+)*-(?P<f>KDE|GNOME)-Snapshot(?P<v>\d{8})\.install\.iso",
          {"kde": "tumbleweed-oem-kde", "gnome": "tumbleweed-oem-gnome"}),
    _Rule("nixos", r"nixos-(?P<f>graphical|minimal)-(?P<v>\d+\.\d+\.\d+)\.[0-9a-f]+-x86_64-linux\.iso",
          _same("graphical", "minimal")),
    # The DVD alone is numbered ("dvd1").
    _Rule("rocky", r"Rocky-(?P<v>\d+\.\d+)-x86_64-(?P<f>dvd|minimal|boot)\d?\.iso",
          _same("dvd", "minimal", "boot")),
    _Rule("rocky", r"Rocky-(?P<v>\d+\.\d+)-(?P<f>Workstation|Workstation-Lite|KDE)-x86_64\.iso",
          _same("workstation", "workstation-lite", "kde")),
    _Rule("almalinux", r"AlmaLinux-(?P<v>\d+\.\d+)-x86_64-(?P<f>dvd|minimal|boot)\.iso",
          _same("dvd", "minimal", "boot")),
    _Rule("almalinux", r"AlmaLinux-(?P<v>\d+\.\d+)-x86_64_v2-(?P<f>dvd|minimal|boot)\.iso",
          {"dvd": "dvd-v2", "minimal": "minimal-v2", "boot": "boot-v2"}),
    _Rule("almalinux", r"AlmaLinux-(?P<v>\d+\.\d+)-x86_64-Live-(?P<f>GNOME|KDE)\.iso",
          {"gnome": "live-gnome", "kde": "live-kde"}),
    # The date is the build, and the only part a point release changes.
    _Rule("elementary", rf"elementaryos-{V}-stable-amd64\.(?P<d>\d+)\.iso", "stable",
          version="{v} ({d})"),
    _Rule("tuxedo", r"TUXEDO-OS-(?P<v>\d{12})\.iso", "standard"),
    _Rule("mageia", rf"Mageia-{V}-x86_64\.iso", "classic-dvd"),
    _Rule("mageia", rf"Mageia-{V}-Live-(?P<f>Plasma|GNOME|Xfce)-x86_64\.iso",
          {"plasma": "live-plasma", "gnome": "live-gnome", "xfce": "live-xfce"}),
    _Rule("mageia", rf"Mageia-{V}-netinstall-x86_64\.iso", "netinstall"),

    _Rule("mxlinux", rf"MX-{V}_(?P<f>Xfce_ahs|Xfce|KDE|fluxbox)_x64\.iso",
          {"xfce": "xfce", "xfce_ahs": "xfce-ahs", "kde": "kde", "fluxbox": "fluxbox"}),
    _Rule("devuan", rf"devuan_[a-z]+_{V}_amd64_"
          r"(?P<f>desktop-live|netinstall|server|minimal-live|desktop)\.iso",
          _same("desktop-live", "netinstall", "server", "minimal-live", "desktop")),
    # VEIM's own name for it: upstream's is mini.iso for every build.
    _Rule("devuan", r"devuan_[a-z]+_(?P<v>\d{8}-[\w.\-]+)_arm64_netboot\.iso", "netboot-arm64"),
    _Rule("slackware", rf"slackware64-{V}-install-dvd\.iso", "install-dvd"),

    _Rule("arch", r"archlinux-(?P<v>\d{4}\.\d{2}\.\d{2})-x86_64\.iso", "standard"),
    # VEIM's own name for it: upstream's is ipxe-arch.efi for every build.
    _Rule("arch", r"ipxe-arch-(?P<v>\d{4}\.\d{2}\.\d{2})\.efi", "ipxe-efi"),
    _Rule("manjaro", rf"manjaro-(?P<f>kde|gnome|xfce)-{V}-\d+-linux\d+\.iso",
          {"kde": "plasma", "gnome": "gnome", "xfce": "xfce"}),
    _Rule("manjaro", rf"manjaro-(?P<f>kde|gnome|xfce)-{V}-minimal-\d+-linux\d+\.iso",
          {"kde": "plasma-minimal", "gnome": "gnome-minimal", "xfce": "xfce-minimal"}),
    _Rule("endeavour", r"EndeavourOS_[A-Za-z_-]+-(?P<v>\d{4}\.\d{2}\.\d{2})\.iso", "standard"),
    _Rule("endeavour", r"EndeavourOS_[A-Za-z_-]+-(?P<v>\d{4}\.\d{2}\.\d{2})_R(?P<r>\d+)\.iso", "standard",
          version="{v} R{r}"),
    _Rule("artix", rf"artix-(?P<f>(?:community-)?[a-z]+-openrc)-{DATE8}-x86_64\.iso",
          _same("plasma-openrc", "xfce-openrc", "base-openrc", "cinnamon-openrc", "mate-openrc",
                "lxqt-openrc", "lxde-openrc", "community-gtk-openrc", "community-qt-openrc")),
    _Rule("artix_other_init", rf"artix-(?P<f>[a-z]+-(?:dinit|runit|s6))-{DATE8}-x86_64\.iso",
          _same("base-runit", "base-dinit", "plasma-dinit", "xfce-dinit", "cinnamon-dinit", "mate-dinit",
                "lxqt-dinit", "lxde-dinit", "base-s6")),
    _Rule("void", rf"void-live-x86_64-(?P<m>musl-)?{DATE8}-(?P<f>base|xfce)\.iso",
          lambda m: ("musl-" if m.group("m") else "") + m.group("f").lower()),
    _Rule("gentoo", rf"install-amd64-minimal-{DATE8}T\d{{6}}Z\.iso", "minimal"),
    _Rule("gentoo", rf"livegui-amd64-{DATE8}T\d{{6}}Z\.iso", "livegui"),
    _Rule("omarchy", rf"omarchy-{V}(?:-x86)?\.iso", "standard"),
    _Rule("omarchy", rf"omarchy-{V}-aarch64\.iso", "standard-arm64"),

    # VEIM's own name for it: upstream's is the same for every build.
    _Rule("bazzite", rf"(?P<f>bazzite(?:-deck)?(?:-gnome)?(?:-nvidia(?:-open)?)?)-stable-live-{DATE8}-amd64\.iso",
          {"bazzite": "desktop-kde", "bazzite-gnome": "desktop-gnome", "bazzite-deck": "deck-kde",
           "bazzite-deck-gnome": "deck-gnome", "bazzite-nvidia": "desktop-nvidia",
           "bazzite-nvidia-open": "desktop-nvidia-open", "bazzite-gnome-nvidia": "desktop-gnome-nvidia",
           "bazzite-gnome-nvidia-open": "desktop-gnome-nvidia-open"}),
    _Rule("garuda", r"garuda-(?P<f>dr460nized-gaming|dr460nized|gnome|kde-lite|xfce|cinnamon|mokka"
                    r"|hyprland|sway|i3|cosmic)-linux-[a-z]+-(?P<v>\d{6})\.iso",
          _same("dr460nized-gaming", "dr460nized", "gnome", "kde-lite", "xfce", "cinnamon", "mokka",
                "hyprland", "sway", "i3", "cosmic")),
    _Rule("cachyos", r"cachyos-(?P<f>desktop|handheld)-linux-(?P<v>\d{6})\.iso",
          _same("desktop", "handheld")),
    _Rule("nobara", r"Nobara-(?P<v>\d+)-(?P<f>Desktop|Official|KDE|GNOME|Steam-HTPC|Steam-Handheld)"
                    r"-(?P<d>\d{4}-\d{2}-\d{2})\.iso",
          # Official, KDE and GNOME were folded into Desktop in Nobara 44.
          {"desktop": "desktop", "official": "desktop", "kde": "desktop", "gnome": "desktop",
           "steam-htpc": "steam-htpc", "steam-handheld": "steam-handheld"},
          version="{v} ({d})"),
    _Rule("pikaos", rf"PikaOS-[A-Za-z]+-(?P<f>Full|Minimal|(?:NVIDIA-)?(?:KDE|GNOME|COSMIC|Hyprland|Niri))"
                    rf"-{V}-amd64-v3-(?P<d>[\d.]+)-\d+\.iso",
          # The images of one desktop each were folded into Full in December 2026.
          {"full": "full", "minimal": "minimal",
           **{nvidia + desktop: "full" for nvidia in ("", "nvidia-")
              for desktop in ("kde", "gnome", "cosmic", "hyprland", "niri")}},
          version="{v} ({d})"),

    _Rule("kali", r"kali-linux-(?P<v>\d{4}\.\d+[a-z]?)-installer-amd64\.iso", "installer"),
    _Rule("kali", r"kali-linux-(?P<v>\d{4}\.\d+[a-z]?)-installer-purple-amd64\.iso", "purple"),
    _Rule("kali", r"kali-linux-(?P<v>\d{4}\.\d+[a-z]?)-installer-netinst-amd64\.iso", "netinst"),
    _Rule("kali", r"kali-linux-(?P<v>\d{4}\.\d+[a-z]?)-(?P<f>live|installer-everything|live-everything)"
                  r"-amd64\.iso", {"live": "live", "installer-everything": "everything",
                                   "live-everything": "live-everything"}),
    _Rule("parrot", rf"Parrot-(?P<f>security|home)-{V}_amd64\.iso", _same("security", "home")),
    _Rule("parrot", rf"Parrot-spin-(?P<f>htb|hyprland|lxqt|mate)-{V}_amd64\.iso",
          _same("htb", "hyprland", "lxqt", "mate")),
    _Rule("tails", rf"tails-amd64-{V}\.iso", "standard"),
    _Rule("hackeros", rf"HackerOS-V{V}(?:-(?P<f>LTS|Cybersecurity|Gaming|Gnome|Xfce|NVIDIA))?\.iso",
          {"": "official", **_same("lts", "cybersecurity", "gaming", "gnome", "xfce", "nvidia")}),
    _Rule("qubes", rf"Qubes-R{V}-x86_64\.iso", "installer"),

    # The two branches differ only in how they write a version.
    _Rule("clonezilla", r"clonezilla-live-(?P<v>\d{8}-[a-z]+)-amd64\.iso", "alternative"),
    _Rule("clonezilla", r"clonezilla-live-(?P<v>\d+\.\d+\.\d+-\d+)-amd64\.iso", "stable"),
    _Rule("systemrescue", rf"systemrescue-{V}-amd64\.iso", "standard"),
    _Rule("grml", r"grml-(?P<f>full|small)-(?P<v>\d{4}\.\d{2}(?:\.\d+)*)-amd64\.iso", _same("full", "small")),
    _Rule("memtest", rf"memtest86plus-{V}-x86_64(?P<g>\.grub)?\.iso",
          lambda m: "grub" if m.group("g") else "x86_64"),
    _Rule("memtest", rf"memtest86plus-{V}-arm64(?P<g>\.grub)?\.iso",
          lambda m: "grub-arm64" if m.group("g") else "standard-arm64"),
    # VEIM's own names: upstream's are the same for every release.
    _Rule("netboot", rf"netboot\.xyz(?P<f>-sb-arm64|-arm64|-sb|-legacy|-multiarch)?-{V}\.iso",
          {"": "standard", "-arm64": "standard-arm64", "-sb": "sb", "-sb-arm64": "sb-arm64", "-legacy": "legacy",
           "-multiarch": "multiarch"}),
    _Rule("netboot", rf"netboot\.xyz(?P<f>-snp|-arm64-snp|-arm64)?-{V}\.efi",
          {"": "efi", "-arm64-snp": "snp-arm64", "-snp": "snp", "-arm64": "arm64"}),
    _Rule("proxmox", r"proxmox-(?P<f>ve|backup-server|mail-gateway|datacenter-manager)"
                     r"_(?P<v>\d+\.\d+-\d+)\.iso",
          {"ve": "installer", "backup-server": "backup-server", "mail-gateway": "mail-gateway",
           "datacenter-manager": "datacenter-manager"}),
    _Rule("proxmox", r"proxmox-ve_(?P<v>\d+\.\d+-\d+)-arm64\.iso", "installer-arm64"),
    _Rule("gparted", r"gparted-live-(?P<v>\d+(?:\.\d+)*-\d+)-amd64\.iso", "standard"),
    _Rule("rescuezilla", rf"rescuezilla-{V}-64bit\.[a-z]+\.iso", "standard"),
    # The version is the release tag, v2025.11_31_x86-64_0.42, which the
    # name spells with the "v" moved (or dropped, as 0.37's was) and the
    # build date added. The Buildroot base can be a point release, 2024.02.2.
    _Rule("shredos", r"shredos-(?P<b>\d{4}\.\d+(?:\.\d+)?_\d+(?:\.\d+)?)_x86-64_v?(?P<n>\d+(?:\.\d+)*)_\d{8}"
                     r"(?P<f>_lite)?\.img",
          {"": "standard", "_lite": "lite"},
          version="{b}_x86-64_{n}"),

    _Rule("supergrub2", r"supergrub2-classic-(?P<v>\d+\.\d+s\d+)-(?P<f>multiarch|x86_64_efi|i386_pc|i386_efi)"
                        r"-CD\.iso",
          {"multiarch": "multiarch", "x86_64_efi": "x86_64-efi", "i386_pc": "i386-pc", "i386_efi": "i386-efi"}),
    # The Secure Boot build, as unpacked from supergrub2-<v>-multiarch-USB.img.zip.
    _Rule("supergrub2", r"supergrub2-(?P<v>\d+\.\d+s\d+)-multiarch-USB\.img", "usb"),
    _Rule("hrmpf", rf"hrmpf-x86_64-{DATE8}\.iso", "standard"),
    _Rule("caine", r"caine(?P<v>\d+(?:\.\d+)?)(?!alpha|beta|rc|pre|test)[a-z]*\.iso", "standard"),  # caine14.0.iso, caine11.iso, caine15lumen.iso

    _Rule("linuxlite", r"linux-lite-(?P<v>\d+\.\d+)-64bit\.iso", "standard"),
    _Rule("freebsd", r"FreeBSD-(?P<v>\d+\.\d+)-RELEASE-amd64-(?P<f>disc1|dvd1|bootonly)\.iso",
          _same("disc1", "dvd1", "bootonly")),
    _Rule("freebsd", r"FreeBSD-(?P<v>\d+\.\d+)-RELEASE-arm64-aarch64-(?P<f>disc1|dvd1|bootonly)\.iso",
          {f: f + ARM64_SUFFIX for f in ("disc1", "dvd1", "bootonly")}),
    _Rule("ipfire", r"ipfire-(?P<v>\d+\.\d+)-core(?P<c>\d+)-x86_64\.iso", "standard",
          version="{v} Core {c}"),
    _Rule("oracle", r"OracleLinux-R(?P<r>\d+)-U(?P<u>\d+)-x86_64-(?P<f>dvd|boot)\.iso",
          _same("dvd", "boot"), version="{r}.{u}"),
    _Rule("oracle", r"OracleLinux-R(?P<r>\d+)-U(?P<u>\d+)-aarch64-boot-uek\.iso", "boot-arm64",
          version="{r}.{u}"),
    # VEIM's own name for it: upstream calls every release "metal-amd64.iso".
    _Rule("talos", rf"talos-{V}-metal-amd64\.iso", "metal"),
    _Rule("centos", r"CentOS-Stream-(?P<s>\d+)-(?P<c>\d{8}\.\d+)-x86_64-(?P<f>dvd1|boot)\.iso",
          {"dvd1": "dvd", "boot": "boot"}, version="{s} ({c})"),
    _Rule("centos", r"CentOS-Stream-Image-(?P<f>GNOME|KDE|MAX|MIN)-Live\.x86_64-(?P<s>\d+)-(?P<c>\d{12})\.iso",
          {"gnome": "gnome-live", "kde": "kde-live", "max": "max-live", "min": "min-live"},
          version="{s} ({c})"),
    # A dated refresh or a respin ("8.1.0-2"), and a series' first image, which has no build.
    _Rule("xcpng", r"xcp-ng-(?P<v>\d+\.\d+\.\d+)-(?P<b>\d+(?:\.\d+)?)(?P<n>-netinstall)?\.iso",
          lambda m: "netinstall" if m.group("n") else "standard", version="{v} ({b})"),
    _Rule("xcpng", r"xcp-ng-(?P<v>\d+\.\d+\.\d+)(?P<n>-netinstall)?\.iso",
          lambda m: "netinstall" if m.group("n") else "standard"),
    _Rule("openeuler", r"openEuler-(?P<v>\d\d\.\d\d(?:-LTS(?:-SP\d+)?)?)(?P<n>-netinst)?-x86_64-dvd\.iso",
          lambda m: ("lts" if "lts" in m.group("v").lower() else "innovation")
                    + ("-netinst" if m.group("n") else "")),
    _Rule("openeuler", r"openEuler-(?P<v>\d\d\.\d\d)-DevStation-x86_64-dvd\.iso", "devstation"),
    _Rule("openeuler", r"openEuler-(?P<v>\d\d\.\d\d-LTS(?:-SP\d+)?)-edge-x86_64-dvd\.iso", "edge"),
    # VEIM's own name for it: upstream's carries only the build time.
    _Rule("openeuler", r"openEuler-(?P<v>\d\d\.\d\d)-embedded-generic-x86-64-(?P<b>\d{14})\.iso", "embedded",
          version="{v} ({b})"),

    _Rule("puppy", rf"BookwormPup64_{V}\.iso", "bookworm"),
    _Rule("puppy", rf"fossapup64-{V}\.iso", "fossa"),
    # The official builds are numbered by series and build date; the 11.x
    # test builds are still recognised, so one on a drive is offered them.
    _Rule("puppy", r"TrixiePup64-Wayland-(?P<v>\d{4}-\d{6})\.iso", "trixie"),
    _Rule("puppy", rf"Trixiepup64_Wayland-{V}\.iso", "trixie"),
    _Rule("puppy", r"TrixiePup64-Retro-(?P<v>\d{4}-\d{6})\.iso", "trixie-retro"),
    _Rule("puppy", r"(?P<f>ResolutePup64|S15Pup64|VoidPup64)-(?P<v>\d+\.\d+-\d{6})\.iso",
          {"resolutepup64": "resolute", "s15pup64": "s15", "voidpup64": "void"}),
    _Rule("tinycore", rf"(?P<f>CorePlus|TinyCorePure64|TinyCore|CorePure64|Core)-{V}\.iso",
          _same("coreplus", "tinycorepure64", "tinycore", "corepure64", "core")),
    _Rule("alpine", rf"alpine-(?P<f>standard|extended|virt|xen)-{V}-x86_64\.iso",
          _same("standard", "extended", "virt", "xen")),
    # The rolling line is numbered by year and month, the stable one like Debian.
    _Rule("sparky_rolling", r"sparkylinux-(?P<v>\d{4}\.\d{2})-x86_64-(?P<f>xfce|kde|lxqt|mate|minimalgui"
                            r"|minimalgui-labwc|minimalcli|gameover|multimedia|rescue)\.iso",
          lambda m: "rolling-" + m.group("f").lower()),
    _Rule("sparky", rf"sparkylinux-{V}-x86_64-(?P<f>xfce|kde|lxqt|mate|minimalgui|minimalcli)\.iso",
          _same("xfce", "kde", "lxqt", "mate", "minimalgui", "minimalcli")),
    _Rule("antix", rf"antiX-{V}_x64-(?P<f>full|core)\.iso", _same("full", "core")),
    # 6.x leaves Plasma unmarked and calls Trinity -tde; 7.0 spells both out.
    _Rule("q4os", rf"q4os-{V}-x64(?P<f>-plasma|-tde|-trinity|-instcd)?\.r\d+\.iso",
          lambda m: {"": "plasma", "-plasma": "plasma", "-tde": "trinity", "-trinity": "trinity",
                     "-instcd": "instcd"}[(m.group("f") or "").lower()]),
    _Rule("fydeos", r"FydeOS_for_PC_(?P<f>iris|apu|slim)_v(?P<v>\d+(?:\.\d+)*(?:-SP\d+)?)-io\.img",
          _same("iris", "apu", "slim")),
    _Rule("fydeos", r"FydeOS_for_You_Surface_(?P<f>Go\d?|Pro_\d(?:_Plus)?)_v(?P<v>\d+(?:\.\d+)*(?:-SP\d+)?)-io\.img",
          lambda m: "surface-" + m.group("f").lower().replace("_plus", "plus").replace("_", "")),
    _Rule("solus", r"Solus-(?P<f>Budgie|GNOME|Plasma|Xfce)-Release-(?P<v>\d{4}-\d{2}-\d{2})\.iso",
          _same("budgie", "gnome", "plasma", "xfce")),
    _Rule("ultramarine", r"ultramarine(?P<f>-gnome|-xfce|-niri)?-(?P<v>\d+)-live-anaconda-x86_64\.iso",
          {"": "plasma", "-gnome": "gnome", "-xfce": "xfce", "-niri": "niri"}),
    _Rule("deepin", rf"deepin-desktop-community-{V}-amd64\.iso", "desktop"),
    _Rule("pardus", rf"Pardus-{V}-(?P<f>XFCE|GNOME|SERVER)-amd64\.iso", _same("xfce", "gnome", "server")),
    _Rule("pureos", rf"pureos-(?P<r>\d+)-(?P<f>gnome|plasma)-live-{DATE8}_amd64\.iso",
          _same("gnome", "plasma"), "{r} ({v})"),
    # live-build calls everybody's image "<name>-amd64.hybrid.iso".
    _Rule("bunsenlabs", rf"{more_desktops.BUNSENLABS}-\d+-(?P<v>\d{{6}})-amd64\.hybrid\.iso", "standard"),
    _Rule("slax", r"slax-(?P<v>\d{4}\.\d+)-64bit-(?P<b>\d+)\.iso", "standard", "{v}-{b}"),
    _Rule("anduinos", r"AnduinOS-(?P<v>\d+\.0\.\d+)-amd64\.iso", "lts"),
    _Rule("anduinos", r"AnduinOS-(?P<v>\d+\.\d+\.\d+)-amd64\.iso", "latest"),
    _Rule("chimera", rf"chimera-linux-x86_64-LIVE-{DATE8}-(?P<f>gnome|plasma|base)\.iso",
          _same("gnome", "plasma", "base")),
    _Rule("guix", rf"guix-system-install-{V}\.x86_64-linux\.iso", "standard"),
    _Rule("ucs", r"UCS_(?P<v>\d+\.\d+-\d+)-amd64\.iso", "standard"),
    _Rule("vanilla", rf"Vanilla-OS-(?P<r>\d+(?:\.\d+)*)-stable-amd64\.{DATE8}\.iso", "stable", lambda m: with_point(m.group("r"), m.group("v"))),
    _Rule("minios", rf"minios-[a-z]+-[a-z]+-(?P<f>standard|toolbox|ultra|minimum)-amd64-{V}\.iso",
          _same("standard", "toolbox", "ultra", "minimum")),
    _Rule("chromeos_flex", r"chromeos_(?P<v>\d+(?:\.\d+)+)_reven_recovery_stable-channel_[A-Za-z0-9_-]+\.img", "stable"),
    _Rule("steamos", r"steamdeck-(?:oobe-)?repair-(?P<d>\d{8}\.\d+)-(?P<v>\d+(?:\.\d+)+)\.img", "deck", "{v} ({d})"),
    _Rule("opnsense", rf"OPNsense-{V}-dvd-amd64\.iso", "dvd"),
    _Rule("foxclone", r"foxclone(?P<v>\d+(?:-\d+)?)[a-z]?-[a-z]+\.iso", "standard"),
    _Rule("freedos", rf"FreeDOS-{V}-LiveCD\.iso", "live"),
    _Rule("uefi_shell", r"UEFI-Shell-[\d.]+-(?P<v>\d{2}H\d)-RELEASE\.iso", "release", lambda m: m.group("v").upper()),
    _Rule("batocera", rf"batocera-x86_64-{V}-(?P<d>\d{{8}})\.img", "standard", lambda m: with_point(m.group("v"), m.group("d"))),
    # 12.90 and up are betas.
    _Rule("libreelec", r"LibreELEC-Generic\.x86_64-(?P<v>\d+\.[1-8]?\d\.\d+)\.img", "generic"),
    _Rule("truenas", rf"TrueNAS(?:-SCALE)?-{V}\.iso", "community"),
    _Rule("openmediavault", rf"openmediavault_{V}-amd64\.iso", "standard"),
    _Rule("ghostbsd", r"GhostBSD-(?P<v>\d+\.\d+[.-]R\d+\.\d+p\d+)(?P<f>-XFCE)?\.iso",
          lambda m: "xfce" if m.group("f") else "mate"),
    _Rule("hirens", rf"HBCD_PE_x64_v{V}\.iso", "pe"),
    _Rule("finnix", r"finnix-(?P<v>\d+)\.iso", "standard"),
    _Rule("memtest86", r"memtest86-(?P<v>\d+\.\d+)-build(?P<b>\d+)\.iso", "free", "{v} (Build {b})"),
    # As Microsoft's page names it: Win11_26H2_English_x64.iso, "v2" for a
    # refresh, and as VEIM does, with the start of its checksum. And as it is named for subscribers, with a month's updates in it.
    _Rule("windows11", r"Win11_(?P<v>\d\dH\d)_(?P<f>[A-Za-z_]+)_(?P<cpu>x64|Arm64)(?:v\d|_[0-9a-f]{8})?\.iso",
          windows.flavor_named, windows.version_named),
    _Rule("windows11", r"(?P<f>[a-z]{2}-[a-z]{2})_windows_11_consumer_editions_version_(?P<v>\d\dh\d)_"
                       r"(?:updated_[a-z]+_\d{4}_)?(?P<cpu>x64|arm64)_dvd_[0-9a-f]+\.iso",
          windows.flavor_named, windows.version_named),
    _Rule("windows10", r"Win10_(?P<v>\d\dH\d)_(?P<f>[A-Za-z_]+)_(?P<cpu>x64)(?:v\d|_[0-9a-f]{8})?\.iso",
          windows.flavor_named, windows.version_named),
    _Rule("windows10", r"(?P<f>[a-z]{2}-[a-z]{2})_windows_10_consumer_editions_version_(?P<v>\d\dh\d)_"
                       r"(?:updated_[a-z]+_\d{4}_)?(?P<cpu>x64)_dvd_[0-9a-f]+\.iso",
          windows.flavor_named, windows.version_named),
    *[_Rule(key, rf"Win{w}_(?P<v>\d\dH\d)_(?P<b>\d{{5}}\.\d+)_{kind}_(?P<f>[a-z]{{2}}-[a-z]{{2}})_(?P<cpu>x64|arm64)\.iso",
            windows.flavor_named, windows.version_made)
      for w in ("11", "10") for key, kind in ((f"windows{w}", "Consumer"), (f"windows{w}_business", "Business"))],
    _Rule("windows_server", rf"{windows.BUILD}\.\w+_SERVER_EVAL_x64FRE_en-us(?:_\d)?\.iso", windows.server_named),
    _Rule("windows_server", rf"windows-server-(?P<f>\d{{4}})-evaluation-{DATE8}\.iso",
          lambda m: m.group("f") if m.group("f") in ("2025", "2022", "2019") else "", windows.undated_server),
    _Rule("windows11", r"Windows11_Client_(?P<cpu>x64|arm64)_(?P<f>[a-z]{2}-[a-z]{2})_(?P<v>\d{5})_\d+\.iso",
          windows.flavor_built, windows.version_built),
]


# Every edition there is, also those this VEIM cannot fetch: it does not adopt
# them, but one a newer VEIM has adopted on the drive stays in the inventory.
_ALL = [cls() for cls in CATALOG]
_EDITIONS = {(r.key, f.id) for r in _ALL for f in r.x86_flavors() + r.arm64_flavors()}
# The editions for ARM64 there are, as (key, flavor id).
_ARM64_EDITIONS = {(r.key, f.id) for r in _ALL for f in r.arm64_flavors()}


def identify(filename: str) -> Optional[IsoIdentity]:
    """What `filename` is, if it is named exactly like an official download."""
    for rule in _RULES:
        found = rule.match(filename)
        if found and (found.key, found.flavor_id) in _EDITIONS:
            return found
    for arm, x86 in zip(ARM64, X86_64):
        as_x86 = re.sub(re.escape(arm), x86, filename, flags=re.IGNORECASE)
        if as_x86 == filename:
            continue
        for rule in _RULES:
            found = rule.match(as_x86)
            if found and (found.key, found.flavor_id + ARM64_SUFFIX) in _ARM64_EDITIONS:
                return IsoIdentity(found.key, found.flavor_id + ARM64_SUFFIX, found.version)
    return None


def known_flavors() -> Dict[str, set]:
    """Recipe key -> flavor ids these rules can produce, without those this
    VEIM cannot fetch. For the tests, which hold this table to the registry."""
    out: Dict[str, set] = {}
    beyond = _EDITIONS - {(r.key, f.id) for r in registry.get_all_recipes() for f in r.get_flavors()}
    hidden = {cls.key for cls in CATALOG} - {r.key for r in registry.get_all_recipes()}
    for rule in _RULES:
        if rule.key in hidden:
            continue
        if isinstance(rule.flavor, str):
            flavors = {rule.flavor}
        elif isinstance(rule.flavor, dict):
            flavors = set(rule.flavor.values())
        else:
            flavors = set()
        flavors = {f for f in flavors if (rule.key, f) not in beyond}
        out.setdefault(rule.key, set()).update(
            f for f in flavors if not f.endswith(ARM64_SUFFIX) or (rule.key, f) in _ARM64_EDITIONS - beyond)
        out[rule.key].update(f + ARM64_SUFFIX for f in flavors
                             if (rule.key, f + ARM64_SUFFIX) in _ARM64_EDITIONS - beyond)
    return out
