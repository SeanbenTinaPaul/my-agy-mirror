"""
Sample action script using pywinauto (UIA backend).
Demonstrates connecting to an app and interacting with its controls.
"""
from pywinauto.application import Application

def main():
    try:
        # Connect to running app
        app = Application(backend="uia").connect(title_re=".*Notepad.*", timeout=3)
        dlg = app.window(title_re=".*Notepad.*")
        dlg.set_focus()

        # Find edit control and type
        edit = dlg.child_window(control_type="Edit")
        if edit.exists():
            edit.type_keys("Automated via pywinauto on E: drive!{ENTER}", with_spaces=True)
            print("Text typed successfully.")

    except Exception as e:
        print(f"Could not connect or interact with target window: {e}")

if __name__ == "__main__":
    main()
