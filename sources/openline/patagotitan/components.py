"""Record the tower generator's assembly boundaries before mesh merging.

The source drawing emits some fittings only as display meshes. Intercept their
source primitives so the catalog keeps dimensions and positions instead of a
tessellation. A wire's sampled sweep supersedes its straight bounding cylinders.
"""

from collections import Counter
from unittest.mock import patch

import numpy as np


def disc(a: np.ndarray, b: np.ndarray, radius: float) -> list:
    """Recover the unit datum from the two drawn shed envelope stations."""
    pitch = 0.170
    step = (b - a) / (0.50 - 0.27)
    if not np.isclose(radius, 0.140) or abs(np.linalg.norm(step) - pitch) > 1e-9:
        raise ValueError("unexpected shed envelope dimensions")
    start = a - 0.27 * step
    return ["disc", start, start + step, "SUSPENSION_765_35"]


class Components:
    """Assign stable marks by item family in the pinned drawing."""

    def __init__(self):
        self.components = []
        self.counts = Counter()
        self.solids = {}
        self.locations = {}
        self.traces = {}
        self.steps = []

    def add(self, group, name, shape, owner="TOWER", location=None, material=None):
        self.counts[name] += 1
        mark = f"{name.replace(' ', '-').lower()}-{self.counts[name]}"
        support, phase = location or (None, None)
        self.components.append([mark, group, name, owner, support, phase, material, [shape]])
        return mark

    def solid(self, solid):
        kind, group, name, a, b, *args = solid
        if name in ("conductor", "shield wire", "string core"):
            return
        location = self.locations.get(id(solid))
        if name == "shed envelope":
            self.solids[id(solid)] = self.add(group, "disc", disc(a, b, *args), "STRING", location)
            return
        owner = {
            "drilled pier": "FOUNDATION",
            "V-yoke plate": "YOKE",
            "bundle yoke": "YOKE",
        }.get(name, "TOWER")
        material = "Concrete" if name == "drilled pier" else "Steel"
        self.solids[id(solid)] = self.add(
            group, name, [kind, a, b, *args], owner, location, material
        )

    def fittings(self, model):
        # Preserve emission order within each assembly. The four jaws after each
        # clamp sweep and the two cheek plates of each clevis belong together.
        for shapes in self.steps:
            self.add("StepBolts", "step bolt", shapes[0], material="Steel")
            self.components[-1][-1].extend(shapes[1:])
        for mesh, group, finish in model.fittings:
            _, name, owner, shape = self.traces[id(mesh)]
            location = self.locations.get(id(mesh))
            material = {
                "galv_hw": "Steel",
                "galv": "Steel",
                "alu": "Aluminum",
                "copper": "Copper",
            }.get(finish)
            if name == "clamp":
                material = None  # The clamp has both aluminum and steel parts.
            if shape[0] == "tube":
                shape.append(finish)
            if name == "clamp jaw":
                if self.components[-1][2] != "clamp":
                    raise ValueError("unexpected assembly order")
                self.components[-1][-1].append(shape)
            elif name == "socket clevis" and self.components[-1][2] == name:
                self.components[-1][-1].append(shape)
            else:
                self.add(group, name, shape, owner, location, material)
            self.solids[id(mesh)] = self.components[-1][0]

    def trace(self, mesh, name, owner, *shape):
        # Keep a reference to each mesh while the generator is merging meshes.
        self.traces[id(mesh)] = (mesh, name, owner, list(shape))
        return mesh


def build(source, lattice, parts):
    """Trace the shape constructors used by the supplied tower design."""
    phase = source.phase_assembly
    shield = source.shield_wire
    sweep, box, plate = source.sweep, source.box, source.plate
    angle = source.angle_bar

    class Model(source.Model):
        def __init__(self, params):
            super().__init__(params)
            self.fittings = []
            self.location = None
            self.ring = None

        def add(self, mesh, group, mat):
            super().add(mesh, group, mat)
            if id(mesh) in parts.traces:
                _, name, _, shape = parts.traces[id(mesh)]
                if name in ("grading ring", "bundle shield ring"):
                    self.ring = name
                if name == "ring arm" and self.ring == "grading ring":
                    parts.traces[id(mesh)] = mesh, "grading ring arm", "STRING", shape
                parts.locations[id(mesh)] = self.location
                self.fittings.append((mesh, group, mat))

        def solid_prism(self, *args):
            super().solid_prism(*args)
            parts.locations[id(self.solids[-1])] = self.location

        def solid_cyl(self, *args):
            super().solid_cyl(*args)
            parts.locations[id(self.solids[-1])] = self.location

    def installed_phase(model, params, x):
        # Supports are declared shield left/right, then the three phases.
        position = (-params.phase_spacing, 0, params.phase_spacing).index(x)
        model.location = (position + 2, "ABC"[position])
        center = phase(model, params, x)
        model.location = None
        return center

    def installed_shield(model, params, top, side):
        model.location = ((side + 1) // 2, None)
        shield(model, params, top, side)
        model.location = None

    def swept(path, radius, *args, **kwargs):
        mesh = sweep(path, radius, *args, **kwargs)
        radii = np.broadcast_to(radius, len(path))
        closed = kwargs.get("closed", False)
        name, owner = sweep_kind(radii, closed)
        return parts.trace(mesh, name, owner, "tube", path, radii, closed)

    def boxed(c, ex, ey, ez, x, y, z):
        mesh = box(c, ex, ey, ez, x, y, z)
        if (x, y, z) not in BOXES:
            return mesh
        name, owner = BOXES[x, y, z]
        a, b, shift = np.asarray(ex) * x / 2, np.asarray(ey) * y / 2, np.asarray(ez) * z
        corners = c - shift / 2 + np.array([-a - b, a - b, a + b, -a + b])
        return parts.trace(mesh, name, owner, "prism", corners, corners + shift)

    def plated(profile, origin, u, v, t, centered=False):
        mesh = plate(profile, origin, u, v, t, centered)
        # Other plates already have exact solids in the drawing.
        if len(profile) == 6 and t == 0.020 and centered:
            face = origin + profile[:, :1] * u + profile[:, 1:] * v
            shift = np.cross(u, v) * t / 2
            return parts.trace(mesh, "yoke neck", "YOKE", "prism", face - shift, face + shift)
        return mesh

    def angled(start, end, u, v, b, t, fillets):
        mesh = angle(start, end, u, v, b, t, fillets)
        if (b, t) == (0.045, 0.005):  # guard arms, outside the angle schedule
            profile = source.angle_profile(b, t, False)
            delta = profile[:, :1] * u + profile[:, 1:] * v
            return parts.trace(mesh, "guard arm", "TOWER", "prism", start + delta, end + delta)
        return mesh

    with patch.multiple(
        source,
        Model=Model,
        Lattice=lattice,
        phase_assembly=installed_phase,
        foundation=lambda m, lat, *args: lat.footing(m, *args),
        shield_wire=installed_shield,
        sweep=swept,
        box=boxed,
        plate=plated,
        angle_bar=angled,
        step_bolts=steps(source, parts),
        signs=lambda *args: None,  # render-only lettering
        **revolved(source, parts),
    ):
        return source.build_tower()


def steps(source, parts):
    """Capture the four solids in the climbing step before instancing."""
    original, instance = source.step_bolts, source.instance
    revolve, prism = source.revolve, source.prism

    def record(*args):
        solids = []

        def shank(profile, seg):
            (_, z0), (r, _), (_, z1), _ = profile
            solids.append(("cyl", np.array([0, 0, z0]), np.array([0, 0, z1]), r))
            return revolve(profile, seg)

        def nut(a, b):
            solids.append(("prism", a, b))
            return prism(a, b)

        def repeat(mesh, positions, frames):
            for pos, rot in zip(positions, frames, strict=True):
                # The generator's default local X is parallel to the shank for
                # X-facing steps. Preserve the axis and use Y as the hex flat datum.
                if abs(rot[0, 2]) > 0.99:
                    rot = source.frame(rot[:, 2], (0, 1, 0))
                parts.steps.append(
                    [
                        [kind, a @ rot.T + pos, b @ rot.T + pos, *sizes]
                        for kind, a, b, *sizes in solids
                    ]
                )
            return instance(mesh, positions, frames)

        with patch.multiple(source, revolve=shank, prism=nut, instance=repeat):
            original(*args)

    return record


def revolved(source, parts):
    """Retain the axis and stations of end fittings and damper weights."""
    revolve, transform = source.revolve, source.xform
    shapes = {}

    def profile(points, *args):
        mesh = revolve(points, *args)
        # Socket, ball and counterweight profiles all have positive stations
        # between the two axial closure points.
        kind = {
            (8, 0.10): ("socket barrel", "STRING"),
            (8, -0.012): ("ball", "STRING"),
            (6, -0.05): ("damper weight", "DAMPER"),
        }.get((len(points), points[0][1]))
        if kind is not None:
            shapes[id(mesh)] = mesh, *kind, np.asarray(points)[1:-1]
        return mesh

    def placed(mesh, rotation=None, origin=(0, 0, 0)):
        result = transform(mesh, rotation, origin)
        if id(mesh) in shapes:
            _, name, owner, profile = shapes[id(mesh)]
            path = np.asarray(origin) + profile[:, 1:] * rotation[:, 2]
            return parts.trace(result, name, owner, "tube", path, profile[:, 0], False)
        return result

    return {"revolve": profile, "xform": placed}


# Dimensions identify the primitive types in this SHA-pinned generator. Each
# position and orientation comes from the authoring call, never a nearest shape.
BOXES = {
    (0.17, 0.012, 0.06): ("socket clevis", "STRING"),
    (0.09, 0.018, 0.055): ("ball eye", "STRING"),
    (0.53, 0.012, 0.065): ("adjustable link", "STRING"),
    (0.19, 0.052, 0.018): ("clamp jaw", "YOKE"),
    (0.10, 0.050, 0.040): ("clamp jaw", "YOKE"),
    (0.085, 0.056, 0.010): ("clamp jaw", "YOKE"),
    (0.07, 0.014, 0.14): ("shield bracket", "TOWER"),
    (0.035, 0.006, 0.13): ("shield bracket", "TOWER"),
    (0.045, 0.032, 0.10): ("damper clamp", "DAMPER"),
    (0.045, 0.035, 0.03): ("ground connector", "FOUNDATION"),
    (0.035, 0.006, 0.09): ("bonding plate", "FOUNDATION"),
    (0.10, 0.20, 0.008): ("guard plate", "TOWER"),
}


def sweep_kind(radii, closed):
    if closed:
        if radii[0] == 0.030:
            return "grading ring", "STRING"
        if radii[0] == 0.028:
            return "bundle shield ring", "YOKE"
        raise ValueError("unknown closed sweep")
    if len(set(radii)) > 1:
        return ("clamp", "YOKE") if radii[0] > 0.02 else ("shield clamp", "SHIELD")
    radius = float(radii[0])
    if radius == 0.011:
        return "ring arm", "YOKE"
    if radius == 0.012:
        return ("link pin", "STRING") if len(radii) == 2 else ("shackle", "STRING")
    return {
        0.0043: ("armour rod", "ARMOUR"),
        0.0135: ("wire stub", "CONDUCTOR"),
        0.00575: ("wire stub", "CONDUCTOR"),
        0.006: ("damper cable", "DAMPER"),
        0.0075: ("bonding lead", "FOUNDATION"),
        0.0095: ("ground rod", "FOUNDATION"),
        0.014: ("clevis pin", "STRING"),
        0.015: ("yoke pin", "YOKE"),
        0.009: ("bracket pin", "TOWER"),
        0.0021: ("guard wire", "TOWER"),
        0.0011: ("barb", "TOWER"),
        0.0036: ("barb", "TOWER"),
    }[radius]
