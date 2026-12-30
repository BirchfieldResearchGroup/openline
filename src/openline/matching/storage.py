"""Read and write the standard 60 Hz matching tables distributed with OpenLine. A table is
read only by the code that wrote it (``fingerprint``); any other code rebuilds it."""

import hashlib
import json
import os
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_LZMA, ZipFile

import numpy as np

from openline import catalog
from openline.conductors import Conductor
from openline.hardware import Yoke
from openline.limits.nesc import FINAL_UNLOADED
from openline.lines import Shield, Strung
from openline.matching import candidates as _candidates
from openline.matching.candidates import (
    Catalog,
    _stand,
    _strings,
    _Table,
    held_with,
    strung_circuits,
)
from openline.structures import Structure
from openline.units import Voltage, n

DIRECTORY = Path(__file__).parent / "_data" / "matches"


@cache
def fingerprint() -> str:
    """Identify the exact catalog, numerical model and defaults used to build the tables."""
    package = Path(__file__).resolve().parents[1]
    digest = hashlib.sha256()
    # Drawing, tessellation and shop details have no effect on electrical matches.
    sources = (
        path
        for path in package.rglob("*.py")
        if path.relative_to(package).parts[0] not in {"geometry", "drawing"}
        and path.stem
        not in {
            "_shop",
            "_equipment",
            "_lattice",
            "_poles",
            "_drawing",
            "drilling",
            "_connectivity",
        }
    )
    for path in sorted(sources, key=lambda p: p.relative_to(package).as_posix()):
        digest.update(path.relative_to(package).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_text(encoding="utf-8").encode())
        digest.update(b"\0")
    return digest.hexdigest()


def _conductor(ref: str) -> Conductor:
    design = catalog.resolve(ref)
    if not isinstance(design, Conductor):
        raise ValueError(f"{ref} is not a conductor")
    return design


def read(voltage: Voltage, directory: Path = DIRECTORY) -> Catalog | None:
    """Load this exact operating voltage, or let the caller compute its own tables."""
    volts = float(voltage.si)
    if not volts.is_integer():
        return None
    path = directory / f"{int(volts)}.npz"
    if not path.is_file():
        return None
    try:
        import lzma  # noqa: F401  # reading the tables needs it; some Pythons are built without
    except ImportError:
        return None
    with np.load(path, allow_pickle=False) as archive:
        meta = json.loads(str(archive["metadata"].item()))
        if (meta.get("source"), meta.get("volts")) != (fingerprint(), volts):
            return None
        way = archive["way"]
        circuit = archive["circuit"]
        conductor = archive["conductor"]
        height = archive["height"]
        key = archive["key"]
        gamma = archive["gamma"]

    conductors = tuple(_conductor(ref) for ref, _ in meta["phase"])
    strung = tuple(Strung(n(tension), FINAL_UNLOADED.temperature) for _, tension in meta["phase"])
    catalog_voltage = Voltage(meta["catalog_volts"])
    strings = _strings(catalog_voltage)
    yokes = catalog.of(Yoke)
    tables = []
    start = 0
    for record in meta["tables"]:
        listed = catalog.resolve(record["structure"])
        if not isinstance(listed, Structure):
            raise ValueError(f"Expected a catalog structure: {record['structure']}")
        stand = _stand(listed)
        shields: tuple[Shield, ...] = ()
        if record["shield"] is not None:
            ref, tension = record["shield"]
            shields = Shield.each(
                _conductor(ref),
                at=stand.shields,
                strung=Strung(n(tension), FINAL_UNLOADED.temperature),
            )
        end = start + record["rows"]
        rows = slice(start, end)
        tables.append(
            _Table(
                listed,
                catalog_voltage,
                shields,
                held_with(stand, strings, yokes, strung_circuits(stand, catalog_voltage)),
                conductors,
                strung,
                way[rows],
                circuit[rows],
                conductor[rows],
                height[rows],
                key[rows],
                gamma[rows],
            )
        )
        start = end
    if not all(len(column) == start for column in (way, circuit, conductor, height, key, gamma)):
        raise ValueError(f"inconsistent matching tables in {path}")
    return Catalog(voltage, tuple(tables), key, gamma)


def write(directory: Path, voltage: Voltage) -> None:
    """Build and store the default catalog for an operating voltage in whole volts."""
    if not float(voltage.si).is_integer():
        raise ValueError("a packaged index needs a voltage in whole volts")
    built = _candidates.build(voltage)
    tables = built.tables
    phase = [
        (catalog.reference(wire), condition.tension.si)
        for wire, condition in zip(tables[0].conductors, tables[0].strung, strict=True)
    ]
    records = []
    for table in tables:
        shield = None
        if table.shields:
            wire = table.shields[0]
            shield = (catalog.reference(wire.conductor), wire.strung.tension.si)
        records.append(
            dict(structure=catalog.reference(table.structure), rows=len(table.way), shield=shield)
        )
    meta = dict(
        volts=voltage.si,
        catalog_volts=tables[0].voltage_class.si,
        source=fingerprint(),
        phase=phase,
        tables=records,
    )
    directory.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=directory, suffix=".npz", delete=False) as tmp:
        path = Path(tmp.name)
    try:
        columns = dict(
            metadata=np.asarray(json.dumps(meta, separators=(",", ":"))),
            way=np.concatenate([t.way for t in tables]),
            circuit=np.concatenate([t.circuit for t in tables]),
            conductor=np.concatenate([t.conductor for t in tables]),
            height=np.concatenate([t.height for t in tables]),
            key=built.key,
            gamma=built.gamma,
        )
        # NumPy reads standard NPY members from a ZIP archive. Values are kept to
        # candidates._BITS bits where they are built, so LZMA holds every rating compactly.
        with ZipFile(path, "w", compression=ZIP_LZMA) as archive:
            for name, values in columns.items():
                with archive.open(f"{name}.npy", "w", force_zip64=True) as member:
                    np.save(member, values, allow_pickle=False)
        os.replace(path, directory / f"{int(voltage.si)}.npz")
    finally:
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    for voltage in _candidates.by_voltage():
        write(DIRECTORY, voltage)
