from typing import List, Dict, Optional, Tuple
from veim_definitions.common import DistroRecipe
from veim_definitions.cautions import warning
from veim_definitions.recipes.fedora import FedoraRecipe, FedoraAtomicRecipe, FedoraSpinsRecipe, FedoraLabsRecipe
from veim_definitions.recipes.ubuntu import UbuntuRecipe, UbuntuLTSRecipe
from veim_definitions.recipes.mint import MintRecipe
from veim_definitions.recipes.debian import DebianRecipe
from veim_definitions.recipes.arch import ArchRecipe
from veim_definitions.recipes.rolling import ManjaroRecipe, EndeavourRecipe, OmarchyRecipe
from veim_definitions.recipes.security import KaliRecipe, ParrotRecipe, CaineRecipe
from veim_definitions.recipes.modern_desktop import PopOSRecipe, KDENeonRecipe, ZorinRecipe, LinuxLiteRecipe
from veim_definitions.recipes.rescue import (
    ClonezillaRecipe, GPartedRecipe, RescuezillaRecipe, ShredOSRecipe,
    NetbootRecipe, SystemRescueRecipe, MemtestRecipe, SuperGrub2Recipe, HrmpfRecipe)
from veim_definitions.recipes.windows import (
    Windows11Recipe, Windows11BusinessRecipe, Windows10Recipe, Windows10BusinessRecipe,
    WindowsServerRecipe)
from veim_definitions.recipes.appliances import (
    BatoceraRecipe, LibreELECRecipe, TrueNASRecipe, OpenMediaVaultRecipe,
    GhostBSDRecipe, HirensRecipe, FinnixRecipe, PassMarkMemTestRecipe, OPNsenseRecipe, FoxcloneRecipe,
    FreeDOSRecipe, UEFIShellRecipe, ChromeOSFlexRecipe, SteamOSRecipe)
from veim_definitions.recipes.more_desktops import (
    SolusRecipe, UltramarineRecipe, DeepinRecipe, PardusRecipe, PureOSRecipe, BunsenLabsRecipe,
    SlaxRecipe, AnduinOSRecipe, ChimeraLinuxRecipe, GuixRecipe, UniventionRecipe, VanillaOSRecipe, MiniOSRecipe)
from veim_definitions.recipes.lightweight import PuppyRecipe, TinyCoreRecipe, AlpineRecipe
from veim_definitions.recipes.gaming import BazziteRecipe, GarudaRecipe, CachyOSRecipe, NobaraRecipe, PikaOSRecipe
from veim_definitions.recipes.community_desktop import (
    OpenSUSERecipe, OpenSUSELeapRecipe, NixOSRecipe, ElementaryRecipe, TuxedoRecipe, MageiaRecipe)
from veim_definitions.recipes.specialized import (
    ArtixRecipe, ArtixOtherInitRecipe, SparkyRecipe, SparkyRollingRecipe, TailsRecipe, FydeOSRecipe,
    HackerOSRecipe, AlmaLinuxRecipe)
from veim_definitions.recipes.debian_family import (
    MXLinuxRecipe, AntiXRecipe, DevuanRecipe, Q4OSRecipe, GrmlRecipe)
from veim_definitions.recipes.independent import VoidRecipe, GentooRecipe, SlackwareRecipe
from veim_definitions.recipes.enterprise import (
    RockyLinuxRecipe, ProxmoxRecipe, QubesRecipe, FreeBSDRecipe, IPFireRecipe, OracleLinuxRecipe,
    TalosRecipe, CentOSStreamRecipe, XCPngRecipe, OpenEulerRecipe)

# Order is the order the filter chips appear in.
CATEGORY_ORDER = [
    "Beginner Friendly",
    "General Purpose",
    "Rolling Release",
    "Enthusiast",
    "Gaming & Performance",
    "Media & Retro Gaming",
    "Security & Privacy",
    "Server & Enterprise",
    "Rescue & Diagnostics",
    "Lightweight",
    "Windows",
]

# Catalog entries that were split after inventories had been written with the
# old key: (key, flavor) as recorded -> the key that flavor lives under now.
MOVED_FLAVORS = {
    ("fedora", "cinnamon"): "fedora_spins",
    ("fedora", "xfce"): "fedora_spins",
    ("fedora", "budgie"): "fedora_spins",
    ("opensuse", "leap-dvd"): "opensuse_leap",
    ("opensuse", "leap-net"): "opensuse_leap",
    ("artix", "base-runit"): "artix_other_init",
    ("sparky", "rolling-xfce"): "sparky_rolling",
    ("sparky", "rolling-kde"): "sparky_rolling",
    ("sparky", "rolling-lxqt"): "sparky_rolling",
    ("sparky", "rolling-mate"): "sparky_rolling",
    ("sparky", "rolling-minimalgui"): "sparky_rolling",
    ("sparky", "rolling-minimalcli"): "sparky_rolling",
    ("sparky", "rolling-gameover"): "sparky_rolling",
    ("sparky", "rolling-multimedia"): "sparky_rolling",
    ("sparky", "rolling-rescue"): "sparky_rolling",
}

# Every entry in the catalog, and the filter chip it appears under.
CATALOG = {
    UbuntuRecipe: "Beginner Friendly",
    UbuntuLTSRecipe: "Beginner Friendly",
    MintRecipe: "Beginner Friendly",
    ZorinRecipe: "Beginner Friendly",
    PopOSRecipe: "Beginner Friendly",
    ElementaryRecipe: "Beginner Friendly",
    TuxedoRecipe: "Beginner Friendly",
    FydeOSRecipe: "Beginner Friendly",
    ChromeOSFlexRecipe: "Beginner Friendly",
    LinuxLiteRecipe: "Beginner Friendly",
    AnduinOSRecipe: "Beginner Friendly",

    FedoraRecipe: "General Purpose",
    FedoraAtomicRecipe: "General Purpose",
    FedoraSpinsRecipe: "General Purpose",
    FedoraLabsRecipe: "General Purpose",
    DebianRecipe: "General Purpose",
    OpenSUSERecipe: "General Purpose",
    OpenSUSELeapRecipe: "General Purpose",
    KDENeonRecipe: "General Purpose",
    MageiaRecipe: "General Purpose",
    MXLinuxRecipe: "General Purpose",
    GhostBSDRecipe: "General Purpose",
    SolusRecipe: "General Purpose",
    UltramarineRecipe: "General Purpose",
    DeepinRecipe: "General Purpose",
    PardusRecipe: "General Purpose",
    VanillaOSRecipe: "General Purpose",

    ArchRecipe: "Rolling Release",
    ManjaroRecipe: "Rolling Release",
    EndeavourRecipe: "Rolling Release",
    ArtixRecipe: "Rolling Release",
    ArtixOtherInitRecipe: "Rolling Release",
    OmarchyRecipe: "Rolling Release",

    GentooRecipe: "Enthusiast",
    SlackwareRecipe: "Enthusiast",
    NixOSRecipe: "Enthusiast",
    DevuanRecipe: "Enthusiast",
    VoidRecipe: "Enthusiast",
    ChimeraLinuxRecipe: "Enthusiast",
    GuixRecipe: "Enthusiast",

    BazziteRecipe: "Gaming & Performance",
    CachyOSRecipe: "Gaming & Performance",
    GarudaRecipe: "Gaming & Performance",
    NobaraRecipe: "Gaming & Performance",
    PikaOSRecipe: "Gaming & Performance",
    SteamOSRecipe: "Gaming & Performance",

    BatoceraRecipe: "Media & Retro Gaming",
    LibreELECRecipe: "Media & Retro Gaming",

    KaliRecipe: "Security & Privacy",
    ParrotRecipe: "Security & Privacy",
    TailsRecipe: "Security & Privacy",
    QubesRecipe: "Security & Privacy",
    HackerOSRecipe: "Security & Privacy",
    CaineRecipe: "Security & Privacy",
    PureOSRecipe: "Security & Privacy",

    AlmaLinuxRecipe: "Server & Enterprise",
    RockyLinuxRecipe: "Server & Enterprise",
    ProxmoxRecipe: "Server & Enterprise",
    CentOSStreamRecipe: "Server & Enterprise",
    OracleLinuxRecipe: "Server & Enterprise",
    OpenEulerRecipe: "Server & Enterprise",
    FreeBSDRecipe: "Server & Enterprise",
    XCPngRecipe: "Server & Enterprise",
    TalosRecipe: "Server & Enterprise",
    IPFireRecipe: "Server & Enterprise",
    TrueNASRecipe: "Server & Enterprise",
    OpenMediaVaultRecipe: "Server & Enterprise",
    OPNsenseRecipe: "Server & Enterprise",
    UniventionRecipe: "Server & Enterprise",

    SystemRescueRecipe: "Rescue & Diagnostics",
    ClonezillaRecipe: "Rescue & Diagnostics",
    GPartedRecipe: "Rescue & Diagnostics",
    RescuezillaRecipe: "Rescue & Diagnostics",
    GrmlRecipe: "Rescue & Diagnostics",
    MemtestRecipe: "Rescue & Diagnostics",
    ShredOSRecipe: "Rescue & Diagnostics",
    NetbootRecipe: "Rescue & Diagnostics",
    SuperGrub2Recipe: "Rescue & Diagnostics",
    HrmpfRecipe: "Rescue & Diagnostics",
    HirensRecipe: "Rescue & Diagnostics",
    FinnixRecipe: "Rescue & Diagnostics",
    PassMarkMemTestRecipe: "Rescue & Diagnostics",
    FoxcloneRecipe: "Rescue & Diagnostics",
    FreeDOSRecipe: "Rescue & Diagnostics",
    UEFIShellRecipe: "Rescue & Diagnostics",

    AntiXRecipe: "Lightweight",
    PuppyRecipe: "Lightweight",
    TinyCoreRecipe: "Lightweight",
    AlpineRecipe: "Lightweight",
    BunsenLabsRecipe: "Lightweight",
    SlaxRecipe: "Lightweight",
    MiniOSRecipe: "Lightweight",
    SparkyRecipe: "Lightweight",
    SparkyRollingRecipe: "Lightweight",
    Q4OSRecipe: "Lightweight",

    Windows11Recipe: "Windows",
    Windows11BusinessRecipe: "Windows",
    Windows10Recipe: "Windows",
    Windows10BusinessRecipe: "Windows",
    WindowsServerRecipe: "Windows",
}


class RecipeRegistry:
    def __init__(self):
        self._recipes: Dict[str, DistroRecipe] = {}
        for cls, category in CATALOG.items():
            recipe = cls()
            recipe.category = category
            if recipe.get_flavors():        # none: all of them need a newer VEIM
                self._recipes[recipe.key] = recipe

    def get_recipe(self, key: str) -> Optional[DistroRecipe]:
        return self._recipes.get(key)

    def get_all_recipes(self) -> List[DistroRecipe]:
        return list(self._recipes.values())

    def warning(self, key: str, flavor_id: str) -> Optional[Tuple[str, str]]:
        """What to know before starting this edition: (level, text), or None."""
        return warning(key, flavor_id)

    def get_categories(self) -> List[str]:
        """"All" plus every category that currently has at least one entry."""
        present = {r.category for r in self._recipes.values()}
        return ["All"] + [c for c in CATEGORY_ORDER if c in present]

registry = RecipeRegistry()
