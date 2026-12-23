"""Compare signed forces with capacities on the installed members and attachments."""

from __future__ import annotations

from openline import units as u
from openline.mechanical.results import Response, Study
from openline.structures.schedule import AxialCapacity

from .results import Check, Checks, collect, responses

__all__ = ["check"]


def _limit(capacity: AxialCapacity | None, force: u.Force) -> u.Force | None:
    if capacity is None:
        return None
    return capacity.tension if force.si >= 0 else capacity.compression


def check(source: Response | Study) -> Checks:
    """Specified axial limits only. Through attachments carry the change across the cut."""
    checks: list[Check] = []
    attachments = {
        (j.mark, i.member): i.capacity for j in source.structure.connections for i in j.members
    }
    for response in responses(source):
        case = response.case.name
        tower = response.structure
        for result in response.members:
            cuts = [
                (s, x, f) for s in result.segments for x, f in ((s.start, s.first), (s.end, s.last))
            ]
            for direction, sign in (("Tension", 1), ("Compression", -1)):
                s, x, f = max(cuts, key=lambda p: sign * p[2].axial.si)
                if sign * f.axial.si <= 0:
                    continue
                limit = _limit(tower.pieces[result.mark].capacity, f.axial)
                checks.append(
                    Check(
                        mark=result.mark,
                        kind="member",
                        case=case,
                        rule=direction,
                        clause="Specified axial limit",
                        demand=abs(f.axial),
                        resistance=limit,
                        station=x,
                        side="before" if x == s.end else "after",
                        forces=f,
                        reason="Missing member capacity" if limit is None else None,
                    )
                )
        for joint in response.connections:
            for t in joint.transfers:
                if not t.axial.si:
                    continue
                limit = _limit(attachments[joint.mark, t.member], t.axial)
                checks.append(
                    Check(
                        mark=joint.mark,
                        kind="connection",
                        case=case,
                        rule="Tension" if t.axial.si > 0 else "Compression",
                        clause="Specified axial limit",
                        demand=abs(t.axial),
                        resistance=limit,
                        load=t.load,
                        inputs=(("Member", t.member),),
                        reason=f"Missing attachment capacity for {t.member}"
                        if limit is None
                        else None,
                    )
                )
    return collect(source, checks, basis=())
