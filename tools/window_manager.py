import ctypes
from ctypes import wintypes
import time
from typing import List, Tuple, Optional
import psutil
from core.logger import ara_logger

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# Set explicit 64-bit argtypes and restype to prevent handle truncation
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.BringWindowToTop.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SwitchToThisWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
user32.SwitchToThisWindow.restype = None
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

def ensure_default_desktop() -> bool:
    """Ensure the calling thread is attached to the interactive 'default' desktop."""
    try:
        hdesk = user32.OpenDesktopW("default", 0, False, 0x01FF)
        if hdesk:
            user32.SetThreadDesktop(hdesk)
            return True
    except Exception as e:
        ara_logger.debug(f"Could not switch thread desktop: {e}")
    return False

def get_visible_windows() -> List[Tuple[int, int, str, str]]:
    """Return a list of (hwnd, pid, process_name, window_title) for all visible windows."""
    ensure_default_desktop()
    windows = []

    def enum_cb(hwnd, lparam):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buff = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buff, length + 1)
                title = buff.value.replace('\u200b', '').strip()
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                try:
                    pname = psutil.Process(pid.value).name().lower()
                except Exception:
                    pname = ""
                windows.append((hwnd, pid.value, pname, title))
        return True

    cb = WNDENUMPROC(enum_cb)
    user32.EnumWindows(cb, 0)
    return windows

def activate_window_hwnd(hwnd: int) -> bool:
    """Restore and bring a specific window to the foreground, bypassing Windows foreground restrictions."""
    try:
        ensure_default_desktop()

        SW_RESTORE = 9
        SW_SHOW = 5
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)
        else:
            user32.ShowWindow(hwnd, SW_SHOW)

        fore_hwnd = user32.GetForegroundWindow()
        fore_thread = user32.GetWindowThreadProcessId(fore_hwnd, None) if fore_hwnd else 0
        curr_thread = kernel32.GetCurrentThreadId()

        # Press and release ALT key to bypass Windows SetForegroundWindow restrictions
        VK_MENU = 0x12
        KEYEVENTF_KEYUP = 0x0002
        user32.keybd_event(VK_MENU, 0, 0, 0)
        user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)

        if fore_thread and fore_thread != curr_thread:
            user32.AttachThreadInput(curr_thread, fore_thread, True)
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
            user32.AttachThreadInput(curr_thread, fore_thread, False)
        else:
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)

        user32.SwitchToThisWindow(hwnd, True)
        time.sleep(0.3)

        # Verification
        active_hwnd = user32.GetForegroundWindow()
        return active_hwnd == hwnd
    except Exception as e:
        ara_logger.error(f"Failed to activate window HWND {hwnd}: {e}")
        return False

def activate_application_window(process_names: List[str], title_keywords: Optional[List[str]] = None, timeout: float = 3.0) -> Tuple[bool, str]:
    """Find and bring to foreground a window belonging to any of process_names. Polls up to timeout seconds."""
    target_pnames = [p.lower() for p in process_names]
    target_keywords = [k.lower() for k in title_keywords] if title_keywords else []

    start = time.time()
    while time.time() - start < timeout:
        windows = get_visible_windows()
        for hwnd, pid, pname, title in windows:
            # Match by process name
            pname_match = any(tp in pname for tp in target_pnames)
            # Match by title keyword if provided
            title_match = True
            if target_keywords:
                title_match = any(kw in title.lower() for kw in target_keywords)

            if pname_match and title_match:
                # Exclude tool/system windows like 'Program Manager'
                if title in ["Program Manager", "Task Switching"]:
                    continue
                ok = activate_window_hwnd(hwnd)
                if ok:
                    ara_logger.info(f"Successfully activated window '{title}' (PID: {pid}, HWND: {hwnd})")
                    return True, f"Window '{title}' activated and brought to foreground."
                else:
                    # Retry once more with SwitchToThisWindow
                    user32.SwitchToThisWindow(hwnd, True)
                    time.sleep(0.2)
                    if user32.GetForegroundWindow() == hwnd:
                        return True, f"Window '{title}' activated in foreground."
        time.sleep(0.4)

    return False, f"Could not find or activate window for processes {process_names} within {timeout}s."
