"""Structured solid cantilever, shared by CHEXA and C3D8I. Units mm, N, MPa."""

import math
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Beam:
    length: float = 1000.0
    width: float = 10.0
    height: float = 10.0
    young: float = 210000.0
    poisson: float = 0.3
    load: float = 100.0
    nx: int = 40
    ny: int = 4
    nz: int = 4

    def __post_init__(self):
        if not all(type(n) is int and n > 0 for n in (self.nx, self.ny, self.nz)):
            raise ValueError('positive integer mesh divisions required')
        if not all(
            math.isfinite(v) and v > 0
            for v in (self.length, self.width, self.height, self.young, self.load)
        ):
            raise ValueError('positive finite geometry, modulus and load required')
        if not -1 < self.poisson < 0.5:
            raise ValueError('invalid Poisson ratio')

    @property
    def theory(self):
        return -4 * self.load * self.length**3 / (self.young * self.width * self.height**3)

    @property
    def face_size(self):
        return (self.ny + 1) * (self.nz + 1)

    def gid(self, i, j, k):
        return i * self.face_size + j * (self.nz + 1) + k + 1

    def face(self, i):
        return range(i * self.face_size + 1, (i + 1) * self.face_size + 1)

    def nodes(self):
        for i in range(self.nx + 1):
            for j in range(self.ny + 1):
                for k in range(self.nz + 1):
                    yield (
                        self.gid(i, j, k),
                        i * self.length / self.nx,
                        j * self.width / self.ny,
                        k * self.height / self.nz,
                    )

    def elements(self):
        offsets = (
            (0, 0, 0),
            (1, 0, 0),
            (1, 1, 0),
            (0, 1, 0),
            (0, 0, 1),
            (1, 0, 1),
            (1, 1, 1),
            (0, 1, 1),
        )
        for i in range(self.nx):
            for j in range(self.ny):
                for k in range(self.nz):
                    yield tuple(self.gid(i + a, j + b, k + c) for a, b, c in offsets)

    def refine(self):
        return replace(self, nx=self.nx * 2, ny=self.ny * 2, nz=self.nz * 2)
