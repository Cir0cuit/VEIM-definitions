"""Freshness Cases for veim_definitions/recipes/windows.py, and what asking
Microsoft for an address may and may not do.

The download page names the one release there is, not older ones. So the Cases
pin what is chosen from it, in any order of its rows.
"""
import base64
import hashlib
import json
import re
import time

import pytest

from veim_definitions import common
from veim_definitions.common import DownloadInfo, ScrapeError, can, is_older
from veim_definitions.iso_identity import identify
from veim_definitions.recipes import windows
from veim_definitions.recipes.windows import (
    BUSINESS, CONSUMER, Windows10BusinessRecipe, Windows10Recipe, Windows11BusinessRecipe, Windows11Recipe,
    WindowsServerRecipe)
from tests.freshness import Case, Resp, assert_newest, assert_no_fallback, identifies_as, use

ESD = "esd" in DownloadInfo.__dataclass_fields__
needs_esd = pytest.mark.skipif(not ESD, reason="this VEIM knows no .esd")
RESOLVES = "resolve" in DownloadInfo.__dataclass_fields__ and can("resolve")
needs_resolve = pytest.mark.skipif(not RESOLVES, reason="this VEIM is not shown these editions")

# ------------------------------------------------------- Windows 11 and 10

PAGES = "https://www.microsoft.com/en-us/software-download/"
SUMS = {"English": "A" * 64, "English International": "B" * 64, "Polish": "C" * 64,
        "Portuguese": "D" * 64, "Brazilian Portuguese": "E" * 64, "Chinese Simplified": "F" * 64}


def _page(version, product, system="Windows 11", gap=" "):
    rows = "".join(f"<tr><td>{name}{gap}64-bit</td><td>{sha}</td></tr>"
                   f"<tr><td>{name}{gap}32-bit</td><td>{'0' * 64}</td></tr>" for name, sha in SUMS.items())
    return (f"<h2>Download {system} (Version {version})</h2><select><option value=\"\">Select</option>"
            f'<option value="{product}">{system} (multi-edition ISO)</option></select>'
            f"<table><tr><th>Country Locale</th><th>Hash Code</th></tr>{rows}</table>")


# ----------------------------------------------------- Windows Server

EVAL = "https://www.microsoft.com/en-us/evalcenter/download-"
GO = "https://go.microsoft.com/fwlink/?linkid="
CDN = "https://software-static.download.prss.microsoft.com/dbazure/"
DATED = {"Last-Modified": "Wed, 16 Mar 2022 10:00:00 GMT"}


def _links(*pairs):
    return "<body>" + "".join(
        f'<a href="{GO}{i}&amp;clcid=0x409" aria-label="{label}">ISO</a>' for i, label in pairs) + "</body>"


def _goes(i, name):
    return {f"{GO}{i}&clcid=0x409": Resp(url=CDN + name, headers=DATED)}


def _server(year, name):
    return {EVAL + f"windows-server-{year}": _links(
        (6, f"Download Windows Server {year} VHD 64-bit (en-US)"),
        # As on 2025's page.
        (7, f"64-bit edition : Download Windows Server {year} Preview ISO 64-bit (en-US)"),
        (8, f"Download Windows Server {year} ISO 64-bit (ko-KR)")),
        **_goes(6, name[:-4] + ".vhd"), **_goes(7, name), **_goes(8, name.replace("en-us", "ru-ru"))}


SERVER_2025 = "26100.32230.260111-0550.lt_release_svc_refresh_SERVER_EVAL_x64FRE_en-us.iso"

SERVERS = {"windows_server": [
        Case(_server("2025", SERVER_2025), "2025", "26100.32230", SERVER_2025,
             newest_urls=(EVAL + "windows-server-2025", GO + "7&clcid=0x409")),
        # Names no build, and is told by its date.
        Case(_server("2022", "SERVER_EVAL_x64FRE_en-us.iso"), "2022", "20348.0 (20220316)",
             "windows-server-2022-evaluation-20220316.iso", newest_urls=(EVAL + "windows-server-2022",))]}


RECIPES = {"windows11": Windows11Recipe, "windows10": Windows10Recipe,
           "windows11_business": Windows11BusinessRecipe, "windows10_business": Windows10BusinessRecipe,
           "windows_server": WindowsServerRecipe}
RETAIL = {
    "windows11": [
        Case({PAGES + "windows11": _page("26H2", 3813)}, "en-us", "26H2", "Win11_26H2_English_x64_aaaaaaaa.iso",
             newest_urls=(PAGES + "windows11",)),
        Case({PAGES + "windows11": _page("26H2", 3813)}, "pt-br", "26H2",
             "Win11_26H2_BrazilianPortuguese_x64_eeeeeeee.iso", newest_urls=(PAGES + "windows11",)),
    ],
    "windows10": Case({PAGES + "windows10ISO": _page("22H2", 2618, "Windows 10")}, "en-gb", "22H2",
                      "Win10_22H2_EnglishInternational_x64_bbbbbbbb.iso", newest_urls=(PAGES + "windows10ISO",)),
}


@pytest.fixture(autouse=True)
def as_a_veim_without_wimlib(monkeypatch):
    """Which reads the download page. What the others do is below."""
    monkeypatch.setattr(windows, "can", lambda feature: feature == "resolve")
    monkeypatch.setattr(common, "can", lambda feature: True)
    monkeypatch.setattr(windows, "_catalogs", {})


# ------------------------------------------- the media tool's catalog

HOST = "http://dl.delivery.mp.microsoft.com/filestreamingservice/files/x/"


def _esd(build, day, release, kind, cpu, language, sha="Sha256", value="a" * 64, host=HOST):
    name = f"{build}.{day}-1200.{release}_release_svc_refresh_{kind}_{cpu}FRE_{language}.esd"
    return {"FileName": name, "LanguageCode": language, "FilePath": host + name, "Size": "1", sha: value}


def _listed(*files):
    return "<MCT><Files>" + "".join(
        "<File>" + "".join(f"<{k}>{v}</{k}>" for k, v in f.items()) + "</File>" for f in files) + "</Files></MCT>"


ELEVEN = [
    _esd("26300.9457", "260913", "26h2_ge", CONSUMER, "x64", "pl-pl"),
    _esd("26300.10251", "261209", "26h2_ge", CONSUMER, "x64", "pl-pl"),     # sorts before as text
    _esd("26200.99999", "261209", "25h2_ge", CONSUMER, "x64", "pl-pl"),
    _esd("26300.10251", "261209", "26h2_ge", CONSUMER, "A64", "pl-pl", value="c" * 64),
    _esd("26300.10251", "261209", "26h2_ge", CONSUMER, "x64", "en-us", value="b" * 64),
    _esd("26300.10251", "261209", "26h2_ge", BUSINESS, "x64", "pl-pl", value="d" * 64),
    _esd("26300.10251", "261209", "26h2_ge", BUSINESS, "A64", "pl-pl", value="e" * 64)]
TEN = [_esd("19045.3803", "231204", "22h2", kind, cpu, "pl-pl", "Sha1", "f" * 40)
       for kind in (CONSUMER, BUSINESS) for cpu in ("x64", "A64")]
MADE = [
    ("windows11", "pl-pl", "Win11_26H2_26300.10251_Consumer_pl-pl_x64.iso", "a"),
    ("windows11", "pl-pl-arm64", "Win11_26H2_26300.10251_Consumer_pl-pl_arm64.iso", "c"),
    ("windows11_business", "pl-pl", "Win11_26H2_26300.10251_Business_pl-pl_x64.iso", "d"),
    ("windows11_business", "pl-pl-arm64", "Win11_26H2_26300.10251_Business_pl-pl_arm64.iso", "e"),
    ("windows10", "pl-pl", "Win10_22H2_19045.3803_Consumer_pl-pl_x64.iso", ""),
    ("windows10", "pl-pl-arm64", "Win10_22H2_19045.3803_Consumer_pl-pl_arm64.iso", ""),
    ("windows10_business", "pl-pl", "Win10_22H2_19045.3803_Business_pl-pl_x64.iso", ""),
    ("windows10_business", "pl-pl-arm64", "Win10_22H2_19045.3803_Business_pl-pl_arm64.iso", "")]


@pytest.fixture
def published(monkeypatch):
    """What the catalogs hold; `published.read` counts how often each is read."""
    class Published(dict):
        read = []
    catalogs = Published({"11": ELEVEN, "10": TEN})
    catalogs.read = []

    def cab(windows_):
        def read(session):
            catalogs.read.append(windows_)
            if isinstance(catalogs[windows_], Exception):
                raise catalogs[windows_]
            return _listed(*catalogs[windows_]).encode()
        return read
    monkeypatch.setattr(windows, "can", lambda feature: True)
    monkeypatch.setattr(windows, "_windows11_cab", cab("11"))
    monkeypatch.setattr(windows, "_windows10_cab", cab("10"))
    monkeypatch.setattr(windows, "unpack_cab", lambda data: {"products.xml": data})
    return catalogs


@needs_esd
@pytest.mark.parametrize("key,flavor,filename,sha", MADE)
def test_the_newest_build_of_the_right_kind(published, key, flavor, filename, sha):
    for order in (ELEVEN, ELEVEN[::-1], ELEVEN[3:] + ELEVEN[:3]):
        published["11"] = order
        windows._catalogs.clear()
        info = RECIPES[key]().fetch_download_info(flavor)
        assert (info.filename, info.sha256, info.esd) == (filename, sha * 64, True)
        assert info.sha1 == ("" if sha else "f" * 40)
        assert identifies_as(identify(filename), key, flavor, info.version)


@needs_esd
def test_the_catalog_is_read_once_for_all_languages(published, monkeypatch):
    for _ in range(3):
        Windows11Recipe().fetch_download_info("pl-pl")
        Windows11BusinessRecipe().fetch_download_info("pl-pl-arm64")
    assert published.read == ["11"]
    windows._catalogs["11"] = windows._catalogs["11"][0], time.time() - windows.KEEP_SECONDS - 1
    Windows11Recipe().fetch_download_info("pl-pl")
    assert published.read == ["11", "11"]


@needs_esd
@pytest.mark.parametrize("files", [
    TimeoutError("timed out"), [], ELEVEN[4:5],
    [_esd("26300.1", "261209", "26h2_ge", CONSUMER, "x64", "pl-pl", value="")],
    [_esd("26300.1", "261209", "26h2_ge", CONSUMER, "x64", "pl-pl", host="http://microsoft.com.example.org/")]])
def test_no_image_without_the_catalog_its_checksum_and_microsoft(published, files):
    """It comes over plain HTTP. And nothing takes its place, least of all the
    download page's older image."""
    published["11"] = files
    with pytest.raises(ScrapeError):
        Windows11Recipe().fetch_download_info("pl-pl")


@needs_esd
def test_a_catalog_that_is_not_the_one_announced_is_refused(monkeypatch):
    monkeypatch.setattr(windows, "trusting", lambda session, url, pem: None)

    class Session:
        content = b"another"

        def post(self, url, **kw):
            digest = base64.b64encode(hashlib.sha256(b"cabinet").digest()).decode()
            return Resp(json.dumps([{"FileLocations": [
                {"FileName": "products.cab", "Digest": digest, "Url": "http://x.microsoft.com/products.cab"}]}]))

        def get(self, url, **kw):
            found = Resp("")
            found.content = self.content
            return found
    session = Session()
    with pytest.raises(ValueError):
        windows._windows11_cab(session)
    session.content = b"cabinet"
    assert windows._windows11_cab(session) == b"cabinet"


def test_a_microsoft_iso_is_older_than_the_months_that_follow():
    assert is_older("26H2", "26H2 (26300.10251)")
    assert is_older("26H2 (26300.9457)", "26H2 (26300.10251)")
    assert is_older("26H2 (26300.10251)", "27H1 (27000.100)")


CASES = {**RETAIL, **SERVERS}
# Read from one catalog that holds the current build of each: see MADE above.
EXEMPT = {"windows11_business": "Microsoft's catalog lists one build at a time",
          "windows10_business": "Windows 10's catalog is its last"}
FOR_ARM64 = [
    pytest.param("windows11", Case({PAGES + "windows11arm64": _page("26H2", 3816, gap="  ")}, "pl-pl-arm64",
                                   "26H2", "Win11_26H2_Polish_Arm64_cccccccc.iso",
                                   newest_urls=(PAGES + "windows11arm64",)), marks=needs_resolve),
]


def _all(table, *marks):
    return [pytest.param(key, case, id=f"{key}-{case.flavor}", marks=marks)
            for key, cases in table.items() for case in (cases if isinstance(cases, list) else [cases])]


@pytest.mark.parametrize("key,case", _all(RETAIL, needs_resolve) + _all(SERVERS) + FOR_ARM64)
def test_the_newest_image_and_nothing_in_its_place(monkeypatch, key, case):
    assert_newest(monkeypatch, RECIPES[key], case)
    assert_no_fallback(monkeypatch, RECIPES[key], case)
    if not case.flavor.endswith("-arm64") or common.KNOWS_ARM64:
        assert identifies_as(identify(case.filename), key, case.flavor, case.newest)


@needs_resolve
def test_each_language_has_its_own_checksum(monkeypatch):
    recipe, _ = use(monkeypatch, Windows11Recipe(), {PAGES + "windows11": _page("26H2", 3813)})
    for flavor, name in (("en-us", "English"), ("en-gb", "English International"), ("pl-pl", "Polish"),
                         ("pt-br", "Brazilian Portuguese"), ("zh-cn", "Chinese Simplified")):
        assert recipe.fetch_download_info(flavor).sha256 == SUMS[name].lower()
    assert recipe.fetch_download_info("uk-ua").sha256 == "", "it is not on this page"


def test_a_label_on_the_wrong_image_is_not_believed(monkeypatch):
    pages = {**_server("2025", SERVER_2025), **_goes(7, SERVER_2025.replace("en-us", "ru-ru"))}
    recipe, _ = use(monkeypatch, WindowsServerRecipe(), pages)
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("2025")
    pages = _server("2025", "17763.3650.221105-1748.rs5_release_svc_refresh_SERVER_EVAL_x64FRE_en-us.iso")
    recipe, _ = use(monkeypatch, WindowsServerRecipe(), pages)
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("2025")


def test_a_page_that_is_gone_is_not_read(monkeypatch):
    """Windows 10's evaluation page leads to a blog now."""
    pages = _server("2025", SERVER_2025)
    page = EVAL + "windows-server-2025"
    recipe, _ = use(monkeypatch, WindowsServerRecipe(), {**pages, page: Resp(pages[page], url="https://blogs.windows.com/x")})
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("2025")


# ------------------------------------------------- asking for an address

class Microsoft:
    """The hosts behind the download page, counting what they are asked."""

    def __init__(self, page, refuses=(), unreachable=()):
        self.page, self.refuses, self.unreachable = page, refuses, unreachable
        self.asked, self.headers = [], {}
        self.adapters = {"https://": type("A", (), {})(), "http://": type("A", (), {})()}

    def get(self, url, params=None, timeout=None, headers=None):
        what = url.rstrip("/").rsplit("/", 1)[-1]
        self.asked.append((what, params or {}, headers or {}))
        if any(host in url for host in self.unreachable):
            raise ConnectionError("Failed to resolve host")
        if "software-download/" in url:
            return Resp(self.page, url=url)
        if what == "mdt.js":
            return Resp('x="https://ov-df.microsoft.com/?w=8DD0AB12&a=1",rticks="+638000"')
        if what in self.refuses:
            return Resp(json.dumps({"Errors": [{"Key": "ErrorSettings.SentinelReject", "Type": 8}]}))
        if what == "getskuinformationbyproductedition":
            return Resp(json.dumps({"ValidationContainer": {"Errors": []}, "Skus": [
                {"Id": "1", "Language": "English International"}, {"Id": "2", "Language": "English"}]}))
        if what == "GetProductDownloadLinksBySku":
            return Resp(json.dumps({"ProductDownloadOptions": [
                {"Uri": "https://software.download.prss.microsoft.com/dbazure/a32.iso?t=1", "DownloadType": 0},
                {"Uri": "https://software.download.prss.microsoft.com/dbazure/a64.iso?t=1", "DownloadType": 1}]}))
        return Resp("")

    def names(self):
        return [what for what, _, _ in self.asked]


@pytest.fixture
def microsoft(monkeypatch):
    monkeypatch.setattr(windows._RetailRecipe, "_addresses", {})
    monkeypatch.setattr(windows._RetailRecipe, "_refused_at", [0.0])

    def made(**kw):
        service, recipe = Microsoft(_page("26H2", 3813), **kw), Windows11Recipe()
        monkeypatch.setattr(windows._RetailRecipe, "get_session", lambda self: service)
        return service, recipe
    return made


@needs_resolve
def test_a_check_asks_only_for_the_page(microsoft):
    service, recipe = microsoft()
    for _ in range(3):
        assert recipe.fetch_download_info("en-us").url == ""
    assert service.names() == ["windows11"] * 3


@needs_resolve
def test_a_download_registers_and_asks_once_for_the_right_image(microsoft):
    service, recipe = microsoft()
    info = recipe.fetch_download_info("en-us")
    assert info.resolve() == "https://software.download.prss.microsoft.com/dbazure/a64.iso?t=1"
    assert service.names() == ["windows11", "tags", "mdt.js", "ov-df.microsoft.com",
                               "getskuinformationbyproductedition", "GetProductDownloadLinksBySku"]
    skus, links = service.asked[-2:]
    assert (skus[1]["productEditionId"], links[1]["SKU"]) == ("3813", "2")
    assert links[2]["Referer"] == PAGES + "windows11"
    visits = {p.get("session_id") or p.get("sessionID") for _, p, _ in service.asked[1:]}
    assert len(visits) == 1 and re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", visits.pop())
    assert service.adapters["https://"].max_retries == 0

    # The address holds for a day: another attempt needs no other.
    assert recipe.fetch_download_info("en-us").resolve() == info.resolve()
    assert service.names().count("GetProductDownloadLinksBySku") == 1


@needs_resolve
@pytest.mark.parametrize("step", ["getskuinformationbyproductedition", "GetProductDownloadLinksBySku"])
def test_a_refusal_is_the_end_of_asking(microsoft, step):
    service, recipe = microsoft(refuses=(step,))
    with pytest.raises(ScrapeError, match="refuses.*browser"):
        recipe.fetch_download_info("en-us").resolve()
    before = len(service.asked)
    for flavor in ("en-us", "en-gb"):
        with pytest.raises(ScrapeError, match="earlier.*browser"):
            recipe.fetch_download_info(flavor).resolve()
    assert service.names()[before:] == ["windows11"] * 2
    # Checks go on as before.
    assert recipe.fetch_download_info("en-us").version == "26H2"


@needs_resolve
@pytest.mark.parametrize("host", ["vlscppe.microsoft.com", "ov-df.microsoft.com"])
def test_a_blocked_check_is_named_and_nothing_is_asked_without_it(microsoft, host):
    """Going on would be refused, and count against the user."""
    service, recipe = microsoft(unreachable=(host,))
    with pytest.raises(ScrapeError, match="filters.*browser"):
        recipe.fetch_download_info("en-us").resolve()
    assert not any("sku" in name.lower() for name in service.names())
    service.unreachable = ()
    assert recipe.fetch_download_info("en-us").resolve(), "it is no refusal"


@needs_resolve
def test_an_address_elsewhere_is_not_taken(microsoft, monkeypatch):
    service, recipe = microsoft()
    real = service.get
    monkeypatch.setattr(service, "get", lambda url, **kw: Resp(real(url, **kw).text.replace(
        "software.download.prss.microsoft.com", "microsoft.com.example.org"), url=url))
    with pytest.raises(ScrapeError):
        recipe.fetch_download_info("en-us").resolve()
