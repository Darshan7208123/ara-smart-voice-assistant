import sys
import os

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from tools.window_manager import ensure_default_desktop, get_visible_windows
ensure_default_desktop()

import uiautomation as auto

def test_extract_urls():
    windows = get_visible_windows()
    print(f"Total windows found: {len(windows)}")
    
    found = False
    for hwnd, pid, pname, title in windows:
        if "chrome" in pname or "edge" in pname:
            print(f"Checking browser: {pname} (PID: {pid}, HWND: {hwnd}) | Title: {title}")
            try:
                ctrl = auto.ControlFromHandle(hwnd)
                edit = ctrl.EditControl(searchDepth=12)
                if edit.Exists(1.0):
                    val = edit.GetValuePattern().Value
                    print(f"  -> Extracted URL from {pname}: {val}")
                    found = True
            except Exception as e:
                print(f"  -> Error inspecting {pname}: {e}")
                
    if not found:
        print("No browser URL extracted.")

if __name__ == "__main__":
    test_extract_urls()
