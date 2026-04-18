"""FreeCAD implementations of ``core.MeshBuilder`` and ``core.Host``.

``PartMeshBuilder`` keeps a lightweight half-edge-like structure in pure
Python. On ``commit`` it triangulates any non-triangular faces and hands the
resulting vertex+triangle arrays to FreeCAD's ``Mesh.Mesh`` (soft output) or,
for simple cases, assembles a ``Part.Shape`` via ``Part.makePolygon`` /
``Part.Face`` / ``Part.Solid`` (hard BRep output).

Imports of FreeCAD modules are deferred to runtime because ``PartMeshBuilder``
is also used in host-independent unit tests.
"""

import os

from ...core import MeshBuilder, Host, GearProfile, GearResult
from ...core.mathx import Vec3
from ...core import mesh_ops


# --------------------------------------------------------------------------
# Lightweight handle graph
# --------------------------------------------------------------------------


class _Vert:
    __slots__ = ("co", "index", "_edges", "_alive")

    def __init__(self, co, index):
        self.co = Vec3(co[0], co[1], co[2] if len(co) > 2 else 0)
        self.index = index
        self._edges = []
        self._alive = True

    @property
    def link_edges(self):
        return [e for e in self._edges if e._alive]


class _Edge:
    __slots__ = ("verts", "index", "_faces", "_alive")

    def __init__(self, v1, v2, index):
        self.verts = (v1, v2)
        self.index = index
        self._faces = []
        self._alive = True
        v1._edges.append(self)
        v2._edges.append(self)

    def other_vert(self, v):
        return self.verts[1] if v is self.verts[0] else self.verts[0]

    @property
    def link_faces(self):
        return [f for f in self._faces if f._alive]


class _Face:
    __slots__ = ("verts", "edges", "index", "normal", "_alive")

    def __init__(self, verts, edges, index):
        self.verts = list(verts)
        self.edges = list(edges)
        self.index = index
        self.normal = Vec3(0, 0, 1)
        self._alive = True
        for e in edges:
            e._faces.append(self)


# --------------------------------------------------------------------------
# Builder
# --------------------------------------------------------------------------


class PartMeshBuilder(MeshBuilder):
    def __init__(self):
        self._verts = []
        self._edges = []
        self._faces = []
        self._vertkey = {}  # (rounded coords) -> vert (for fast add_edge dedup lookup)

    # primitives
    def add_vert(self, co):
        v = _Vert(co, len(self._verts))
        self._verts.append(v)
        return v

    def _find_edge(self, v1, v2):
        for e in v1._edges:
            if not e._alive:
                continue
            if e.other_vert(v1) is v2:
                return e
        return None

    def add_edge(self, v1, v2):
        if self._find_edge(v1, v2) is not None:
            raise ValueError("edge exists")
        e = _Edge(v1, v2, len(self._edges))
        self._edges.append(e)
        return e

    def add_face(self, verts):
        verts = list(verts)
        edges = []
        for i in range(len(verts)):
            a = verts[i]
            b = verts[(i + 1) % len(verts)]
            e = self._find_edge(a, b)
            if e is None:
                e = _Edge(a, b, len(self._edges))
                self._edges.append(e)
            edges.append(e)
        f = _Face(verts, edges, len(self._faces))
        self._faces.append(f)
        return f

    def remove_vert(self, v):
        if not v._alive:
            return
        v._alive = False
        for e in list(v._edges):
            if e._alive:
                self.remove_edge(e)

    def remove_edge(self, e):
        if not e._alive:
            return
        e._alive = False
        for f in list(e._faces):
            if f._alive:
                self.remove_face(f)

    def remove_face(self, f):
        if not f._alive:
            return
        f._alive = False

    # iteration
    def iter_verts(self): return (v for v in self._verts if v._alive)
    def iter_edges(self): return (e for e in self._edges if e._alive)
    def iter_faces(self): return (f for f in self._faces if f._alive)

    @property
    def verts(self): return [v for v in self._verts if v._alive]

    @property
    def edges(self): return [e for e in self._edges if e._alive]

    @property
    def faces(self): return [f for f in self._faces if f._alive]

    # indexing
    def index_update_verts(self):
        i = 0
        for v in self._verts:
            if v._alive:
                v.index = i
                i += 1

    def index_update_edges(self):
        i = 0
        for e in self._edges:
            if e._alive:
                e.index = i
                i += 1

    # ops
    def extrude_face_region(self, geom):
        face_list = [g for g in geom if isinstance(g, _Face) and g._alive]
        boundary = {}  # edge -> count in selected faces
        for f in face_list:
            for e in f.edges:
                boundary[e] = boundary.get(e, 0) + 1
        boundary_edges = [e for e, c in boundary.items() if c == 1]

        vmap = {}
        new_verts = []
        for f in face_list:
            for v in f.verts:
                if v not in vmap:
                    nv = self.add_vert(Vec3(v.co[0], v.co[1], v.co[2]))
                    vmap[v] = nv
                    new_verts.append(nv)

        new_faces = []
        for f in face_list:
            new_faces.append(self.add_face([vmap[v] for v in f.verts]))
            self.remove_face(f)

        side_out = []
        for e in boundary_edges:
            a, b = e.verts
            if a in vmap and b in vmap:
                side_out.append(self.add_face([a, b, vmap[b], vmap[a]]))

        result = list(new_verts) + list(new_faces) + list(side_out)
        return result

    def remove_doubles(self, verts, dist):
        verts = [v for v in verts if v._alive]
        mapping = mesh_ops.remove_doubles_merge(verts, dist)
        for v, keep in mapping.items():
            if keep is v:
                continue
            # relink edges
            for e in list(v._edges):
                if not e._alive:
                    continue
                va, vb = e.verts
                va = keep if va is v else va
                vb = keep if vb is v else vb
                if va is vb:
                    self.remove_edge(e)
                    continue
                # dedup
                existing = self._find_edge(va, vb)
                if existing is not None and existing is not e:
                    self.remove_edge(e)
                else:
                    e.verts = (va, vb)
                    if e not in keep._edges:
                        keep._edges.append(e)
            v._alive = False
        return {"verts": [v for v in verts if v._alive]}

    def triangle_fill(self, edges, use_beauty=True):
        # collect loop of verts from edge list
        edges = [e for e in edges if e._alive]
        if not edges:
            return {"geom": []}
        adj = {}
        for e in edges:
            a, b = e.verts
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
        # walk starting at any vert
        start = edges[0].verts[0]
        loop = [start]
        prev = None
        cur = start
        while True:
            nexts = [v for v in adj.get(cur, ()) if v is not prev]
            if not nexts:
                break
            nxt = nexts[0]
            if nxt is start:
                break
            loop.append(nxt)
            prev = cur
            cur = nxt
            if len(loop) > len(edges) + 2:
                break
        pts = [(v.co[0], v.co[1]) for v in loop]
        tris = mesh_ops.ear_clip_triangulate(pts)
        new_faces = []
        for (i, j, k) in tris:
            try:
                new_faces.append(self.add_face([loop[i], loop[j], loop[k]]))
            except Exception:
                pass
        return {"geom": new_faces}

    def recalc_face_normals(self, faces=None):
        if faces is None:
            faces = list(self.iter_faces())
        for f in faces:
            if len(f.verts) < 3:
                continue
            a, b, c = f.verts[0].co, f.verts[1].co, f.verts[2].co
            f.normal = Vec3(*mesh_ops.triangle_area_normal(a, b, c))
        return {"faces": faces}

    def reverse_faces(self, faces):
        for f in faces:
            f.verts.reverse()
            f.normal = Vec3(-f.normal[0], -f.normal[1], -f.normal[2])
        return {"faces": faces}

    def dissolve_faces(self, faces):
        faces = [f for f in faces if f._alive]
        if not faces:
            return {"region": []}
        # Collect boundary verts (appearing in edges used only once)
        edge_count = {}
        for f in faces:
            for e in f.edges:
                edge_count[e] = edge_count.get(e, 0) + 1
        boundary = [e for e, c in edge_count.items() if c == 1]
        # walk boundary into an ordered loop
        if not boundary:
            return {"region": []}
        adj = {}
        for e in boundary:
            a, b = e.verts
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
        start = boundary[0].verts[0]
        ordered = [start]
        prev = None
        cur = start
        guard = 2 * len(boundary) + 10
        while guard > 0:
            guard -= 1
            nexts = [v for v in adj.get(cur, ()) if v is not prev]
            if not nexts:
                break
            nxt = nexts[0]
            if nxt is start:
                break
            ordered.append(nxt)
            prev = cur
            cur = nxt
        # remove inner faces, create merged face
        for f in faces:
            self.remove_face(f)
        new_face = self.add_face(ordered)
        return {"region": [new_face]}

    def smooth_vert(self, verts, factor=1.0):
        mesh_ops.laplacian_smooth([v for v in verts if v._alive], factor=factor)
        return {"verts": list(verts)}

    def duplicate(self, geom):
        vert_map = {}
        new_verts = []
        for v in geom:
            if isinstance(v, _Vert) and v._alive:
                nv = self.add_vert(Vec3(v.co[0], v.co[1], v.co[2]))
                vert_map[v] = nv
                new_verts.append(nv)
        new_edges = []
        for e in geom:
            if isinstance(e, _Edge) and e._alive:
                a, b = e.verts
                if a in vert_map and b in vert_map:
                    try:
                        new_edges.append(self.add_edge(vert_map[a], vert_map[b]))
                    except ValueError:
                        pass
        geom_out = list(new_verts) + list(new_edges)
        return {"geom": geom_out, "vert_map": vert_map}

    def edge_split(self, edge, vert, factor):
        if not edge._alive:
            raise RuntimeError("dead edge")
        a, b = edge.verts
        if vert is b:
            factor = 1.0 - factor
        ax, ay, az = a.co[0], a.co[1], a.co[2]
        bx, by, bz = b.co[0], b.co[1], b.co[2]
        nx = ax + (bx - ax) * factor
        ny = ay + (by - ay) * factor
        nz = az + (bz - az) * factor

        # remove original, create two new edges
        self.remove_edge(edge)
        nv = self.add_vert(Vec3(nx, ny, nz))
        e1 = self.add_edge(a, nv)
        self.add_edge(nv, b)
        return e1, nv

    def normal_update(self):
        self.recalc_face_normals()

    def copy(self):
        new = PartMeshBuilder()
        vmap = {}
        for v in self.iter_verts():
            vmap[v] = new.add_vert(Vec3(v.co[0], v.co[1], v.co[2]))
        for e in self.iter_edges():
            a, b = e.verts
            if a in vmap and b in vmap:
                try:
                    new.add_edge(vmap[a], vmap[b])
                except ValueError:
                    pass
        for f in self.iter_faces():
            try:
                new.add_face([vmap[v] for v in f.verts])
            except Exception:
                pass
        return new

    # commit boundary
    def to_mesh_arrays(self):
        """Return ``(vertices, triangles)`` arrays for FreeCAD's ``Mesh.Mesh``.

        Non-triangular faces are fan-triangulated; this is sufficient for gear
        bodies which consist of quads (sides) + triangulated caps.
        """
        self.index_update_verts()
        verts = [(v.co[0], v.co[1], v.co[2]) for v in self.iter_verts()]
        tris = []
        for f in self.iter_faces():
            fvs = f.verts
            for i in range(1, len(fvs) - 1):
                tris.append((fvs[0].index, fvs[i].index, fvs[i + 1].index))
        return verts, tris


# --------------------------------------------------------------------------
# Host
# --------------------------------------------------------------------------


def _find_addon_path():
    here = os.path.dirname(os.path.abspath(__file__))
    candidate = os.path.abspath(os.path.join(here, "..", ".."))
    if os.path.exists(os.path.join(candidate, "implicitgear")):
        return candidate
    return None


class FreeCADHost(Host):
    """Drives ``core.gear.genGear`` from a FreeCAD ``FeaturePython`` object.

    The feature exposes ``App::Property*`` fields whose names match
    ``core.GearProfile``. Scene-level defaults come from a companion
    "GearDefaults" document object (if present) or a locally-initialised
    default ``GearProfile``.
    """

    def __init__(self, feature, defaults_feature=None):
        self._feature = feature
        self._defaults = defaults_feature

    def _profile_from_feature(self, feat):
        if feat is None:
            return GearProfile()
        p = GearProfile()
        for name in vars(p).keys():
            if hasattr(feat, name):
                try:
                    setattr(p, name, getattr(feat, name))
                except Exception:
                    pass
        overrides = getattr(feat, "local_overrides", None)
        if overrides is not None:
            p.local_overrides = set(overrides)
        return p

    def get_active_profile(self):
        return self._profile_from_feature(self._feature)

    def get_scene_profile(self):
        return self._profile_from_feature(self._defaults)

    def get_mesh_builder(self):
        return PartMeshBuilder()

    def commit(self, builder):
        """Attach the built geometry to the feature as a ``Mesh.Mesh``.

        Requires FreeCAD's ``Mesh`` module. Silently no-ops outside FreeCAD
        (e.g. in unit tests).
        """
        try:
            import Mesh  # noqa
        except ImportError:
            return
        verts, tris = builder.to_mesh_arrays()
        facets = []
        for (i, j, k) in tris:
            a = verts[i]; b = verts[j]; c = verts[k]
            facets.append((a, b, c))
        mesh = Mesh.Mesh(facets)
        self._feature.Mesh = mesh

    def write_back(self, result):
        if result is None:
            return
        try:
            self._feature.pitch_out = result.pitch_out
        except Exception:
            pass

    def addon_path(self):
        return _find_addon_path()
