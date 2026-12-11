import io
import json
import threading
import time
from urllib.error import HTTPError, URLError

import pytest

from walksim import updates


def release(version, tag=None, **fields):
    tag = tag or "windows-v" + version
    name = f"WalkSim-Mobility-{version}-Windows-x64-Setup.exe"
    return dict(
        draft=False, prerelease=False, tag_name=tag,
        html_url=f"{updates.REPOSITORY}/releases/tag/{tag}",
        assets=[dict(name=name, state="uploaded", size=123,
                     browser_download_url=f"{updates.REPOSITORY}/releases/download/{tag}/{name}")],
    ) | fields


class Response(io.BytesIO):
    def __init__(self, request, payload):
        super().__init__(payload)
        self.url = request.full_url

    def geturl(self):
        return self.url


def fetch(data):
    return lambda request, timeout: Response(request, json.dumps(data).encode())


def test_select_semantic_maximum_ignoring_invalid_releases():
    malformed = release("9.0.0")
    malformed["assets"][0]["name"] = "Other-9.0.0.exe"
    insecure = release("8.0.0")
    insecure["assets"][0]["browser_download_url"] = "https://wrong.example/installer.exe"
    assert updates.select_release([
        release("3.5.10"), release("6.0.0", prerelease=True), release("7.0.0", draft=True),
        release("3.5.9"), release("4.0.0", assets=[]),
        release("9.0.0", tag="unrelated-v9.0.0"), malformed, insecure,
    ]).version == "3.5.10"
    assert updates.select_release([release("3.6.0", tag="v3.6.0")]).version == "3.6.0"


@pytest.mark.parametrize(("installed","status"), [
    ("3.5.9", "available"), ("3.5.10", "current"), ("3.6.0", "ahead"),
])
def test_status(installed, status):
    result = updates.check_updates(installed, opener=fetch([release("3.5.10")]))
    assert result.status == status
    assert result.release.page == updates.REPOSITORY + "/releases/tag/windows-v3.5.10"


def test_pagination_requires_complete_catalog():
    calls = []
    def opener(request, timeout):
        calls.append(request.full_url)
        assert request.get_header("Authorization") is None
        data = [release("3.5.9")] * 100 if len(calls) == 1 else [release("3.5.10")]
        return Response(request, json.dumps(data).encode())
    result = updates.check_updates("3.5.9", opener=opener)
    assert result.status == "available" and result.release.version == "3.5.10"
    assert calls == [updates.API + "?per_page=100&page=" + str(i) for i in (1, 2)]


@pytest.mark.parametrize(("data","status"), [
    ([], "unavailable"), ([release("4.0.0", assets=[])], "unavailable"),
    ({"message":"rate limit"}, "api"), ([123], "api"),
])
def test_missing_or_invalid_catalog(data, status):
    assert updates.check_updates(opener=fetch(data)).status == status


def test_network_and_http_errors():
    for error, status in [(URLError("offline"), "network"),
                          (HTTPError(updates.API, 403, "limited", {}, None), "api"),
                          (TimeoutError(), "network")]:
        def opener(request, timeout, error=error):
            raise error
        assert updates.check_updates(opener=opener).status == status
    assert updates.check_updates(opener=lambda r, timeout: Response(r, b"{")).status == "api"


def test_windows_dialog_is_manual_nonblocking_and_opens_exact_page(monkeypatch):
    from PySide6.QtCore import QEvent, QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication

    from walksim.ui import about_dialog

    app = QApplication.instance() or QApplication([])
    # Only the platform switch of this module is replaced; Linux Qt remains intact.
    from types import SimpleNamespace
    monkeypatch.setattr(about_dialog, "sys", SimpleNamespace(platform="win32"))
    gate = threading.Event()
    calls = []
    def slow_check():
        calls.append(True)
        gate.wait(2)
        return updates.UpdateResult("available", updates.select_release([release("3.5.9")]))
    monkeypatch.setattr(about_dialog, "check_updates", slow_check)
    opened = []
    monkeypatch.setattr(about_dialog.QDesktopServices, "openUrl", opened.append)
    dialog = about_dialog.AboutDialog()
    dialog.show()
    app.processEvents()
    assert not calls
    dialog.update_button.click()
    assert not dialog.update_button.isEnabled()

    loop = QEventLoop()
    QTimer.singleShot(20, loop.quit)
    loop.exec()
    assert not dialog.update_button.isEnabled()
    gate.set()
    deadline = time.monotonic() + 3
    while not dialog.update_button.isEnabled() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    assert dialog.update_button.isEnabled()
    dialog.download_button.click()
    assert opened[0].toString() == updates.REPOSITORY + "/releases/tag/windows-v3.5.9"
    gate.clear()
    dialog.update_button.click()
    dialog.close()
    dialog.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    gate.set()
