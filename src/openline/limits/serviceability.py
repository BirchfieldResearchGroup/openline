"""Service movement and hardware limits on selected points."""

import math

from openline import units as u
from openline.mechanical.loads import Movement
from openline.mechanical.results import Response, Study
from openline.records import Record
from openline.structures.supports import Support

from ._validation import fraction, index, positive
from .results import Check, Checks, Inputs, Value, collect, responses

__all__ = ["Hardware", "Joint", "check"]


class Joint(Record):
    """Limits on the magnitude of motion, optionally relative to a second joint."""

    mark: str
    relative_to: str | None = None
    horizontal: u.Length | None = None
    vertical: u.Length | None = None
    rotation: u.Angle | None = None
    drift: float | None = None
    """Horizontal movement divided by the absolute difference in joint heights."""

    def __post_init__(self) -> None:
        if not self.mark.strip() or self.relative_to == self.mark:
            raise ValueError("specify distinct joint marks")
        positive(u.Length, self.horizontal, self.vertical)
        positive(u.Angle, self.rotation)
        if self.drift is not None:
            if self.relative_to is None:
                raise ValueError("drift requires a reference joint")
            fraction(self.drift)
        if all(v is None for v in (self.drift, self.horizontal, self.vertical, self.rotation)):
            raise ValueError("specify a movement limit")


class Hardware(Record):
    """Project limits on movement and hardware loads at one wire support."""

    support: Support
    swing: u.Angle | None = None
    tension: u.Force | None = None
    """Maximum tension per string at the lower pin."""
    reaction: u.Force | None = None
    """Resultant force limit per upper pin or fixed wire clamp."""
    stay: u.Force | None = None
    """Axial limit per stay, in either tension or compression."""
    travel: u.Length | None = None
    """Available extension or shortening per stay from its installed length."""

    def __post_init__(self) -> None:
        positive(u.Angle, self.swing)
        positive(u.Force, self.tension, self.reaction, self.stay)
        positive(u.Length, self.travel)
        if all(
            v is None for v in (self.swing, self.tension, self.reaction, self.stay, self.travel)
        ):
            raise ValueError("specify a hardware limit")


def check(
    source: Response | Study, *, joints: tuple[Joint, ...] = (), hardware: tuple[Hardware, ...] = ()
) -> Checks:
    """Check selected movements in each solved case, retaining the reference motion."""
    if not joints and not hardware:
        raise ValueError("specify serviceability limits")
    heights = {j.mark: j.point.height for j in source.structure.connections}
    supports = source.structure.supports
    index(
        joints,
        lambda j: (j.mark, j.relative_to),
        {
            (j.mark, j.relative_to)
            for j in joints
            if j.mark in heights and (j.relative_to is None or j.relative_to in heights)
        },
    )
    index(hardware, lambda h: h.support, supports)
    checks: list[Check] = []
    for joint in joints:
        height = (
            abs(heights[joint.mark] - heights[joint.relative_to]) if joint.relative_to else None
        )
        if joint.drift is not None and (height is None or height.si == 0):
            raise ValueError("drift requires joints at different heights")
        for response in responses(source):
            d = response.displacement(joint.mark)
            base = (
                response.displacement(joint.relative_to)
                if joint.relative_to
                else Movement(joint=joint.mark)
            )
            dx, dy, dz = d.across - base.across, d.along - base.along, d.up - base.up
            horizontal = u.m(math.hypot(dx.si, dy.si))
            rotation = u.Angle(
                math.hypot(
                    (d.rotation_across - base.rotation_across).si,
                    (d.rotation_along - base.rotation_along).si,
                    (d.rotation_up - base.rotation_up).si,
                )
            )
            inputs: Inputs = (
                ("Relative to", joint.relative_to or "Ground"),
                ("Across", dx),
                ("Along", dy),
                ("Up", dz),
            )
            measures: tuple[tuple[str, Value, Value | None], ...] = (
                ("Horizontal displacement", horizontal, joint.horizontal),
                ("Vertical displacement", abs(dz), joint.vertical),
                ("Rotation", rotation, joint.rotation),
                ("Drift", horizontal.si / height.si if height and height.si else 0.0, joint.drift),
            )
            for name, demand, limit in measures:
                if limit is None:
                    continue
                checks.append(
                    Check(
                        kind="joint",
                        mark=joint.mark,
                        case=response.case.name,
                        rule=name,
                        clause="Specified movement limit",
                        demand=demand,
                        resistance=limit,
                        inputs=(*inputs, ("Height", height)) if height is not None else inputs,
                    )
                )
    for h in hardware:
        mark = f"Support {supports.index(h.support) + 1}"
        for response in responses(source):
            state = next((s for s in response.supports if s.support == h.support), None)
            if h.reaction is not None:
                critical = (
                    max(
                        state.reactions,
                        key=lambda f: math.hypot(f.across.si, f.along.si, f.up.si),
                        default=None,
                    )
                    if state
                    else None
                )
                checks.append(
                    Check(
                        kind="support",
                        mark=mark,
                        support=h.support,
                        case=response.case.name,
                        rule="Mount reaction",
                        clause="Specified mount limit",
                        load=critical,
                        demand=u.n(
                            math.hypot(critical.across.si, critical.along.si, critical.up.si)
                        )
                        if critical
                        else None,
                        resistance=h.reaction,
                        reason=None if critical else "No mount forces in this case",
                        inputs=(("Joint", critical.joint),) if critical else (),
                    )
                )
            for rule, limit in (("Stay force", h.stay), ("Stay travel", h.travel)):
                if limit is None:
                    continue
                if state is None or not state.stays:
                    checks.append(
                        Check(
                            kind="support",
                            mark=mark,
                            support=h.support,
                            case=response.case.name,
                            rule=rule,
                            clause="Specified stay limit",
                            resistance=limit,
                            reason="No stay forces in this case",
                        )
                    )
                    continue
                for link in state.stays:
                    checks.append(
                        Check(
                            kind="support",
                            mark=link.mark,
                            support=h.support,
                            case=response.case.name,
                            rule=rule,
                            clause="Specified stay limit",
                            load=link.reaction,
                            demand=abs(link.axial)
                            if isinstance(limit, u.Force)
                            else abs(link.extension),
                            resistance=limit,
                            inputs=(
                                ("Anchor", link.reaction.joint),
                                ("Axial", link.axial),
                                ("Extension", link.extension),
                            ),
                        )
                    )
            if h.swing is not None:
                checks.append(
                    Check(
                        kind="support",
                        mark=mark,
                        support=h.support,
                        case=response.case.name,
                        rule="Swing",
                        clause="Specified swing limit",
                        resistance=h.swing,
                        demand=abs(state.swing) if state else None,
                        reason=None if state else "No support solution in this case",
                    )
                )
            if h.tension is not None:
                if state is None or not state.tensions:
                    checks.append(
                        Check(
                            kind="support",
                            mark=mark,
                            support=h.support,
                            case=response.case.name,
                            rule="String tension",
                            clause="Specified tension limit",
                            resistance=h.tension,
                            reason="No string tensions in this case",
                        )
                    )
                else:
                    for number, tension in enumerate(state.tensions, 1):
                        checks.append(
                            Check(
                                kind="support",
                                mark=mark,
                                support=h.support,
                                case=response.case.name,
                                rule=f"String {number} tension",
                                clause="Specified tension limit",
                                demand=tension,
                                resistance=h.tension,
                            )
                        )
    return collect(source, checks)
