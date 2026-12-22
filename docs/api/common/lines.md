# Lines

```{openline:api} openline.lines
```

## Building a line on a catalog tower

A tower supplies supports. The line chooses conductors, hardware, span, stringing
conditions and earth. The {doc}`765 kV example </examples/lines/patagotitan>` uses
`Circuit.uniform` for three six-conductor phases and `Shield.each` for two shield wires.
Spacer and damper distances run from the first structure along the span.

When a drawing gives unit weight and horizontal tension directly, use
`mechanical.catenary` to calculate the drop. When working from a conductor design
and its stringing condition, use `mechanical.sag` at the desired temperature.

For the 426.72 m span in the example, the specified phase weight and tension give
16.842 m of sag. The lowest center of the level hexagon is 0.381 sin(60°) m below
the bundle center. Subtracting the 0.0135 m wire radius gives 15.500 m of clearance.
The design sheet uses the full bundle radius as its vertical allowance and reports 15.46 m.
