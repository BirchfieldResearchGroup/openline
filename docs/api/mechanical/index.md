# Mechanical

`connectivity(tower)` traces documented joints. `readiness(tower, case)` checks
the data for equilibrium and looks for mechanisms in the unloaded framing.

## A frame under its own weight

Use a tower with scheduled members, explicit attachments and foundation
restraints, as in `examples/lines/lattice.py`.

```python
from openline import drawing, mechanical
from openline.limits import axial

dead = mechanical.LoadCase(name="Steel weight", loads=(mechanical.SelfWeight(),))
response = mechanical.analyze(tower, dead)
base = response.reaction("J0001")
leg = response.member("L0-001")
checks = axial.check(response)
drawing.axial(response).save("forces.svg")
drawing.scene(tower).deformed(response, scale=10).save("motion.glb")
```

Forces run across, along and up. Moments follow the right-hand rule. Each
member runs from start to end along local x. Local y and z follow its section.
Positive axial force means tension. At a through joint, use
`leg.at(station, side="before")` or `side="after"` to choose the cut.

Axial members carry their distributed loads at the panel points. Flexural
members use Euler–Bernoulli bending in both planes and Saint-Venant torsion.
Angle torsion uses thin-wall theory. Assign offsets, releases and effective
restraints from the actual detail. Sharing a plate alone gives no stiffness.

With `order=2`, bars follow the rotated chord. Frames use the quadratic
change of length from transverse slopes at moderate rotations. Set `steps`
for incremental loading. A stalled iteration can bisect a step. Inspect
`response.history` for load fractions and residuals at each accepted step.
Increase `divisions` to refine the flexural intervals
without adding physical joints. Check convergence of the quantities of
interest. A buckling factor scales the first-order reference loads to a
linearized bifurcation. Strength requires separate checks.

## Adjacent spans and insulator swing

`SpanLoad` acts at one end of a span. Give the horizontal length on the
line, the bearing from along toward across, and the rise from start to end.
Keep both signs at either end. The stringing tension is horizontal on the
bare span. In `examples/lines/coupled.py`, two spans turn at one mast.

```python
from openline import units as u

back = mechanical.SpanLoad(line, "end", u.celsius(15), bearing=u.degrees(-5))
ahead = mechanical.SpanLoad(line, "start", u.celsius(15), bearing=u.degrees(5), rise=u.m(12))
case = mechanical.LoadCase(name="Turn", loads=(back, ahead))
review = mechanical.readiness(line.structure, case)
if review.ready:
    response = mechanical.analyze(line.structure, case)
    string = response.support(line.structure.phases[0])
    swing, tension = string.swing, string.tensions
```

`ahead.pulls` gives the wire forces at the installed coordinates. During
analysis the remote ends stay fixed. Each movement of the mounting joints
changes the strings, yoke and span chords together. `string.pulls` gives
the factored wire forces at the displaced bundle center, `string.position`.
`string.reactions` gives the upper pin loads. For a braced string,
`string.stays` gives each anchor reaction, axial force and change in length.
Positive axial force means tension. Swing measures the change
in direction from the mount centroid to the bundle center. Compare
`string.installed` with `string.position` for the total shift. A slack V leg
carries zero tension. When it leaves the yoke free to turn, the unloaded
pin is shown closest to its mount.

Give a mounting joint per upper pin in `Support.joints`. For phases with
two strain ends, choose one per phase in `terminations=(support,)`.
Use `released=(support,)` for static removal of a whole bundle or shield at
that end. A release calculation excludes impact and transient forces.

The wire model uses a uniform load and one centerline per bundle. Each
wire carries its own tension. Strings are inextensible, the yoke is rigid,
and the joints turn freely. Intermediate dampers, spacers and hardware
weight are separate from the wire forces. Use `SelfWeight()` for the
scheduled masses and `Equipment(support, up=u.n(-700))` for an additional
known load at the bundle center. Count each item once.

## Wind and ice

Pass `wind` and `ice` to `SpanLoad` for wire loads. Wind acts normal to
the horizontal route. The catenary lies in the plane of the chord and
the resultant load. For a bare inclined span use the same `rise` in
`tension` and `sag`. Sag is measured vertically below the chord.

Include `Wind` and `Ice` directly in a load case for the tower. The one
active ice coating in a combination adds weight and increases member drag
width. Case factors scale forces. An `Exposure(1.2, above=u.m(15))` in
`exposure` scales wind pressure or radial ice thickness for members with
midpoints at least 15 m above the datum. Split members at a boundary when
the load must change there. Drag uses the wind component normal to each
member and the installed profile. Ice coats the outer perimeter of round
and convex sections and both legs of angles.

Give projected `areas` on `Wind` and ice `volumes` on `Ice` as pairs of
component mark and quantity. Give zero for an excluded component. Exposure
scales these loads at the component attachment. Supply your own drag,
shielding and site factors. The loads describe the specified conditions
without selecting a design standard.

The generated lattice example has an elastic factor below one under steel
weight with the stated joints. Use it to study stability.

The [Patagotitan example](../../examples/lines/patagotitan.md) solves two
adjacent spans on a proposed 765 kV suspension tower. Its 580 angles meet
at 704 joints, including 24 added for the analysis. Read
`PATAGOTITAN.assumptions` before using the results. The example checks
resized angles, reinforced attachments and four insulated stays per phase
under 17 static cases. The assumed attachment strengths, hardware limits,
foundation capacities and site loads still need project verification.

`response.iterations` records the corrections at each load step.
`response.force_error` and `response.moment_error` measure the largest
unbalanced components at the final step. `response.residual` takes the
larger of the two relative errors. Each uses its own largest applied,
internal or element end component, with floors of 1 N and 1 N m.

## From several cases to one cut

In `examples/lines/portal.py`, the frame carries transverse and longitudinal
pulls at a through attachment. Each case includes one source of steel weight.
Solve each combination in full before comparing their effects.

```python
study = mechanical.study(frame, cases, order=2, divisions=8, steps=4)
results = study.envelope
peak = results.member("B1").moment_y.maximum
governing = results.response(peak.case)
drawing.member(governing, "B1").save("beam.svg")
drawing.foundation(results, "A").save("foot.svg")
```

Inspect `peak.station`, `peak.side` and `peak.forces` together. Each
component can reach its extreme at a different cut. The foundation sheet
reverses the support reaction to give the load on the footing.
`drawing.gaps(tower)` shows unassigned ends even before a solve.
`drawing.buckling(stability, mode=1)` includes the factor and the reference case.

Use the same `order` and `divisions` in `readiness` and `analyze`.
Second-order transverse distributed loading needs an interior station in
each interval. Use at least two divisions and verify convergence of the
quantities that govern the decision. A small residual measures equilibrium
on the chosen mesh. It gives no bound on discretization error.

A study keeps each requested case. Inspect `study.failed` for loss of
stability or convergence and `study.incomplete` for missing inputs.
`study.envelope` requires every case to solve.

## Supports and stability

Use `Springs(bearings=...)` for a rigid footing. Each `Bearing` acts at its
own point along a unit direction, with constant stiffness or a `SoilCurve`
of signed displacements and forces. Include the unloaded origin and an
explicit zero-force interval for separation. The solver stops outside the
specified range. `response.bearings` gives the deflection, force on the soil
and tangent at each bearing. `response.foundation("A", point=base)` shifts all six
actions to the base in structure coordinates.

Pass a first-order `preload` to `buckling` to hold one loading fixed as
another increases. Pass it to `modes` for initial stress in the stiffness.
Use the same structure and mesh. The eigenproblems require bilateral
members, linear ground stiffness and loads independent of wire movement.
Each vibration mode includes effective mass across, along and up for
uniform base translation. Check mesh convergence separately.

## Calculation reports

```python
from openline import reporting

report = reporting.structural(
    study,
    revision="01",
    basis="Elastic frame under six load cases",
    drawings=(drawing.loads(governing), drawing.member(governing, "B1")),
)
report.save("portal.html")
```

With checks, use `reporting.structural(study, strength, service, soil)` for
results from the same study. Set `summary=True` for a short report with
the model assumptions, case outcomes, governing ratios and checks without
results. The full report keeps each
combination, its convergence history, simultaneous cuts, reactions and
check inputs. CSV identifies every value by table, row and field. For PDF,
install `openline[reports]`. See `examples/lines/benchmark.py` for a
hand calculation and `examples/lines/coupled.py` for a suspended conductor.

```{openline:api} openline.reporting
```

## Loads and calculations

```{openline:api} openline.mechanical
:order: mass masses weight stiffness modulus expansion strength strung tension sag connectivity Connectivity takeoff Takeoff TakeoffItem readiness analyze study envelope modes buckling Load LoadCase Combination Distributed Movement Pretension SelfWeight SpanLoad WirePull Equipment Exposure Wind Ice TemperatureChange Instability Nonconvergence
```

## Results

```{openline:api} openline.mechanical.results
```
