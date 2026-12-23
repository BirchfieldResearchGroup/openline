# Parameters

```{openline:api} openline.electrical
:order: impedance admittance parameters wires propagation propagation_sweep internal_impedance resistance gmr resistivity temperature_coefficient
```

The quasi-TEM earth model can give negative shunt loss at high frequencies.
In the bundled-line case in `tests/openline/test_propagation.py`, the terminal
admittance fails the passivity check at 28.5 MHz for 10 m and 50 m lines.
Verify passivity over the range used for a transient study.

## Results

```{openline:api} openline.electrical.matrices
```

```{openline:api} openline.electrical.results
:order: Parameters Sequence
```

```{openline:api} openline.electrical.waves
:order: Propagation PropagationMode PropagationSweep
```

## Matching

```{openline:api} openline.matching
:order: matches Candidates Match
```
