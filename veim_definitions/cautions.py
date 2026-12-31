"""What to know about an image before it is started, where a wrong step costs a
whole disk. VEIM shows it in the catalog; one too old for that ignores it.

ERASES is for automated installers: one confirmation or less, and a disk is
gone. VEIM asks before it downloads one, and marks it in Ventoy's menu.
CAREFUL is for a dangerous choice that is easily made by mistake.

Say what happens, on which disk, and what to do about it, from the project's
documentation, the files of the image or a test.
"""
from typing import Dict, Optional, Tuple

ERASES, CAREFUL = "erases", "careful"

_KIWI_OEM = ("Its “Install” entry writes a ready-made system over a whole disk. It names the disk and "
             "asks once, with “Yes” already selected. Disconnect the disks you want to keep, or read "
             "that question before you press Enter.")
_SPARKY = ("In its text installer (“Advanced Installer”), “Auto” erases a disk as soon as you select it. "
           "The question whether to continue comes after that, and “No” does not bring the disk back.")
_WINDOWS_SETUP = ("In the list of disks, “Next” on unallocated space installs at once, without a last "
                  "question. An encrypted disk, or one from Linux without a partition table, can look "
                  "unallocated. Check the number and the size of the disk first.")

# (key, edition) -> (level, text). Edition "" is every edition of the entry, and
# one without "-arm64" is for both processors.
WARNINGS: Dict[Tuple[str, str], Tuple[str, str]] = {
    ("openmediavault", ""): (ERASES,
        "It erases the disk without asking. After the language, the password and the time zone it "
        "takes the whole disk, and if the computer has only one, it never even names it. "
        "Disconnect every disk you want to keep before you start it."),
    ("chromeos_flex", ""): (ERASES,
        "Installing it erases a whole disk, and you cannot choose which: it takes the largest "
        "internal one. It asks once and does not name the disk. Trying it without installing "
        "erases nothing. Disconnect every disk you want to keep before you install it."),
    ("steamos", ""): (ERASES,
        "“Wipe Device & Install SteamOS” erases the first NVMe drive, whatever is on it. It asks once "
        "and does not name the drive. It is made for the Steam Deck: in a computer with several "
        "NVMe drives that can be the one with Windows or your files."),
    ("opensuse_leap", "leap-immutable"): (ERASES,
        "“Install” is already selected in its menu, and “Yes” in the only question that follows, so "
        "pressing Enter twice erases a whole disk. The question names the disk: read it first, or "
        "disconnect the disks you want to keep."),
    ("opensuse_leap", "leap-oem-kde"): (ERASES, _KIWI_OEM),
    ("opensuse_leap", "leap-oem-gnome"): (ERASES, _KIWI_OEM),
    ("opensuse", "tumbleweed-oem-kde"): (ERASES, _KIWI_OEM),
    ("opensuse", "tumbleweed-oem-gnome"): (ERASES, _KIWI_OEM),

    ("q4os", "instcd"): (CAREFUL,
        "The second entry of its menu, “NO questions, FULL automated”, erases the disk without "
        "asking. Choose “Classic install”, the first one, to decide about the disk yourself."),
    ("tuxedo", ""): (CAREFUL,
        "The entry “WebFAI” in its menu does not say that it erases anything. The system you pick "
        "there is installed without further questions on all built-in drives, and connected USB "
        "drives can be erased too, this one included. Choose “Live Mode & Install” instead."),
    ("deepin", ""): (CAREFUL,
        "“Full disk” installation also formats the second disk of a computer that has two. If there "
        "is anything on it, choose the manual installation, or disconnect that disk."),
    ("ipfire", ""): (CAREFUL,
        "“Unattended installation” in its menu waits 10 seconds and then erases the disk without a "
        "question. The normal “Install IPFire” names the disk and asks."),
    ("openeuler", "embedded"): (CAREFUL,
        "The “install” entry erases the disk whose name you type, at once and without a last "
        "question. The first entry only starts it in memory."),
    ("sparky", ""): (CAREFUL, _SPARKY),
    ("sparky_rolling", ""): (CAREFUL, _SPARKY),
    ("ghostbsd", ""): (CAREFUL,
        "Its installer erases the disks you ticked as soon as you press “Install” on the boot manager "
        "page. There is no last question, and this USB drive can be in the list as well."),
    ("shredos", ""): (CAREFUL,
        "It is made to erase disks beyond recovery. It starts with no disk selected, but once one is, "
        "a capital S begins at once. Check the model and the size of the disk before that."),
    ("fydeos", ""): (CAREFUL,
        "Its installer starts erasing as soon as you press “Install”, without another question. Check "
        "which disk is selected on that page. Trying it without installing erases nothing."),
    ("windows10", ""): (CAREFUL, _WINDOWS_SETUP),
    ("windows10_business", ""): (CAREFUL, _WINDOWS_SETUP),
    ("windows_server", "2022"): (CAREFUL, _WINDOWS_SETUP),
    ("windows_server", "2019"): (CAREFUL, _WINDOWS_SETUP),
    ("talos", ""): (CAREFUL,
        "“Reset Talos installation” in its menu erases the Talos system on this computer without a "
        "question. The first entry only starts it in memory."),
}


def warning(key: str, flavor_id: str) -> Optional[Tuple[str, str]]:
    """(level, text) for one edition, or None."""
    return WARNINGS.get((key, flavor_id.removesuffix("-arm64"))) or WARNINGS.get((key, ""))
