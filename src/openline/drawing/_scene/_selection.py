"""Index physical occurrences once. The connection graph is independent of the scene tree."""

from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass

from openline.geometry import Assembly, Item
from openline.hardware import Fitting
from openline.lines import Line
from openline.records import Missing
from openline.structures import Tower
from openline.structures.connections import Connection, Hole
from openline.structures.geometry import Point
from openline.units import Length, m

type Key = tuple[str, Length | None]


@dataclass(frozen=True, slots=True)
class Joint:
    connection: Connection
    station: Length | None
    participants: tuple[Key, ...]
    point: Point


class Index:
    """All the solids of a part travel together, even when the part spans several joints."""

    def __init__(self, assembly: Assembly) -> None:
        design = assembly.design
        self.design = design
        structure = design.structure if isinstance(design, Line) else design
        self.title = structure.name
        self.span = design.span if isinstance(design, Line) else None
        self.height = design.height if isinstance(design, Line) else m(0)
        self.pieces = structure.pieces if isinstance(structure, Tower) else {}
        self.components = structure.components if isinstance(structure, Tower) else {}
        self.wires = {w.mark: w for w in assembly.wires}
        grouped: dict[Key, list[Item]] = defaultdict(list)
        for item in assembly.items:
            if item.face is None:
                grouped[item.mark, item.station].append(item)
        if not grouped:
            raise Missing("a scene needs spatial geometry, try a documented elevation")
        self.parts = {key: tuple(items) for key, items in grouped.items()}
        self.by_mark: dict[str, set[Key]] = defaultdict(set)
        self.by_group: dict[str, set[Key]] = defaultdict(set)
        self.by_phase: dict[str, set[Key]] = defaultdict(set)
        self.by_station: dict[Length, set[Key]] = defaultdict(set)
        self.by_connection: dict[str, set[Key]] = defaultdict(set)
        self.joints: list[Joint] = []
        self.holes: dict[str, list[Hole]] = defaultdict(list)
        for key, items in self.parts.items():
            first = items[0]
            self.by_mark[first.mark].add(key)
            self.by_group[first.group].add(key)
            if first.phase is not None:
                self.by_phase[first.phase].add(key)
            if first.station is not None:
                self.by_station[first.station].add(key)

        if isinstance(structure, Tower):
            stations: tuple[Length | None, ...] = (
                (None,) if self.span is None else (m(0), self.span)
            )
            for connection in structure.connections:
                for hole in connection.holes:
                    self.holes[hole.part].append(hole)
            for station in stations:
                for joint in structure.connections:
                    marks = (*(e.member for e in joint.members), *joint.parts, *joint.bolts)
                    keys = tuple((mark, station) for mark in marks)
                    if any(key in self.parts for key in keys):
                        p = joint.point.raised(self.height)
                        along = p.along if station is None else p.along + station
                        point = Point(p.across, along, p.height)
                        self.joints.append(Joint(joint, station, keys, point))
                        self.by_connection[joint.mark].update(keys)

    def path(self, item: Item) -> tuple[str, ...]:
        """Group an occurrence under its installation or the continuous span."""
        if self.span is None:
            return (item.group,)
        station = item.station
        if station is not None and station in (m(0), self.span) and item.group != "Accessories":
            return f"Structure at {station.si:g} m", item.group
        return "Span", item.group

    def select(
        self,
        mark: str | None,
        group: str | None,
        phase: str | None,
        station: Length | None,
        connection: str | None,
        fitting: type[Fitting] | None,
    ) -> Iterator[set[Key]]:
        if mark is not None:
            yield self.by_mark.get(mark, set())
        if group is not None:
            yield self.by_group.get(group, set())
        if phase is not None:
            yield self.by_phase.get(phase, set())
        if station is not None:
            yield self.by_station.get(station, set())
        if connection is not None:
            yield self.by_connection.get(connection, set())
        if fitting is not None:
            yield {
                key for key, items in self.parts.items() if isinstance(items[0].fitting, fitting)
            }
