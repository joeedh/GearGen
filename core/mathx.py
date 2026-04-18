"""Minimal 3D vector type used by the CAD-agnostic core.

The gear code only needs element access, arithmetic, length, normalize, dot,
and 2D rotation — no Matrix/Quaternion are required for generation. ``Vec3``
is duck-typed with ``mathutils.Vector`` (supports ``v[i]``, ``v.x/y/z``,
``v.length``, ``v.normalize()``, ``v.dot()``) so host adapters can pass it
straight into Blender's bmesh or FreeCAD's Part/Mesh builders.
"""

from math import sqrt


class Vec3:
    __slots__ = ("_x", "_y", "_z")

    def __init__(self, x=0.0, y=0.0, z=0.0):
        if hasattr(x, "__len__") or hasattr(x, "__iter__"):
            it = list(x)
            self._x = float(it[0])
            self._y = float(it[1])
            self._z = float(it[2]) if len(it) > 2 else 0.0
        else:
            self._x = float(x)
            self._y = float(y)
            self._z = float(z)

    # Indexed access (co[0], co[1], co[2])
    def __getitem__(self, i):
        if i == 0: return self._x
        if i == 1: return self._y
        if i == 2: return self._z
        raise IndexError(i)

    def __setitem__(self, i, v):
        v = float(v)
        if i == 0: self._x = v
        elif i == 1: self._y = v
        elif i == 2: self._z = v
        else: raise IndexError(i)

    @property
    def x(self): return self._x
    @x.setter
    def x(self, v): self._x = float(v)
    @property
    def y(self): return self._y
    @y.setter
    def y(self, v): self._y = float(v)
    @property
    def z(self): return self._z
    @z.setter
    def z(self, v): self._z = float(v)

    def __iter__(self):
        yield self._x
        yield self._y
        yield self._z

    def __len__(self):
        return 3

    def __repr__(self):
        return "Vec3(%g, %g, %g)" % (self._x, self._y, self._z)

    def __eq__(self, other):
        try:
            return self._x == other[0] and self._y == other[1] and self._z == other[2]
        except Exception:
            return False

    def __hash__(self):
        return hash((self._x, self._y, self._z))

    # Arithmetic
    def __add__(self, o):
        return Vec3(self._x + o[0], self._y + o[1], self._z + o[2])

    def __iadd__(self, o):
        self._x += o[0]; self._y += o[1]; self._z += o[2]
        return self

    def __sub__(self, o):
        return Vec3(self._x - o[0], self._y - o[1], self._z - o[2])

    def __isub__(self, o):
        self._x -= o[0]; self._y -= o[1]; self._z -= o[2]
        return self

    def __mul__(self, s):
        s = float(s)
        return Vec3(self._x * s, self._y * s, self._z * s)

    __rmul__ = __mul__

    def __imul__(self, s):
        s = float(s); self._x *= s; self._y *= s; self._z *= s
        return self

    def __truediv__(self, s):
        s = float(s); return Vec3(self._x / s, self._y / s, self._z / s)

    def __itruediv__(self, s):
        s = float(s); self._x /= s; self._y /= s; self._z /= s
        return self

    def __neg__(self):
        return Vec3(-self._x, -self._y, -self._z)

    # Vector ops
    def dot(self, o):
        return self._x * o[0] + self._y * o[1] + self._z * o[2]

    @property
    def length(self):
        return sqrt(self._x * self._x + self._y * self._y + self._z * self._z)

    @property
    def length_squared(self):
        return self._x * self._x + self._y * self._y + self._z * self._z

    def normalize(self):
        L = self.length
        if L > 0.0:
            self._x /= L; self._y /= L; self._z /= L
        return self

    def normalized(self):
        v = Vec3(self._x, self._y, self._z)
        v.normalize()
        return v

    def copy(self):
        return Vec3(self._x, self._y, self._z)

    def to_tuple(self):
        return (self._x, self._y, self._z)


def rotate2d(x, y, costh, sinth):
    """Rotate an (x, y) pair around the origin by an angle whose cos/sin are precomputed."""
    return (costh * x + sinth * y, costh * y - sinth * x)
