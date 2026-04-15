import os
import sys


def _set_tk_env() -> None:
    # Try both onedir and onefile layouts.
    roots = []
    meipass = getattr(sys, "_MEIPASS", "")
    if meipass:
        roots.append(meipass)

    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    roots.append(exe_dir)
    roots.append(os.path.join(exe_dir, "_internal"))

    for root in roots:
        tcl_data = os.path.join(root, "_tcl_data")
        tk_data = os.path.join(root, "_tk_data")
        if os.path.isdir(tcl_data):
            os.environ["TCL_LIBRARY"] = tcl_data
        if os.path.isdir(tk_data):
            os.environ["TK_LIBRARY"] = tk_data
        if os.environ.get("TCL_LIBRARY") and os.environ.get("TK_LIBRARY"):
            return

    # Fallback for non-PyInstaller layouts.
    for root in roots:
        tcl_data = os.path.join(root, "tcl", "tcl8.6")
        tk_data = os.path.join(root, "tcl", "tk8.6")
        if os.path.isdir(tcl_data):
            os.environ["TCL_LIBRARY"] = tcl_data
        if os.path.isdir(tk_data):
            os.environ["TK_LIBRARY"] = tk_data
        if os.environ.get("TCL_LIBRARY") and os.environ.get("TK_LIBRARY"):
            return


_set_tk_env()
