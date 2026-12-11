"""Entrada del ejecutable; no requiere un intérprete instalado en Windows."""

import faulthandler
import json
import multiprocessing
import os
import sys
import traceback
from pathlib import Path


def launch():
    multiprocessing.freeze_support()
    # No iniciar otra instancia del nuevo ejecutable durante la actualización.
    if getattr(sys, "frozen", False) and sys.platform == "win32":
        import ctypes

        kernel = ctypes.windll.kernel32
        kernel.OpenMutexW.restype = ctypes.c_void_p
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel.OpenMutexW(0x00100000, False, "VanLinux.WalkSimMobility.Setup")
        if handle:
            kernel.CloseHandle(handle)
            ctypes.windll.user32.MessageBoxW(
                None, "Espere a que termine el instalador.", "WalkSim Mobility", 0x40
            )
            return 1
    # Esta ruta permite verificar exactamente el ejecutable instalado en CI.
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        report = Path(sys.argv[2]).resolve()
        report.parent.mkdir(parents=True, exist_ok=True)
        try:
            from PySide6.QtCore import qInstallMessageHandler

            from walksim.installation_check import check_installation

            with report.with_name("runtime.log").open("w", encoding="utf-8") as log:
                def log_message(kind, context, message):
                    log.write(f"{kind.name}: {message}\n")
                    log.flush()

                faulthandler.enable(file=log)
                previous = qInstallMessageHandler(log_message)
                try:
                    result = check_installation(report.parent)
                finally:
                    qInstallMessageHandler(previous)
                    faulthandler.disable()
            result["ok"] = True
            code = 0
        except Exception:
            result = {"ok": False, "error": traceback.format_exc()}
            code = 1
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return code

    from PySide6.QtCore import QStandardPaths
    from PySide6.QtWidgets import QApplication, QMessageBox

    try:
        # Los diálogos comienzan en una carpeta de trabajo del alumno.
        documents = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation
        )
        work = Path(documents or Path.home()) / "WalkSim"
        work.mkdir(parents=True, exist_ok=True)
        os.chdir(work)
        from walksim.app import main

        return main()
    except Exception:
        detail = traceback.format_exc()
        log = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "WalkSim" / "inicio.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(detail, encoding="utf-8")
        app = QApplication.instance() or QApplication([])
        QMessageBox.critical(
            None, "WalkSim Mobility", f"No se pudo iniciar WalkSim.\nRegistro: {log}"
        )
        del app
        return 1


if __name__ == "__main__":
    raise SystemExit(launch())
