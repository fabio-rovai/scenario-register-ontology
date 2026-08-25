"""Component 3: ingest the openly licensed reference validation catalogue and
compute three-colour coverage against the harmonised register evidence.

Sources, both openly licensed and both named by the challenge itself:
  vectorgrp/OSC-NCAP-scenarios      MPL-2.0, Euro NCAP protocol scenarios in
                                    OpenSCENARIO XML
  ika-rwth-aachen/alks-scenarios    MIT, UN/ECE R157 ALKS scenarios as a Python
                                    generator rather than .xosc instances

No ASAM standard text is reproduced. We read instance documents and public
parameter names, which are facts rather than expression.

The output that matters is coverage in THREE colours, not two:
  covered        the register expresses the condition and holds records
  uncovered      the register expresses the condition and holds none
  notAssessable  the register cannot express the condition at all

Every existing coverage method collapses the third into the second, which is how
a coding-scheme artefact becomes a false safety finding.
"""

import collections
import glob
import json
import os
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "data", "ref")
OBS_DATE = "2026-08-25"
NS = "https://gov.tesseract.academy/def/scenario#"
SCHEME_NS = "https://gov.tesseract.academy/def/scenario/scheme#"

PREFIXES = f"""@prefix scen: <{NS}> .
@prefix scheme: <{SCHEME_NS}> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix owl:  <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
"""

# Ambient-light concepts a reference environment can stand for. Derived from the
# catalogue's own declared illuminance, not from its name.
#   Sunny  100000 lx  -> Daylight
#   Night      0.1 lx -> darkness. The catalogue encodes night by repurposing the
#              Sun element as the Moon, and says so in an XML comment. A parser
#              reads elevation +66 degrees, which is high sun. See the note below.
ENV_TO_CONCEPT = {
    "Sunny": "Daylight",
    "Night": "DarknessNoStreetlights",
}


def esc(s):
    return str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def scan_ncap():
    """Return (scenarios, environments, stats) from the Euro NCAP repository."""
    root = os.path.join(REF, "ncap", "OpenSCENARIO", "NCAP")
    scenarios = {}
    n_files = 0
    lighting = collections.Counter()
    for f in glob.glob(os.path.join(root, "**", "*.xosc"), recursive=True):
        if os.sep + "Catalogs" + os.sep in f:
            continue
        try:
            r = ET.parse(f).getroot()
        except ET.ParseError:
            continue
        n_files += 1
        params = {d.get("name"): d.get("value") for d in r.iter("ParameterDeclaration")}
        sid = params.get("Scenario_ID")
        lighting[params.get("LightingConditions")] += 1
        if not sid:
            continue
        protocol = os.path.relpath(f, root).split(os.sep)[0]
        s = scenarios.setdefault(sid, {"protocol": protocol, "files": 0,
                                       "lighting": set(), "desc": ""})
        s["files"] += 1
        if params.get("LightingConditions"):
            s["lighting"].add(params["LightingConditions"])
        hdr = r.find("FileHeader")
        if hdr is not None and hdr.get("description") and not s["desc"]:
            s["desc"] = hdr.get("description")

    environments = {}
    for f in glob.glob(os.path.join(root, "Catalogs", "Environments", "*.xosc")):
        r = ET.parse(f).getroot()
        for env in r.iter("Environment"):
            sun = next(env.iter("Sun"), None)
            wx = next(env.iter("Weather"), None)
            environments[env.get("name")] = {
                "illuminance": sun.get("illuminance") if sun is not None else None,
                "elevation": sun.get("elevation") if sun is not None else None,
                "cloud": wx.get("fractionalCloudCover") if wx is not None else None,
            }
    stats = {"files": n_files, "distinct_scenarios": len(scenarios),
             "lighting_declared": sum(v for k, v in lighting.items() if k),
             "lighting_absent": lighting.get(None, 0)}
    return scenarios, environments, stats


def scan_alks():
    """UN/ECE R157 ALKS. Published as a generator, not as .xosc instances."""
    root = os.path.join(REF, "alks")
    gens = sorted(os.path.basename(p).replace("_scenario_generator.py", "")
                  for p in glob.glob(os.path.join(root, "alks_scenarios",
                                                  "*_scenario_generator.py")))
    return gens


def emit(scenarios, environments, alks, stats, census):
    L = [PREFIXES]
    L.append('scen:EuroNCAP a scen:ReferenceCatalogue ; rdfs:label "Euro NCAP protocol '
             'scenarios, OpenSCENARIO implementation by Vector Informatik" ; '
             'scen:sourceRepository "github.com/vectorgrp/OSC-NCAP-scenarios" ; '
             'scen:licence "MPL-2.0" .')
    L.append('scen:UNECE_R157 a scen:ReferenceCatalogue ; rdfs:label "UN/ECE R157 ALKS '
             'scenarios, generator implementation by ika RWTH Aachen" ; '
             'scen:sourceRepository "github.com/ika-rwth-aachen/alks-scenarios" ; '
             'scen:licence "MIT" .')

    for sid, s in sorted(scenarios.items()):
        node = f'scen:refscenario-{sid.replace("_", "-")}'
        L.append(f'{node} a scen:ReferenceScenario ; '
                 f'rdfs:label "{esc(sid)}" ; '
                 f'scen:inCatalogue scen:EuroNCAP ; '
                 f'scen:protocol "{esc(s["protocol"])}" ; '
                 f'scen:variantCount {s["files"]} ; '
                 f'scen:observationDate "{OBS_DATE}"^^xsd:date'
                 + (f' ; rdfs:comment "{esc(s["desc"])}"' if s["desc"] else "")
                 + " .")
    for g in alks:
        node = f'scen:refscenario-r157-{g}'
        L.append(f'{node} a scen:ReferenceScenario ; rdfs:label "R157 {esc(g)}" ; '
                 f'scen:inCatalogue scen:UNECE_R157 ; '
                 f'scen:observationDate "{OBS_DATE}"^^xsd:date .')

    for name, e in sorted(environments.items()):
        node = f'scen:refenv-{name}'
        L.append(f'{node} a scen:ReferenceEnvironment ; rdfs:label "{esc(name)}" ; '
                 f'scen:inCatalogue scen:EuroNCAP ; '
                 f'scen:illuminanceLux "{esc(e["illuminance"])}" ; '
                 f'scen:sunElevationExpression "{esc(e["elevation"])}" ; '
                 f'scen:fractionalCloudCover "{esc(e["cloud"])}" ; '
                 f'scen:standsForConcept scen:{ENV_TO_CONCEPT[name]} ; '
                 f'scen:observationDate "{OBS_DATE}"^^xsd:date .')
    # The Night environment carries its meaning in an XML comment, not in data.
    L.append('scen:refenv-Night scen:encodesMoonAsSun true ; scen:machineReadableWarning '
             '"Declared sun elevation is positive and high while illuminance is 0.1 lux. '
             'The catalogue repurposes the Sun element to represent the Moon because '
             'OpenSCENARIO has no lunar element, and states this only in an XML comment. '
             'Any consumer deriving solar geometry from this file reads high daylight sun." .')

    # ---- three-colour coverage over the ambient-light axis -------------------
    ref_light = {ENV_TO_CONCEPT[n] for n in environments}
    all_light = ["Daylight", "Twilight", "DarknessStreetlightsLit",
                 "DarknessStreetlightsUnlit", "DarknessNoStreetlights",
                 "DarknessLightingUnknown"]
    LIGHT_FIELD = {"stats19-2024": "light_conditions", "baac-2024": "lum",
                   "statbel-2017": "CD_LIGHT_CONDITION"}
    from build import SCHEMES
    tally = collections.Counter()
    for concept in all_light:
        for sid, meta in SCHEMES.items():
            field = LIGHT_FIELD[sid]
            mapping = meta["fields"][field][1]
            codes = [c for c, tgts in mapping.items()
                     if any(t[1] == concept for t in tgts)]
            counts = census[sid]["fields"][field]
            n = sum(int(counts.get(c, 0)) for c in codes)
            if not codes:
                status, reason = "notAssessable", (
                    f"Scheme {sid} has no code for this condition, so absence of "
                    f"evidence here is not evidence of absence.")
            elif n == 0:
                status, reason = "uncovered", "Scheme can express it; no records found."
            else:
                status, reason = "covered", ""
            tally[status] += 1
            node = (f'scen:coverage-{sid}-{concept}-AmbientLight-{OBS_DATE}')
            line = (f'{node} a scen:CoverageObservation ; '
                    f'scen:concernsScheme scheme:{sid} ; '
                    f'scen:concernsConcept scen:{concept} ; '
                    f'scen:aboutDimension scen:AmbientLight ; '
                    f'scen:coverageStatus "{status}" ; '
                    f'scen:recordCount {n} ; '
                    f'scen:representedInReference {"true" if concept in ref_light else "false"} ; '
                    f'scen:observationDate "{OBS_DATE}"^^xsd:date')
            if reason:
                line += f' ; scen:coverageReason "{esc(reason)}"'
            L.append(line + " .")
    return "\n".join(L) + "\n", tally, ref_light, all_light, stats


def main():
    if not os.path.isdir(os.path.join(REF, "ncap")):
        print("reference repositories absent; keeping the committed reference.ttl.")
        print("  clone them with:  bash data/fetch_reference.sh")
        return
    census = json.load(open(os.path.join(HERE, "data", "census.json")))
    scenarios, environments, stats = scan_ncap()
    alks = scan_alks()
    ttl, tally, ref_light, all_light, stats = emit(scenarios, environments, alks,
                                                   stats, census)
    out = os.path.join(HERE, "ontology", "reference.ttl")
    open(out, "w").write(ttl)
    print(f"Euro NCAP: {stats['files']} scenario files, "
          f"{stats['distinct_scenarios']} distinct Scenario_ID, "
          f"{len(environments)} environments {sorted(environments)}")
    print(f"  LightingConditions declared in {stats['lighting_declared']} files, "
          f"absent in {stats['lighting_absent']}")
    print(f"UN/ECE R157: {len(alks)} scenario generators {alks}")
    missing = [c for c in all_light if c not in ref_light]
    print(f"\nReference catalogue represents {len(ref_light)} of {len(all_light)} "
          f"ambient-light conditions.")
    print(f"  NOT represented: {', '.join(missing)}")
    print(f"\nThree-colour coverage over ambient light, "
          f"{len(all_light)} conditions x 3 registers = {sum(tally.values())} cells:")
    for k in ("covered", "uncovered", "notAssessable"):
        print(f"  {k:14s} {tally[k]}")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
