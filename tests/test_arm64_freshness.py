"""Every ARM64 edition, held to what its x86-64 twin is held to.

A project publishes both the same way, so the Cases of the freshness modules
are read again with the processor's name exchanged in every page, URL and
filename. What a project does differently for ARM64 is in ELSEWHERE.
"""
import dataclasses
import importlib
from pathlib import Path

import pytest

from veim_definitions.common import ARM64, ARM64_SUFFIX, KNOWS_ARM64, X86_64, ScrapeError
from veim_definitions.iso_identity import identify
from tests.freshness import Resp, assert_newest, assert_no_fallback, identifies_as, use

# Entry -> (part of an x86-64 URL, what the ARM64 one has there).
ELSEWHERE = {
    "ubuntu": [("https://releases.ubuntu.com/", "https://cdimage.ubuntu.com/releases/")],
    "ubuntu_lts": [("https://releases.ubuntu.com/", "https://cdimage.ubuntu.com/releases/")],
    "opensuse": [("opensuse.org/tumbleweed/", "opensuse.org/ports/aarch64/tumbleweed/")],
}
# Entry -> what an ARM64 URL has at its end, for those with the first part.
QUERY = {"popos": ("https://api.pop-os.org/", "?arch=arm64")}


def _swap(text, one, other):
    """`text` with `other` for `one`; an `other` it had becomes a third one's."""
    for a, b in zip(one, other):
        text = text.replace(b, "riscv64").replace(a, b)
    return text


def _url(key, url):
    for x86, arm in ELSEWHERE.get(key, ()):
        url = url.replace(x86, arm)
    start, query = QUERY.get(key, ("", ""))
    return url + query if query and url.startswith(start) else url


def _page(page, change):
    if isinstance(page, str):
        return change(page)
    if isinstance(page, Resp):
        return Resp(change(page.text), page.status_code, change(page.url), page.headers)
    return page


def _for_arm64(key, case):
    def change(text):
        text = _swap(text, X86_64, ARM64)
        for x86, arm in ELSEWHERE.get(key, ()):
            text = text.replace(x86, arm)
        return text

    def url(x86):
        return _url(key, _swap(x86, X86_64, ARM64))
    extra = dict(case.extra)
    if "keep_order" in extra:
        extra["keep_order"] = tuple(url(u) for u in extra["keep_order"])
    return dataclasses.replace(
        case, flavor=case.flavor + ARM64_SUFFIX, filename=_swap(case.filename or "", X86_64, ARM64),
        pages={url(u): _page(p, change) for u, p in case.pages.items()},
        newest_urls=tuple(url(u) for u in case.newest_urls), extra=extra)


def _twins():
    """(key, recipe class, x86-64 Case, ARM64 Case) wherever both exist."""
    for path in sorted(Path(__file__).parent.glob("test_freshness_*.py")):
        module = importlib.import_module(f"tests.{path.stem}")
        for key, cases in getattr(module, "CASES", {}).items():
            cls = module.RECIPES[key]
            for i, case in enumerate(cases if isinstance(cases, list) else [cases]):
                if case.flavor in cls.ARM64_FLAVORS:
                    yield pytest.param(key, cls, case, _for_arm64(key, case), id=f"{key}-{case.flavor}-{i}")


TWINS = list(_twins())


@pytest.fixture(autouse=True)
def patched(request, monkeypatch):
    values = getattr(request.node, "callspec", None)
    if values is not None:
        for name, value in values.params["case"].extra.get("patch", {}).items():
            monkeypatch.setattr(values.params["cls"], name, value)


@pytest.mark.parametrize("key,cls,case,arm", TWINS)
def test_reports_the_newest_release_in_any_page_order(monkeypatch, key, cls, case, arm):
    assert_newest(monkeypatch, cls, arm)


@pytest.mark.parametrize("key,cls,case,arm", TWINS)
def test_refuses_rather_than_falling_back(monkeypatch, key, cls, case, arm):
    assert_no_fallback(monkeypatch, cls, arm)


@pytest.mark.skipif(not KNOWS_ARM64, reason="this VEIM is shown no ARM64 editions")
@pytest.mark.parametrize("key,cls,case,arm", TWINS)
def test_iso_identity_reads_the_filename_back(key, cls, case, arm):
    if identify(case.filename) is not None:
        assert identifies_as(identify(arm.filename), key, arm.flavor, arm.newest)


@pytest.mark.parametrize("key,cls,case,arm", TWINS)
def test_one_processors_image_is_never_given_for_the_other(monkeypatch, key, cls, case, arm):
    """Pages that hold only the one, asked for the other."""
    for asked, there, its in ((arm, case, ARM64), (case, arm, X86_64)):
        # A few fixtures list some images for both: those are taken out.
        pages = {url: _page(page, lambda text: _swap(text, its, ("s390x", "s390x")))
                 for url, page in zip(asked.pages, there.pages.values())}
        recipe, _ = use(monkeypatch, cls(), pages)
        with pytest.raises(ScrapeError):
            recipe.fetch_download_info(asked.flavor)
