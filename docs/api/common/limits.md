# Limits

```{openline:api} openline.limits
```

```{openline:api} openline.limits.rules
```

## Reading a check

Pass a response or a study to a check. The study keeps failed and incomplete
cases visible. A known failure governs even when other checks are missing.
The largest known ratio is available as `utilization`. Inspect `status` and
`missing` before relying on it. An empty selection is inapplicable.

```python
from openline.limits import axial

checks = axial.check(study)
leg = checks.member("AD")
print(leg.status, leg.utilization)
for item in checks.missing:
    print(item.case, item.mark, item.reason)
```

```{openline:api} openline.limits.results
```

## Specified axial limits

The member check reads the installed piece's tension and compression limits.
The attachment check reads the limit at each end or through connection.

```{openline:api} openline.limits.axial
```

## ASCE/SEI 10-15

Use the member marks, sections, steel grades and drill patterns on the tower.
Give the engineering decisions that establish each resistance in a basis.
This example illustrates one angle and one of its connections. Its numbers
are illustrative. Other loaded connections still require their own details.

```python
from openline import units as u
from openline.limits import asce10

brace = asce10.Member(
    mark="P",
    role="brace",
    flat_width=u.mm(85),
    slenderness=asce10.angle_slenderness(110, eccentric_ends=2, restrained_ends=0),
    net=u.mm2(1680),
    one_leg=True,
)
end = asce10.Connection(
    joint="B",
    member="P",
    block=asce10.Block(shear=u.mm2(600), tension=u.mm2(280)),
    end=u.mm(40),
    edge=u.mm(32),
    finish="rolled",
)
joints = asce10.Joints(
    fastener=asce10.Fastener(shear=u.kn(45), proof=u.mpa(240), prying=1.25),
    shear=u.mpa(120),
    fit=u.mm(0.5),
    details=(end,),
)
basis = asce10.Basis(members=(brace,), connections=joints)
checks = asce10.check(study, basis=basis)
```

The checks cover selected rules of
[ASCE/SEI 10-15](https://sp360.asce.org/personifyebusiness/Merchandise/Product-Details/productId/233128914).
A pass applies to the checks performed. It does not certify a structure.

- Assign a `Brace` to a through incidence with available stiffness on each
  supported principal axis. With `Member.effective=(1.0, 1.0)` each
  braced station starts a new interaction panel. The two K factors act on
  their respective lengths. A one-axis brace shortens only that length.
  The point restraint screen uses the ASD equations in
  [AISC 360-16 Appendix 6](https://www.aisc.org/globalassets/aisc/publications/standards/a360-16-spec-and-commentary_june-2018.pdf#page=297).
  Establish flat width to the fillet and the critical net section,
  including any short-leg adjustment.
  The column curve uses the local stress from Section 3.7 for plain angles.
  Establish full effectiveness separately for other shapes.
- Bending uses installed principal axes. In Section 3.13 the governing cut
  retains its six simultaneous actions. Section 3.12 calls for separate panel
  and end peaks. Their stations appear in `inputs` with the maximum compression
  from the same case. Amplification requires first-order forces. Supply design
  moments where lateral support or full effectiveness is unavailable.
  For second-order studies, `Bending(direct=True)` enables a project check
  using solved panel peaks and axial resistance without another moment
  magnifier. Euler stability is checked separately. This is a project rule.
- Set the bolt pitch and material on the installed parts. Give shear,
  proof stress and prying in `Fastener`. A `Connection` adds local
  distances, edge finish, opening direction and rupture details.
- Where a project specifies resistance for a complete attachment, give
  `asce10.TransferLimit(joint="J4", member="L2", force=F, moment=M)`.
  This checks the sum of the force and moment resultant ratios at that
  joint. Supply `points=(start, end)` to check the same transfer at both
  faces of a fitting. The moment includes the lever arm to each face.
  The intercepts must cover the whole attachment in every direction.
  Detail the welds, fasteners and mating parts separately.

Use `Angles.members(tower)` for equal angles and `Joints` for a project
schedule of drilled connections. Give each angle end its connected leg
count. The [elastic bolt group method](https://lwlin.me.berkeley.edu/me102B/eccentric.pdf)
distributes the force and moment to the bolts through each member with
equal stiffness in three directions.
Shared bolt demands add by magnitude. The installed weld group carries
the unresolved wrench and is also checked independently for the full
transfer. OpenLine integrates each line using its throat and checks
traction at both ends. Missing load paths stay visible.
The tube development check assumes full penetration around the wall.
The equal-angle net section check searches staggered chains on the
developed legs and retains the specified minimum deduction.
Check bearing and single-bolt rupture on each layer. For straight rows
of parallel bores, sum the shear demands and check one net shear plane
along the clear pitches, using the shortest end ligaments. Review
staggered paths, shear across multiple gauges, gusset and splice failure
paths, contact, weld access and load sharing on the fabrication drawings.

```{openline:api} openline.limits.asce10
```

## Serviceability

Give limits for the selected service cases. For drift, give a reference
joint at another elevation. Hardware checks use the solved string state.
`Hardware.tension` limits the tension at each lower pin. `Hardware.reaction`
limits the largest upper pin or clamp resultant including direct equipment
loads. For push-pull stays, `Hardware.stay` limits the absolute axial
force per link and `Hardware.travel` limits extension and shortening.
`Hardware.link` adds pin-ended elastic buckling, terminal loads, the summed hub
reaction and a dry-arc length check. Buckling uses the installed
`Stay.core`, the effective modulus and the displaced pin distance.
The dry-arc check subtracts `Stay.terminals` from that distance.
Set `Link.ends` to check the terminal paths at the solved axial force.
The calculation carries that force to each section with its eccentric
moment and checks pin shear, lug bearing, weld stress and articulation.
Verify stress concentrations, end stiffness and insulation performance
separately. For a surface gap, pass a `Clearance` with the two sets of
marks and their required minimum distance to `check(clearances=...)`.
A suspended mass is shared equally among the upper mounts for free
vibration of the tower.

```python
from openline.limits import serviceability

apex = serviceability.Joint(mark="D", relative_to="A", drift=1 / 200)
movement = serviceability.check(study, joints=(apex,))
```

```{openline:api} openline.limits.serviceability
```

## Foundations

Each footing takes the action on its base, including the moment from moving
the reaction to that point. Additional weight acts through the base centroid.
Give independent resistances on the same load basis as the study.

`Pier.springs(point, tip=..., shaft=..., lateral=...)` builds soil
bearings at a grade point. Supply the displacements that mobilize each
specified traction. Assign the springs to the base joint and release its
fixed directions. Use a separate capacity check on the combined reaction.

```python
from openline.limits import foundations

soil = foundations.Contact(across=u.m(2), along=u.m(3), pressure=u.kpa(120))
foot = foundations.Footing(
    joint="A",
    weight=u.kn(100),
    contact=soil,
    sliding=u.kn(35),
    uplift=u.kn(50),
    overturning=u.kn_m(50),
    torsion=u.kn_m(10),
)
checked = foundations.check(study, basis=(foot,))
```

The optional rectangular contact check uses
[linear contact pressure under a rigid footing](https://www.fhwa.dot.gov/engineering/geotech/pubs/010943.pdf#page=127).
Loss of full contact leaves the pressure check missing. Site resistance,
partial contact and interaction of soil failure modes require separate evaluation.

```{openline:api} openline.limits.foundations
```

For a circular shaft, `Footing.pier` uses a compression-only tip and uniform
shaft friction shared by axial force and torque. The lateral soil pressure
varies linearly with depth to balance shear and moment at grade. Supply
allowable pressures from the site investigation.

## Fatigue

Use stress ranges from one physical point and a project S-N curve. Open
ranges count as half cycles. `fatigue.damage` sums the resulting life fractions.

```{openline:api} openline.limits.fatigue
```

## NESC

```{eval-rst}
.. automodule:: openline.limits.nesc

.. autodata:: openline.limits.nesc.FINAL_UNLOADED

.. autodata:: openline.limits.nesc.GROUND
```
