"""Small clipboard helper using only the Python standard library.

The virtual keyboard runs as a desktop app (local machine) and as a Streamlit
app. For the desktop app this copies to the OS clipboard. For a remote
Streamlit deployment, server-side clipboard access is not the user's browser
clipboard; the web UI also exposes the typed text via Streamlit's copyable code
block / sidebar control.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys


class ClipboardError(RuntimeError):
    """Raised when the typed text could not be copied."""


def _run_command(command, text, *, env=None):
    return subprocess.run(
        command,
        input=text,
        text=True,
        capture_output=True,
        check=False,
        env=env,
    )


def _copy_windows(text):
    # Use Win32 clipboard API via ctypes to avoid `clip` adding an extra newline.
    import ctypes
    from ctypes import wintypes

    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.argtypes = []
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE

    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL

    data = text.encode("utf-16-le") + b"\x00\x00"
    hglob = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
    if not hglob:
        raise ClipboardError("GlobalAlloc failed.")
    locked = kernel32.GlobalLock(hglob)
    if not locked:
        raise ClipboardError("GlobalLock failed.")
    try:
        ctypes.memmove(locked, data, len(data))
    finally:
        kernel32.GlobalUnlock(hglob)

    if not user32.OpenClipboard(None):
        raise ClipboardError("Could not open clipboard.")
    try:
        if not user32.EmptyClipboard():
            raise ClipboardError("Could not empty clipboard.")
        if not user32.SetClipboardData(CF_UNICODETEXT, hglob):
            raise ClipboardError("Could not set clipboard data.")
        # Ownership transferred to system on success.
        hglob = None
    finally:
        user32.CloseClipboard()


def copy_text(text):
    """Copy *text* to the system clipboard.

    Returns None on success and raises ClipboardError on failure.
    """
    if not isinstance(text, str):
        text = str(text)

    if sys.platform.startswith("win"):
        try:
            _copy_windows(text)
            return None
        except Exception as exc:
            # Fallback to clip if ctypes path fails.
            if not shutil.which("clip"):
                raise ClipboardError(str(exc) or "Windows clipboard copy failed.")
            result = _run_command(["clip"], text)
            if result.returncode != 0:
                message = (result.stderr or result.stdout or "").strip()
                raise ClipboardError(message or str(exc) or "Clipboard command failed.")
            return None

    if sys.platform == "darwin":
        if not shutil.which("pbcopy"):
            raise ClipboardError("Clipboard command 'pbcopy' was not found.")
        result = _run_command(["pbcopy"], text)
        if result.returncode != 0:
            message = (result.stderr or result.stdout or "").strip()
            raise ClipboardError(message or "Clipboard command failed.")
        return None

    # Wayland/X11 Linux/Unix. Try common commands in order.
    candidates = []
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-copy"):
        candidates.append(["wl-copy"])
    if os.environ.get("DISPLAY") and shutil.which("xclip"):
        candidates.append(["xclip", "-selection", "clipboard"])
    if os.environ.get("DISPLAY") and shutil.which("xsel"):
        candidates.append(["xsel", "--clipboard", "--input"])
    if shutil.which("wl-copy"):
        candidates.append(["wl-copy"])
    if shutil.which("xclip"):
        candidates.append(["xclip", "-selection", "clipboard"])
    if shutil.which("xsel"):
        candidates.append(["xsel", "--clipboard", "--input"])

    seen = set()
    unique = []
    for cmd in candidates:
        key = tuple(cmd)
        if key not in seen:
            seen.add(key)
            unique.append(cmd)
    candidates = unique

    if not candidates:
        raise ClipboardError("No clipboard command found (tried wl-copy, xclip, xsel).")

    last_error = None
    for command in candidates:
        result = _run_command(command, text)
        if result.returncode == 0:
            return None
        last_error = (result.stderr or result.stdout or "").strip()
    raise ClipboardError(last_error or "Clipboard command failed.")
