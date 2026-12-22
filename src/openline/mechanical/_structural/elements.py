"""Local elastic stiffness, initial stress and consistent mass of straight members."""

import numpy as np

from openline.materials import Material
from openline.structures._spatial import Array
from openline.structures.schedule import Piece

# End translations and right-handed rotations in x,y,z order.
AXIAL = np.zeros(12)
AXIAL[[0, 6]] = [-1, 1]
_BENDING = ([1, 5, 7, 11], [2, 4, 8, 10])
_SIGN = np.array([1.0, -1.0, 1.0, -1.0])


def matrices(
    piece: Piece, material: type[Material], length: float, flexural: bool
) -> tuple[Array, Array]:
    """Bending and torsion stiffness and the initial stress matrix per unit tension."""
    k = np.zeros((12, 12))
    g = np.zeros_like(k)
    if not flexural:
        for indices in ([1, 7], [2, 8]):
            g[np.ix_(indices, indices)] = np.array([[1.0, -1.0], [-1.0, 1.0]]) / length
        return k, g

    h = length
    i = piece.inertia
    bending = (
        np.array(
            [
                [12, 6 * h, -12, 6 * h],
                [6 * h, 4 * h * h, -6 * h, 2 * h * h],
                [-12, -6 * h, 12, -6 * h],
                [6 * h, 2 * h * h, -6 * h, 4 * h * h],
            ]
        )
        * material.modulus.si
        / h**3
    )
    geometric = np.array(
        [
            [36, 3 * h, -36, 3 * h],
            [3 * h, 4 * h * h, -3 * h, -h * h],
            [-36, -3 * h, 36, -3 * h],
            [3 * h, -h * h, -3 * h, 4 * h * h],
        ]
    ) / (30 * h)
    y, z = _BENDING
    signs = np.outer(_SIGN, _SIGN)
    k[np.ix_(y, y)] = bending * i.z.si
    k[np.ix_(z, z)] = bending * signs * i.y.si
    # v' = rotation about z and w' = minus rotation about y.
    k[np.ix_(y, z)] = bending * _SIGN * i.yz.si
    k[np.ix_(z, y)] = k[np.ix_(y, z)].T
    g[np.ix_(y, y)] = geometric
    g[np.ix_(z, z)] = geometric * signs
    gj = material.shear_modulus().si * piece.section.torsion.si
    k[np.ix_([3, 9], [3, 9])] = np.array([[1.0, -1.0], [-1.0, 1.0]]) * gj / h
    return k, g


def equivalent(line: Array, h: float, flexural: bool) -> Array:
    """Consistent end forces and moments. A bar's weight acts at its panel points."""
    f = np.zeros(12)
    f[:3] = f[6:9] = line * h / 2
    if flexural:
        f[4:6] = np.array([-line[2], line[1]]) * h**2 / 12
        f[10:12] = -f[4:6]
    return f


def mass(piece: Piece, h: float, total: float, flexural: bool) -> Array:
    """Consistent translational mass with polar rotary inertia for torsion."""
    m = np.zeros((12, 12))
    linear = np.array([[2.0, 1.0], [1.0, 2.0]]) * total / 6
    m[np.ix_([0, 6], [0, 6])] = linear
    if not flexural:
        for indices in ([1, 7], [2, 8]):
            m[np.ix_(indices, indices)] = linear
        return m
    i = piece.inertia
    m[np.ix_([3, 9], [3, 9])] = linear * (i.y.si + i.z.si) / piece.section.area.si
    block = np.array(
        [
            [156, 22 * h, 54, -13 * h],
            [22 * h, 4 * h * h, 13 * h, -3 * h * h],
            [54, 13 * h, 156, -22 * h],
            [-13 * h, -3 * h * h, -22 * h, 4 * h * h],
        ]
    ) * (total / 420)
    y, z = _BENDING
    m[np.ix_(y, y)] = block
    m[np.ix_(z, z)] = block * np.outer(_SIGN, _SIGN)
    return m
