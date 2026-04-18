"""CAD-agnostic gear generator.

Port of the old ``involute.genGear``. The signature changes from
``genGear(ob, scene)`` (which reached into ``ob.geargen`` / ``ob.data``
through bpy) to ``genGear(local, scene, builder, addon_path=...)`` which
takes plain ``GearProfile`` objects and writes into a ``MeshBuilder``.
"""

from math import pi, cos, sin, sqrt

from .mathx import Vec3
from . import myrandom
from . import involute_profile, node_gear
from .profile import resolve, handle_versioning
from .host import GearResult


def _safe_triangle_fill(builder, edges, profile):
    """Jitter-retry wrapper around ``builder.triangle_fill`` to work around
    scanfill robustness issues in Blender (and to give FreeCAD's ear-clipping
    similar fallback behaviour)."""
    vset = set()
    for e in edges:
        vset.add(e.verts[0])
        vset.add(e.verts[1])
    vset = list(vset)
    cos_cache = [Vec3(v.co[0], v.co[1], v.co[2]) for v in vset]

    items = []
    steps = 5
    mintotf = None
    mini = None

    builder.index_update_edges()
    copyedges = set()
    for e in edges:
        copyedges.add(e.index)

    for i in range(steps):
        cos2 = [Vec3(v.co[0], v.co[1], v.co[2]) for v in vset]
        for j in range(len(cos2)):
            for k in range(2):
                cos2[j][k] += (myrandom.random() - 0.5) * profile.twid * 0.001

        copy = builder.copy()
        copy.index_update_edges()

        edges2 = []
        vset2 = set()
        for e in copy.iter_edges():
            vset2.add(e.verts[0])
            vset2.add(e.verts[1])
            if e.index in copyedges:
                edges2.append(e)
        vset2 = list(vset2)

        for _j in range(5):
            copy.smooth_vert(vset2, factor=1.0)

        totf = len(list(copy.iter_faces()))
        copy.triangle_fill(list(edges2), use_beauty=True)
        totf = len(list(copy.iter_faces())) - totf

        for j, v in enumerate(vset):
            v.co[0] = cos_cache[j][0]
            v.co[1] = cos_cache[j][1]
            v.co[2] = cos_cache[j][2]

        items.append([cos2, totf])
        if mini is None or (totf > 0 and totf < mintotf):
            mini = i
            mintotf = totf

    if mini is not None:
        for i, v in enumerate(vset):
            v.co[0] = items[mini][0][i][0]
            v.co[1] = items[mini][0][i][1]
            v.co[2] = items[mini][0][i][2]

    builder.triangle_fill(list(edges), use_beauty=True)

    for i, v in enumerate(vset):
        v.co[0] = cos_cache[i][0]
        v.co[1] = cos_cache[i][1]
        v.co[2] = cos_cache[i][2]


def _gen_circle_cutouts(builder, radius, numteeth, local, scene, shaftdiam):
    circles = []

    def circle(p, r):
        circles.append([Vec3(p[0], p[1], p[2]), r, False, 0.0])

    def keyedcircle(p, r, keydepth):
        circles.append([Vec3(p[0], p[1], p[2]), r, True, keydepth])

    def circle_isect(p, r, margin=0.0005):
        for c in circles:
            dx = p[0] - c[0][0]
            dy = p[1] - c[0][1]
            dz = p[2] - c[0][2]
            dis = sqrt(dx * dx + dy * dy + dz * dz)
            if dis < r + c[1] + margin:
                return True
        return False

    r3 = radius * 0.2
    r2 = radius - 0.5 * resolve(local, scene, "depth") - r3 * 1.75

    def find_number_of_circles():
        margin = r3 * 0.45
        minsteps = (r2 * pi) / (r3 + margin)
        return max(int(minsteps), 1)

    if resolve(local, scene, "genshaft"):
        if resolve(local, scene, "key_shaft"):
            keyedcircle(Vec3(0, 0, 0), shaftdiam * 0.5, resolve(local, scene, "key_depth"))
        else:
            circle(Vec3(0, 0, 0), shaftdiam * 0.5)

    if not resolve(local, scene, "no_cutouts"):
        steps = find_number_of_circles()
        t = -pi
        dt = (2 * pi) / steps
        for _i in range(steps):
            p = Vec3(sin(t) * r2, cos(t) * r2, 0)
            if not circle_isect(p, r3):
                circle(p, r3)
            t += dt

    csteps = 64
    for p, r, dokey, keydepth in circles:
        t = -pi
        df = (2 * pi) / csteps
        vs = []
        for _i in range(csteps):
            x = sin(t) * r + p[0]
            y = cos(t) * r + p[1]
            z = p[2]
            if dokey and r - y < keydepth * r:
                y = r - keydepth * r
            vs.append(builder.add_vert(Vec3(x, y, z)))
            t += df
        for i in range(len(vs)):
            builder.add_edge(vs[i], vs[(i + 1) % len(vs)])


def _gen_shaft_spacer(builder, local, scene, radius, side, thickness):
    sw = resolve(local, scene, "spacer_width")
    st = resolve(local, scene, "spacer_thick")

    r1 = resolve(local, scene, "shaft_diameter") * sw - resolve(local, scene, "spacer_thick") * 0.5
    r2 = r1 + st
    steps = 64

    th = -pi
    dth = (2 * pi) / steps

    lastv1 = None
    lastv2 = None
    firstv1 = None
    firstv2 = None

    faces = []
    zoff = side * 0.5 * thickness

    for i in range(steps):
        x1 = sin(th) * r1; y1 = cos(th) * r1
        x2 = sin(th) * r2; y2 = cos(th) * r2

        v1 = builder.add_vert(Vec3(x1, y1, zoff + side * 0.0002))
        v2 = builder.add_vert(Vec3(x2, y2, zoff + side * 0.0002))

        if i > 0:
            vs = [lastv1, v1, v2, lastv2]
            if side < 0:
                vs.reverse()
            faces.append(builder.add_face(vs))
        else:
            firstv1 = v1
            firstv2 = v2

        lastv1 = v1
        lastv2 = v2
        th += dth

    builder.index_update_verts()
    vs = [lastv1, firstv1, firstv2, lastv2]
    if side < 0:
        vs.reverse()
    faces.append(builder.add_face(vs))

    geom = faces[:]
    vset = set()
    for f in faces:
        for v in f.verts:
            if v.index not in vset:
                vset.add(v.index)
                geom.append(v)

    geom = builder.extrude_face_region(geom)
    extrude = side * resolve(local, scene, "spacer_height")
    for v in geom:
        if not _is_vert(v):
            continue
        v.co[2] += extrude


def _is_vert(v):
    return hasattr(v, "co") and not hasattr(v, "verts")


def genGear(local, scene, builder, addon_path=None, tooth_builder_factory=None):
    """Generate a gear into ``builder``.

    Parameters
    ----------
    local : GearProfile
        Per-object settings. ``local.local_overrides`` controls which fields
        shadow the scene-level defaults.
    scene : GearProfile
        Scene-level defaults.
    builder : MeshBuilder
        Fresh mesh builder that will receive the generated geometry.
    addon_path : str, optional
        Path to the GearGen addon on disk — needed by the Node.js implicit
        gear helper. Host supplies this via ``Host.addon_path()``.
    tooth_builder_factory : callable, optional
        Callable that returns a fresh ``MeshBuilder`` (used for the internal
        tooth/face scratch meshes). Defaults to ``type(builder)``.

    Returns
    -------
    GearResult
        Contains the computed ``pitch_out`` and ``numteeth`` so the host can
        write them back onto its underlying object/feature.
    """
    result = GearResult()

    shaftdiam = resolve(local, scene, "shaft_diameter") / resolve(local, scene, "xy_scale")

    handle_versioning(scene, local)

    gearwid = resolve(local, scene, "modulus") * 2
    teethsize = gearwid

    numteeth = int(local.numteeth)
    perim = numteeth * teethsize
    radius = 0.5 * perim / pi

    profile = involute_profile.Profile(
        teethsize * 0.5,
        resolve(local, scene, "pressure_angle"),
        numteeth,
        resolve(local, scene, "backlash"),
        resolve(local, scene, "depth"),
        inner_gear_mode=local.inner_gear_mode,
    )

    # Use the Node.js helper to lay down the 2D boundary loop.
    node_gear.genGear(profile, builder, addon_path)
    radius = profile.radius

    # Remove the stray face node_gear may have left behind (historical).
    faces = list(builder.iter_faces())
    if faces:
        builder.remove_face(faces[0])

    inner_race_set = None
    if local.inner_gear_mode:
        outer_radius = radius + resolve(local, scene, "depth") + local.inner_gear_depth
        steps = max(int(2 * outer_radius * pi / 0.5), 12)
        inner_race_set = set()

        dt = 2 * pi / steps
        t = -pi
        vs = []
        for _i in range(steps):
            x = sin(t) * outer_radius
            y = cos(t) * outer_radius
            vs.append(builder.add_vert(Vec3(x, y, 0)))
            t += dt

        for i in range(len(vs)):
            v1 = vs[i]
            v2 = vs[(i + 1) % len(vs)]
            builder.add_edge(v1, v2)
            inner_race_set.add(v1)
    else:
        _gen_circle_cutouts(builder, radius, numteeth, local, scene, shaftdiam)

    result.pitch_out = radius * resolve(local, scene, "xy_scale")
    result.numteeth = numteeth

    builder.remove_doubles(list(builder.iter_verts()), dist=0.01)

    thickness = resolve(local, scene, "thickness")
    zmin = -thickness * 0.5
    zmax = thickness * 0.5

    layer = []
    layers = [layer]
    elayers = [list(builder.iter_edges())]

    shaftverts = set()

    for v in builder.iter_verts():
        v.co[2] = zmin
        layer.append(v)

    builder.index_update_verts()
    builder.index_update_edges()

    if (resolve(local, scene, "double_helical") or resolve(local, scene, "helical_on")
            or resolve(local, scene, "taper_on")):
        steps = resolve(local, scene, "subdivisions") * 2
    else:
        steps = 1

    shape = resolve(local, scene, "herring_shape")
    dochannel = resolve(local, scene, "double_helical") and resolve(local, scene, "herringchannel_on")
    chanwid = resolve(local, scene, "herringchannel_width")
    chanblend = resolve(local, scene, "herringchannel_blend")

    dz = (zmax - zmin) / steps
    z = zmin + dz

    for i in range(steps):
        layer = []
        elayer = []
        layers.append(layer)
        elayers.append(elayer)
        vmap = {}

        for v in layers[0]:
            v2 = builder.add_vert(Vec3(v.co[0], v.co[1], z))
            layer.append(v2)
            try:
                v2.index = v.index
            except AttributeError:
                pass
            vmap[v.index] = v2

        for e in elayers[0]:
            try:
                newe = builder.add_edge(vmap[e.verts[0].index], vmap[e.verts[1].index])
                elayer.append(newe)
            except ValueError:
                pass

        absz = abs(z)
        if dochannel and absz <= (chanwid + chanblend) * 0.5:
            if absz > chanwid * 0.5:
                sz = 1.0 - 2.0 * (absz - chanwid * 0.5) / chanblend
            else:
                sz = 1
            sz *= resolve(local, scene, "herringchannel_depth")

            signsz = 1 if local.inner_gear_mode else -1
            szradius = (radius + signsz * resolve(local, scene, "depth")
                        + resolve(local, scene, "backlash") * 4 * signsz)

            startv = layer[0]
            v = startv
            e = list(v.link_edges)[0]
            _i = 0
            while _i < 10000000:
                co2 = Vec3(v.co[0], v.co[1], v.co[2])
                co2.normalize()
                co2 = co2 * szradius

                v.co[0] += (co2[0] - v.co[0]) * sz
                v.co[1] += (co2[1] - v.co[1]) * sz
                v.co[2] += (co2[2] - v.co[2]) * sz

                for e2 in v.link_edges:
                    if e2 != e:
                        e = e2
                        break

                v = e.other_vert(v)
                if v == startv:
                    break
                _i += 1

            if _i == 10000000:
                print("error: infinite loop in gear gen code")

        z += dz

    if resolve(local, scene, "genshaft"):
        for layer in layers:
            for v in layer:
                if sqrt(v.co[0] * v.co[0] + v.co[1] * v.co[1]) <= shaftdiam * 0.5001:
                    shaftverts.add(v)

    if local.inner_gear_mode:
        builder.index_update_verts()
        for v in builder.iter_verts():
            if abs(sqrt(v.co[0] ** 2 + v.co[1] ** 2) - outer_radius) < 0.01:
                inner_race_set.add(v)

    dth = 2 * pi / numteeth
    if resolve(local, scene, "double_helical") or resolve(local, scene, "helical_on"):
        th3 = (2.0 / gearwid) * dth * resolve(local, scene, "helical_angle") * 0.25 * thickness / 4
    else:
        th3 = 0

    ds = 1.0 / steps
    s = 0

    if local.invert_helical:
        th3 = -th3

    def herringshape(s):
        s2 = 1.0 - abs(s - 0.5) * 2.0
        if shape == "SMOOTHSTEP":
            s2 = s2 * s2 * (3.0 - 2.0 * s2)
        elif shape == "WIDE":
            s2 = 1.0 - pow(1.0 - s2, 2.0)
        elif shape == "PINCHED":
            s2 *= s2
        return s2

    def identshape(s): return 1.0 - s
    def helicalshape(s): return 1.0 - s

    if resolve(local, scene, "double_helical"):
        shapef = herringshape
    elif resolve(local, scene, "helical_on"):
        shapef = helicalshape
    else:
        shapef = identshape

    for i in range(steps):
        layer = layers[i]
        s2 = shapef(s)
        th4 = th3 * s2
        costh4 = cos(th4); sinth4 = sin(th4)

        for v in layer:
            if v in shaftverts:
                continue
            try:
                x, y = v.co[0], v.co[1]
            except Exception:
                print("bmesh error, dead vert")
                layer.remove(v)
                continue
            v.co[0] = costh4 * x + sinth4 * y
            v.co[1] = costh4 * y - sinth4 * x

        s += ds

    if resolve(local, scene, "taper_on"):
        if not local.inner_gear_mode:
            scale = (radius - resolve(local, scene, "taper_amount")) / radius
        else:
            scale = (radius + resolve(local, scene, "taper_amount")) / radius

        taperh = resolve(local, scene, "taper_height")

        tapersteps = 1
        for i, layer in enumerate(layers):
            z_i = layer[0].co[2]
            if z_i >= zmin + taperh:
                tapersteps = i
                break

        scale2 = scale
        dt = 1.0 / tapersteps
        t = 0

        for i, layer in enumerate(layers):
            z_i = layer[0].co[2]
            if z_i >= zmin + taperh and z_i <= zmax - taperh:
                continue
            for v in layer:
                if v in shaftverts:
                    continue
                if local.inner_gear_mode and v in (inner_race_set or ()):
                    continue
                v.co[0] *= scale2
                v.co[1] *= scale2

            if i < tapersteps:
                t += dt
                t2 = 1.0 - (1.0 - t) * (1.0 - t)
                scale2 = scale + (1 - scale) * t2
            elif i >= len(layers) - tapersteps:
                t -= dt
                t2 = 1.0 - (1.0 - t) * (1.0 - t)
                scale2 = scale + (1 - scale) * t2

    for i, elayer in enumerate(elayers):
        if i == 0:
            continue
        last = elayers[i - 1]
        for j, e2 in enumerate(elayer):
            if j >= len(last):
                break
            e1 = last[j]
            try:
                builder.add_face([e1.verts[0], e2.verts[0], e2.verts[1], e1.verts[1]])
            except Exception:
                pass

    _safe_triangle_fill(builder, elayers[0], profile)
    _safe_triangle_fill(builder, elayers[-1], profile)

    builder.recalc_face_normals()

    for v in builder.iter_verts():
        v.co[2] += local.zoff

    builder.recalc_face_normals()
    builder.recalc_face_normals()

    if resolve(local, scene, "spacer_on") and not resolve(local, scene, "inner_gear_mode"):
        _gen_shaft_spacer(builder, local, scene, radius, 1, thickness)
        _gen_shaft_spacer(builder, local, scene, radius, -1, thickness)

    xy_scale = local.xy_scale
    for v in builder.iter_verts():
        v.co[0] *= xy_scale
        v.co[1] *= xy_scale

    return result
