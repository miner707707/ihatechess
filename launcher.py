"""Ihatechess desktop entry point (also the PyInstaller entry for Ihatechess.exe).

Start-up crashes go to <config dir>/crash.log and a message box, because a
windowed .exe has no console to print to.
"""

import sys
import traceback
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))


def main() -> int:
    try:
        from chessvision.ui.launcher import run

        return run()
    except Exception:  # noqa: BLE001 - last-resort report, then exit
        from chessvision.config import default_config_dir

        log = default_config_dir() / "crash.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(traceback.format_exc(), encoding="utf-8")
        msg = f"Ihatechess could not start.\n\nDetails were saved to:\n{log}"
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, msg, "Ihatechess", 0x10)
        elif sys.stderr:
            print(msg, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
