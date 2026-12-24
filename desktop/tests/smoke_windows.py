"""Optional end-to-end WebView2 checks on a Windows workbench installation."""

import argparse
import csv
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import time
import traceback
from unittest.mock import patch

import webview

DESKTOP = Path(__file__).resolve().parents[1]


def capture(window, path):
    from System import Action
    from System.IO import FileStream, FileMode, FileAccess
    from Microsoft.Web.WebView2.Core import CoreWebView2CapturePreviewImageFormat as Format
    stream = FileStream(str(path), FileMode.CreateNew, FileAccess.Write)
    tasks = []
    try:
        window.native.Invoke(Action(lambda: tasks.append(
            window.native.webview.CoreWebView2.CapturePreviewAsync(Format.Png, stream))))
        assert tasks[0].Wait(12000)
    finally:
        stream.Dispose()


def exercise(window, folder, args):
    js = window.evaluate_js

    def wait(condition, timeout=14):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if js(condition):
                return
            time.sleep(0.1)
        raise AssertionError((condition, js("document.body.innerText.slice(-1500)")))

    def click(selector):
        js(f"document.querySelector('{selector}').click()")

    def change(id_, value):
        js(f"var field = document.getElementById('{id_}'); field.value={json.dumps(value)};"
           "field.dispatchEvent(new Event('change'))")

    def shot(name):
        if args.screens:
            time.sleep(.35)
            print(name, js("[innerWidth, innerHeight, document.body.scrollWidth, document.body.scrollHeight]"))
            capture(window, args.screens / (name + ".png"))

    def export(kind):
        wait("!document.querySelector('#export').disabled")
        change("export", kind)
        wait("!document.querySelector('#export').disabled", 35)
        path = folder / kind
        assert path.is_file(), js("document.querySelector('#status').textContent")
        return path

    wait("document.querySelector('#cosine')?.textContent==='0.937372' && !document.querySelector('#run').disabled")
    shot("workbench")
    change("language", "en")
    wait("!document.querySelector('#language').disabled && document.documentElement.lang==='en'")
    shot("workbench.en")
    click("[data-tab=matches]")
    wait("document.querySelectorAll('#matches tr').length===14")
    shot("matches.en")
    change("matchFilter", "unpaired")
    assert js("document.querySelectorAll('#matches tr').length") == 6
    change("matchFilter", "all")
    click("#matches tr:nth-child(8) button")
    wait("document.querySelector('#chart svg').textContent.includes('+3.55 ppm')")
    change("unit", "ppm")
    click("#applyTolerance")
    wait("document.querySelector('#pairs').textContent==='7/14' && !document.querySelector('#run').disabled")
    assert len(list(csv.DictReader(export("matches").open(encoding="utf-8-sig")))) == 14
    click("#importSpectrum")
    change("dataText", "wrong")
    click("#submitData")
    wait("document.querySelector('#dataError').textContent.length>0")
    assert js("document.querySelector('#pairs').textContent") == "7/14"
    change("dataText", "m/z,intensity\n138.0657,100\n295,12")
    click("#submitData")
    wait("document.querySelector('#pairs').textContent==='1/2' && !document.querySelector('#dataDialog').open")
    report = json.loads(export("report").read_text(encoding="utf8"))
    assert report["comparison"]["matched"] == 1 and report["unit"] == "ppm"
    assert "Imported measurement" in export("svg").read_text(encoding="utf8")
    click("#importSpectrum")
    click("#clearData")
    wait("document.querySelector('#pairs').textContent==='7/14'")
    change("unit", "Da")
    click("#applyTolerance")
    wait("document.querySelector('#pairs').textContent==='8/14'")
    change("language", "zh")
    wait("!document.querySelector('#language').disabled && document.documentElement.lang==='zh-CN'")
    click("[data-tab=matches]")
    shot("matches")
    change("preset", "isomers")
    wait("document.querySelectorAll('#series tr').length===3 && !document.querySelector('#run').disabled")
    shot("isomers")
    with export("ranking").open(encoding="utf-8-sig") as file:
        assert [r["name"] for r in csv.DictReader(file)] == ["Caffeine", "Isomer B", "Isomer A"]
    click("#history")
    wait("document.querySelector('#historyDialog').open")
    click("#historyList button:last-child")
    wait("document.querySelector('[data-tab=series]').hidden && !document.querySelector('#historyDialog').open")
    if not args.inference:
        return
    click("#sweep")
    click("#run")
    wait("document.querySelectorAll('#series tr').length===3 && !document.querySelector('#export').disabled", 240)
    shot("sweep")
    assert js("document.querySelector('#series tr td:nth-child(3)').textContent") == "20"
    assert export("library").read_text(encoding="utf8").count("BEGIN IONS") == 3
    click("#series button")
    wait("document.querySelector('#energy').value==='20' && !document.querySelector('#run').disabled")
    click("#batch")
    click("#exampleData")
    click("#submitData")
    wait("document.querySelectorAll('#series tr').length===2 && !document.querySelector('#export').disabled", 240)
    click("#importSpectrum")
    click("#exampleData")
    wait("document.querySelector('#series tr:nth-child(2) .observed')!==null")
    click("#series tr:nth-child(2) button")
    wait("document.querySelector('#count').textContent==='262' && !document.querySelector('#mismatch').hidden")
    click("#history")
    wait("document.querySelectorAll('#historyList button').length===3")
    click("#historyList button:nth-child(2)")
    wait("document.querySelectorAll('#series tr').length===3 && !document.querySelector('#historyDialog').open")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inference", action="store_true")
    parser.add_argument("--screens", type=Path, help="New folder for optional screenshots")
    args = parser.parse_args()
    if args.screens:
        args.screens = args.screens.resolve()
        args.screens.mkdir(parents=True)
    sys.path.insert(0, str(DESKTOP))
    issues = []
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["ICEBERG_DATA_DIR"] = tmp
        app = runpy.run_path(str(DESKTOP / "iceberg_glass.pyw"))
        bridge = app["Bridge"]()
        bridge._pick_destination = lambda directory, kind: str(Path(tmp) / kind)
        start = webview.start
        create = webview.create_window

        def test():
            window = webview.windows[0]
            try:
                exercise(window, Path(tmp), args)
            except Exception:
                issues.append(traceback.format_exc())
            finally:
                window.destroy()

        def create_test_window(*a, **kw):
            kw.update(width=1740, height=1280, x=-3500, y=-2000, focus=False)
            return create(*a, **kw)

        with patch.object(webview, "start", lambda **kw: start(test, **kw)), \
                patch.object(webview, "create_window", create_test_window), \
                patch.dict(app["main"].__globals__, {"Bridge": lambda: bridge}):
            app["main"]()
    if issues:
        sys.exit(issues[0])
    print("Native WebView2 checks passed.")


if __name__ == "__main__":
    main()
