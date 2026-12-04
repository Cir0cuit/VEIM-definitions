from email.utils import parsedate_to_datetime
from veim_definitions.common import DistroRecipe, FlavorInfo, DownloadInfo, ScrapeError, version_key
from veim_definitions.common import log

class ArchRecipe(DistroRecipe):
    key = "arch"
    name = "Arch Linux"
    description = "A lightweight, flexible, and bleeding-edge rolling release distribution."

    FLAVORS = [
        FlavorInfo("standard", "Standard ISO"),
        FlavorInfo("ipxe-efi", "iPXE netboot (UEFI)"),
    ]

    IPXE_EFI = "https://archlinux.org/static/netboot/ipxe-arch.efi"

    def fetch_download_info(self, flavor_id: str) -> DownloadInfo:
        if flavor_id.lower() == "ipxe-efi":
            return self._ipxe_efi()
        session = self.get_session()
        api_url = "https://archlinux.org/releng/releases/json/"

        try:
            r = session.get(api_url, timeout=10)
            r.raise_for_status()
            releases = r.json().get("releases", [])
        except Exception as e:
            log.warning(f"[Arch] Failed checking Arch API: {e}")
            raise ScrapeError(self.name, f"could not read the Arch release index ({e})")

        # The newest release by its own version, not the index's
        # "latest_version": where that is missing, the only other "version"
        # in the index is its schema number, and a summary that lags the list
        # names last month's image. A release taken off the mirrors is
        # marked unavailable, and is not on offer.
        available = [rel for rel in releases
                     if rel.get("available") and rel.get("iso_url") and rel.get("version")]
        if not available:
            raise ScrapeError(self.name, "the Arch release index lists no downloadable release")
        rel = max(available, key=lambda rel: version_key(rel["version"]))

        raw_iso = rel["iso_url"]
        iso_url = f"https://geo.mirror.pkgbuild.com{raw_iso}" if raw_iso.startswith("/") else raw_iso
        return DownloadInfo(
            version=rel["version"],
            url=iso_url,
            sha256=rel.get("sha256_sum") or "",
            filename=iso_url.rsplit("/", 1)[-1],
        )

    def _ipxe_efi(self) -> DownloadInfo:
        # One file under a name that never changes: it fetches the newest
        # release at boot. Its own date is the only version it has, and the
        # download is saved under a name carrying it. Arch signs it (.sig)
        # but publishes no SHA-256.
        try:
            head = self.get_session().head(self.IPXE_EFI, allow_redirects=True, timeout=15)
            head.raise_for_status()
            built = parsedate_to_datetime(head.headers["Last-Modified"])
        except Exception as e:
            log.warning(f"[Arch] Could not read the netboot image date: {e}")
            raise ScrapeError(self.name, "archlinux.org did not say when ipxe-arch.efi was built")
        version = built.strftime("%Y.%m.%d")
        return DownloadInfo(version=version, url=self.IPXE_EFI, filename=f"ipxe-arch-{version}.efi")
