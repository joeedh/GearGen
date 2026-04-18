"""Pure-Python implementations of the ``bmesh.ops`` subset that the gear
generator uses. Consumed by ``hosts/freecad/adapter.PartMeshBuilder``.

These are minimal reference implementations sufficient to build a gear:

* ``ear_clip_triangulate`` — polygon triangulation (replaces ``bmesh.ops.triangle_fill``).
* ``remove_doubles_merge`` — spatial-hash vertex merge.
* ``laplacian_smooth`` — 1-ring average smoothing.
* ``recalc_face_normals`` / ``reverse_faces`` — normal orientation helpers.

They operate on the lightweight handle graph defined by
``hosts/freecad/adapter.py``. The Blender adapter does NOT use these — it
forwards to ``bmesh.ops`` directly to preserve native performance and proven
numerical behaviour.
"""

from math import sqrt
from .mathx import Vec3


def _cross2d(ax, ay, bx, by):
    return ax * by - ay * bx


def _point_in_triangle(px, py, ax, ay, bx, by, cx, cy):
    d1 = _cross2d(px - ax, py - ay, bx - ax, by - ay)
    d2 = _cross2d(px - bx, py - by, cx - bx, cy - by)
    d3 = _cross2d(px - cx, py - cy, ax - cx, ay - cy)
    has_neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
    has_pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
    return not (has_neg and has_pos)


def ear_clip_triangulate(polygon_xy):
    """Triangulate a simple 2D polygon given as a list of (x, y) pairs.

    Returns a list of (i, j, k) index triples into the input list. Handles
    both CCW and CW polygons (output triangles follow the input's winding).
    """
    n = len(polygon_xy)
    if n < 3:
        return []

    # compute signed area to decide winding
    area2 = 0.0
    for i in range(n):
        x1, y1 = polygon_xy[i]
        x2, y2 = polygon_xy[(i + 1) % n]
        area2 += x1 * y2 - x2 * y1
    ccw = area2 > 0

    indices = list(range(n))
    triangles = []

    guard = 2 * n
    while len(indices) > 3 and guard > 0:
        guard -= 1
        ear_found = False
        m = len(indices)
        for i in range(m):
            ia = indices[(i - 1) % m]
            ib = indices[i]
            ic = indices[(i + 1) % m]
            ax, ay = polygon_xy[ia]
            bx, by = polygon_xy[ib]
            cx, cy = polygon_xy[ic]
            c = _cross2d(bx - ax, by - ay, cx - ax, cy - ay)
            if (ccw and c <= 0) or (not ccw and c >= 0):
                continue  # reflex vertex
            # check no other vertex lies inside the candidate triangle
            any_inside = False
            for j in indices:
                if j in (ia, ib, ic):
                    continue
                px, py = polygon_xy[j]
                if _point_in_triangle(px, py, ax, ay, bx, by, cx, cy):
                    any_inside = True
                    break
            if any_inside:
                continue
            triangles.append((ia, ib, ic))
            del indices[i]
            ear_found = True
            break
        if not ear_found:
            break

    if len(indices) == 3:
        triangles.append((indices[0], indices[1], indices[2]))
    return triangles


def remove_doubles_merge(verts, dist):
    """Group vertices whose coordinates are within ``dist``.

    Returns a mapping ``{vert: merged_vert}``: the first vertex in each
    spatial-hash bucket acts as the canonical one.
    """
    if dist <= 0.0:
        return {v: v for v in verts}
    cell = dist * 2.0
    buckets = {}
    mapping = {}
    for v in verts:
        key = (int(v.co[0] / cell), int(v.co[1] / cell), int(v.co[2] / cell))
        merged = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    k = (key[0] + dx, key[1] + dy, key[2] + dz)
                    for u in buckets.get(k, ()):
                        ddx = v.co[0] - u.co[0]
                        ddy = v.co[1] - u.co[1]
                        ddz = v.co[2] - u.co[2]
                        if ddx * ddx + ddy * ddy + ddz * ddz <= dist * dist:
                            merged = u
                            break
                    if merged is not None:
                        break
                if merged is not None:
                    break
            if merged is not None:
                break
        if merged is None:
            buckets.setdefault(key, []).append(v)
            mapping[v] = v
        else:
            mapping[v] = merged
    return mapping


def laplacian_smooth(verts, factor=1.0):
    """Move each vertex toward the average of its 1-ring neighbours."""
    old = {v: Vec3(v.co[0], v.co[1], v.co[2]) for v in verts}
    for v in verts:
        ns = list(v.link_edges)
        if not ns:
            continue
        sx = sy = sz = 0.0
        count = 0
        for e in ns:
            u = e.other_vert(v)
            uo = old.get(u, u.co)
            sx += uo[0]; sy += uo[1]; sz += uo[2]
            count += 1
        if count == 0:
            continue
        sx /= count; sy /= count; sz /= count
        v.co[0] += (sx - old[v][0]) * factor
        v.co[1] += (sy - old[v][1]) * factor
        v.co[2] += (sz - old[v][2]) * factor


def triangle_area_normal(a, b, c):
    ux = b[0] - a[0]; uy = b[1] - a[1]; uz = b[2] - a[2]
    vx = c[0] - a[0]; vy = c[1] - a[1]; vz = c[2] - a[2]
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    L = sqrt(nx * nx + ny * ny + nz * nz)
    if L == 0:
        return (0.0, 0.0, 0.0)
    return (nx / L, ny / L, nz / L)
