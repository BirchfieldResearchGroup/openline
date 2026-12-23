"""Reproduce the proposed Patagotitan studies. Each CSV retains its case names and SI units."""

import argparse
import csv
import math
import runpy
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

from openline import geometry, mechanical, ratings
from openline import units as u
from openline.limits import serviceability
from openline.mechanical.results import Response
from openline.structures.connections import Inventory
from openline.structures.schedule import Stay

ROOT = Path(__file__).resolve().parents[1]


def _distances(state):
    tower = state.structure if isinstance(state, Response) else state
    case = state.case.name if isinstance(state, Response) else "Unloaded"
    parts = tower.components.values()
    stays = tuple(c.mark for c in parts if isinstance(c.attachment, Stay))
    for name in ("disc", "grading ring", "bundle shield ring"):
        targets = tuple(c.mark for c in parts if c.name == name)
        gap = geometry.separation(state, stays, targets)
        a, b = gap.first_point, gap.second_point
        yield (
            (
                case,
                name,
                gap.first,
                gap.second,
                gap.gap.to(u.mm),
                a.across.si,
                a.along.si,
                a.height.si,
                b.across.si,
                b.along.si,
                b.height.si,
            )
        )


def _surface_rows(state):
    return tuple(_distances(state))


def surfaces(model, out):
    """CAD minima over the installed assembly and every solved first-order case."""
    with (out / "clearances.csv").open("w", newline="") as handle:
        table = csv.writer(handle)
        table.writerow(
            (
                "State",
                "Target",
                "Stay",
                "Nearest",
                "Gap mm",
                "x1 m",
                "y1 m",
                "z1 m",
                "x2 m",
                "y2 m",
                "z2 m",
            )
        )
        states = (model["tower"], *model["study"].responses)
        with ProcessPoolExecutor(max_workers=4) as pool:
            for rows in pool.map(_surface_rows, states):
                table.writerows(rows)
                handle.flush()
                print("Surfaces", rows[0][0], flush=True)


def ground(model, out):
    """Proposed toe, shaft and lateral mobilization at 20, 10 and 25 mm respectively."""
    tower = model["tower"]
    piers = {p.joint: p.pier for p in model["piers"]}
    joints = tuple(
        replace(
            j,
            restraint=None,
            springs=piers[j.mark].springs(j.point, tip=u.mm(20), shaft=u.mm(10), lateral=u.mm(25)),
        )
        if j.mark in piers
        else j
        for j in tower.connections
    )
    flexible = replace(
        tower, inventory=Inventory(components=tuple(tower.components.values()), connections=joints)
    )
    with (out / "soil.csv").open("w", newline="") as handle:
        table = csv.writer(handle)
        table.writerow(
            (
                "Case",
                "Max soil motion mm",
                "Peak bearing force kN",
                "Steel ratio",
                "Ground ratio",
                "Service ratio",
            )
        )
        for case in model["cases"]:
            installed = tuple(
                replace(load, line=replace(load.line, structure=flexible))
                if isinstance(load, mechanical.SpanLoad)
                else load
                for load in case.loads
            )
            result = mechanical.study(flexible, (replace(case, loads=installed),), steps=4)
            response = result.response(case.name)
            values = model["assess"](result)
            table.writerow(
                (
                    case.name,
                    max(abs(b.displacement.to(u.mm)) for b in response.bearings),
                    max(abs(b.force.to(u.kn)) for b in response.bearings),
                    *(c.utilization for c in values),
                )
            )
            handle.flush()


def release(model, out):
    """Compare abrupt and 0.1 s line-end unloading. Wire inertia and fracture are excluded."""
    study = model["study"]
    joints = tuple(j for s in study.structure.supports for j in s.joints)
    initial = study.response("Installed")
    with (out / "release.csv").open("w", newline="") as handle:
        table = csv.writer(handle)
        table.writerow(
            ("Case", "Release s", "Step s", "Time s", "Joint", "Across mm", "Along mm", "Up mm")
        )
        for case in model["cases"][7:]:
            after = study.response(case.name)
            for ramp in (0.0, 0.1):
                for step in (0.01, 0.005):
                    history = mechanical.transient(
                        initial,
                        after,
                        step=u.seconds(step),
                        steps=round(1 / step),
                        damping=0.02,
                        frequency=u.hz(1),
                        joints=joints,
                        release=u.seconds(ramp) if ramp else None,
                    )
                    for sample in history:
                        for d in sample.displacements:
                            table.writerow(
                                (
                                    case.name,
                                    ramp,
                                    step,
                                    sample.time.si,
                                    d.joint,
                                    d.across.to(u.mm),
                                    d.along.to(u.mm),
                                    d.up.to(u.mm),
                                )
                            )
                    handle.flush()

    _release_summary(out)


def _release_summary(out):
    """Compare matching support stations at both time steps."""
    from matplotlib.figure import Figure

    series = defaultdict(list)
    with (out / "release.csv").open(newline="") as handle:
        for name, ramp, step, t, joint, *values in list(csv.reader(handle))[1:]:
            series[name, float(ramp), float(step), joint].append(
                (float(t), math.hypot(*map(float, values)))
            )
    peaks = {key: max(history, key=lambda row: row[1]) for key, history in series.items()}
    with (out / "release-peaks.csv").open("w", newline="") as handle:
        table = csv.writer(handle)
        table.writerow(
            ("Case", "Release s", "Joint", "Time s", "Peak mm", "10 ms peak mm", "Change %")
        )
        for (name, ramp, dt, joint), (t, peak) in peaks.items():
            if dt != 0.005:
                continue
            coarse = peaks[name, ramp, 0.01, joint][1]
            change = 100 * (coarse - peak) / peak if peak else None
            table.writerow((name, ramp, joint, t, peak, coarse, change))

    name, _, dt, joint = max((k for k in peaks if k[2] == 0.005), key=lambda k: peaks[k][1])
    fig = Figure(figsize=(10, 5.4))
    ax = fig.add_axes((0.095, 0.21, 0.865, 0.62))
    fig.text(0.095, 0.925, "Patagotitan    /    Release response", weight="bold", size=16)
    fig.text(
        0.095, 0.87, f"{name}     /     Joint {joint}     /     Resultant displacement", size=11
    )
    for ramp, color, label in (
        (0.0, "#143b55", "Sudden release"),
        (0.1, "#b45422", "100 ms release"),
    ):
        key = (name, ramp, dt, joint)
        times, displacements = zip(*series[key], strict=True)
        t, peak = peaks[key]
        ax.plot(
            times, displacements, color=color, linewidth=1.9, label=f"{label}   {peak:.1f} mm peak"
        )
        ax.plot(t, peak, "o", ms=5, color=color)
    ax.grid(axis="y", color="#d5dce1")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set(
        xlim=(0, 1),
        ylim=(0, ax.get_ylim()[1] * 1.18),
        xlabel="Time from release (s)",
        ylabel="Displacement (mm)",
    )
    ax.legend(
        frameon=True,
        edgecolor="none",
        facecolor="white",
        framealpha=1.0,
        loc="upper center",
        ncols=2,
    )
    fig.text(
        0.095,
        0.045,
        "Linearized frame    /    5 ms step    /    2% mass damping at 1 Hz"
        "    /    Wire inertia and fracture excluded",
        size=9,
    )
    fig.savefig(out / "release.png", dpi=180)
    fig.savefig(out / "release.svg")


def convergence(model, out):
    tower = model["tower"]
    with (out / "mesh.csv").open("w", newline="") as handle:
        table = csv.writer(handle)
        table.writerow(
            (
                "Case",
                "Divisions",
                "Joint",
                "Across mm",
                "Along mm",
                "Up mm",
                "Steel ratio",
                "Member",
                "Residual",
            )
        )
        for case in (model["cases"][1], model["cases"][10]):
            for n in (2, 4, 8):
                result = mechanical.study(tower, (case,), order=2, divisions=n)
                state = result.response(case.name)
                steel = model["assess"](result)[0]
                for support in tower.phases:
                    for key in support.joints:
                        d = state.displacement(key)
                        table.writerow(
                            (
                                case.name,
                                n,
                                key,
                                d.across.to(u.mm),
                                d.along.to(u.mm),
                                d.up.to(u.mm),
                                steel.utilization,
                                steel.governing.mark,
                                state.residual,
                            )
                        )
                handle.flush()


def wind(model, out):
    """First-order strength, foundation and service bracket for transverse wind only."""
    parts = model["tower"].components.values()
    gap = serviceability.Clearance(
        mark="Stay to string and rings",
        first=tuple(c.mark for c in parts if isinstance(c.attachment, Stay)),
        second=tuple(
            c.mark for c in parts if c.name in ("disc", "grading ring", "bundle shield ring")
        ),
        minimum=u.mm(10),
    )
    with (out / "wind.csv").open("w", newline="") as handle:
        table = csv.writer(handle)
        table.writerow(("Trial speed m/s", "Status", "Ratio", "Mark", "Rule", "Gap mm"))

        def evaluate(speed):
            case = model["weather"]("Across", speed.si, 90)
            result = mechanical.study(model["tower"], (case,))
            clearance = serviceability.check(result, clearances=(gap,))
            checks = (*model["assess"](result), clearance)
            if any(g.missing or not g.governing for g in checks):
                raise ValueError(f"incomplete trial at {speed}")
            worst = max(checks, key=lambda group: group.utilization).governing
            table.writerow(
                (
                    speed.si,
                    worst.status,
                    worst.utilization,
                    worst.mark,
                    worst.rule,
                    clearance.governing.resistance.to(u.mm),
                )
            )
            handle.flush()
            return checks

        rating = ratings.structural(
            evaluate, lower=u.m_per_s(24), upper=u.m_per_s(27), tolerance=u.m_per_s(0.025)
        )
        print("Transverse trial", rating.capacity, rating.failed, rating.failure.mark, flush=True)


if __name__ == "__main__":
    jobs = {f.__name__: f for f in (surfaces, ground, release, convergence, wind)}
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("studies", choices=jobs, nargs="+")
    cli.add_argument("--out", type=Path, default=ROOT / "dist/structural/studies")
    args = cli.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    example = runpy.run_path(str(ROOT / "examples/lines/patagotitan.py"))
    if len(example["study"].responses) != len(example["cases"]):
        raise ValueError("resolve failed cases before publishing")
    for name in args.studies:
        jobs[name](example, args.out)
        print(args.out / name, flush=True)
