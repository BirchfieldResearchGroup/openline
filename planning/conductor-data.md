# Conductor data backlog

Internal; not published. Of 1,932 conductors, openline calculates mass and impedance for all
and rated strength for 1,931. Values no document at hand gives are educated guesses, each with
its basis beside it in the code; a document that gives one replaces it.

## Documents to buy or borrow

Each replaces educated guesses.

| Document | Gives | Guessed for |
|---|---|--:|
| ASTM B779 (full) | Lay past 7.1; rating factors | 235 |
| ASTM B778 (full) | Rating factors | 90 |
| CAN/CSA C60889, C60888 | Wire strengths | 191 |
| CSA C49 | Lay, rating; whether Midal's C49 are C61089's | 86 |
| ASTM B232 (current) | Lay and rating of 3/4 | 6 |
| ASTM B227 (current) | Copper-clad wire at 0.0808 in | 6 |

## Not modeled

- Nasturtium/TW's equivalent wire, 0.21004 in, falls between B230's printed bands.
- Steel permeability with field and stress: steel takes its small-signal value, measured by
  temperature (Meyberg et al., 2021).

## To check

- B231 table 1, Cockscomb: 16.4 klbf, Magnolia's; its wires give 15.4.
- Metric rated strengths off their wires': B232 tables 2 and 4 (to 1.9% above), B524-99 table 2
  (to 6% below). Midal's AAC strengths run 1.4% below B231's rating.
- B856-03's Bunting and Squab strengths, 2 to 4% off their wires', which B856-22 corrects.
- Southwire's 30HS and 30EHS masses run 4.8% above B227's 8.15 g/cm3.
- Prysmian's GMRs run above openline's, to 2.5%; its 91- and 127-wire A1 to 4.1%, its 30/7
  ACSR/AW to 3.3%.
- CME's AC resistances of its largest ACSS/TW run up to 4.2% above openline's (Santee).
