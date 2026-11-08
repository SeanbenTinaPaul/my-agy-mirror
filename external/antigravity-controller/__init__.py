"""Google Antigravity SDK - Automation Controller

A robust automation engine powered by Google Antigravity SDK.
"""

try:
    from .config import ControllerConfig
    from .controller import AutomationController, create_controller
    from .tools import system_status, http_dispatch, execute_powershell_script
except ImportError:
    from config import ControllerConfig
    from controller import AutomationController, create_controller
    from tools import system_status, http_dispatch, execute_powershell_script

__all__ = [
    "ControllerConfig",
    "AutomationController",
    "create_controller",
    "system_status",
    "http_dispatch",
    "execute_powershell_script",
]
