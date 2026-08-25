# Scenario Register Ontology

A provenance-carrying model of national road collision registers and their
projection onto a common condition taxonomy, built for scenario-based validation
of automated driving.

The problem it addresses is narrow and measurable. National accident registers do
not encode the same world. They disagree about which conditions exist, they cross
different axes together, and they change their own codes over time. Harmonising
them by mapping code to code produces a catalogue that validates cleanly and is
wrong, because every row parses and every code is a member of some valid list.

## The finding in one table

| Register | Can it record twilight? | Can it record sun glare? |
|---|---|---|
| France, BAAC | yes, 3,599 collisions in 2024, 6.62% | yes, 817 collisions in 2024, 1.50% |
| Belgium, Statbel | yes, 13,688 collisions 2017-2024, 4.73% | no |
| UK, STATS19 | no | no |

Twilight is where low sun glare and pedestrian conspicuity failures live. Two
European registers measure it. One cannot represent it. Build a cross-border
scenario catalogue naively and coverage analysis will report that the UK has no
twilight scenarios, which is a fact about a coding scheme rather than about
British roads.

## Coverage in three colours

Component 3 matches the harmonised evidence against the openly licensed reference
catalogues, Euro NCAP scenarios under MPL-2.0 and UN/ECE R157 ALKS under MIT.
Coverage is reported in three colours rather than two.

| Colour | Meaning | Cells |
|---|---|---|
| covered | the register expresses the condition and holds records | 15 |
| uncovered | the register expresses the condition and holds none | 0 |
| notAssessable | the register cannot express the condition at all | 3 |

Every existing method folds the third colour into the second, which turns a
coding-scheme limitation into a reported gap in road safety evidence.

The reference catalogue is itself narrower than the registers. It declares two
lighting environments, `Sunny` and `Night`, covering two of the six ambient-light
conditions the three registers distinguish, and only 3 of its 132 scenario files
bind a lighting parameter at all.

## Design

A code is never a property of a collision. It is a dated claim by a named
register under a named scheme version. That reification is what lets the model
hold disagreement rather than average it away.

- `scen:ConditionAssertion` records that a register asserted a native code on a
  dimension, under a scheme version, on a date.
- `scen:MappingAssertion` records that a native code projects onto a common
  concept, graded `close`, `broad` or `narrow`. Never `exact`, because no two
  national schemes carve these axes identically, and a SHACL shape rejects any
  `skos:exactMatch` that appears.
- `scen:ExpressibilityAssertion` records whether a scheme can express a concept at
  all. It carries three answers, `expressible`, `inexpressible` and `notAssessed`.
  A validator with only two answers asserts that France cannot record wet roads
  when the truth is that we did not map that field. Absence of evidence is not
  evidence of absence.

Assertion identity includes the observation date. Without it, distinct dated
claims collapse onto one node and the register's history disappears.

## Verify it yourself

```
bash data/fetch_reference.sh   # clone the openly licensed reference catalogues
python3 build.py               # census, then emit ontology, schemes, evidence, shapes
python3 reference.py           # ingest reference catalogues, compute three-colour coverage
python3 verify.py              # dual computation, exits non-zero on any disagreement
```

Every headline number is computed twice, once set-based from the source CSVs and
once by SPARQL over the emitted graph. The build fails if the two disagree. A
known-answer regression asserts that twilight is inexpressible in the UK scheme
and expressible in both others.

Validation runs through pyshacl across three shape layers and through the Open
Ontologies engine. Both agree, and the lint is clean.

## Data

Nothing licensed is redistributed here. The pipeline fetches from the publishers:
UK STATS19 under the Open Government Licence v3.0, French BAAC under Licence
Ouverte, Belgian Statbel open data. No ASAM standard text is reproduced anywhere,
because ASAM standards are paid products.

`BUILD_REPORT.md` records what was fetched, what could not be obtained, which of
our own predictions died, and the two defects that our verification caught in this
repository's own output.

## Licence

Code MIT. Ontology and documentation CC BY 4.0.

## Contact

Built by Fabio Rovai at The Tesseract Academy. If you maintain a national
collision register, a scenario catalogue or a validation pipeline and want the
harmonisation defects in your own data enumerated, write to
fabio@thetesseractacademy.com.
