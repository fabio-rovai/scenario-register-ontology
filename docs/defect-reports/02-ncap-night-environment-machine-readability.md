# Issue 2: the Night environment's meaning lives in a comment, not in the data

Target: `vectorgrp/OSC-NCAP-scenarios` (MPL-2.0)
Status: **drafted, not yet filed.**
Raised by: Fabio Rovai, The Tesseract Academy, fabio@thetesseractacademy.com
Observed: 25 August 2026, at commit `15365d1`.

## What we first thought, and why it was wrong

We flagged `Catalogs/Environments/Environments.xosc` as carrying a copy-paste
defect, because the `Night` environment declares a sun elevation of roughly
66 degrees together with an illuminance of 0.1 lux, which is physically
impossible for the Sun.

Reading the file rather than the parsed values corrected us. The comment says
`using sun to represent the moon with maximum elevation in Germany`. The
elevation is deliberate, OpenSCENARIO has no lunar element, and repurposing
`Sun` is the only mechanism the schema offers. This is a reasonable workaround
that the authors documented. We record the mistaken reading here rather than
deleting it, because the reason we made it is the substance of the issue.

## The actual issue

```xml
<Environment name="Night">
  <Weather fractionalCloudCover="zeroOktas">
    <Sun elevation="${66*pi/180}" azimuth="${178*pi/180}" illuminance="0.1" />
  </Weather><!--using sun to represent the moon with maximum elevation in Germany-->
</Environment>
```

Every machine-readable value in that element says bright, high daylight sun. The
one thing that says otherwise is an XML comment, and no parser reads comments.
A consumer that derives solar geometry from this catalogue, for example to
compute glare incidence, to classify a scenario as day or night, or to align it
against accident evidence, will read a sun 66 degrees above the horizon and
conclude noon.

This matters specifically for scenario-to-evidence matching. We are aligning
these scenarios against national collision registers, where lighting is recorded
explicitly, and the automated alignment initially placed `Night` scenarios
against daytime collisions for exactly this reason.

## Suggested fix, in decreasing order of preference


1. Set a negative sun elevation for `Night`, which is both physically correct and
   consistent with the 0.1 lux illuminance, and record the lunar illumination in
   a `Property` so the intent survives parsing.
2. Add a `<Properties><Property name="lightSource" value="moon"/></Properties>`
   block to the environment so the convention is machine-readable while leaving
   the current geometry untouched.
3. If neither is desirable, note the convention in the repository README as well
   as the inline comment, so consumers meet it before they parse.

## A related observation, offered rather than requested

Two lighting environments are declared, `Sunny` and `Night`. Between them they
represent two of the six ambient-light conditions that the UK, French and Belgian
national collision registers distinguish. Twilight is absent, and the state of
street lighting, which all three registers record and which materially changes a
night-time pedestrian scenario, is collapsed into a single `Night`.

We also observe that the `LightingConditions` parameter is declared in 3 of the
132 scenario files in the repository, so lighting is unbound for the large
majority of them.

Neither point is a defect in this repository. Both are consequences of the
protocols themselves, and we mention them only because they set the ceiling on
what any coverage analysis against this catalogue can currently claim about
lighting.

## Context

Full working: https://github.com/fabio-rovai/scenario-register-ontology. The
alignment and the three-colour coverage report are reproducible with
`python3 reference.py` and `python3 verify.py`. We would be glad to contribute a
patch for whichever approach the maintainers prefer.
