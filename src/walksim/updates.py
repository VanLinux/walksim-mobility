"""Manual, anonymous and bounded lookup of official Windows releases."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from walksim import __version__

REPOSITORY = "https://github.com/VanLinux/walksim-mobility"
API = "https://api.github.com/repos/VanLinux/walksim-mobility/releases"
TAG = re.compile(r"(?:windows-)?v((?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))")
TIMEOUT = 15
PAGE_SIZE = 100
MAX_PAGES = 20
MAX_BYTES = 8 * 1024 * 1024


@dataclass(frozen=True)
class Release:
    version: str
    page: str
    download: str


@dataclass(frozen=True)
class UpdateResult:
    status: str
    release: Release | None = None


def version_key(version):
    if not isinstance(version, str) or not TAG.fullmatch("v" + version):
        raise ValueError("Versión inválida")
    return tuple(map(int, version.split(".")))


def select_release(releases):
    eligible = []
    for item in releases:
        if not isinstance(item, dict):
            raise ValueError("Publicación inválida")
        if item.get("draft") is not False or item.get("prerelease") is not False:
            continue
        tag = item.get("tag_name")
        match = TAG.fullmatch(tag) if isinstance(tag, str) else None
        if not match:
            continue
        version = match[1]
        name = f"WalkSim-Mobility-{version}-Windows-x64-Setup.exe"
        page = f"{REPOSITORY}/releases/tag/{tag}"
        download = f"{REPOSITORY}/releases/download/{tag}/{name}"
        assets = item.get("assets")
        if not isinstance(assets, list) or item.get("html_url") != page:
            continue
        if any(
            isinstance(asset, dict)
            and asset.get("name") == name
            and asset.get("state") == "uploaded"
            and type(asset.get("size")) is int
            and asset["size"] > 0
            and asset.get("browser_download_url") == download
            for asset in assets
        ):
            eligible.append(Release(version, page, download))
    return max(eligible, key=lambda r: version_key(r.version), default=None)


def check_updates(installed=__version__, *, opener=urlopen):
    """Return a separate failure state; never report 'current' on an incomplete lookup."""
    try:
        current = version_key(installed)
        releases = []
        deadline = time.monotonic() + TIMEOUT
        for page in range(1, MAX_PAGES + 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return UpdateResult("network")
            request = Request(
                f"{API}?per_page={PAGE_SIZE}&page={page}",
                headers={"Accept": "application/vnd.github+json",
                         "User-Agent": "WalkSim-Mobility",
                         "X-GitHub-Api-Version": "2022-11-28"},
            )
            with opener(request, timeout=min(remaining, 5)) as response:
                if response.geturl() != request.full_url:
                    return UpdateResult("api")
                # Read in bounded blocks and check total deadline, including slow responses.
                payload = bytearray()
                while True:
                    if time.monotonic() >= deadline:
                        return UpdateResult("network")
                    block = response.read1(65536)
                    if not block:
                        break
                    payload.extend(block)
                    if len(payload) > MAX_BYTES:
                        return UpdateResult("api")
            data = json.loads(payload)
            if not isinstance(data, list) or len(data) > PAGE_SIZE:
                return UpdateResult("api")
            releases.extend(data)
            if len(data) < PAGE_SIZE:
                break
        else:
            return UpdateResult("api")
        newest = select_release(releases)
        if newest is None:
            return UpdateResult("unavailable")
        candidate = version_key(newest.version)
        status = (
            "available" if candidate > current else "ahead" if candidate < current else "current"
        )
        return UpdateResult(status, newest)
    except HTTPError:
        return UpdateResult("api")
    except (URLError, OSError, TimeoutError):
        return UpdateResult("network")
    except (ValueError, TypeError, RecursionError):
        return UpdateResult("api")
