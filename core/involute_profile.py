"""CAD-agnostic involute tooth-profile generation.

Port of the old ``involute_gen.py``. Operates through a ``MeshBuilder`` so it
can be driven against Blender's bmesh or FreeCAD's in-memory builder without
change.

Based on http://lcamtuf.coredump.cx/gcnc/ch6/#6.2
"""

from math import pi, cos, sin, sqrt

from .mathx import Vec3
from .myrandom import seed, random


weld_threshold = 0.0001


def cutedge(builder, e, totcuts):
    vs = [e.verts[0], e.verts[1]]
    v = e.verts[0]
    for i in range(totcuts):
        fac = 1 / (totcuts - i + 1)
        e, v = builder.edge_split(e, v, 1.0 - fac)
        vs.append(v)
    return vs


class Profile:
    """Per-tooth geometric parameters. Plain data; no host dependency."""

    def __init__(self, twid, pressureth, numteeth, backlash,
                 depthscale=1.0, inner_gear_mode=False):
        th = pi * pressureth / 180  # typ. 20 deg

        self.inner_gear_mode = inner_gear_mode
        self.backlash = backlash
        self.twid = twid
        self.numteeth = numteeth
        self.pressureth = pressureth

        self.tdepth = (twid * 2 / pi) * depthscale
        self.radius = ((twid * 2) * numteeth) / pi / 2

        self._dx = sin(th) * self.tdepth
        self._dy = cos(th) * self.tdepth

        self.centv = None
        self.edges = None
        self.verts = None
        self.minvx = None
        self.maxvy = None
        self.geom = None


def vrnd():
    rx = random() * 2.0 - 1.0
    ry = random() * 2.0 - 1.0
    rz = 0
    return Vec3(rx, ry, rz)


def trap(profile, builder, s):
    dx = profile._dx
    dy = profile._dy
    offy = 0
    twid2 = profile.twid / 2
    v1 = builder.add_vert(Vec3(-twid2 + dx, -dy + offy, 0))
    v2 = builder.add_vert(Vec3(twid2 - dx, -dy + offy, 0))
    v3 = builder.add_vert(Vec3(-twid2 - dx * 2, dy * 2 + offy, 0))
    v4 = builder.add_vert(Vec3(twid2 + dx * 2, dy * 2 + offy, 0))
    return builder.add_face([v1, v2, v4, v3])


def rot(f, th):
    costh = cos(th); sinth = sin(th)
    for v in f.verts:
        x = v.co[0] * costh + v.co[1] * sinth
        y = v.co[1] * costh - v.co[0] * sinth
        v.co[0] = x
        v.co[1] = y


def trans(f, x, y):
    for v in f.verts:
        v.co[0] += x
        v.co[1] += y


class _FuncSortI:
    def __init__(self, func, item):
        self.item = item
        self.func = func

    def __eq__(self, b): return self.func(self.item, b.item) == 0
    def __lt__(self, b): return self.func(self.item, b.item) < 0
    def __gt__(self, b): return self.func(self.item, b.item) > 0


def funcsort(lst, func):
    lst2 = [_FuncSortI(func, x) for x in lst]
    lst2.sort()
    for i, item in enumerate(lst2):
        lst[i] = item.item


def intersect_line_line_2d(a1, a2, b1, b2):
    """2D segment/segment intersection. Port of mathutils.geometry.intersect_line_line_2d.
    Returns Vec3(x, y, 0) on intersection or None. Only x/y are considered."""
    x1, y1 = a1[0], a1[1]
    x2, y2 = a2[0], a2[1]
    x3, y3 = b1[0], b1[1]
    x4, y4 = b2[0], b2[1]

    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if den == 0.0:
        return None
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
    u = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / den
    if 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0:
        return Vec3(x1 + t * (x2 - x1), y1 + t * (y2 - y1), 0.0)
    return None


def myintersect_line_line_2d(a1, a2, b1, b2):
    return intersect_line_line_2d(a1, a2, b1, b2)


def isectline(builder, a, b):
    def veq(p, q):
        dx = p[0] - q[0]; dy = p[1] - q[1]; dz = p[2] - q[2]
        return sqrt(dx * dx + dy * dy + dz * dz) <= 0.0001

    isects = []
    for e in list(builder.iter_edges()):
        v0co = e.verts[0].co
        v1co = e.verts[1].co
        shared = veq(a, v0co) or veq(a, v1co) or veq(b, v0co) or veq(b, v1co)
        if shared:
            continue

        isect = myintersect_line_line_2d(a, b, v0co, v1co)
        if isect is not None:
            isects.append([e, isect])

    def xydis(x1, y1, x2, y2):
        dx = x1 - y1
        dy = x2 - y2
        return dx * dx + dy * dy

    def cmp(i1, i2):
        d1 = xydis(i1[1][0], i1[1][1], a[0], a[1])
        d2 = xydis(i2[1][0], i2[1][1], a[0], a[1])
        return d1 - d2

    funcsort(isects, cmp)
    return isects


def addline(builder, a, b):
    isects = isectline(builder, a.co, b.co)
    if len(isects) == 0:
        builder.add_edge(a, b)
        return

    firstv = a
    lastnewv = a

    limit = 0.000001
    for e, isect in isects:
        isect_v = Vec3(isect[0], isect[1], 0)
        if (isect_v - a.co).length < limit or (isect_v - b.co).length < limit:
            continue

        newe, newv = builder.edge_split(e, e.verts[0], 0.5)
        newv.co[0] = isect[0]
        newv.co[1] = isect[1]

        if lastnewv is not None:
            builder.add_edge(lastnewv, newv)
        lastnewv = newv

    newv = b
    builder.add_edge(lastnewv, newv)
    return firstv, newv


def coincident(v1, v2, p, fac=0.0000012):
    p = Vec3(p[0], p[1], p[2] if len(p) > 2 else 0)
    v1 = Vec3(v1[0], v1[1], v1[2] if len(v1) > 2 else 0)
    v2 = Vec3(v2[0], v2[1], v2[2] if len(v2) > 2 else 0)
    p -= v1
    vec = v2 - v1
    vec.normalize()
    p.normalize()
    d = vec.dot(p)
    return abs(d) >= 1.0 - fac


def inside(edges, p, radius):
    vec = Vec3(0.6523, 0.5, 0.0)
    vec.normalize()
    v1 = Vec3(p[0], p[1], p[2] if len(p) > 2 else 0)
    v2 = v1 + vec * (100.0 * radius)

    tot = 0
    for e in edges:
        if coincident(e.verts[0].co, e.verts[1].co, v1):
            return False
        isect = myintersect_line_line_2d(e.verts[0].co, e.verts[1].co, v1, v2)
        if isect is not None:
            tot += 1
    return tot & 1 == 1


def addtrap(profile, builder, trap_face):
    delvs = set()
    vs = []
    builder.index_update_verts()
    radius = profile.radius

    for v in trap_face.verts:
        v2 = builder.add_vert(Vec3(v.co[0], v.co[1], v.co[2]))
        try:
            v2.index = -2
        except AttributeError:
            pass
        vs.append(v2)

    for v in vs:
        if inside(list(builder.iter_edges()), v.co, radius):
            delvs.add(v)

    trap_edges = _face_edges(trap_face)
    for i in range(len(trap_edges)):
        v1 = vs[i]
        v2 = vs[(i + 1) % len(trap_edges)]
        addline(builder, v1, v2)

    for v in list(builder.iter_verts()):
        idx = getattr(v, "index", 0)
        if idx == -2:
            continue
        if inside(_face_edges(trap_face, builder=builder) if hasattr(trap_face, "edges") else trap_face.edges,
                  v.co, radius):
            delvs.add(v)

    for v in delvs:
        try:
            builder.remove_vert(v)
        except Exception:
            pass

    for e in list(builder.iter_edges()):
        v1 = e.verts[0]
        v2 = e.verts[1]
        l1 = len(list(v1.link_edges))
        l2 = len(list(v2.link_edges))
        if l1 > 2 and l2 > 2:
            try:
                builder.remove_edge(e)
            except Exception:
                pass


def _face_edges(face, builder=None):
    """Return the edges of ``face``. Works for both bmesh and stub builders."""
    return list(face.edges)


def cut_tooth(profile, face_builder, net_builder):
    steps = 26
    radius = profile.radius

    for i in range(-steps, 0):
        f = trap(profile, face_builder, i / steps)
        offx = radius * i / steps
        trans(f, 0, radius)
        trans(f, offx, 0)
        rot(f, -offx / radius)
        addtrap(profile, net_builder, f)


def smooth(builder, fac=1.0):
    cos_cache = [Vec3(v.co[0], v.co[1], v.co[2]) for v in builder.iter_verts()]
    builder.index_update_verts()

    for i, v in enumerate(builder.iter_verts()):
        sum_v = Vec3(v.co[0], v.co[1], v.co[2])
        tot = 1
        for e in v.link_edges:
            v2 = e.other_vert(v)
            sum_v += cos_cache[v2.index]
            tot += 1
        sum_v /= tot
        v.co[0] += (sum_v[0] - v.co[0]) * fac
        v.co[1] += (sum_v[1] - v.co[1]) * fac
        v.co[2] += (sum_v[2] - v.co[2]) * fac


def make_profile(profile, face_builder, net_builder):
    cut_tooth(profile, face_builder, net_builder)
    smooth(net_builder, 0.1)

    minvx = None
    maxvy = None
    radius = profile.radius
    tdepth = profile.tdepth

    thres = 0.001
    cutoff_limit = radius + tdepth + thres

    def docutoff(v):
        return v.co[0] * v.co[0] + v.co[1] * v.co[1] > cutoff_limit * cutoff_limit

    def cut_at_radius(e, r):
        x1 = e.verts[0].co[0]
        y1 = e.verts[0].co[1]
        x2 = e.verts[1].co[0]
        y2 = e.verts[1].co[1]
        t = (sqrt(r ** 2 * x1 ** 2 - 2 * r ** 2 * x1 * x2
                  + r ** 2 * x2 ** 2 + r ** 2 * y1 ** 2 - 2 * r ** 2 * y1 * y2
                  + r ** 2 * y2 ** 2 - x1 ** 2 * y2 ** 2 + 2 * x1 * x2 * y1 * y2
                  - x2 ** 2 * y1 ** 2) + x1 ** 2 - x1 * x2 + y1 ** 2 - y1 * y2) \
            / (x1 ** 2 - 2 * x1 * x2 + x2 ** 2 + y1 ** 2 - 2 * y1 * y2 + y2 ** 2)
        t = abs(t)
        net_builder.edge_split(e, e.verts[0], t)

    for e in list(net_builder.iter_edges()):
        if docutoff(e.verts[0]) == docutoff(e.verts[1]):
            continue
        cut_at_radius(e, cutoff_limit - 0.001)

    for v in list(net_builder.iter_verts()):
        if v.co[0] < profile.twid * 0.25:
            net_builder.remove_vert(v)
            continue

    for v in list(net_builder.iter_verts()):
        if v.co[0] < 0 or docutoff(v):
            net_builder.remove_vert(v)
            continue
        if minvx is None or v.co[0] < minvx.co[0]:
            minvx = v
        if maxvy is None or v.co[1] > maxvy.co[1]:
            maxvy = v

    profile.edges = list(net_builder.iter_edges())
    profile.verts = list(net_builder.iter_verts())
    profile.minvx = minvx
    profile.maxvy = maxvy
    profile.geom = profile.verts + profile.edges

    return profile


def finalgen(net_builder, profile):
    steps = profile.numteeth - 1
    dth = 2 * pi / steps
    th = dth

    def rotv(v, costh, sinth):
        x = v.co[0] * costh + v.co[1] * sinth
        y = v.co[1] * costh - v.co[0] * sinth
        v.co[0] = x
        v.co[1] = y

    def rotvs(vs, th):
        costh = cos(th); sinth = sin(th)
        for v in vs:
            if not _is_vert(v):
                continue
            rotv(v, costh, sinth)

    rotvs(profile.verts, -0.5 * pi * 2 / profile.numteeth)

    lastbase1 = None
    lastbase2 = None
    firstbase1 = None
    firstbase2 = None

    def roundbase(e):
        vs = cutedge(net_builder, e, 16)
        s = 0
        ds = 1.0 / len(vs)
        for v in vs:
            vec = Vec3(v.co[0], v.co[1], v.co[2])
            vec.normalize()
            s2 = 1.0 - s
            fac = 1.0 - s2 * s2
            v.co[0] -= vec[0] * profile.tdepth * fac * 0.2
            v.co[1] -= vec[1] * profile.tdepth * fac * 0.2
            v.co[2] -= vec[2] * profile.tdepth * fac * 0.2
            s += ds

    bases = []
    base2 = None

    for i in range(steps):
        net_builder.index_update_verts()
        geom = net_builder.duplicate(profile.geom)

        if profile.minvx not in geom["vert_map"]:
            print("Error, no minvx mapping!")
            continue
        if profile.maxvy not in geom["vert_map"]:
            print("Error, no maxvy mapping!")
            continue

        tip1 = geom["vert_map"][profile.maxvy]
        base1 = geom["vert_map"][profile.minvx]

        net_builder.index_update_verts()
        geom_list = geom["geom"]

        geom2 = net_builder.duplicate(profile.geom)
        tip2 = geom2["vert_map"][profile.maxvy]
        base2 = geom2["vert_map"][profile.minvx]
        geom2_list = geom2["geom"]

        net_builder.add_edge(tip1, tip2)

        if firstbase1 is None:
            firstbase1 = base1
            firstbase2 = base2

        if lastbase1 is not None:
            e = net_builder.add_edge(lastbase2, base1)
            bases.append(e)

        lastbase1 = base1
        lastbase2 = base2
        rotvs(geom_list, th)
        for v in geom2_list:
            if not _is_vert(v):
                continue
            v.co[0] = -v.co[0]
        rotvs(geom2_list, th)

        th += dth

    if base2 is not None:
        bases.append(net_builder.add_edge(firstbase1, base2))

    for e in bases:
        roundbase(e)

    # add some randomness
    for v in net_builder.iter_verts():
        rnd = vrnd()
        v.co[0] += rnd[0] * 0.005
        v.co[1] += rnd[1] * 0.005
        v.co[2] += rnd[2] * 0.005

    net_builder.triangle_fill(list(net_builder.iter_edges()), use_beauty=True)

    ok = True
    try:
        ret = net_builder.dissolve_faces(list(net_builder.iter_faces()))
        ok = len(list(ret["region"])) == 1
    except Exception:
        ok = False

    if not ok:
        print("Error generating involute shape!")
        return net_builder

    face = ret["region"][0]
    net_builder.normal_update()
    if face.normal[2] < 0:
        net_builder.reverse_faces(list(net_builder.iter_faces()))
        net_builder.normal_update()

    vs = list(face.verts)
    vcos = [Vec3(v.co[0], v.co[1], v.co[2]) for v in net_builder.iter_verts()]

    net_builder.index_update_verts()

    for e in list(net_builder.iter_edges()):
        if len(list(e.link_faces)) == 0:
            net_builder.remove_edge(e)
    for v in list(net_builder.iter_verts()):
        if len(list(v.link_edges)) == 0:
            net_builder.remove_vert(v)

    for i in range(len(vs)):
        v1 = vs[i]
        v2 = vs[(i + 1) % len(vs)]
        v3 = vs[(i + 2) % len(vs)]

        vec1 = vcos[v2.index] - vcos[v1.index]
        vec2 = vcos[v3.index] - vcos[v2.index]
        vec1.normalize()
        vec2.normalize()

        vec = vec1 + vec2
        vec.normalize()

        t = vec[0]; vec[0] = vec[1]; vec[1] = -t

        v2.co[0] -= vec[0] * profile.backlash
        v2.co[1] -= vec[1] * profile.backlash
        v2.co[2] -= vec[2] * profile.backlash

    if profile.inner_gear_mode:
        maxdot = 0
        for v in net_builder.iter_verts():
            d = v.co[0] * v.co[0] + v.co[1] * v.co[1] + v.co[2] * v.co[2]
            if d > maxdot:
                maxdot = d
        if maxdot != 0:
            maxr = sqrt(maxdot)
            for v in net_builder.iter_verts():
                r = sqrt(v.co[0] ** 2 + v.co[1] ** 2 + v.co[2] ** 2)
                if r == 0:
                    continue
                v.co[0] /= r; v.co[1] /= r; v.co[2] /= r
                nr = profile.radius + (maxr - r)
                v.co[0] *= nr; v.co[1] *= nr; v.co[2] *= nr

    return net_builder


def _is_vert(v):
    # Duck-type check: verts have .co attribute.
    return hasattr(v, "co") and not hasattr(v, "verts")


def genGear(profile, net_builder, face_builder):
    """Run the algorithm on the provided builders. The builders must be empty
    on entry. ``net_builder`` is the accumulated tooth network (the final
    result); ``face_builder`` is a scratch mesh used by ``trap()``."""
    seed(0)
    make_profile(profile, face_builder, net_builder)
    finalgen(net_builder, profile)
    return net_builder
