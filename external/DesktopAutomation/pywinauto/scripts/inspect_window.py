"""
Inspect an application window using pywinauto (UIA backend).
Usage:
    python inspect_window.py [WindowTitleRegex]
Example:
    python inspect_window.py "Notepad"
"""
import sys
from pywinauto import Desktop
from pywinauto.application import Application

def inspect(title_query: str = ""):
    if not title_query:
        print("Listing open top-level windows:")
        windows = Desktop(backend="uia").windows()
        for win in windows:
            text = win.window_text()
            if text:
                print(f" - \"{text}\" (Class: {win.class_name()})")
        return

    print(f"Connecting to window matching regex '.*{title_query}.*'...")
    try:
        app = Application(backend="uia").connect(title_re=f".*{title_query}.*", timeout=3)
        dlg = app.window(title_re=f".*{title_query}.*")
        print(f"Found Window: \"{dlg.window_text()}\"\n")
        print("Printing control identifiers (first 2 levels):")
        dlg.print_control_identifiers(depth=2)
    except Exception as e:
        print(f"Error connecting to window: {e}")

if __name__ == "__main__":
    query = sys.argv[1] if len(sys.argv) > 1 else ""
    inspect(query)
