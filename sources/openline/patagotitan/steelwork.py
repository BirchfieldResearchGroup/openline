"""Resolve installed equal-angle frames and climbing equipment.

These checks are specific to the pinned member table and drawing. A changed
frame or attachment pattern requires another review. See document.toml.
"""

import numpy as np


def _unit(v):
    return v / np.linalg.norm(v)


def profiles(groups):
    """Square the scheduled legs about their bisector, retaining both heel cuts."""
    chords = {
        *(f"LE{i:03}" for i in range(1, 9)),
        *(f"FO{i:03}" for i in range(1, 16, 2)),
        *(f"BR{i:03}" for i in (6, 8, 10, 12)),
        *(f"PE{i:03}" for i in range(1, 9)),
    }
    braces = {f"PE{i:03}" for i in (*range(9, 29), *range(49, 69))}
    corrected = set()
    for rows in groups.values():
        for row in rows:
            mark, role, (b, t), start, end, first, last = row
            axis = _unit(np.asarray(end) - start)
            offsets = np.asarray(first) - first[0]
            stations = offsets @ axis
            projected = offsets - np.outer(stations, axis)
            legs = projected[[1, -1]]
            if np.allclose(legs @ legs.T, b**2 * np.eye(2), atol=1e-12, rtol=0):
                continue
            profile = np.array([[0, 0], [b, 0], [b, t], [t, t], [t, b], [0, b]])
            if (
                not ((mark in chords and role == "chord") or (mark in braces and role == "brace"))
                or not np.allclose(profile @ legs / b, projected, atol=1e-10, rtol=0)
                or not np.allclose(np.asarray(last) - last[0], offsets, atol=1e-10, rtol=0)
            ):
                raise ValueError(f"review the installed profile of {mark}")
            # Keep the roll and winding of this equal angle. Each leg takes
            # half the correction. Axial offsets retain the oblique end cuts.
            u, v = map(_unit, legs)
            sign = np.sign(np.cross(u, v) @ axis)
            y = _unit(u - sign * np.cross(axis, v))
            z = sign * np.cross(axis, y)
            adjusted = profile @ np.array([y, z]) + np.outer(stations, axis)
            if max(np.linalg.norm(adjusted - offsets, axis=1)) > 0.003:
                raise ValueError(f"review the corner displacement of {mark}")
            row[5:] = [
                np.vstack((face[0], (face[0] + adjusted[1:]).round(14))) for face in (first, last)
            ]
            corrected.add(mark)
    if corrected != chords | braces:
        raise ValueError("the set of skewed profiles has changed")


def attachments(components, groups, climbing):
    """Locate each climbing fitting on its documented leg or fork chord."""
    chords = {
        mark: (np.asarray(start), np.asarray(end))
        for rows in groups.values()
        for mark, role, _, start, end, *_ in rows
        if role == "chord"
    }

    def station(mark, member, heel):
        start, end = chords[member]
        fraction = (heel[2] - start[2]) / (end[2] - start[2])
        if not 0 < fraction < 1 or not np.allclose(
            start + fraction * (end - start), heel, atol=1e-9, rtol=0
        ):
            raise ValueError(f"review {mark} on {member}")
        return round(float(fraction * np.linalg.norm(end - start)), 12)

    runs = climbing["runs"]
    counts = climbing["steps_per_member"]
    bolts = {mark: shapes[0] for mark, group, *_, shapes in components if group == "StepBolts"}
    if len(bolts) != len(runs) * sum(counts):
        raise ValueError("the climbing runs have changed")
    steps = (
        member
        for run in runs
        for member, count in zip(run, counts, strict=True)
        for _ in range(count)
    )
    for i, member in enumerate(steps, 1):
        mark = f"step-bolt-{i}"
        kind, a, b, radius = bolts[mark]
        shank = (np.asarray(b) - a) / 0.210
        heel = a + 0.045 * shank + 0.055 * shank[[1, 0, 2]]
        if kind != "cyl" or radius != 0.008:
            raise ValueError(f"review {mark} on {member}")
        yield [mark, member, station(mark, member, heel)]

    # The guard arms sit against the inner faces of the mounting plates.
    guards = {mark: shapes[0] for mark, group, *_, shapes in components if group == "AntiClimb"}
    for i, member in enumerate(climbing["guard_legs"], 1):
        arm, plate = f"guard-arm-{i}", f"guard-plate-{i}"
        base = np.asarray(guards[arm][1][0])
        center = np.mean(guards[plate][1], axis=0)
        if not np.allclose(center + np.array([0, 0, 0.050]), base, atol=1e-9, rtol=0):
            raise ValueError(f"review {arm} and {plate}")
        margins = [0.100, -0.002, 0] if i <= 4 else [-0.002, 0.100, 0]
        distance = station(arm, member, base + np.sign(base) * margins)
        yield [arm, member, distance]
        yield [plate, member, distance]
