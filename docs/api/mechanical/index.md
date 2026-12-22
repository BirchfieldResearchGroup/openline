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

`order=2` includes the quadratic change of length from transverse slopes
at moderate rotations. Use `steps` to apply the actions in equal increments.
Increase `divisions` to refine the flexural intervals
without adding physical joints. Check convergence of the quantities of
interest. A buckling factor scales the first-order reference loads to a
linearized bifurcation. Strength requires separate checks.

`SpanLoad` acts at one end of a level span. Combine both adjacent spans in
one case for a suspension point. Wire pulls include the specified ice and
crosswind. A V-string must balance those pulls at its actual pins. If the
assembly would need to swing, the calculation raises `Missing`.
`SelfWeight` counts the tower takeoff. Supply other equipment loads separately.

The generated lattice example has an elastic factor below one under steel
weight with the stated joints. Use it to study stability. Patagotitan has
unresolved attachments, foundations, sections and material properties.
`readiness` reports what is still needed before solving it.

## Loads and calculations

```{openline:api} openline.mechanical
:order: mass masses weight stiffness modulus expansion strength strung tension sag connectivity Connectivity takeoff Takeoff TakeoffItem readiness analyze envelope modes buckling Load LoadCase Combination Distributed Movement Pretension SelfWeight SpanLoad WirePull Wind Ice TemperatureChange Instability Nonconvergence
```

## Results

```{openline:api} openline.mechanical.results
```
