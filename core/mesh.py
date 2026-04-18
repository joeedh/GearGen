"""Abstract mesh builder interface.

The gear generator talks only to ``MeshBuilder`` and never to ``bmesh``
directly. Host adapters implement the interface: ``BMeshBuilder`` wraps
Blender's ``bmesh`` for zero-cost interop; ``PartMeshBuilder`` keeps an
in-memory half-edge structure that the FreeCAD adapter converts to
``Part.Shape`` / ``Mesh.Mesh`` on commit.

Handle invariants: vertex/edge/face handles remain valid across ``add_*``
calls. Operations that explicitly invalidate handles (``remove_doubles``,
``dissolve_faces``, ``triangle_fill``) document that fact in their docstring,
and the ``BMeshBuilder`` re-looks-up by index where needed.
"""

from abc import ABC, abstractmethod


class VertHandle(ABC):
    """Opaque vertex handle. Must expose mutable ``co`` (3-indexable), ``index``,
    and iteration over incident edges via ``link_edges``."""
    # Duck-typed interface:
    #   v.co: Vec3-like with __getitem__/__setitem__ and length/normalize/dot
    #   v.index: int
    #   v.link_edges: iterable of EdgeHandle
    pass


class EdgeHandle(ABC):
    # e.verts: 2-tuple of VertHandle
    # e.index: int
    # e.other_vert(v) -> VertHandle
    # e.link_faces: iterable of FaceHandle
    pass


class FaceHandle(ABC):
    # f.verts: iterable of VertHandle
    # f.index: int
    # f.normal: Vec3-like
    pass


class MeshBuilder(ABC):
    """Surface the gear generator needs. See module docstring for invariants."""

    # ---- primitives ----

    @abstractmethod
    def add_vert(self, co): ...
    """Create a vertex at ``co`` (3-indexable). Returns a VertHandle."""

    @abstractmethod
    def add_edge(self, v1, v2): ...
    """Create an edge between two VertHandles. Returns an EdgeHandle.

    Implementations should raise ``ValueError`` if the edge already exists, to
    mirror bmesh semantics (callers catch and ignore)."""

    @abstractmethod
    def add_face(self, verts): ...
    """Create a face from an ordered sequence of VertHandles. Returns a FaceHandle."""

    @abstractmethod
    def remove_face(self, f): ...

    @abstractmethod
    def remove_edge(self, e): ...

    @abstractmethod
    def remove_vert(self, v): ...

    # ---- iteration ----

    @abstractmethod
    def iter_verts(self): ...

    @abstractmethod
    def iter_edges(self): ...

    @abstractmethod
    def iter_faces(self): ...

    @property
    @abstractmethod
    def verts(self): ...  # sequence-like view over all verts

    @property
    @abstractmethod
    def edges(self): ...

    @property
    @abstractmethod
    def faces(self): ...

    # ---- indexing ----

    @abstractmethod
    def index_update_verts(self): ...

    @abstractmethod
    def index_update_edges(self): ...

    # ---- ops (names mirror bmesh.ops surface used by the gear code) ----

    @abstractmethod
    def extrude_face_region(self, geom):
        """Extrude ``geom`` (a list of face and/or vert/edge handles). Returns
        the new geometry list (mix of verts/edges/faces) matching bmesh's
        ``bmesh.ops.extrude_face_region`` ``geom`` result."""

    @abstractmethod
    def remove_doubles(self, verts, dist):
        """Merge verts within ``dist``. Invalidates vert/edge handles outside
        the returned set; callers should re-fetch by index if needed."""

    @abstractmethod
    def triangle_fill(self, edges, use_beauty=True):
        """Fill a closed edge loop with triangles."""

    @abstractmethod
    def recalc_face_normals(self, faces=None):
        ...

    @abstractmethod
    def reverse_faces(self, faces):
        ...

    @abstractmethod
    def dissolve_faces(self, faces):
        """Dissolve adjacent coplanar faces; returns a dict with ``"region"``
        matching bmesh semantics."""

    @abstractmethod
    def smooth_vert(self, verts, factor=1.0):
        ...

    @abstractmethod
    def duplicate(self, geom):
        """Duplicate ``geom``; returns ``{"geom": [...], "vert_map": {old: new}}``
        matching ``bmesh.ops.duplicate`` semantics."""

    @abstractmethod
    def edge_split(self, edge, vert, factor):
        """Split ``edge`` at ``factor`` measured from ``vert``. Returns ``(new_edge, new_vert)``."""

    @abstractmethod
    def normal_update(self):
        ...

    @abstractmethod
    def copy(self):
        """Return a deep copy of this builder (used by safe_triangle_fill for
        jitter-retry)."""

    # ---- commit boundary ----

    # Adapters provide their own commit path (bm.to_mesh / feature.Mesh = ...);
    # it's not on the MeshBuilder interface because each host wants to target a
    # different kind of output object.
