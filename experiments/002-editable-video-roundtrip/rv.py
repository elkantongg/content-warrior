"""Connect to a running DaVinci Resolve from an external Python process."""
import os, sys
APP = "/Applications/DaVinci Resolve.app"
os.environ.setdefault("RESOLVE_SCRIPT_API", APP + "/Contents/Resources/Developer/Scripting")
os.environ.setdefault("RESOLVE_SCRIPT_LIB", APP + "/Contents/Libraries/Fusion/fusionscript.so")
sys.path.append(os.environ["RESOLVE_SCRIPT_API"] + "/Modules")
import DaVinciResolveScript as dvr  # noqa: E402

def get():
    r = dvr.scriptapp("Resolve")
    if r is None:
        raise SystemExit("G0: scriptapp('Resolve') returned None")
    return r
