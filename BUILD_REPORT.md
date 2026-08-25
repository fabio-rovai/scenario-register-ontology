# Build report

Built 25 August 2026. Everything below is either a measured number or a stated
absence. Nothing here is estimated.

## What was fetched

| Register | Publisher | Coverage | Rows | Licence |
|---|---|---|---|---|
| STATS19 | UK Department for Transport | last 5 years | 513,801 collisions, 937,265 vehicles, 652,821 casualties | Open Government Licence v3.0 |
| BAAC | France, Ministere de l'Interieur | 2024 | 54,402 collisions, 70,249 locations, 92,677 vehicles, 125,188 users | Licence Ouverte |
| Geolocated collisions | Belgium, Statbel | 2017 to 2024 | 289,532 collisions | Open data |

Licences were read from the publisher, not from a vendor summary. The UK licence
was confirmed from the data.gov.uk CKAN record (`license_id: uk-ogl`). The French
licence was confirmed from the data.gouv.fr dataset API (`fr-lo`).

## What could not be obtained, and why

- **ASAM OpenSCENARIO is a paid standard.** No standard text is quoted or
  republished anywhere in this repository. Where scenario formalisms are
  referenced, the reference is to the open instance repositories that the
  challenge itself names, and to public interface identifiers, which are facts
  rather than expression.
- **`DeSinister/CycleCrash` carries no licence file at all**, so it is
  all-rights-reserved by default and cannot be redistributed or built upon. It is
  recorded here and not used.
- **French `surf` and Belgian `CD_ROAD_CONDITION` surface fields are harvested but
  not yet mapped.** This matters, see the correction below.

## Corrections to earlier states of this build

These are stated rather than silently fixed, because a correction that disappears
is indistinguishable from a result that was always right.

1. **`matchKind` was attached to the wrong node.** In the first emitter the match
   grade hung off the national code, so a UK weather code projecting onto both
   precipitation and wind produced two conflicting `matchKind` triples on one
   subject. It was caught because our own engine reported 580 statements where
   rdflib reported 572 triples. The mapping is now reified as
   `scen:MappingAssertion`, one node per code, axis, concept and grade.
2. **The model asserted false inexpressibility.** Because only the UK surface
   field was mapped, the graph claimed that France cannot express wet road
   surfaces. France can. The claim was an artefact of our mapping coverage, not a
   property of the French scheme. `scen:assessmentStatus` now carries three
   answers, `expressible`, `inexpressible` and `notAssessed`, and a boolean
   verdict is emitted only where the axis was actually assessed. Absence of
   evidence is no longer recorded as evidence of absence.

## Findings

### 1. The twilight gap

Two of three registers treat twilight as a first-class lighting condition. The
third cannot express it at all.

| Register | Twilight category | Collisions | Share |
|---|---|---|---|
| France BAAC | `lum=2`, Crepuscule ou aube | 3,599 (2024) | 6.62% |
| Belgium Statbel | `CD_LIGHT_CONDITION=2`, Aube, crepuscule | 13,688 (2017-2024) | 4.73% |
| UK STATS19 | none | not representable | not applicable |

STATS19 offers daylight and four darkness variants. There is no dawn or dusk
code. A cross-border scenario catalogue built by mapping codes flatly will report
zero UK twilight scenarios, and a coverage analysis will read that as a gap in UK
evidence. It is a property of the coding scheme, not of British roads.

### 2. The glare gap

France records `atm=7`, Temps eblouissant, on 817 collisions in 2024, which is
1.50%. Neither the UK nor the Belgian scheme has any glare category. Sun glare is
a named failure mode for camera-based perception, so one of three European
registers can supply evidence for it and the other two are structurally blind to
it. France also records overcast conditions (`atm=8`, 2,374 collisions) with no
equivalent in either other scheme.

### 3. Negative evidence is unavailable almost everywhere

No register can state that glare was absent, and none can state that visibility
was unobscured. `NoGlare` is inexpressible in all three schemes and `NoObscurant`
in all three. A record without a glare code cannot be distinguished from a record
where glare was assessed and found absent. Any downstream model that treats
missing as negative will be wrong in an unknown direction.

### 4. Three incompatible structures for one dimension

The UK pre-crosses precipitation with wind into single enumerated codes such as
"Raining + high winds". Belgium uses set-valued composite codes in a field typed
as a code, for example `2/3` for rain with fog. France is flat and single-valued
but carries glare and overcast categories that neither other scheme has. No flat
code-to-code mapping between these schemes can be correct, which is why the model
projects each scheme onto orthogonal axes rather than onto each other.

### 5. Within-country drift, before any border is crossed

The 2025 STATS19 data guide describes 111 field definitions, of which 74 carry an
enumerated code list, totalling 1,779 codes. A second sheet remaps 102 codes
across 13 fields between the 2011 and 2024 formats, including `weather_conditions`
(8 codes), `vehicle_manoeuvre` (20), `junction_detail` (10) and
`vehicle_location_restricted_lane` (12). Pooling STATS19 across that boundary
without applying the map merges incompatible semantics under one label.

### 6. The reference catalogue is blinder than the registers

Component 3 needs something to match against. We ingested the two openly licensed
reference catalogues the challenge itself names: `vectorgrp/OSC-NCAP-scenarios`
under MPL-2.0, which implements Euro NCAP protocol scenarios in OpenSCENARIO XML,
and `ika-rwth-aachen/alks-scenarios` under MIT, which implements UN/ECE R157 ALKS
scenarios as a generator rather than as instance documents. No ASAM standard text
is reproduced; we read instance documents and public parameter names.

| Measure | Value |
|---|---|
| Euro NCAP scenario files | 132 |
| Distinct `Scenario_ID` | 19, across three protocols |
| Declared lighting environments | 2, `Sunny` and `Night` |
| Ambient-light conditions the three registers distinguish | 6 |
| Ambient-light conditions the reference catalogue represents | 2 |
| Files that bind `LightingConditions` | 3 of 132 |
| UN/ECE R157 scenario generators | 3, cut-in, cut-out and deceleration |

Twilight is absent from the reference catalogue as well as from STATS19, so a
twilight scenario cannot be tested and could not be found if it were. The state of
street lighting, which all three registers record and which materially changes a
night-time pedestrian scenario, collapses into a single `Night`.

### 7. Three-colour coverage, computed

Over the ambient-light axis, six conditions across three registers gives eighteen
coverage cells: **15 covered, 0 uncovered, 3 notAssessable**. The three
not-assessable cells are UK twilight, and the lighting-unknown condition in the
French and Belgian schemes. A conventional two-colour report would print those
three as gaps in the evidence. They are not gaps. They are conditions the coding
schemes cannot express, and the distinction is the difference between a research
question and a false safety finding.

### Hypothesis that died, twice

**First.** We predicted the Belgian composite codes would badly fragment scenario
clustering. They do not. Only 510 rows carry a composite code, which is 0.18% of
the Belgian data, and the plain rain code accounts for 98.4% of all rain rows.
The composite structure remains a genuine correctness defect, because a
code-typed field carrying set expressions breaks grouping and any code-to-code
map, but it is not a coverage problem and is not reported as one.

**Second, and more instructive.** We flagged the Euro NCAP `Night` environment as
carrying a copy-paste defect, because it declares a sun elevation of roughly 66
degrees together with an illuminance of 0.1 lux, which is impossible for the Sun.
Reading the raw file rather than the parsed values corrected us: the comment says
`using sun to represent the moon with maximum elevation in Germany`. OpenSCENARIO
has no lunar element, so repurposing `Sun` is the only mechanism available, and
the authors documented it. The reading was wrong and the correction stands here.

What survives is smaller and better. Every machine-readable value in that element
says bright daylight, and the one thing that says otherwise is an XML comment,
which no parser reads. Our own alignment initially placed `Night` scenarios
against daytime collisions for exactly that reason. The graph now records the
condition explicitly on `scen:refenv-Night`, and a report is drafted for the
maintainers at `docs/defect-reports/02`.

## Defect found in a source register

The data.gov.uk record for UK Road Safety Data, dataset
`cb7ae6f0-4be6-4935-9277-47e5ce24a11f`, links its data guide at
`dft-road-casualty-statistics-road-safety-open-dataset-data-guide-2024.xlsx`,
which returns 404. The live file is the 2025 edition. The national open data
catalogue points at a dead link for the only document that defines the code lists
for the entire dataset. Not yet reported to the publisher.

A related trap: `data.dft.gov.uk` returns a one byte body to HEAD requests and to
some plain GETs, so a missing file can look like a successful empty download. Send
a User-Agent header and check the transferred size.

## Verification

Three independent paths, all run on every build.

| Path | Result |
|---|---|
| pyshacl, three shape layers, RDFS inference | all three layers conform |
| Open Ontologies engine v1.2.0, validate and lint | valid, 0 lint issues on all three files |
| Dual computation, source CSV against SPARQL | 9 of 9 headline numbers agree |

Statement counts from the two engines now match exactly on all three files, at
179, 886 and 1,195. The earlier mismatch was a real defect and is described in the
corrections section.

A known-answer regression is asserted on every run: twilight must be
inexpressible in the UK scheme and expressible in both others. The build fails if
that inverts.

## Scope limits

- The condition axes are mapped for lighting and weather in all three registers,
  and for road surface in the UK only. Surface mapping for France and Belgium is
  harvested but not modelled, so surface conclusions apply to the UK alone.
- The evidence graph carries aggregate assertions, one node per scheme, field and
  code, over the full population. It does not yet carry per-collision assertions.
- Belgian data covers 2017 to 2024, French data covers 2024, UK data covers the
  last five years. Shares are within-register and are not compared across
  differing periods.
