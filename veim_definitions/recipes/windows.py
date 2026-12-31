"""Windows, from Microsoft only.

Microsoft's media tool downloads an .esd, which it lists in a catalog with a
checksum. It is renewed with every month's updates, holds for every edition and
language, and asking for it is not counted. A VEIM that can("esd") makes the ISO
of it. Any other is given the ISOs of the download page, which come out once or
twice a year.

Those are behind an address that is made up for whoever asks, lasts a day,
and is refused for a day or more to somebody who asks a few times too often. So
what a check needs - the release and the checksum - is read from the public
page, and the address is asked for only by DownloadInfo.resolve, which VEIM
calls when a download the user ordered begins.

Evaluation images of Windows 11 are missing on purpose: they can never be
activated. Those of Windows Server can.
"""
import base64
import hashlib
import html
import re
import time
import xml.etree.ElementTree as ElementTree
from email.utils import parsedate
from typing import NamedTuple

from veim_definitions.common import (
    ARM64, ARM64_SUFFIX, DistroRecipe, DownloadInfo, FlavorInfo, ScrapeError, can, log,
    table_rows, trusting, unpack_cab)


class Language(NamedTuple):
    id: str
    name: str           # in VEIM
    microsoft: str      # on the page, in the reply and, without spaces, in filenames
    code: str


LANGUAGES = [
    Language("en-us", "English (United States)", "English", "en-us"),
    Language("en-gb", "English (International)", "English International", "en-gb"),
    Language("zh-cn", "Chinese (Simplified)", "Chinese Simplified", "zh-cn"),
    Language("nl-nl", "Dutch", "Dutch", "nl-nl"),
    Language("fr-fr", "French", "French", "fr-fr"),
    Language("de-de", "German", "German", "de-de"),
    Language("it-it", "Italian", "Italian", "it-it"),
    Language("ja-jp", "Japanese", "Japanese", "ja-jp"),
    Language("ko-kr", "Korean", "Korean", "ko-kr"),
    Language("pl-pl", "Polish", "Polish", "pl-pl"),
    Language("pt-br", "Portuguese (Brazil)", "Brazilian Portuguese", "pt-br"),
    Language("ru-ru", "Russian", "Russian", "ru-ru"),
    Language("es-es", "Spanish", "Spanish", "es-es"),
    Language("tr-tr", "Turkish", "Turkish", "tr-tr"),
    Language("uk-ua", "Ukrainian", "Ukrainian", "uk-ua"),
]
_IN_FILENAMES = {l.microsoft.replace(" ", "").lower(): l.id for l in LANGUAGES}


# --------------------------------------------- for iso_identity's rules

def flavor_named(m: re.Match) -> str:
    said = m.group("f").lower().replace("_", "")
    language = _IN_FILENAMES.get(said) or (said if said in {l.code for l in LANGUAGES} else "")
    return language + (ARM64_SUFFIX if language and m.group("cpu").lower() == "arm64" else "")


def version_named(m: re.Match) -> str:
    return m.group("v").upper()


# What Microsoft names a file by since 26H2.
_BUILDS = {"26100": "24H2", "26200": "25H2", "26300": "26H2"}


def flavor_built(m: re.Match) -> str:
    """No edition for a build whose release is not known here."""
    return flavor_named(m) if m.group("v") in _BUILDS else ""


def version_built(m: re.Match) -> str:
    return _BUILDS[m.group("v")]


# ------------------------------------------- the media tool's catalog

# Signs for the host that has Windows 11's catalog, and for few others outside
# Windows: "Microsoft Root Certificate Authority 2011".
MICROSOFT_ROOT = """\
-----BEGIN CERTIFICATE-----
MIIF7TCCA9WgAwIBAgIQP4vItfyfspZDtWnWbELhRDANBgkqhkiG9w0BAQsFADCB
iDELMAkGA1UEBhMCVVMxEzARBgNVBAgTCldhc2hpbmd0b24xEDAOBgNVBAcTB1Jl
ZG1vbmQxHjAcBgNVBAoTFU1pY3Jvc29mdCBDb3Jwb3JhdGlvbjEyMDAGA1UEAxMp
TWljcm9zb2Z0IFJvb3QgQ2VydGlmaWNhdGUgQXV0aG9yaXR5IDIwMTEwHhcNMTEw
MzIyMjIwNTI4WhcNMzYwMzIyMjIxMzA0WjCBiDELMAkGA1UEBhMCVVMxEzARBgNV
BAgTCldhc2hpbmd0b24xEDAOBgNVBAcTB1JlZG1vbmQxHjAcBgNVBAoTFU1pY3Jv
c29mdCBDb3Jwb3JhdGlvbjEyMDAGA1UEAxMpTWljcm9zb2Z0IFJvb3QgQ2VydGlm
aWNhdGUgQXV0aG9yaXR5IDIwMTEwggIiMA0GCSqGSIb3DQEBAQUAA4ICDwAwggIK
AoICAQCygEGqNThNE3IyaCJNuLLx/9VSvGzH9dJKjDbu0cJcfoyKrq8TKG/Ac+M6
ztAlqFo6be+ouFmrEyNozQwph9FvgFyPRH9dkAFSWKxRxV8qh9zc2AodwQO5e7BW
6KPeZGHCnvjzfLnsDbVU/ky2ZU+I8JxImQxCCwl8MVkXeQZ4KI2JOkwDJb5xalwL
54RgpJki49KvhKSn+9GY7Qyp3pSJ4Q6g3MDOmT3qCFK7VnnkH4S6Hri0xElcTzFL
h93dBWcmmYDgcRGjuKVB4qRTufcyKYMME782XgSzS0NHL2vikR7TmE/dQgfI6B0S
/Jmpaz6SfsjWaTr8ZL22CZ3K/QwLopt3YEsDlKQwaRLWQi3BQUzK3Kr9j1uDRprZ
/LHR47PJf0h6zSTwQY9cdNCssBAgBkm3xy0hyFfj0IbzA2j70M5xwYmZSmQBbP3s
MJHPQTySx+W6hh1hhMdfgzlirrSSL0fzC/hV66AfWdC7dJse0Hbm8ukG1xDo+mTe
acY1logC8Ea4PyeZb8txiSk190gWAjWP1Xl8TQLPX+uKg09FcYj5qQ1OcunCnAfP
SRtOBA5jUYxe2ADBVSy2xuDCZU7JNDn1nLPEfuhhbhNfFcRf2X7tHc7uROzLLoax
7Dj2cO2rXBPB2Q8Nx4CyVe0096yb5MPa50c8prWPMd/FS6/r8QIDAQABo1EwTzAL
BgNVHQ8EBAMCAYYwDwYDVR0TAQH/BAUwAwEB/zAdBgNVHQ4EFgQUci06AjGQQ7kU
BU7h6qfHMdEjiTQwEAYJKwYBBAGCNxUBBAMCAQAwDQYJKoZIhvcNAQELBQADggIB
AH9yzw+3xRXbm8BJyiZb/p4T5tPw0tuXX/JLP02zrhmu7deXoKzvqTqjwkGw5biR
nhOBJAPmCf0/V0A5ISRW0RAvS0CpNoZLtFNXmvvxfomPEf4YbFGq6O0JlbXlccmh
6Yd1phV/yX43VF50k8XDZ8wNT2uoFwxtCJJ+i92Bqi1wIcM9BhS7vyRep4TXPw8h
Ir1LAAbblxzYXtTFC1yHblCk6MM4pPvLLMWSZpuFXst6bJN8gClYW1e1QGm6CHmm
ZGIVnYeWRbVmIyADixxzoNOieTPgUFmG2y/lAiXqcyqfABTINseSO+lOAOzYVgm5
M0kS0lQLAausR7aRKX1MtHWAUgHoyoL2n8ysnI8X6i8msKtyrAv+nlEex0NVZ09R
s1fWtuzuUrc66U7h14GIvE+OdbtLqPA1qibUZ2dJsnBMO5PcHd94kIZysjik0dyS
TclY6ysSXNQ7roxrsIPlAT/4CTL2kzU0Iq/dNw13CYArzUgA8YyZGUcFAenRv9FO
0OYoQzeZpApKCNmacXPSqs0xE2N2oTdvkjgefRI8ZjLny23h/FKJ3crWZgWalmG+
oijHHKOnNlA8OqTfSm7mhzvO6/DggTedEzxSjr25HTTGHdUKaj2YKXCMiSrRq4IQ
SB/c9O+lxbtVGjhjhE63bK2VVOxlIhBJF7jAHscPrFRH
-----END CERTIFICATE-----
"""
UPDATES = "https://fe3.delivery.mp.microsoft.com/UpdateMetadataService/updates/search/v1/bydeviceinfo"
# Windows 10 gets no more releases: this is its last catalog.
WINDOWS10_CATALOG = "https://go.microsoft.com/fwlink/?LinkId=841361"
KEEP_SECONDS = 3600
_catalogs: dict = {}        # "11" or "10" -> (its files, when they were read)

CONSUMER, BUSINESS = "CLIENTCONSUMER_RET", "CLIENTBUSINESS_VOL"


def _windows11_cab(session) -> bytes:
    """Asked for as Windows Update does. What comes back names the catalog's
    address, which holds for a day, and its checksum."""
    trusting(session, UPDATES.split("/Update")[0], MICROSOFT_ROOT)
    r = session.post(UPDATES, timeout=25, json={
        "Products": "PN=Windows.Products.Cab.amd64&V=0.0.0.0",
        "DeviceAttributes": "DUScan=1;OSVersion=10.0.26100.1"})
    r.raise_for_status()
    found = next(f for update in r.json() for f in update["FileLocations"]
                 if f["FileName"].lower() == "products.cab")
    cab = session.get(found["Url"], timeout=25)
    cab.raise_for_status()
    # It comes over plain HTTP.
    if hashlib.sha256(cab.content).digest() != base64.b64decode(found["Digest"]):
        raise ValueError("its checksum is wrong")
    return cab.content


def _windows10_cab(session) -> bytes:
    r = session.get(WINDOWS10_CATALOG, timeout=25)
    r.raise_for_status()
    if not r.url.startswith("https://"):
        raise ValueError(f"it leads to {r.url}")
    return r.content


def catalog(recipe: DistroRecipe, windows: str) -> list:
    """Every file in Microsoft's catalog, as {field: text}. Kept for an hour:
    a check of all languages would ask for the same one again and again."""
    files, read = _catalogs.get(windows, ([], 0.0))
    if files and time.time() - read < KEEP_SECONDS:
        return files
    try:
        cab = (_windows11_cab if windows == "11" else _windows10_cab)(recipe.get_session())
        root = ElementTree.fromstring(unpack_cab(cab)["products.xml"])
        files = [{e.tag: (e.text or "").strip() for e in f} for f in root.iter("File")]
        if not files:
            raise ValueError("it is empty")
    except Exception as e:
        log.warning(f"[{recipe.name}] Microsoft's catalog: {e!r}")
        raise ScrapeError(recipe.name, f"could not read Microsoft's catalog ({e})")
    _catalogs[windows] = files, time.time()
    return files


def from_catalog(recipe: DistroRecipe, windows: str, kind: str, language: str, arm64: bool) -> DownloadInfo:
    """The newest .esd for this language, as an image to be made."""
    found = {}
    for f in catalog(recipe, windows):
        m = re.fullmatch(rf"(\d{{5}})\.(\d+)\.\d{{6}}-\d{{4}}\.(\d\dh\d)_\w+_{kind}_"
                         rf"{'A64' if arm64 else 'x64'}FRE_{language}\.esd", f.get("FileName", ""), re.I)
        if m:
            found[(int(m.group(1)), int(m.group(2)))] = m, f
    if not found:
        raise ScrapeError(recipe.name, "Microsoft's catalog has no image in this language")
    m, f = found[max(found)]
    url, sha256, sha1 = f.get("FilePath", ""), f.get("Sha256", "").lower(), f.get("Sha1", "").lower()
    # The file comes over plain HTTP too: without a checksum anybody on the way
    # could have put another in its place.
    if not re.match(r"https?://[a-z0-9.-]+\.microsoft\.com/", url) or not (
            re.fullmatch(r"[0-9a-f]{64}", sha256) or re.fullmatch(r"[0-9a-f]{40}", sha1)):
        raise ScrapeError(recipe.name, "Microsoft's catalog gives no checksum for this image")
    release, build = m.group(3).upper(), f"{m.group(1)}.{m.group(2)}"
    return DownloadInfo(
        version=with_build(release, build), url=url, sha256=sha256, sha1=sha1, esd=True,
        filename=f"Win{windows}_{release}_{build}_{'Business' if kind == BUSINESS else 'Consumer'}_"
                 f"{language}_{'arm64' if arm64 else 'x64'}.iso")


def with_build(release: str, build: str) -> str:
    return f"{release} ({build})"


def version_made(m: re.Match) -> str:
    return with_build(m.group("v").upper(), m.group("b"))


# --------------------------------------------------- Windows 11 and 10

def _visit_id() -> str:
    """A random UUID. The uuid module is not in every VEIM."""
    h = hashlib.sha256(f"{time.time_ns()} {time.perf_counter_ns()} {id(object())}".encode()).hexdigest()
    return f"{h[:8]}-{h[8:12]}-4{h[13:16]}-a{h[17:20]}-{h[20:32]}"


class _RetailRecipe(DistroRecipe):
    """The multi-edition image: Home, Pro and the others, chosen at setup."""

    NEEDS = "resolve"
    FLAVORS = [FlavorInfo(l.id, l.name) for l in LANGUAGES]

    PAGES = "https://www.microsoft.com/en-us/software-download/"
    PAGE = ""
    PAGE_ARM64 = ""
    PREFIX = ""                 # of the filename
    WINDOWS = ""                # its catalog

    API = "https://www.microsoft.com/software-download-connector/api/"
    PROFILE = "606624d44113"
    ORG = "y6jn8c31"
    INSTANCE = "560dc9f3-1aa5-4a2f-b63c-9e18f8d0e175"

    # For as long as this VEIM runs. An address holds for a day, and is good
    # for every attempt until then.
    LASTS_SECONDS = 23 * 3600
    REFUSED_SECONDS = 24 * 3600
    _addresses: dict = {}       # filename -> (address, when it was given)
    _refused_at = [0.0]         # shared by all: Microsoft refuses the caller

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        edition, cpu = self.edition_for(flavor_id)
        language = next((l for l in LANGUAGES if l.id == edition), None)
        if language is None:
            raise ScrapeError(self.name, f"unknown language {flavor_id!r}")
        if can("esd"):
            return from_catalog(self, self.WINDOWS, CONSUMER, language.code, cpu is ARM64)
        page = self.PAGES + (self.PAGE_ARM64 if cpu is ARM64 else self.PAGE)
        try:
            r = self.get_session().get(page, timeout=20)
            r.raise_for_status()
        except Exception as e:
            log.warning(f"[{self.name}] Could not read {page}: {e}")
            raise ScrapeError(self.name, f"could not read Microsoft's download page ({e})")
        text = r.text
        releases = re.findall(r"Version (\d\dH\d)\b", text)
        products = re.findall(r'<option value="(\d+)"[^>]*>\s*Windows 1[01]\b', text)
        if not releases or not products:
            raise ScrapeError(self.name, "Microsoft's download page names no release")
        version, product = max(releases), max(products, key=int)
        sha256 = next((row[1].lower() for row in table_rows(text)
                       if len(row) == 2 and row[0].split() == [*language.microsoft.split(), "64-bit"]
                       and re.fullmatch(r"[0-9A-Fa-f]{64}", row[1])), "")
        if not sha256:
            log.warning(f"[{self.name}] {page} gives no SHA-256 for {language.microsoft}")
        spelled = language.microsoft.replace(" ", "")
        # With the start of the checksum, unlike Microsoft's own name: that stays
        # as it is when the image is renewed, and an older file by it would be
        # compared with the checksum of the new one, and called damaged.
        fname = (f"{self.PREFIX}_{version}_{spelled}_{'Arm64' if cpu is ARM64 else 'x64'}"
                 f"{'_' + sha256[:8] if sha256 else ''}.iso")
        return DownloadInfo(
            version=version, url="", filename=fname, sha256=sha256,
            resolve=lambda: self._address(fname, page, product, language.microsoft,
                                          2 if cpu is ARM64 else 1))

    def _instead(self, page: str) -> str:
        return (f"You can download it in a browser from {page} and add the file to the drive "
                "with VEIM, which then checks it for updates like any other.")

    def _address(self, fname: str, page: str, product: str, language: str, kind: int) -> str:
        """Ask Microsoft for the image. Once: another try is the surest way to
        be refused for longer."""
        address, given = self._addresses.get(fname, ("", 0.0))
        if address and time.time() - given < self.LASTS_SECONDS:
            return address
        if time.time() - self._refused_at[0] < self.REFUSED_SECONDS:
            raise ScrapeError(self.name, "Microsoft refused this connection earlier, and asking "
                                         "again so soon would only prolong that. Try tomorrow. "
                                         + self._instead(page))
        # Without the adapter that repeats a request.
        session = self.get_session()
        for scheme in ("https://", "http://"):
            session.adapters[scheme].max_retries = 0
        visit = _visit_id()
        self._register(session, visit, page)
        common = {"profile": self.PROFILE, "friendlyFileName": "undefined", "Locale": "en-US",
                  "sessionID": visit}
        skus = self._ask(session, "getskuinformationbyproductedition", page,
                         {**common, "productEditionId": product, "SKU": "undefined"}).get("Skus") or []
        sku = next((s.get("Id") for s in skus if s.get("Language") == language), None)
        if not sku:
            raise ScrapeError(self.name, f"Microsoft offers no {language} image right now. "
                                         + self._instead(page))
        options = self._ask(session, "GetProductDownloadLinksBySku", page,
                            {**common, "productEditionId": "undefined", "SKU": sku}
                            ).get("ProductDownloadOptions") or []
        address = next((o.get("Uri") for o in options if o.get("DownloadType") == kind), "")
        if not re.match(r"https://[a-z0-9.-]+\.microsoft\.com/\S+\.iso\?", address or "", re.I):
            raise ScrapeError(self.name, "Microsoft gave no address for the image. "
                                         + self._instead(page))
        self._addresses[fname] = address, time.time()
        return address

    def _register(self, session, visit: str, page: str) -> None:
        """What the page does before it asks. Microsoft refuses who does not."""
        try:
            session.get("https://vlscppe.microsoft.com/tags", timeout=20,
                        params={"org_id": self.ORG, "session_id": visit})
            script = session.get("https://ov-df.microsoft.com/mdt.js", timeout=20,
                                 params={"instanceId": self.INSTANCE, "PageId": "si",
                                         "session_id": visit}).text
            w = re.search(r"[?&]w=([A-F0-9]+)", script)
            ticks = re.search(r'rticks="\+?(\d+)', script)
            if not w or not ticks:
                raise ValueError("unknown script")
            session.get("https://ov-df.microsoft.com/", timeout=20,
                        params={"session_id": visit, "CustomerId": self.INSTANCE, "PageId": "si",
                                "w": w.group(1), "mdt": int(time.time() * 1000),
                                "rticks": ticks.group(1)})
        except Exception as e:
            # Not gone on without: that would be refused, and count.
            log.warning(f"[{self.name}] No session with Microsoft: {e}")
            raise ScrapeError(self.name,
                              "Microsoft's download check (vlscppe.microsoft.com and "
                              "ov-df.microsoft.com) could not be reached. DNS and ad filters often "
                              "block it. " + self._instead(page))

    def _ask(self, session, what: str, page: str, params: dict) -> dict:
        try:
            r = session.get(self.API + what, params=params, timeout=30, headers={"Referer": page})
            status, reply = r.status_code, (r.json() if r.status_code == 200 else {})
        except Exception as e:
            log.warning(f"[{self.name}] {what}: {e}")
            raise ScrapeError(self.name, "Microsoft's download service gave no usable answer. "
                                         + self._instead(page))
        errors = [str(e.get("Key") or e.get("Value"))
                  for e in (reply.get("Errors") or
                            (reply.get("ValidationContainer") or {}).get("Errors") or [])]
        if status == 200 and not errors:
            return reply
        log.warning(f"[{self.name}] {what}: HTTP {status} {errors}")
        if status in (403, 429) or any("Sentinel" in e for e in errors):
            self._refused_at[0] = time.time()
            raise ScrapeError(self.name, "Microsoft refuses downloads to this connection for now, "
                                         "which usually passes within a day or two. "
                                         + self._instead(page))
        raise ScrapeError(self.name, "Microsoft's download service reported an error. "
                                     + self._instead(page))


class Windows11Recipe(_RetailRecipe):
    key = "windows11"
    name = "Windows 11"
    description = "Microsoft's current desktop system: Home, Pro and Education in one image."
    PAGE, PAGE_ARM64, PREFIX, WINDOWS = "windows11", "windows11arm64", "Win11", "11"
    ARM64_FLAVORS = tuple(l.id for l in LANGUAGES)


class Windows10Recipe(_RetailRecipe):
    key = "windows10"
    name = "Windows 10"
    description = "The desktop system before Windows 11, for computers that cannot run that."
    PAGE, PREFIX, WINDOWS = "windows10ISO", "Win10", "10"
    ARM64_FLAVORS = tuple(l.id for l in LANGUAGES)

    def needs(self, flavor_id: str) -> str:
        # The download page has none for ARM64.
        return "esd" if flavor_id.endswith(ARM64_SUFFIX) else super().needs(flavor_id)


class _BusinessRecipe(DistroRecipe):
    """The image for volume licences, with Enterprise in it."""

    NEEDS = "esd"
    FLAVORS = [FlavorInfo(l.id, l.name) for l in LANGUAGES]
    ARM64_FLAVORS = tuple(l.id for l in LANGUAGES)
    WINDOWS = ""

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        edition, cpu = self.edition_for(flavor_id)
        language = next((l for l in LANGUAGES if l.id == edition), None)
        if language is None:
            raise ScrapeError(self.name, f"unknown language {flavor_id!r}")
        return from_catalog(self, self.WINDOWS, BUSINESS, language.code, cpu is ARM64)


class Windows11BusinessRecipe(_BusinessRecipe):
    key = "windows11_business"
    name = "Windows 11 Enterprise"
    description = "Enterprise, Education and Pro in one image, for volume licences."
    WINDOWS = "11"


class Windows10BusinessRecipe(_BusinessRecipe):
    key = "windows10_business"
    name = "Windows 10 Enterprise"
    description = "Enterprise, Education and Pro in one image, for volume licences."
    WINDOWS = "10"


# ----------------------------------------------------- Windows Server

# The build at the start of a filename: 26300.9457.260913-1737.26h2_ge_...
BUILD = r"(?P<v>\d{5}\.\d+)\.\d{6}-\d{4}"
CDN = r"https://software-static\.download\.prss\.microsoft\.com/\S+/([^/?]+\.iso)"


def _evaluation(recipe: DistroRecipe, page: str, label: str, image: str):
    """(filename, response) of the image the page links as `label`, whose
    filename has to match `image`: labels on these pages have been wrong."""
    session = recipe.get_session()
    url = f"https://www.microsoft.com/en-us/evalcenter/download-{page}"
    try:
        r = session.get(url, timeout=20)
        r.raise_for_status()
        if "/evalcenter/" not in r.url:
            raise ValueError(f"it leads to {r.url}")
        links = []
        for tag in re.findall(r"<a\b[^>]*>", r.text):
            href = re.search(r'\bhref="(https://go\.microsoft\.com/fwlink/[^"]+)"', tag)
            said = re.search(r'\baria-label="([^"]*)"', tag)
            if href and said and re.search(label, html.unescape(said.group(1))):
                links.append(html.unescape(href.group(1)))
        if not links:
            raise ValueError("it has no such link")
        for link in dict.fromkeys(links):
            found = session.head(link, timeout=20, allow_redirects=True)
            found.raise_for_status()
            name = re.fullmatch(CDN, found.url, re.I)
            if name and re.fullmatch(image, name.group(1), re.I):
                return name.group(1), found
        raise ValueError("its link leads to another file")
    except Exception as e:
        log.warning(f"[{recipe.name}] {url}: {e}")
        raise ScrapeError(recipe.name, f"could not read Microsoft's evaluation page ({e})")


_SERVERS = {"26100": "2025", "20348": "2022", "17763": "2019"}


def undated(major: str, day: str) -> str:
    """The version of a server image that names no build."""
    return f"{major}.0 ({day})"


def undated_server(m: re.Match) -> str:
    major = next((b for b, year in _SERVERS.items() if year == m.group("f")), "0")
    return undated(major, m.group("v"))


def server_named(m: re.Match) -> str:
    return _SERVERS.get(m.group("v").split(".")[0], "")


class WindowsServerRecipe(DistroRecipe):
    """The one evaluation image there is a way on from: Microsoft documents how a
    licence turns an installed one into the full version, for all of these.
    learn.microsoft.com/windows-server/get-started/upgrade-conversion-options"""
    key = "windows_server"
    name = "Windows Server"
    description = "Runs for 180 days, and becomes the full version with a licence. In English."

    FLAVORS = [
        FlavorInfo("2025", "2025"),
        FlavorInfo("2022", "2022"),
        FlavorInfo("2019", "2019"),
    ]

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        if flavor_id not in {f.id for f in self.FLAVORS}:
            raise ScrapeError(self.name, f"unknown edition {flavor_id!r}")
        fname, found = _evaluation(
            self, f"windows-server-{flavor_id}", rf"Windows Server {flavor_id}\b.*\bISO 64-bit \(en-US\)",
            rf"(?:{BUILD}\.\w+_)?SERVER_EVAL_x64FRE_en-us(?:_\d)?\.iso")
        build = re.match(BUILD, fname)
        if build:
            if _SERVERS.get(build.group("v").split(".")[0]) != flavor_id:
                raise ScrapeError(self.name, f"Microsoft's page for {flavor_id} links to {fname}")
            return DownloadInfo(version=build.group("v"), url=found.url, filename=fname)
        # 2022's says nothing about the release, so it is told by its date.
        dated = parsedate(found.headers.get("Last-Modified") or "")
        if not dated:
            raise ScrapeError(self.name, "Microsoft does not say how old this image is")
        day = "%04d%02d%02d" % dated[:3]
        # Behind a build number, should the next one come with its own.
        major = next(b for b, year in _SERVERS.items() if year == flavor_id)
        return DownloadInfo(version=undated(major, day), url=found.url,
                            filename=f"windows-server-{flavor_id}-evaluation-{day}.iso")
