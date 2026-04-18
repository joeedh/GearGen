"""Host-independent tests for the CAD-agnostic core.

Uses ``PartMeshBuilder`` (pure Python) so these tests run under plain
``pytest`` without Blender or FreeCAD installed.
"""

from GearGen.core import GearProfile, Vec3
from GearGen.core.profile import resolve
from GearGen.core import mesh_ops
from GearGen.hosts.freecad.adapter import PartMeshBuilder


def test_vec3_ops():
    v = Vec3(1, 2, 3)
    w = Vec3(4, 5, 6)
    assert (v + w) == Vec3(5, 7, 9)
    assert (w - v) == Vec3(3, 3, 3)
    assert v.dot(w) == 1 * 4 + 2 * 5 + 3 * 6
    assert round(v.length, 5) == round((1 + 4 + 9) ** 0.5, 5)


def test_gear_profile_defaults_match_legacy():
    p = GearProfile()
    assert p.modulus == 2.0
    assert p.numteeth == 9
    assert p.pressure_angle == 20.0
    assert p.depth == 1.0
    assert p.thickness == 6.0


def test_resolve_falls_back_to_scene_when_not_overridden():
    scene = GearProfile()
    local = GearProfile()
    scene.depth = 3.0
    local.depth = 99.0
    # No local override set -> falls back to scene
    assert resolve(local, scene, "depth") == 3.0
    local.local_overrides = {"depth"}
    assert resolve(local, scene, "depth") == 99.0


def test_part_mesh_builder_basic():
    b = PartMeshBuilder()
    a = b.add_vert(Vec3(0, 0, 0))
    c = b.add_vert(Vec3(1, 0, 0))
    d = b.add_vert(Vec3(0, 1, 0))
    b.add_face([a, c, d])
    verts, tris = b.to_mesh_arrays()
    assert len(verts) == 3
    assert len(tris) == 1


def test_ear_clip_square():
    tris = mesh_ops.ear_clip_triangulate([(0, 0), (1, 0), (1, 1), (0, 1)])
    assert len(tris) == 2
    seen = set()
    for tri in tris:
        for idx in tri:
            seen.add(idx)
    assert seen == {0, 1, 2, 3}


def test_remove_doubles_merges_colocated():
    b = PartMeshBuilder()
    a = b.add_vert(Vec3(0, 0, 0))
    a2 = b.add_vert(Vec3(1e-6, 0, 0))
    b.add_edge(a, a2)
    b.remove_doubles(b.verts, dist=1e-4)
    alive = [v for v in b.verts if v._alive]
    assert len(alive) == 1


def test_edge_split_creates_new_vertex():
    b = PartMeshBuilder()
    a = b.add_vert(Vec3(0, 0, 0))
    c = b.add_vert(Vec3(2, 0, 0))
    e = b.add_edge(a, c)
    new_edge, new_vert = b.edge_split(e, a, 0.5)
    assert abs(new_vert.co[0] - 1.0) < 1e-9
