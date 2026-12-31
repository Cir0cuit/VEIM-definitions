"""Recognising official downloads by name.

Adoption rests on this being strict: a name that is merely similar must come
back as nothing, because the alternative is offering to overwrite somebody's
customised image with the stock one.
"""
import pytest

from veim_definitions.common import KNOWS_ARM64, can
from veim_definitions.iso_identity import identify, known_flavors
from veim_definitions.registry import registry

# (filename, key, flavor, version) exactly as the recipes reported them on
# 2026-09-21. tests/test_recipes_live.py holds the same promise against the
# live mirrors; this keeps it without a network.
OFFICIAL = [
    ("Fedora-KDE-Desktop-Live-44-1.7.x86_64.iso", "fedora", "kde", "44"),
    ("Fedora-Server-dvd-x86_64-44-1.7.iso", "fedora", "server", "44"),
    ("Fedora-Server-netinst-x86_64-44-1.7.iso", "fedora", "server-netinst", "44"),
    ("Fedora-IoT-ostree-44-20260427.0.x86_64.iso", "fedora", "iot", "44 (20260427.0)"),
    ("fedora-coreos-45.20261201.3.2-live-iso.x86_64.iso", "fedora", "coreos", "45.20261201.3.2"),
    ("netboot.xyz-multiarch-3.0.3.iso", "netboot", "multiarch", "3.0.3"),
    ("Fedora-Cinnamon-Live-44-1.7.x86_64.iso", "fedora_spins", "cinnamon", "44"),
    ("Fedora-MATE_Compiz-Live-44-1.7.x86_64.iso", "fedora_spins", "mate", "44"),
    ("Fedora-Xfce-Live-x86_64-41-1.4.iso", "fedora_spins", "xfce", "41"),
    ("Fedora-Sericea-ostree-x86_64-44-1.7.iso", "fedora_atomic", "sway-atomic", "44"),
    ("Fedora-COSMIC-Atomic-ostree-x86_64-44-1.7.iso", "fedora_atomic", "cosmic-atomic", "44"),
    ("Fedora-Silverblue-Installer-45-1.3.x86_64.iso", "fedora_atomic", "silverblue", "45"),
    ("Fedora-CosmicAtomic-Installer-45-1.3.x86_64.iso", "fedora_atomic", "cosmic-atomic", "45"),
    ("Fedora-SwayAtomic-Installer-45-1.4.x86_64.iso", "fedora_atomic", "sway-atomic", "45"),
    ("Fedora-BudgieAtomic-Installer-45-1.4.x86_64.iso", "fedora_atomic", "budgie-atomic", "45"),
    ("Fedora-Onyx-ostree-x86_64-44-1.7.iso", "fedora_atomic", "budgie-atomic", "44"),
    ("Fedora-Python-Classroom-Live-44-1.7.x86_64.iso", "fedora_labs", "python-classroom", "44"),
    ("ubuntucinnamon-26.04.1-desktop-amd64.iso", "ubuntu_lts", "cinnamon", "26.04.1"),
    ("ubuntu-unity-26.04-desktop-amd64.iso", "ubuntu_lts", "unity", "26.04"),
    ("ubuntukylin-26.04.1-desktop-amd64.iso", "ubuntu_lts", "kylin", "26.04.1"),
    ("debian-live-13.7.0-amd64-lxqt.iso", "debian", "lxqt", "13.7.0"),
    ("kali-linux-2026.2-installer-netinst-amd64.iso", "kali", "netinst", "2026.2"),
    ("alpine-virt-3.24.2-x86_64.iso", "alpine", "virt", "3.24.2"),
    ("garuda-hyprland-linux-garuda-260819.iso", "garuda", "hyprland", "260819"),
    ("sparkylinux-2026.06-x86_64-gameover.iso", "sparky_rolling", "rolling-gameover", "2026.06"),
    ("sparkylinux-2026.06-x86_64-xfce.iso", "sparky_rolling", "rolling-xfce", "2026.06"),
    ("sparkylinux-2026.09-x86_64-minimalgui-labwc.iso", "sparky_rolling", "rolling-minimalgui-labwc",
     "2026.09"),
    ("TinyCorePure64-16.2.iso", "tinycore", "tinycorepure64", "16.2"),
    ("Core-17.1.iso", "tinycore", "core", "17.1"),
    ("proxmox-backup-server_4.2-1.iso", "proxmox", "backup-server", "4.2-1"),
    ("proxmox-mail-gateway_9.1-1.iso", "proxmox", "mail-gateway", "9.1-1"),
    ("proxmox-datacenter-manager_1.1-1.iso", "proxmox", "datacenter-manager", "1.1-1"),
    ("linux-lite-8.0-64bit.iso", "linuxlite", "standard", "8.0"),
    ("FreeBSD-15.1-RELEASE-amd64-disc1.iso", "freebsd", "disc1", "15.1"),
    ("ipfire-2.29-core203-x86_64.iso", "ipfire", "standard", "2.29 Core 203"),
    ("OracleLinux-R10-U2-x86_64-dvd.iso", "oracle", "dvd", "10.2"),
    ("talos-1.14.1-metal-amd64.iso", "talos", "metal", "1.14.1"),
    ("CentOS-Stream-10-20260914.0-x86_64-dvd1.iso", "centos", "dvd", "10 (20260914.0)"),
    ("CentOS-Stream-Image-GNOME-Live.x86_64-10-202608080808.iso", "centos", "gnome-live", "10 (202608080808)"),
    ("CentOS-Stream-Image-KDE-Live.x86_64-10-202604020202.iso", "centos", "kde-live", "10 (202604020202)"),
    ("CentOS-Stream-Image-MAX-Live.x86_64-10-202608080808.iso", "centos", "max-live", "10 (202608080808)"),
    ("CentOS-Stream-Image-MIN-Live.x86_64-9-202608080808.iso", "centos", "min-live", "9 (202608080808)"),
    ("xcp-ng-8.3.0-20260806.iso", "xcpng", "standard", "8.3.0 (20260806)"),
    ("xcp-ng-8.3.0-20250606.2-netinstall.iso", "xcpng", "netinstall", "8.3.0 (20250606.2)"),
    ("xcp-ng-8.2.1.iso", "xcpng", "standard", "8.2.1"),          # a series' first image is undated
    ("xcp-ng-8.1.0-2-netinstall.iso", "xcpng", "netinstall", "8.1.0 (2)"),  # a respin
    ("openEuler-24.03-LTS-SP4-x86_64-dvd.iso", "openeuler", "lts", "24.03-LTS-SP4"),
    ("openEuler-25.09-netinst-x86_64-dvd.iso", "openeuler", "innovation-netinst", "25.09"),
    ("openEuler-26.09-DevStation-x86_64-dvd.iso", "openeuler", "devstation", "26.09"),
    ("openEuler-24.03-LTS-SP4-edge-x86_64-dvd.iso", "openeuler", "edge", "24.03-LTS-SP4"),
    # VEIM's own name: upstream's carries only the build time (see recipes/enterprise.py).
    ("openEuler-26.09-embedded-generic-x86-64-20260929034257.iso", "openeuler", "embedded",
     "26.09 (20260929034257)"),
    ("caine14.0.iso", "caine", "standard", "14.0"),
    ("caine11.iso", "caine", "standard", "11"),
    ("caine15lumen.iso", "caine", "standard", "15"),             # since 15 the codename follows
    ("supergrub2-classic-2.06s4-x86_64_efi-CD.iso", "supergrub2", "x86_64-efi", "2.06s4"),
    ("supergrub2-2.06s4-multiarch-USB.img", "supergrub2", "usb", "2.06s4"),
    ("hrmpf-x86_64-20251231.iso", "hrmpf", "standard", "20251231"),
    ("ubuntu-26.04.1-desktop-amd64.iso", "ubuntu_lts", "desktop", "26.04.1"),
    ("ubuntu-26.04.1-live-server-amd64.iso", "ubuntu_lts", "server", "26.04.1"),
    ("kubuntu-26.04.1-desktop-amd64.iso", "ubuntu_lts", "kubuntu", "26.04.1"),
    ("ubuntu-mate-25.10-desktop-amd64.iso", "ubuntu", "mate", "25.10"),
    # A long-term support image is Ubuntu LTS's, any other Ubuntu's; Ubuntu
    # LTS has no MATE, so a MATE one stays Ubuntu's.
    ("ubuntu-26.10-desktop-amd64.iso", "ubuntu", "desktop", "26.10"),
    ("ubuntu-25.04-desktop-amd64.iso", "ubuntu", "desktop", "25.04"),
    ("kubuntu-26.10-desktop-amd64.iso", "ubuntu", "kubuntu", "26.10"),
    ("ubuntu-24.04.5.1-desktop-amd64.iso", "ubuntu_lts", "desktop", "24.04.5.1"),
    ("ubuntu-26.04-live-server-amd64.iso", "ubuntu_lts", "server", "26.04"),
    ("ubuntu-mate-24.04.5-desktop-amd64.iso", "ubuntu", "mate", "24.04.5"),
    ("xubuntu-26.10-minimal-amd64.iso", "ubuntu", "xubuntu-minimal", "26.10"),
    ("xubuntu-26.04.1-minimal-amd64.iso", "ubuntu_lts", "xubuntu-minimal", "26.04.1"),
    ("linuxmint-22.3-cinnamon-64bit.iso", "mint", "cinnamon", "22.3"),
    ("lmde-7-cinnamon-64bit.iso", "mint", "lmde", "7"),
    ("lmde-6-cinnamon-64bit.iso", "mint", "lmde", "6"),
    ("debian-13.7.0-amd64-netinst.iso", "debian", "netinst", "13.7.0"),
    ("debian-live-13.7.0-amd64-kde.iso", "debian", "kde", "13.7.0"),
    ("debian-13.8.0-amd64-DVD-1.iso", "debian", "dvd", "13.8.0"),
    ("debian-edu-13.8.0-amd64-netinst.iso", "debian", "edu-netinst", "13.8.0"),
    ("debian-live-13.8.0-amd64-debian-junior.iso", "debian", "junior", "13.8.0"),
    ("pop-os_22.04_amd64_nvidia_58.iso", "popos", "nvidia", "22.04 (Build 58)"),
    ("Zorin-OS-18.1-Core-64-bit.iso", "zorin", "core", "18.1"),
    ("Zorin-OS-18-Core-64-bit-r3.iso", "zorin", "core", "18.0 r3"),
    ("Zorin-OS-17.3-Education-64-bit-r2.iso", "zorin", "education", "17.3 r2"),
    ("Zorin-OS-18.1-Lite-64-bit.iso", "zorin", "lite", "18.1"),
    ("Zorin-OS-17.3-Lite-64-bit-r2.iso", "zorin", "lite", "17.3 r2"),
    ("neon-user-desktop-20260903-0454.iso", "kde_neon", "user", "20260903-0454"),
    ("neon-user-desk-20261025-1825.iso", "kde_neon", "user", "20261025-1825"),
    ("neon-user-mobile-20261025-0728.iso", "kde_neon", "mobile", "20261025-0728"),
    ("openSUSE-Leap-15.6-DVD-x86_64-Current.iso", "opensuse_leap", "leap-dvd", "15.6"),
    ("Leap-16.0-offline-installer-x86_64-Build178.27.install.iso", "opensuse_leap", "leap-dvd",
     "16.0 (Build 178.27)"),
    ("Leap-16.0-online-installer-x86_64-Build178.27.install.iso", "opensuse_leap", "leap-net",
     "16.0 (Build 178.27)"),
    ("Leap-16.1-OEM.x86_64-16.1.0-KDE-Build3.31.install.iso", "opensuse_leap", "leap-oem-kde",
     "16.1 (Build 3.31)"),
    ("Leap-16.0-OEM.x86_64-16.0.0-GNOME-Build18.97.install.iso", "opensuse_leap", "leap-oem-gnome",
     "16.0 (Build 18.97)"),
    ("Leap-16.1-Immutable.x86_64-Base-SelfInstall-Build3.31.iso", "opensuse_leap", "leap-immutable",
     "16.1 (Build 3.31)"),
    ("openSUSE-Tumbleweed-KDE-Live-x86_64-Snapshot20260919-Media.iso", "opensuse",
     "tumbleweed-kde", "20260919"),
    ("openSUSE-Tumbleweed-NET-x86_64-Snapshot20260919-Media.iso", "opensuse",
     "tumbleweed-net", "20260919"),
    ("openSUSE-Tumbleweed-XFCE-Live-x86_64-Snapshot20261202-Media.iso", "opensuse",
     "tumbleweed-xfce", "20261202"),
    ("openSUSE-Tumbleweed-Rescue-CD-x86_64-Snapshot20261202-Media.iso", "opensuse",
     "tumbleweed-rescue", "20261202"),
    ("openSUSE-MicroOS-DVD-x86_64-Snapshot20261202-Media.iso", "opensuse", "microos", "20261202"),
    ("Tumbleweed-OEM.x86_64-1.0.0-KDE-Snapshot20261202.install.iso", "opensuse",
     "tumbleweed-oem-kde", "20261202"),
    ("Tumbleweed-OEM.x86_64-1.0.0-GNOME-Snapshot20261202.install.iso", "opensuse",
     "tumbleweed-oem-gnome", "20261202"),
    ("nixos-minimal-26.05.10304.6d663c0533ff-x86_64-linux.iso", "nixos", "minimal", "26.05.10304"),
    ("Rocky-10.2-x86_64-dvd1.iso", "rocky", "dvd", "10.2"),
    ("Rocky-10.2-x86_64-boot.iso", "rocky", "boot", "10.2"),
    ("Rocky-10.3-Workstation-x86_64.iso", "rocky", "workstation", "10.3"),
    ("Rocky-10.3-Workstation-Lite-x86_64.iso", "rocky", "workstation-lite", "10.3"),
    ("Rocky-10.3-KDE-x86_64.iso", "rocky", "kde", "10.3"),
    ("AlmaLinux-10.2-x86_64-minimal.iso", "almalinux", "minimal", "10.2"),
    ("AlmaLinux-10.3-x86_64-Live-GNOME.iso", "almalinux", "live-gnome", "10.3"),
    ("AlmaLinux-10.3-x86_64-Live-KDE.iso", "almalinux", "live-kde", "10.3"),
    ("AlmaLinux-10.3-x86_64_v2-dvd.iso", "almalinux", "dvd-v2", "10.3"),
    ("AlmaLinux-10.3-x86_64_v2-minimal.iso", "almalinux", "minimal-v2", "10.3"),
    ("AlmaLinux-10.3-x86_64_v2-boot.iso", "almalinux", "boot-v2", "10.3"),
    ("pop-os_24.04_amd64_intel_20.iso", "popos", "intel", "24.04 (Build 20)"),
    ("pop-os_24.04_amd64_generic_28.iso", "popos", "intel", "24.04 (Build 28)"),
    ("elementaryos-8.1-stable-amd64.20260219.iso", "elementary", "stable", "8.1 (20260219)"),
    ("TUXEDO-OS-202609161651.iso", "tuxedo", "standard", "202609161651"),
    ("Mageia-10-x86_64.iso", "mageia", "classic-dvd", "10"),
    ("Mageia-10-Live-Plasma-x86_64.iso", "mageia", "live-plasma", "10"),
    ("Mageia-10-netinstall-x86_64.iso", "mageia", "netinstall", "10"),
    ("MX-25.3_Xfce_x64.iso", "mxlinux", "xfce", "25.3"),
    ("MX-25.3_Xfce_ahs_x64.iso", "mxlinux", "xfce-ahs", "25.3"),
    ("devuan_excalibur_6.1.1_amd64_netinstall.iso", "devuan", "netinstall", "6.1.1"),
    ("devuan_excalibur_6.1.1_amd64_desktop-live.iso", "devuan", "desktop-live", "6.1.1"),
    ("devuan_excalibur_6.1.1_amd64_minimal-live.iso", "devuan", "minimal-live", "6.1.1"),
    ("devuan_excalibur_6.1.1_amd64_desktop.iso", "devuan", "desktop", "6.1.1"),
    ("slackware64-15.0-install-dvd.iso", "slackware", "install-dvd", "15.0"),
    ("archlinux-2026.09.01-x86_64.iso", "arch", "standard", "2026.09.01"),
    ("ipxe-arch-2021.07.24.efi", "arch", "ipxe-efi", "2021.07.24"),
    ("manjaro-kde-26.1.2-260910-linux71.iso", "manjaro", "plasma", "26.1.2"),
    ("manjaro-kde-27.0-minimal-261123-linux618.iso", "manjaro", "plasma-minimal", "27.0"),
    ("manjaro-gnome-27.0-minimal-261123-linux73.iso", "manjaro", "gnome-minimal", "27.0"),
    ("manjaro-xfce-27.0-minimal-261123-linux618.iso", "manjaro", "xfce-minimal", "27.0"),
    ("EndeavourOS_Titan-Nova-2026.08.15.iso", "endeavour", "standard", "2026.08.15"),
    ("EndeavourOS_Titan-Nova-2026.08.15_R1.iso", "endeavour", "standard", "2026.08.15 R1"),
    ("EndeavourOS_Endeavour_neo-2024.09.22.iso", "endeavour", "standard", "2024.09.22"),
    ("artix-plasma-openrc-20261104-x86_64.iso", "artix", "plasma-openrc", "20261104"),
    ("artix-lxqt-openrc-20261102-x86_64.iso", "artix", "lxqt-openrc", "20261102"),
    ("artix-lxde-openrc-20261102-x86_64.iso", "artix", "lxde-openrc", "20261102"),
    ("artix-community-gtk-openrc-20261102-x86_64.iso", "artix", "community-gtk-openrc", "20261102"),
    ("artix-community-qt-openrc-20261104-x86_64.iso", "artix", "community-qt-openrc", "20261104"),
    ("artix-base-runit-20260813-x86_64.iso", "artix_other_init", "base-runit", "20260813"),
    ("artix-base-dinit-20261102-x86_64.iso", "artix_other_init", "base-dinit", "20261102"),
    ("artix-plasma-dinit-20261104-x86_64.iso", "artix_other_init", "plasma-dinit", "20261104"),
    ("artix-xfce-dinit-20261102-x86_64.iso", "artix_other_init", "xfce-dinit", "20261102"),
    ("artix-cinnamon-dinit-20261102-x86_64.iso", "artix_other_init", "cinnamon-dinit", "20261102"),
    ("artix-mate-dinit-20261102-x86_64.iso", "artix_other_init", "mate-dinit", "20261102"),
    ("artix-lxqt-dinit-20261102-x86_64.iso", "artix_other_init", "lxqt-dinit", "20261102"),
    ("artix-lxde-dinit-20261102-x86_64.iso", "artix_other_init", "lxde-dinit", "20261102"),
    ("artix-base-s6-20261102-x86_64.iso", "artix_other_init", "base-s6", "20261102"),
    ("void-live-x86_64-20250202-xfce.iso", "void", "xfce", "20250202"),
    ("void-live-x86_64-musl-20250202-base.iso", "void", "musl-base", "20250202"),
    ("install-amd64-minimal-20260913T163055Z.iso", "gentoo", "minimal", "20260913"),
    ("livegui-amd64-20260913T163055Z.iso", "gentoo", "livegui", "20260913"),
    ("omarchy-4.0.4.iso", "omarchy", "standard", "4.0.4"),
    ("omarchy-4.5.0-x86.iso", "omarchy", "standard", "4.5.0"),
    ("garuda-dr460nized-gaming-linux-garuda-260819.iso", "garuda", "dr460nized-gaming", "260819"),
    ("garuda-xfce-linux-lts-260819.iso", "garuda", "xfce", "260819"),
    ("garuda-cosmic-linux-garuda-260819.iso", "garuda", "cosmic", "260819"),
    ("cachyos-handheld-linux-260628.iso", "cachyos", "handheld", "260628"),
    ("omarchy-4.5.0-x86.iso", "omarchy", "standard", "4.5.0"),
    ("Nobara-44-Steam-HTPC-2026-09-02.iso", "nobara", "steam-htpc", "44 (2026-09-02)"),
    ("Nobara-44-Desktop-2026-12-11.iso", "nobara", "desktop", "44 (2026-12-11)"),
    ("Nobara-43-KDE-2026-03-14.iso", "nobara", "desktop", "43 (2026-03-14)"),
    ("Nobara-43-Official-2026-03-14.iso", "nobara", "desktop", "43 (2026-03-14)"),
    ("Nobara-43-GNOME-2026-03-14.iso", "nobara", "desktop", "43 (2026-03-14)"),
    ("PikaOS-Nest-Full-4.0-amd64-v3-26.12.29-66.iso", "pikaos", "full", "4.0 (26.12.29)"),
    ("PikaOS-Nest-Minimal-4.0-amd64-v3-26.12.29-52.iso", "pikaos", "minimal", "4.0 (26.12.29)"),
    ("PikaOS-Nest-KDE-4.0-amd64-v3-26.08.20-4.iso", "pikaos", "full", "4.0 (26.08.20)"),
    ("PikaOS-Nest-NVIDIA-KDE-4.0-amd64-v3-26.08.20-4.iso", "pikaos", "full", "4.0 (26.08.20)"),
    ("PikaOS-Nest-NVIDIA-COSMIC-4.0-amd64-v3-26.08.20-4.iso", "pikaos", "full", "4.0 (26.08.20)"),
    ("PikaOS-Nest-NVIDIA-Hyprland-4.0-amd64-v3-26.08.20-4.iso", "pikaos", "full", "4.0 (26.08.20)"),
    ("PikaOS-Nest-NVIDIA-Niri-4.0-amd64-v3-26.08.20-4.iso", "pikaos", "full", "4.0 (26.08.20)"),
    ("PikaOS-Nest-Niri-4.0-amd64-v3-26.08.20-4.iso", "pikaos", "full", "4.0 (26.08.20)"),
    ("kali-linux-2026.2-installer-amd64.iso", "kali", "installer", "2026.2"),
    ("kali-linux-2026.2-installer-purple-amd64.iso", "kali", "purple", "2026.2"),
    ("Parrot-security-7.3_amd64.iso", "parrot", "security", "7.3"),
    ("Parrot-home-7.5_amd64.iso", "parrot", "home", "7.5"),
    ("Parrot-spin-htb-7.5_amd64.iso", "parrot", "htb", "7.5"),
    ("Parrot-spin-hyprland-7.5_amd64.iso", "parrot", "hyprland", "7.5"),
    ("Parrot-spin-lxqt-7.4_amd64.iso", "parrot", "lxqt", "7.4"),
    ("Parrot-spin-mate-7.10_amd64.iso", "parrot", "mate", "7.10"),
    # VEIM's own names: upstream's carry no version (see recipes/gaming.py).
    ("bazzite-stable-live-20261006-amd64.iso", "bazzite", "desktop-kde", "20261006"),
    ("bazzite-deck-stable-live-20261006-amd64.iso", "bazzite", "deck-kde", "20261006"),
    ("tails-amd64-7.13.iso", "tails", "standard", "7.13"),
    ("HackerOS-V5.0.iso", "hackeros", "official", "5.0"),
    ("HackerOS-V4.9-Cybersecurity.iso", "hackeros", "cybersecurity", "4.9"),
    ("HackerOS-V5.0-Gnome.iso", "hackeros", "gnome", "5.0"),
    ("HackerOS-V5.0-Xfce.iso", "hackeros", "xfce", "5.0"),
    ("HackerOS-V5.1-NVIDIA.iso", "hackeros", "nvidia", "5.1"),
    ("Qubes-R4.3.1-x86_64.iso", "qubes", "installer", "4.3.1"),
    ("clonezilla-live-20260913-resolute-amd64.iso", "clonezilla", "alternative", "20260913-resolute"),
    ("clonezilla-live-3.3.3-37-amd64.iso", "clonezilla", "stable", "3.3.3-37"),
    ("systemrescue-13.02-amd64.iso", "systemrescue", "standard", "13.02"),
    ("grml-small-2026.09-amd64.iso", "grml", "small", "2026.09"),
    ("grml-full-2026.09.1-amd64.iso", "grml", "full", "2026.09.1"),
    ("memtest86plus-8.10-x86_64.grub.iso", "memtest", "grub", "8.10"),
    # VEIM's own names: upstream's carry no version (see recipes/rescue.py).
    ("netboot.xyz-3.0.3.iso", "netboot", "standard", "3.0.3"),
    ("netboot.xyz-sb-3.0.3.iso", "netboot", "sb", "3.0.3"),
    ("netboot.xyz-3.0.3.efi", "netboot", "efi", "3.0.3"),
    ("netboot.xyz-snp-3.0.3.efi", "netboot", "snp", "3.0.3"),
    ("netboot.xyz-arm64-3.0.3.efi", "netboot", "arm64", "3.0.3"),
    ("netboot.xyz-sb-arm64-3.0.3.iso", "netboot", "sb-arm64", "3.0.3"),
    ("netboot.xyz-legacy-3.0.3.iso", "netboot", "legacy", "3.0.3"),
    ("proxmox-ve_9.2-1.iso", "proxmox", "installer", "9.2-1"),
    ("gparted-live-1.8.1-6-amd64.iso", "gparted", "standard", "1.8.1-6"),
    ("rescuezilla-2.6.2-64bit.noble.iso", "rescuezilla", "standard", "2.6.2"),
    ("rescuezilla-2.6.2-64bit.resolute.iso", "rescuezilla", "standard", "2.6.2"),
    ("shredos-2025.11_31_x86-64_v0.42_20260716.img", "shredos", "standard", "2025.11_31_x86-64_0.42"),
    ("shredos-2024.11_27_x86-64_0.38_20250123.img", "shredos", "standard", "2024.11_27_x86-64_0.38"),
    ("shredos-2024.02.2_26.0_x86-64_0.37_20240610.img", "shredos", "standard", "2024.02.2_26.0_x86-64_0.37"),
    ("shredos-2025.11_32_x86-64_v0.43.1_20261010_lite.img", "shredos", "lite", "2025.11_32_x86-64_0.43.1"),
    ("shredos-2025.11_31_x86-64_v0.42_20260716_lite.img", "shredos", "lite", "2025.11_31_x86-64_0.42"),
    ("shredos-2024.02.2_26.0_x86-64_0.37_20240610_lite.img", "shredos", "lite", "2024.02.2_26.0_x86-64_0.37"),
    ("BookwormPup64_10.0.12.iso", "puppy", "bookworm", "10.0.12"),
    ("Trixiepup64_Wayland-11.4.iso", "puppy", "trixie", "11.4"),
    ("TrixiePup64-Wayland-2606-261003.iso", "puppy", "trixie", "2606-261003"),
    ("TrixiePup64-Retro-2509-261203.iso", "puppy", "trixie-retro", "2509-261203"),
    ("ResolutePup64-26.04-261202.iso", "puppy", "resolute", "26.04-261202"),
    ("S15Pup64-22.12-261202.iso", "puppy", "s15", "22.12-261202"),
    ("VoidPup64-22.02-261202.iso", "puppy", "void", "22.02-261202"),
    ("CorePure64-15.0.iso", "tinycore", "corepure64", "15.0"),
    ("alpine-extended-3.24.2-x86_64.iso", "alpine", "extended", "3.24.2"),
    ("sparkylinux-8.4-x86_64-minimalcli.iso", "sparky", "minimalcli", "8.4"),
    ("antiX-26_x64-core.iso", "antix", "core", "26"),
    ("q4os-6.9-x64.r1.iso", "q4os", "plasma", "6.9"),
    ("q4os-6.9-x64-tde.r1.iso", "q4os", "trinity", "6.9"),
    ("q4os-7.0-x64-plasma.r1.iso", "q4os", "plasma", "7.0"),
    ("q4os-7.0-x64-trinity.r1.iso", "q4os", "trinity", "7.0"),
]

# Not adoptable, each for its own reason.
LEFT_ALONE = [
    "clonezilla-live-galaxybook-20260808.iso",      # customised: no official version in it
    "clonezilla-live-3.3.3-37-amd64-custom.iso",    # official name with something added
    "my-archlinux-2026.09.01-x86_64.iso",
    "ipxe-arch-2021.07.24.iso",                     # the netboot image is only an .efi here
    "ubuntu-26.04.1-desktop-amd64 (1).iso",
    "xubuntu-26.10-minimal-riscv64.iso",            # not x86_64
    "linux-lite-8.0-rc2-64bit.iso",                 # a release candidate
    "Zorin-OS-18-Core-Beta-64-bit-r1.iso",          # a beta
    "Zorin-OS-17-Lite-Beta-64-bit.iso",             # a beta
    "FreeBSD-15.2-BETA1-amd64-disc1.iso",
    "CentOS-Stream-10-latest-x86_64-dvd1.iso",
    "CentOS-Stream-Image-GNOME-Live.ppc64le-10-202608080808.iso",  # another architecture
    "CentOS-Stream-Image-XFCE-Live.x86_64-9-202608080808.iso",     # an edition the catalog does not offer
    "metal-amd64.iso",                              # Talos, under the name that says nothing
    "xcp-ng-8.3.0-rc1.iso",                         # a release candidate
    "xcp-ng-9.0-alpha.iso",                         # an alpha, unnumbered
    "caine16beta.iso",                              # a pre-release word where the codename goes
    "caine15.0rc.iso",
    "openEuler-26.09-DevStation-everything-x86_64-dvd.iso",  # an edition the catalog does not offer
    "openEuler-25.09-edge-x86_64-dvd.iso",          # Edge is offered from the LTS line only
    "openeuler-image-generic-x86-64-20260929034257.iso",  # Embedded, under the name without its release
    "supergrub2-classic-2.06s5-beta1-multiarch-CD.iso",
    "supergrub2-2.06s3-beta4-multiarch-USB.img",
    "supergrub2-2.06s4-multiarch-USB.img.zip",      # the archive: Ventoy boots only what is inside
    "supergrub2-classic-2.06s4-multiarch-USB.img",  # published, but not in the catalog
    "Fedora-Silverblue-Installer-45_Beta-1.3.x86_64.iso",  # a beta
    "q4os-7.0-x64-plasma.r8-testing.iso",           # a testing build
    "sparkylinux-2026.01~dev2-x86_64-labwc.iso",    # a development build
    "Win11_25H2_Klingon_x64.iso",
    "Windows11_Client_x64_en-us_99999_1.iso",       # a build of no release known here
    "debian-13-261201-amd64.hybrid.iso",            # somebody's own live-build image
    "mylive-12-240101-amd64.hybrid.iso",
    "Win11_25H2_English_x32.iso",
    "tiny11_25H2_English_x64.iso",
    "en-us_windows_11_business_editions_version_26h2_updated_dec_2026_x64_dvd_9a9c5aa2.iso",
    "HBCD_PE_x64.iso",
    "memtest.iso",
    "netboot.xyz-sb-3.0.3.efi",                     # no such edition: the ISO is the Secure Boot one
    "netboot.xyz-snponly-3.0.3.iso",                # published, but not in the catalog
    "fedora-coreos-45.20261201.3.2-metal.x86_64.iso",
    "netboot.xyz-legacy-3.0.3.efi",                 # published, but not in the catalog
    "artix-base-lowmem-openrc-20210405-x86_64.iso",  # a testing-iso build only
    "debian-13.8.0-amd64-DVD-2.iso",                # a package disc, not bootable on its own
    "debian-mac-13.8.0-amd64-netinst.iso",          # an edition the catalog does not offer
    "HackerOS-V5.0-Hydra.iso",
    "HackerOS-V5.1-Blue.iso",
    "shredos-2025.11_31_i686_v0.42_20260716_lite.img",    # 32-bit
    "shredos-2025.11_31_x86-64_v0.42_20260716_lite.iso",  # the catalog offers the .img
    # Official, but the name is the same for every release.
    "netboot.xyz.iso",
    "netboot.xyz.efi",
    "ipxe-arch.efi",
    "bazzite-stable-amd64.iso",
    "bazzite-stable-live-amd64.iso",
    "openSUSE-Tumbleweed-DVD-x86_64-Current.iso",
    "openSUSE-MicroOS-DVD-x86_64-Current.iso",
    "Tumbleweed-OEM.x86_64-KDE.iso",
    # Published, but not in the catalog.
    "openSUSE-MicroOS.x86_64-16.0.0-SelfInstall-Snapshot20261202.install.iso",
    "openSUSE-Tumbleweed-XFCE-Live-armv7hl-Snapshot20261202-Media.iso",
    "debian-13.8.0-arm64-gnome.iso",                 # built for amd64 only
    "ubuntu-26.10-live-server-arm64+largemem.iso",
    "Leap-16.1-Immutable.x86_64-Base-RT-SelfInstall-Build3.31.iso",
    "Leap-16.1-OEM.x86_64-15.6.0-KDE-Build3.31.install.iso",  # a release that is not its own
    "Leap-16.1-OEM.x86_64-KDE.iso",
    "Leap-16.1-Immutable.x86_64-Base-SelfInstall.iso",
    "latest-nixos-minimal-x86_64-linux.iso",
    "Rocky-10-latest-x86_64-dvd.iso",
    "Rocky-10-KDE-x86_64-latest.iso",
    "AlmaLinux-10-latest-x86_64-boot.iso",
    "AlmaLinux-10-latest-x86_64-Live-GNOME.iso",
    "AlmaLinux-10-latest-x86_64_v2-dvd.iso",
    "Leap-16.0-offline-installer-x86_64.install.iso",
]


# Read by the rules for x86-64 (iso_identity.py). Real names, one for each of
# the ways a project puts the processor into them.
FOR_ARM64 = [
    ("ubuntu-26.10-desktop-arm64.iso", "ubuntu", "desktop-arm64", "26.10"),
    ("ubuntu-26.04.1-live-server-arm64.iso", "ubuntu_lts", "server-arm64", "26.04.1"),
    ("debian-13.8.0-arm64-DVD-1.iso", "debian", "dvd-arm64", "13.8.0"),
    ("pop-os_26.04_arm64_generic_1.iso", "popos", "intel-arm64", "26.04 (Build 1)"),
    ("elementaryos-8.1-stable-arm64.20260219.iso", "elementary", "stable-arm64", "8.1 (20260219)"),
    ("Fedora-Server-dvd-aarch64-45-1.4.iso", "fedora", "server-arm64", "45"),
    ("Fedora-CosmicAtomic-Installer-45-1.4.aarch64.iso", "fedora_atomic", "cosmic-atomic-arm64", "45"),
    ("Fedora-IoT-ostree-45-20261031.0.aarch64.iso", "fedora", "iot-arm64", "45 (20261031.0)"),
    ("openSUSE-MicroOS-DVD-aarch64-Snapshot20261223-Media.iso", "opensuse", "microos-arm64", "20261223"),
    ("Leap-16.1-Immutable.aarch64-Base-SelfInstall-Build4.15.iso", "opensuse_leap",
     "leap-immutable-arm64", "16.1 (Build 4.15)"),
    ("void-live-aarch64-musl-20250202-xfce.iso", "void", "musl-xfce-arm64", "20250202"),
    ("install-arm64-minimal-20261227T234611Z.iso", "gentoo", "minimal-arm64", "20261227"),
    ("nixos-minimal-26.11.3810.c0e0185d28c3-aarch64-linux.iso", "nixos", "minimal-arm64", "26.11.3810"),
    ("kali-linux-2026.4-installer-netinst-arm64.iso", "kali", "netinst-arm64", "2026.4"),
    ("Parrot-home-7.5_arm64.iso", "parrot", "home-arm64", "7.5"),
    ("AlmaLinux-10.3-aarch64-Live-KDE.iso", "almalinux", "live-kde-arm64", "10.3"),
    ("Rocky-10.3-aarch64-dvd1.iso", "rocky", "dvd-arm64", "10.3"),
    ("Rocky-10.3-Workstation-Lite-aarch64.iso", "rocky", "workstation-lite-arm64", "10.3"),
    ("proxmox-ve_9.3-1-arm64.iso", "proxmox", "installer-arm64", "9.3-1"),
    ("FreeBSD-15.2-RELEASE-arm64-aarch64-disc1.iso", "freebsd", "disc1-arm64", "15.2"),
    ("OracleLinux-R10-U3-aarch64-boot-uek.iso", "oracle", "boot-arm64", "10.3"),
    ("CentOS-Stream-10-20261215.0-aarch64-dvd1.iso", "centos", "dvd-arm64", "10 (20261215.0)"),
    ("CentOS-Stream-Image-MIN-Live.aarch64-10-202510080808.iso", "centos", "min-live-arm64",
     "10 (202510080808)"),
    ("openEuler-24.03-LTS-SP4-netinst-aarch64-dvd.iso", "openeuler", "lts-netinst-arm64", "24.03-LTS-SP4"),
    ("alpine-virt-3.25.1-aarch64.iso", "alpine", "virt-arm64", "3.25.1"),
    ("grml-small-2026.12-arm64.iso", "grml", "small-arm64", "2026.12"),
    ("hrmpf-aarch64-20251231.iso", "hrmpf", "standard-arm64", "20251231"),
    ("ipfire-2.29-core207-aarch64.iso", "ipfire", "standard-arm64", "2.29 Core 207"),
    ("talos-1.15.0-metal-arm64.iso", "talos", "metal-arm64", "1.15.0"),
    ("memtest86plus-9.20-arm64.iso", "memtest", "standard-arm64", "9.20"),
    ("memtest86plus-9.20-arm64.grub.iso", "memtest", "grub-arm64", "9.20"),
    ("netboot.xyz-arm64-3.0.3.iso", "netboot", "standard-arm64", "3.0.3"),
    ("netboot.xyz-arm64-snp-3.0.3.efi", "netboot", "snp-arm64", "3.0.3"),
    ("fedora-coreos-45.20261201.3.2-live-iso.aarch64.iso", "fedora", "coreos-arm64", "45.20261201.3.2"),
    ("omarchy-4.6.3-aarch64.iso", "omarchy", "standard-arm64", "4.6.3"),
]


@pytest.mark.skipif(not KNOWS_ARM64, reason="this VEIM is shown no ARM64 editions")
@pytest.mark.parametrize("filename,key,flavor,version", FOR_ARM64)
def test_an_image_for_arm64_is_recognised_as_that(filename, key, flavor, version):
    found = identify(filename)
    assert found is not None, f"{filename} was not recognised"
    assert (found.key, found.flavor_id, found.version) == (key, flavor, version)


@pytest.mark.parametrize("filename,key,flavor,version", OFFICIAL)
def test_official_download_is_recognised(filename, key, flavor, version):
    found = identify(filename)
    assert found is not None, f"{filename} was not recognised"
    assert (found.key, found.flavor_id, found.version) == (key, flavor, version)


# Editions a VEIM without the feature is not shown. It has to know them all the
# same: it drops what it does not recognise from the inventory of a drive that a
# newer VEIM has adopted them on.
NEEDING = [
    ("torrent", "kali-linux-2026.4-live-amd64.iso", "kali", "live", "2026.4"),
    ("torrent", "kali-linux-2026.4-live-arm64.iso", "kali", "live-arm64", "2026.4"),
    ("torrent", "kali-linux-2026.4-installer-everything-amd64.iso", "kali", "everything", "2026.4"),
    ("torrent", "kali-linux-2026.4-live-everything-amd64.iso", "kali", "live-everything", "2026.4"),
    ("resolve", "Win11_26H2_English_x64v2.iso", "windows11", "en-us", "26H2"),
    ("esd", "Win11_26H2_26300.10251_Business_pl-pl_x64.iso", "windows11_business", "pl-pl", "26H2 (26300.10251)"),
    ("esd", "Win10_22H2_19045.3803_Consumer_en-us_arm64.iso", "windows10", "en-us-arm64", "22H2 (19045.3803)"),
    ("resolve", "Windows11_Client_x64_en-us_26300_9457.iso", "windows11", "en-us", "26H2"),
    ("resolve", "Windows11_Client_arm64_pl-pl_26300_9457.iso", "windows11", "pl-pl-arm64", "26H2"),
    ("resolve", "Win11_26H2_Polish_Arm64.iso", "windows11", "pl-pl-arm64", "26H2"),
    ("resolve", "Win11_26H2_Chinese_Simplified_x64.iso", "windows11", "zh-cn", "26H2"),
    ("resolve", "Win10_22H2_EnglishInternational_x64v1.iso", "windows10", "en-gb", "22H2"),
    ("resolve", "pl-pl_windows_11_consumer_editions_version_26h2_updated_dec_2026_x64_dvd_9a9c5aa2.iso",
     "windows11", "pl-pl", "26H2"),
]


@pytest.mark.parametrize("feature,filename,key,flavor,version", NEEDING)
def test_what_this_veim_cannot_fetch_it_still_recognises(feature, filename, key, flavor, version):
    found = identify(filename)
    if flavor.endswith("-arm64") and not KNOWS_ARM64:
        return
    assert found is not None and tuple(vars(found).values()) == (key, flavor, version)
    recipe = registry.get_recipe(key)
    shown = recipe is not None and flavor in {f.id for f in recipe.get_flavors()}
    assert shown == can(feature)


@pytest.mark.parametrize("filename", LEFT_ALONE)
def test_anything_else_is_left_alone(filename):
    assert identify(filename) is None


def test_case_of_the_name_does_not_matter():
    """FAT and exFAT keep the case a file was copied with, whatever that was."""
    assert identify("ARCHLINUX-2026.09.01-X86_64.ISO").key == "arch"


def test_every_rule_names_a_flavor_the_catalog_offers():
    """A rule pointing at a flavor that does not exist would adopt an ISO
    that every check then fails on."""
    for key, flavors in known_flavors().items():
        recipe = registry.get_recipe(key)
        assert recipe is not None, f"rule for unknown recipe {key!r}"
        offered = {f.id for f in recipe.get_flavors()}
        assert flavors <= offered, f"{key}: rules name {flavors - offered}, recipe offers {offered}"
