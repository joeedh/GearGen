"""CAD-agnostic wrapper around the external Node.js implicit-gear generator.

Port of the old ``involute_gen_node.py``. The Node.js process emits a list of
2D boundary vertices on stdout; this module calls ``builder.add_vert`` /
``builder.add_edge`` to reproduce them. The host provides the on-disk path to
the addon via ``host.addon_path()``.
"""

import json
import os
import os.path
import stat
import subprocess
import sys
from math import pi

from .mathx import Vec3


def _normpath(path):
    return os.path.abspath(os.path.normpath(path))


def _readJSON(path):
    with open(path, "r") as f:
        return json.loads(f.read())


def _check_gearcache_validity(implicitgearjs_path):
    path = os.path.join(implicitgearjs_path, "package.json")
    if not os.path.exists(path):
        return
    j1 = _readJSON(path)

    cache_path = os.path.join(implicitgearjs_path, "gearcache.json")
    if not os.path.exists(cache_path):
        return
    j2 = _readJSON(cache_path)

    if j1.get("gearcache_version") != j2.get("VERSION"):
        print("Outdated gear cache version; deleting cache. . .")
        os.remove(cache_path)


def _find_nodejs():
    windows = "win" in sys.platform.lower()
    splitchar = ";" if windows else ":"
    paths = os.environ.get("PATH", "").split(splitchar)
    node_bin = "node.exe" if windows else "node"

    for path in paths:
        path = _normpath(path)
        testpath = os.path.join(path, node_bin)
        try:
            if os.path.exists(testpath) and not stat.S_ISDIR(os.stat(testpath).st_mode):
                return testpath
        except Exception:
            continue
    return None


def _cachedGear(profile, implicitgearjs_path, builder):
    path = os.path.join(implicitgearjs_path, "gearcache.json")
    if not os.path.exists(path):
        return False

    phash = "%.5f,%.5f,%.5f,%i,%.5f" % (
        profile.tdepth, profile.pressureth / 180 * pi,
        profile.twid, profile.numteeth, profile.backlash,
    )
    phash += "," + ("true" if profile.inner_gear_mode else "false")

    with open(path, "r") as f:
        obj = json.loads(f.read())

    if phash not in obj:
        return False

    rec = obj[phash]
    profile.radius = rec["radius"]

    lastv = None
    startv = None
    for coords in rec["verts"]:
        v = builder.add_vert(Vec3(coords[0], coords[1], 0))
        if lastv is not None:
            builder.add_edge(lastv, v)
        else:
            startv = v
        lastv = v

    if lastv is not None and startv is not None:
        builder.add_edge(lastv, startv)

    return True


def genGear(profile, builder, addon_path):
    """Populate ``builder`` with the gear's 2D boundary loop. The caller owns
    ``builder``; this function never creates faces."""
    if not addon_path:
        raise RuntimeError(
            "node_gear.genGear: no addon path provided. Host.addon_path() "
            "must return the directory containing implicitgear/."
        )

    implicitgearjs_path = os.path.join(addon_path, "implicitgear")
    _check_gearcache_validity(implicitgearjs_path)

    if _cachedGear(profile, implicitgearjs_path, builder):
        print("loaded gear from cache")
        return builder

    nodepath = _find_nodejs()
    if nodepath is None:
        raise RuntimeError("Need node.js installed")

    curdir = os.getcwd()
    os.chdir(implicitgearjs_path)

    args = [
        nodepath,
        os.path.join(implicitgearjs_path, "nodemain.js"),
        "numteeth=" + str(profile.numteeth),
        "modulus=" + str(profile.twid),
        "depth=" + str(profile.tdepth),
        "backlash=" + str(profile.backlash),
        "inner_gear_mode=" + str(profile.inner_gear_mode),
        "pressureth=" + str(profile.pressureth / 180.0 * pi),
    ]

    proc = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    stdout, stderr = proc.stdout, proc.stderr

    os.chdir(curdir)

    if isinstance(stdout, bytes):
        stdout = stdout.decode("latin-1")
    if isinstance(stderr, bytes):
        stderr = stderr.decode("latin-1")

    sys.stderr.write(stderr)
    stdout = stdout.replace("\r", "")

    profile.radius = -1
    vs = []
    for l in stdout.split("\n"):
        l = l.strip()
        if l == "" or l.startswith("#"):
            continue
        if l.startswith("pitch:"):
            profile.radius = float(l[6:].strip())
        else:
            x, y = [float(f) for f in l.split(" ")]
            v = builder.add_vert(Vec3(x, y, 0))
            if len(vs) > 0:
                builder.add_edge(vs[-1], v)
            vs.append(v)

    if len(vs) > 1:
        builder.add_edge(vs[-1], vs[0])
    return builder
