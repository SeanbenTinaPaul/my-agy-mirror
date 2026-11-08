"""
Sample action script using uiautomation.
Demonstrates deterministic, zero-vision interaction with a desktop app.
"""
import uiautomation as auto

def main():
    # 1. Target window (searchDepth=1 looks directly at top-level desktop windows)
    window = auto.WindowControl(searchDepth=1, SubName="Notepad")

    if not window.Exists(maxSearchSeconds=2):
        print("Target window not found. Please open the target app first.")
        return

    # Bring window to foreground if needed
    window.SetActive()

    # 2. Find an Edit box (by ClassName, AutomationId, or Name)
    edit_box = window.EditControl(searchDepth=2)
    if edit_box.Exists(0):
        # Deterministic text entry without coordinate clicking
        edit_box.SendKeys("Automated via uiautomation on E: drive!\n")
        print("Text sent successfully.")

    # 3. Find and click a button (example)
    # button = window.ButtonControl(searchDepth=2, Name="Save")
    # if button.Exists(0):
    #     button.Click()

if __name__ == "__main__":
    main()
