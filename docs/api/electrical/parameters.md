# Parameters

```{openline:api} openline.electrical
:order: impedance admittance parameters wires propagation propagation_sweep internal_impedance resistance gmr resistivity temperature_coefficient
```

The quasi-TEM earth model can give negative shunt loss at high frequencies.
OpenLine removes negative eigenvalues of the reduced phase conductance
at each frequency, leaving susceptance unchanged. Subtract
`electrical.shunt.correction(line, temperature, frequency)` from the
admittance in S/m to inspect the original Wise result. A large correction
calls for reviewing the frequency range. Check broadband passivity and
causality separately before transient use.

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
