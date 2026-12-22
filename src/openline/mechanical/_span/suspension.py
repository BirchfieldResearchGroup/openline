"""Condense pin-jointed string and rigid yoke equilibrium to the mounting points.

The two taut leg axes and their resultant lie in one plane. Its rotation about
the upper chord and the yoke's roll within it are the two free coordinates.
If either leg goes slack, the active leg and its radius to the bundle align
with the resultant. String length limits are unilateral in both descriptions.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial

import numpy as np
from scipy.optimize import root  # type: ignore[import-untyped]

from openline.records import Missing
from openline.structures._spatial import Array

from .._errors import Instability, Nonconvergence

type Pull = Callable[[Array], Array]


@dataclass
class State:
    center: Array
    pins: Array
    forces: Array
    residual: Array = field(default_factory=lambda: np.empty(0))


type Equation = Callable[[Array, Array], State]
type Branch = Callable[[Pull], Equation]


def _direction(vector: Array) -> Array:
    length = float(np.linalg.norm(vector))
    if length < 1e-10:
        raise Missing("undefined string direction at zero resultant or collapsed geometry")
    return vector / length


def _balance(eq: Equation, mounts: Array, guess: Array) -> tuple[Array, State]:
    """Check physical equilibrium independently of the root finder's status flag."""

    # Work in increments. The trust region must not collapse when the
    # initial swing of a nearly symmetric system is close to zero.
    def residual(change: Array) -> Array:
        return eq(guess + change, mounts).residual

    correction = root(
        residual, np.zeros_like(guess), method="hybr", options={"xtol": 1e-10, "eps": 1e-12}
    )
    q = guess + np.asarray(correction.x, dtype=float)
    state = eq(q, mounts)
    if not np.isfinite(q).all() or np.linalg.norm(state.residual) > 1e-8:
        raise Nonconvergence("string equilibrium did not converge")
    return q, state


def _tangent(eq: Equation, q: Array, mounts: Array) -> Array:
    """Implicit derivative of mount forces along the equilibrated hardware branch."""

    def evaluate(x: Array) -> Array:
        state = eq(x[: len(q)], x[len(q) :].reshape(mounts.shape))
        return np.concatenate((state.residual, state.forces.ravel()))

    x = np.r_[q, mounts.ravel()]
    h = 1e-5
    jac = np.column_stack(
        [(evaluate(x + d) - evaluate(x - d)) / (2 * h) for d in h * np.eye(len(x))]
    )
    if not len(q):
        return jac
    # R(q,x)=0 gives dq/dx=-(dR/dq)^-1 dR/dx.
    r, f = jac[: len(q)], jac[len(q) :]
    try:
        change = np.linalg.solve(r[:, : len(q)], r[:, len(q) :])
    except np.linalg.LinAlgError as exc:
        raise Instability("singular suspension tangent") from exc
    return f[:, len(q) :] - f[:, : len(q)] @ change


@dataclass(frozen=True)
class Suspension:
    """Installed leg lengths and the two pin offsets from the bundle center, in metres."""

    legs: tuple[float, ...] = ()
    half: float = 0.0
    drop: float = 0.0
    strain: bool = False

    def _single(self, force: Pull, active: int) -> Equation:
        radius = math.hypot(self.half, self.drop)
        length = self.legs[active] + radius

        def single(direction: Array, mounts: Array) -> State:
            center = mounts[active] + length * direction
            pull = force(center)
            forces = np.zeros_like(mounts)
            forces[active] = pull
            pins = np.tile(center - radius * direction, (len(mounts), 1))
            if self.half:
                # With only one taut leg the unloaded pin can rotate freely
                # about it. Choose the feasible pose closest to its own mount.
                sign = 1 if active == 0 else -1
                delta = mounts[1] - mounts[0]
                e = _direction(direction)
                axis = _direction(delta - e * (delta @ e))
                pitch = (self.drop * axis + sign * self.half * e) / radius
                pins[1 - active] += sign * 2 * self.half * pitch
            return State(center, pins, forces, direction - _direction(pull))

        return single

    def _pair(self, force: Pull, scale: float) -> Equation:
        left, right = self.legs
        radius = math.hypot(self.half, self.drop)

        def pair(q: Array, mounts: Array) -> State:
            across, down, along = _basis(mounts)
            swing = q[0]
            pitch = q[1] if radius else 0.0
            fall = math.cos(swing) * down + math.sin(swing) * along
            normal = np.cross(across, fall)
            pin_axis = math.cos(pitch) * across + math.sin(pitch) * fall
            vertical = math.cos(pitch) * fall - math.sin(pitch) * across
            # Circle intersection after moving each upper mount by the
            # opposite pin offset. Select the hanging intersection.
            shift = np.array([-self.half * pin_axis, self.half * pin_axis])
            a, b = mounts - shift
            width = float(np.linalg.norm(b - a))
            if not abs(left - right) < width < left + right:
                raise Missing("taut strings cannot meet at this pin separation")
            x = (left**2 - right**2 + width**2) / (2 * width)
            chord = (b - a) / width
            mid = a + x * chord + math.sqrt(max(left**2 - x**2, 0.0)) * np.cross(normal, chord)
            pins = mid + shift
            center = mid + self.drop * vertical
            pull = force(center)
            # Resolve the in-plane components. Out-of-plane force and
            # moment about the bundle center must vanish at equilibrium.
            lines = pins - mounts
            plane = np.array([across, fall])
            try:
                coefficients = np.linalg.solve(plane @ lines.T, plane @ pull)
            except np.linalg.LinAlgError as err:
                raise Missing("collinear string directions") from err
            forces = lines * coefficients[:, None]
            residual = [float(normal @ pull) / scale]
            if radius:
                moment = np.cross(pins - center, forces).sum(axis=0)
                residual.append(float(moment @ normal) / (scale * radius))
            return State(center, pins, forces, np.asarray(residual))

        return pair

    def _active(
        self, mounts: Array, force: Pull, reference: Array, *, braced: bool
    ) -> tuple[Branch, Array, State]:
        if not self.legs:

            def fixed(load: Pull) -> Equation:
                def clamp(_: Array, m: Array) -> State:
                    return State(m[0], np.empty((0, 3)), load(m[0])[None, :])

                return clamp

            return fixed, np.empty(0), fixed(force)(np.empty(0), mounts)

        initial = force(reference)
        direction = _direction(initial)
        if len(self.legs) == 1:
            branch: Branch = partial(self._single, active=0)
            guess = _direction(reference - mounts[0]) if braced else direction
            q, state = _balance(branch(force), mounts, guess)
            return branch, q, state

        _, down, along = _basis(mounts)
        # A stiff restraint keeps the stable branch close to its installed position.
        swing = 0.0 if braced else math.atan2(float(direction @ along), float(direction @ down))
        guess = np.array([swing, 0.0]) if self.half or self.drop else np.array([swing])
        branch = partial(self._pair, scale=float(np.linalg.norm(initial)))
        try:
            q, state = _balance(branch(force), mounts, guess)
        except (Missing, Nonconvergence):
            pass
        else:
            tension = np.einsum("ij,ij->i", state.forces, state.pins - mounts)
            if np.all(tension >= 0) and np.all(np.cos(q) > 0):
                return branch, q, state

        # A taut solution with a compressive multiplier violates the
        # unilateral constraints. Test each free leg's length independently.
        for i in range(2):
            branch = partial(self._single, active=i)
            try:
                q, state = _balance(branch(force), mounts, direction)
            except (Missing, Nonconvergence):
                continue
            slack = 1 - i
            if np.linalg.norm(state.pins[slack] - mounts[slack]) <= self.legs[slack] + 1e-9:
                return branch, q, state
        raise Nonconvergence("no supported tension-only equilibrium for this string geometry")

    def solve(
        self,
        mounts: Array,
        force: Pull,
        reference: Array,
        *,
        tangent: bool,
        stays: "Stays | None" = None,
    ) -> tuple[State, Array | None]:
        external = force
        if stays is not None:
            force = stays.pull(external, stays.anchors)
        branch, q, state = self._active(mounts, force, reference, braced=stays is not None)
        pull = force(state.center)
        scale = max(float(np.linalg.norm(pull)), 1.0)
        imbalance = state.forces.sum(axis=0) - pull
        moment = np.cross(mounts - state.center, state.forces).sum(axis=0)
        if (
            not np.all(np.isfinite(state.forces))
            or np.linalg.norm(imbalance) > scale * 1e-8
            or (np.linalg.norm(moment) > scale * 1e-8 * max((1.0, *self.legs)))
        ):
            raise Nonconvergence("string force or moment imbalance")
        for i, length in enumerate(self.legs):
            line = state.pins[i] - mounts[i]
            if not self.strain and line[2] >= 0 and np.linalg.norm(state.forces[i]) > 1e-8:
                raise Missing("a suspension string would need to invert")
            gap = length - float(np.linalg.norm(line))
            if gap < -1e-8 or (gap > 1e-8 and np.linalg.norm(state.forces[i]) > 1e-8):
                raise Missing("string length or slackness condition violated")
        if stays is not None:
            return stays.condense(branch, external, mounts, q, tangent)
        return state, _tangent(branch(force), q, mounts) if tangent else None


def _basis(mounts: Array) -> tuple[Array, Array, Array]:
    across = _direction(mounts[1] - mounts[0])
    down = _direction(np.array([0.0, 0.0, -1.0]) + across[2] * across)
    return across, down, np.cross(across, down)


@dataclass
class Stays:
    """Bilateral links condensed with the string constraints at the seat."""

    anchors: Array
    lengths: Array
    stiffness: Array

    def forces(self, center: Array, anchors: Array) -> Array:
        axis = center - anchors
        lengths = np.linalg.norm(axis, axis=1)
        if np.any(lengths <= 1e-9):
            raise Missing("collapsed stay")
        return axis * (self.stiffness * (lengths - self.lengths) / lengths)[:, None]

    def pull(self, external: Pull, anchors: Array) -> Pull:
        def load(center: Array) -> Array:
            return external(center) - self.forces(center, anchors).sum(axis=0)

        return load

    def condense(
        self,
        branch: Branch,
        external: Pull,
        mounts: Array,
        q: Array,
        tangent: bool,
    ) -> tuple[State, Array | None]:
        """Differentiate the converged active set, including both sides of every link."""
        n = len(mounts)

        def combined(values: Array, points: Array) -> State:
            anchors = points[n:]
            pull = self.pull(external, anchors)
            result = branch(pull)(values, points[:n])
            result.forces = np.vstack((result.forces, self.forces(result.center, anchors)))
            return result

        points = np.vstack((mounts, self.anchors))
        return combined(q, points), _tangent(combined, q, points) if tangent else None
