"""
Inspect the UI Automation control tree of a target window.
Usage:
    python inspect_window.py [WindowSubName] [depth]
Example:
    python inspect_window.py "Notepad" 2
"""
import sys
import uiautomation as auto

def inspect(title_sub: str = "", max_depth: int = 2):
    if not title_sub:
        print("Listing top-level windows:")
        root = auto.GetRootControl()
        for win in root.GetChildren():
            if win.Name and win.IsTopLevelWindow:
                print(f" - [{win.ClassName}] \"{win.Name}\" (PID: {win.ProcessId})")
        return

    print(f"Searching for window with title containing: '{title_sub}' (depth <= {max_depth})...")
    window = auto.WindowControl(searchDepth=1, SubName=title_sub)
    if not window.Exists(maxSearchSeconds=2):
        print(f"Error: Window matching '{title_sub}' not found.")
        return

    print(f"Found Window: [{window.ClassName}] \"{window.Name}\" (PID: {window.ProcessId})\n")
    print(f"{'Depth':<6} {'Control Type':<20} {'AutomationId':<20} {'Name'}")
    print("-" * 80)

    def print_tree(control, current_depth):
        if current_depth > max_depth:
            return
        indent = "  " * (current_depth - 1)
        name = control.Name or ""
        aid = control.AutomationId or ""
        ctype = control.ControlTypeName or ""
        print(f"{current_depth:<6} {indent + ctype:<20} {aid:<20} \"{name}\"")
        for child in control.GetChildren():
            print_tree(child, current_depth + 1)

    print_tree(window, 1)

if __name__ == "__main__":
    query = sys.argv[1] if len(sys.argv) > 1 else ""
    depth = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    inspect(query, depth)
