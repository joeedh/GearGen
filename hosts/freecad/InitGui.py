"""FreeCAD workbench GUI Init hook.

Registers a minimal ``GearGen`` workbench that exposes a single command to
create a ``GearFeature`` on the active document. Extend with richer commands
and task panels (``task_panel.py``) as needed.
"""

try:
    import FreeCAD
    import FreeCADGui
except ImportError:  # not running inside FreeCAD — import stays a no-op
    FreeCAD = None
    FreeCADGui = None


class GearGenWorkbench:
    MenuText = "GearGen"
    ToolTip = "Involute gear generator"

    def Initialize(self):
        try:
            from . import commands  # noqa: F401
        except Exception:
            pass

    def Activated(self):
        pass

    def Deactivated(self):
        pass

    def GetClassName(self):
        return "Gui::PythonWorkbench"


if FreeCADGui is not None:
    FreeCADGui.addWorkbench(GearGenWorkbench())
