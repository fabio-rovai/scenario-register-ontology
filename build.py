"""Scenario Register Ontology (SRO-AD) builder.

Emits, from the harvested UK/FR/BE registers:
  ontology/scenario.ttl        OWL 2 core
  ontology/schemes.ttl         SKOS registry, one ConceptScheme per national coded field
  ontology/evidence.ttl        aggregate ConditionAssertions + ExpressibilityAssertions
  shapes/layer1_structural.ttl
  shapes/layer2_scheme.ttl
  shapes/layer3_crosssource.ttl

Design notes that are load-bearing:
  - A code is never a property of a collision. It is a dated claim by a named
    register under a named scheme VERSION (scen:ConditionAssertion).
  - Assertion identity includes the scheme version and the observation date, or
    distinct dated claims collapse onto one node.
  - Inexpressibility is data, not a footnote: scen:ExpressibilityAssertion records
    that a scheme cannot express a concept, which is what makes the twilight and
    glare gaps queryable instead of anecdotal.
  - Mappings are graded skos:closeMatch / broadMatch / narrowMatch. Never
    exactMatch: no two national schemes carve these axes identically.
"""

import csv
import json
import os
import collections

csv.field_size_limit(10_000_000)

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OBS_DATE = "2026-08-25"

NS = "https://gov.tesseract.academy/def/scenario#"
SCHEME_NS = "https://gov.tesseract.academy/def/scenario/scheme#"

PREFIXES = f"""@prefix scen: <{NS}> .
@prefix scheme: <{SCHEME_NS}> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix owl:  <http://www.w3.org/2002/07/owl#> .
@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
@prefix sh:   <http://www.w3.org/ns/shacl#> .
@prefix dct:  <http://purl.org/dc/terms/> .
"""

# ---------------------------------------------------------------- common axes
# The shared taxonomy. Deliberately orthogonal, because the national schemes
# disagree about which axes exist and which are crossed together.
AXES = {
    "AmbientLight": ["Daylight", "Twilight", "DarknessStreetlightsLit",
                     "DarknessStreetlightsUnlit", "DarknessNoStreetlights",
                     "DarknessLightingUnknown"],
    "Precipitation": ["NoPrecipitation", "Rain", "Snow", "Hail"],
    "Wind": ["CalmOrModerateWind", "HighWind"],
    "VisibilityObscurant": ["NoObscurant", "FogOrMist", "SmokeOrOther"],
    "Glare": ["NoGlare", "DazzlingLight"],
    "CloudCover": ["CloudCoverNotRecorded", "Overcast"],
    "SurfaceState": ["Dry", "WetOrDamp", "SnowOnSurface", "FrostOrIce", "Flood"],
    "SurfaceContaminant": ["NoContaminant", "OilOrDiesel", "Mud",
                           "LooseDebris", "SurfaceClean"],
}

# --------------------------------------------------- national scheme mappings
# (native code -> [(axis, concept, matchKind)]). A single native code may project
# onto SEVERAL axes: that is the whole point, the UK crosses precipitation with
# wind, Belgium crosses conditions with a slash, France crosses nothing.
# matchKind: close | broad | narrow.  Absent from a scheme => inexpressible.

UK_LIGHT = {
    "1": [("AmbientLight", "Daylight", "close")],
    "4": [("AmbientLight", "DarknessStreetlightsLit", "close")],
    "5": [("AmbientLight", "DarknessStreetlightsUnlit", "close")],
    "6": [("AmbientLight", "DarknessNoStreetlights", "close")],
    "7": [("AmbientLight", "DarknessLightingUnknown", "close")],
}
UK_WEATHER = {
    "1": [("Precipitation", "NoPrecipitation", "close"), ("Wind", "CalmOrModerateWind", "close")],
    "2": [("Precipitation", "Rain", "close"), ("Wind", "CalmOrModerateWind", "close")],
    "3": [("Precipitation", "Snow", "close"), ("Wind", "CalmOrModerateWind", "close")],
    "4": [("Precipitation", "NoPrecipitation", "close"), ("Wind", "HighWind", "close")],
    "5": [("Precipitation", "Rain", "close"), ("Wind", "HighWind", "close")],
    "6": [("Precipitation", "Snow", "close"), ("Wind", "HighWind", "close")],
    "7": [("VisibilityObscurant", "FogOrMist", "close")],
    "8": [("VisibilityObscurant", "SmokeOrOther", "broad")],
}
UK_SURFACE = {
    "1": [("SurfaceState", "Dry", "close")],
    "2": [("SurfaceState", "WetOrDamp", "close")],
    "3": [("SurfaceState", "SnowOnSurface", "close")],
    "4": [("SurfaceState", "FrostOrIce", "close")],
    "5": [("SurfaceState", "Flood", "close")],
    "6": [("SurfaceContaminant", "OilOrDiesel", "close")],
    "7": [("SurfaceContaminant", "Mud", "close")],
}
FR_LUM = {
    "1": [("AmbientLight", "Daylight", "close")],
    "2": [("AmbientLight", "Twilight", "close")],
    "3": [("AmbientLight", "DarknessNoStreetlights", "close")],
    "4": [("AmbientLight", "DarknessStreetlightsUnlit", "close")],
    "5": [("AmbientLight", "DarknessStreetlightsLit", "close")],
}
FR_ATM = {
    "1": [("Precipitation", "NoPrecipitation", "close")],
    "2": [("Precipitation", "Rain", "narrow")],   # pluie legere
    "3": [("Precipitation", "Rain", "narrow")],   # pluie forte
    "4": [("Precipitation", "Snow", "broad"), ("Precipitation", "Hail", "broad")],
    "5": [("VisibilityObscurant", "FogOrMist", "broad"),
          ("VisibilityObscurant", "SmokeOrOther", "broad")],
    "6": [("Wind", "HighWind", "close")],
    "7": [("Glare", "DazzlingLight", "close")],
    "8": [("CloudCover", "Overcast", "close")],
}
BE_LIGHT = {
    "1": [("AmbientLight", "Daylight", "close")],
    "2": [("AmbientLight", "Twilight", "close")],
    "3": [("AmbientLight", "DarknessStreetlightsLit", "close")],
    "4": [("AmbientLight", "DarknessNoStreetlights", "close")],
    "5": [("AmbientLight", "DarknessStreetlightsUnlit", "close")],
}
BE_WEATHER_ATOM = {
    "1": [("Precipitation", "NoPrecipitation", "close")],
    "2": [("Precipitation", "Rain", "close")],
    "3": [("VisibilityObscurant", "FogOrMist", "close")],
    "4": [("Wind", "HighWind", "close")],
    "5": [("Precipitation", "Snow", "close")],
    "6": [("Precipitation", "Hail", "close")],
    "7": [("VisibilityObscurant", "SmokeOrOther", "close")],
}

SCHEMES = {
    "stats19-2024": dict(
        register="GB-DfT", country="GB", version="2024",
        fields={"light_conditions": ("AmbientLight", UK_LIGHT),
                "weather_conditions": ("Weather", UK_WEATHER),
                "road_surface_conditions": ("Surface", UK_SURFACE)}),
    "baac-2024": dict(
        register="FR-MI", country="FR", version="2024",
        fields={"lum": ("AmbientLight", FR_LUM), "atm": ("Weather", FR_ATM)}),
    "statbel-2017": dict(
        register="BE-Statbel", country="BE", version="2017",
        fields={"CD_LIGHT_CONDITION": ("AmbientLight", BE_LIGHT),
                "CD_WEATHER": ("Weather", BE_WEATHER_ATOM)}),
}

MISSING_CODES = {"-1", "9", "99", ""}   # not-recorded sentinels, never mapped


def safe_code(c):
    return (str(c).replace("/", "_") or "EMPTY")


def esc(s):
    return str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


# ------------------------------------------------------------------ census
def census():
    """Full-population counts. No sampling: every row of every register."""
    out = {}
    uk = collections.defaultdict(collections.Counter)
    n_uk = 0
    with open(os.path.join(DATA, "dft-road-casualty-statistics-collision-last-5-years.csv"),
              encoding="utf-8", errors="replace") as fh:
        for row in csv.DictReader(fh):
            n_uk += 1
            for f in ("light_conditions", "weather_conditions", "road_surface_conditions"):
                uk[f][row[f].strip()] += 1
    out["stats19-2024"] = {"n": n_uk, "fields": {k: dict(v) for k, v in uk.items()}}

    fr = collections.defaultdict(collections.Counter)
    n_fr = 0
    with open(os.path.join(DATA, "FR_Caract_2024.csv"), encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter=";"):
            n_fr += 1
            for f in ("lum", "atm"):
                fr[f][row[f].strip()] += 1
    out["baac-2024"] = {"n": n_fr, "fields": {k: dict(v) for k, v in fr.items()}}

    be = collections.defaultdict(collections.Counter)
    be_lab = {}
    n_be = 0
    with open(os.path.join(DATA, "OPENDATA_MAP_2017-2024.txt"), encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh, delimiter="|"):
            n_be += 1
            for f, lf in (("CD_LIGHT_CONDITION", "TX_LIGHT_CONDITION_FR"),
                          ("CD_WEATHER", "TX_WEATHER_FR")):
                c = row[f].strip()
                be[f][c] += 1
                be_lab.setdefault((f, c), row[lf].strip())
    out["statbel-2017"] = {"n": n_be, "fields": {k: dict(v) for k, v in be.items()},
                           "labels": {f"{f}|{c}": l for (f, c), l in be_lab.items()}}
    return out


# ------------------------------------------------------------------ emitters
def emit_core():
    L = [PREFIXES, f"""<{NS.rstrip('#')}> a owl:Ontology ;
  dct:title "Scenario Register Ontology for Automated Driving Validation" ;
  dct:description "Reified, provenance-carrying model of national road collision registers and their projection onto a common condition taxonomy." ;
  owl:versionInfo "0.1.0" .
"""]
    classes = [
        ("Collision", "A real-world road collision event recorded by one or more registers."),
        ("SourceRegister", "A national or regional authority that publishes collision records."),
        ("CodingScheme", "A dated, versioned coding scheme published by a register. Codes are only meaningful relative to a scheme version."),
        ("ConditionDimension", "An orthogonal axis of environmental condition, such as ambient light or precipitation."),
        ("ConditionAssertion", "A dated claim by a register that, under a named scheme version, a collision carried a given native code on a given dimension. Reified because registers disagree and schemes change."),
        ("ExpressibilityAssertion", "A dated claim that a named scheme can or cannot express a given common concept. Inexpressibility is a first-class finding, not a footnote."),
        ("MappingAssertion", "A dated, graded claim that a native code projects onto a common concept."),
        ("CoverageObservation", "A dated result of matching a reference validation scenario against a derived scenario catalogue."),
        ("FunctionalScenario", "An abstract scenario derived from collision evidence."),
        ("ReferenceScenario", "A validation scenario from an external catalogue such as Euro NCAP or UN/ECE R157."),
        ("ReferenceCatalogue", "An external, openly licensed collection of validation scenarios."),
        ("ReferenceEnvironment", "An environment definition declared by a reference catalogue, such as a lighting condition."),
    ]
    for c, d in classes:
        L.append(f'scen:{c} a owl:Class ; rdfs:label "{c}" ; rdfs:comment "{esc(d)}" .')
    def dom(classes):
        if len(classes) == 1:
            return f"scen:{classes[0]}"
        inner = " ".join(f"scen:{c}" for c in classes)
        return f"[ owl:unionOf ( {inner} ) ]"

    props = [
        ("assertedBy", "SourceRegister", ["ConditionAssertion", "CodingScheme"],
         "Register making the claim."),
        ("underScheme", "CodingScheme", ["ConditionAssertion", "MappingAssertion"],
         "Scheme version the code is drawn from."),
        ("aboutDimension", "ConditionDimension",
         ["ConditionAssertion", "ExpressibilityAssertion", "MappingAssertion"],
         "Axis the claim concerns."),
        ("mapsToConcept", None, ["ConditionAssertion", "MappingAssertion"],
         "Common-taxonomy concept the native code projects onto."),
        ("concernsScheme", "CodingScheme", ["ExpressibilityAssertion", "CoverageObservation"],
         "Scheme an expressibility or coverage claim is about."),
        ("concernsConcept", None, ["ExpressibilityAssertion", "CoverageObservation"],
         "Common concept an expressibility or coverage claim is about."),
        ("inCatalogue", "ReferenceCatalogue", ["ReferenceScenario", "ReferenceEnvironment"],
         "Catalogue a reference scenario or environment belongs to."),
        ("standsForConcept", None, ["ReferenceEnvironment"],
         "Common concept a reference environment stands for, derived from its declared illuminance."),
    ]
    for p, rng, doms, d in props:
        r = f" ; rdfs:range scen:{rng}" if rng else ""
        L.append(f'scen:{p} a owl:ObjectProperty ; rdfs:label "{p}" ; '
                 f'rdfs:domain {dom(doms)}{r} ; rdfs:comment "{esc(d)}" .')
    dprops = [
        ("nativeCode", "string", "Verbatim code as published."),
        ("nativeLabel", "string", "Verbatim label as published."),
        ("observationDate", "date", "Date the claim was observed. Part of assertion identity."),
        ("recordCount", "integer", "Number of source records carrying this code."),
        ("matchKind", "string", "close, broad or narrow. Never exact."),
        ("isExpressible", "boolean", "Whether the scheme can express the concept at all."),
        ("inexpressibilityReason", "string", "Why a scheme cannot express a concept."),
        ("isInferred", "boolean", "True when the value was inferred rather than published."),
        ("uncertainty", "decimal", "Required on inferred values. 0 means certain."),
        ("isAtomicCode", "boolean", "False when a code-typed field carries a set expression."),
        ("assessmentStatus", "string", "expressible, inexpressible or notAssessed. Three answers, never two."),
        ("sourceRepository", "string", "Public repository a reference catalogue was read from."),
        ("licence", "string", "Licence of the reference catalogue."),
        ("protocol", "string", "Protocol a reference scenario belongs to."),
        ("variantCount", "integer", "Number of scenario files sharing one scenario identifier."),
        ("illuminanceLux", "string", "Illuminance declared by a reference environment."),
        ("sunElevationExpression", "string", "Sun elevation expression as published, verbatim."),
        ("fractionalCloudCover", "string", "Cloud cover declared by a reference environment."),
        ("encodesMoonAsSun", "boolean", "True when a catalogue repurposes the Sun element to represent the Moon."),
        ("machineReadableWarning", "string", "Where a file's meaning lives in a comment rather than in data."),
        ("coverageStatus", "string", "covered, uncovered or notAssessable. Three colours, never two."),
        ("representedInReference", "boolean", "Whether the reference catalogue can represent this condition at all."),
        ("coverageReason", "string", "Why a coverage cell is not simply covered."),
    ]
    DOMS = {
        "nativeCode": ["ConditionAssertion", "MappingAssertion"],
        "nativeLabel": ["MappingAssertion"],
        "observationDate": ["ConditionAssertion", "ExpressibilityAssertion",
                            "MappingAssertion", "CoverageObservation"],
        "recordCount": ["ConditionAssertion", "CoverageObservation"],
        "matchKind": ["MappingAssertion"],
        "isExpressible": ["ExpressibilityAssertion"],
        "inexpressibilityReason": ["ExpressibilityAssertion"],
        "isInferred": ["ConditionAssertion"],
        "uncertainty": ["ConditionAssertion", "MappingAssertion"],
        "isAtomicCode": ["ConditionAssertion", "MappingAssertion"],
        "assessmentStatus": ["ExpressibilityAssertion"],
        "sourceRepository": ["ReferenceCatalogue"],
        "licence": ["ReferenceCatalogue"],
        "protocol": ["ReferenceScenario"],
        "variantCount": ["ReferenceScenario"],
        "illuminanceLux": ["ReferenceEnvironment"],
        "sunElevationExpression": ["ReferenceEnvironment"],
        "fractionalCloudCover": ["ReferenceEnvironment"],
        "encodesMoonAsSun": ["ReferenceEnvironment"],
        "machineReadableWarning": ["ReferenceEnvironment"],
        "coverageStatus": ["CoverageObservation"],
        "representedInReference": ["CoverageObservation"],
        "coverageReason": ["CoverageObservation"],
    }
    for p, t, d in dprops:
        L.append(f'scen:{p} a owl:DatatypeProperty ; rdfs:label "{p}" ; '
                 f'rdfs:domain {dom(DOMS[p])} ; '
                 f'rdfs:range xsd:{t} ; rdfs:comment "{esc(d)}" .')
    for axis in AXES:
        L.append(f'scen:{axis} a scen:ConditionDimension ; rdfs:label "{axis}" .')
    return "\n".join(L) + "\n"


def emit_schemes(cen):
    L = [PREFIXES, "# Common taxonomy: one SKOS scheme per orthogonal axis.\n"]
    for axis, concepts in AXES.items():
        L.append(f'scheme:{axis} a skos:ConceptScheme ; skos:prefLabel "{axis} (common)" .')
        for c in concepts:
            L.append(f'scen:{c} a skos:Concept ; skos:inScheme scheme:{axis} ; '
                     f'skos:prefLabel "{c}" .')
    L.append("\n# National coding schemes, each declaring its OWN codes and version.\n")
    for sid, meta in SCHEMES.items():
        L.append(f'scen:{meta["register"].replace("-", "_")} a scen:SourceRegister ; '
                 f'rdfs:label "{meta["register"]}" .')
        L.append(f'scheme:{sid} a scen:CodingScheme, skos:ConceptScheme ; '
                 f'skos:prefLabel "{sid}" ; scen:assertedBy scen:{meta["register"].replace("-", "_")} ; '
                 f'owl:versionInfo "{meta["version"]}" .')
        counts = cen[sid]["fields"]
        labels = cen[sid].get("labels", {})
        for field, (_grp, mapping) in meta["fields"].items():
            observed = counts.get(field, {})
            for code in sorted(observed, key=str):
                cid = f'scheme:{sid}-{field}-{safe_code(code)}'
                lab = labels.get(f"{field}|{code}", "")
                L.append(f'{cid} a skos:Concept ; skos:inScheme scheme:{sid} ; '
                         f'skos:notation "{esc(code)}" ; scen:nativeCode "{esc(code)}" ; '
                         f'skos:prefLabel "{esc(lab) or field + " " + code}" ; '
                         f'scen:isAtomicCode {"false" if "/" in code else "true"} .')
                for axis, concept, kind in mapping.get(code, []):
                    rel = {"close": "closeMatch", "broad": "broadMatch",
                           "narrow": "narrowMatch"}[kind]
                    L.append(f'{cid} skos:{rel} scen:{concept} .')
                    mid = (f'scheme:mapping-{sid}-{field}-{safe_code(code)}'
                           f'-{axis}-{concept}-{OBS_DATE}')
                    L.append(f'{mid} a scen:MappingAssertion ; scen:underScheme scheme:{sid} ; '
                             f'scen:nativeCode "{esc(code)}" ; scen:aboutDimension scen:{axis} ; '
                             f'scen:mapsToConcept scen:{concept} ; scen:matchKind "{kind}" ; '
                             f'scen:observationDate "{OBS_DATE}"^^xsd:date .')
    return "\n".join(L) + "\n"


def emit_evidence(cen):
    """Aggregate assertions: one node per (scheme, field, code), full population."""
    L = [PREFIXES]
    for sid, meta in SCHEMES.items():
        counts = cen[sid]["fields"]
        for field, (_grp, mapping) in meta["fields"].items():
            for code, n in sorted(counts.get(field, {}).items(), key=lambda x: str(x[0])):
                safe = code.replace("/", "_") or "EMPTY"
                aid = f'scen:assertion-{sid}-{field}-{safe}-{OBS_DATE}'
                L.append(f'{aid} a scen:ConditionAssertion ; '
                         f'scen:assertedBy scen:{meta["register"].replace("-", "_")} ; '
                         f'scen:underScheme scheme:{sid} ; '
                         f'scen:nativeCode "{esc(code)}" ; '
                         f'scen:observationDate "{OBS_DATE}"^^xsd:date ; '
                         f'scen:recordCount {n} ; '
                         f'scen:isInferred false ; '
                         f'scen:isAtomicCode {"false" if "/" in code else "true"} .')
                seen_axes = set()
                for axis, concept, kind in mapping.get(code, []):
                    L.append(f'{aid} scen:mapsToConcept scen:{concept} .')
                    if axis not in seen_axes:      # a code may hit one axis twice
                        seen_axes.add(axis)
                        L.append(f'{aid} scen:aboutDimension scen:{axis} .')
    L.append("\n# Expressibility: which schemes can represent which common concepts.")
    for sid, meta in SCHEMES.items():
        reachable = set()
        for _f, (_g, mapping) in meta["fields"].items():
            for tgts in mapping.values():
                for _axis, concept, _k in tgts:
                    reachable.add(concept)
        # Axes this scheme's MAPPED fields actually cover. An axis we never mapped
        # is "not assessed", which is not the same as "cannot express". A validator
        # that only answers yes/no will assert the false claim that France cannot
        # express wet road surfaces, when in truth we simply did not map its surf
        # field. Three answers, not two.
        covered_axes = set()
        for _f, (_g, mapping) in meta["fields"].items():
            for tgts in mapping.values():
                for axis, _c, _k in tgts:
                    covered_axes.add(axis)
        for axis, concepts in AXES.items():
            assessed = axis in covered_axes
            for c in concepts:
                ok = c in reachable
                eid = f'scen:expressibility-{sid}-{c}-{OBS_DATE}'
                status = "expressible" if ok else ("inexpressible" if assessed else "notAssessed")
                line = (f'{eid} a scen:ExpressibilityAssertion ; '
                        f'scen:concernsScheme scheme:{sid} ; scen:concernsConcept scen:{c} ; '
                        f'scen:aboutDimension scen:{axis} ; '
                        f'scen:observationDate "{OBS_DATE}"^^xsd:date ; '
                        f'scen:assessmentStatus "{status}"')
                if status != "notAssessed":
                    line += f' ; scen:isExpressible {"true" if ok else "false"}'
                if status == "inexpressible":
                    line += (' ; scen:inexpressibilityReason '
                             f'"Scheme {sid} declares codes on this axis but none projects onto this concept."')
                if status == "notAssessed":
                    line += (' ; scen:inexpressibilityReason '
                             f'"Axis not covered by any field mapped for {sid}; absence of evidence, not evidence of absence."')
                L.append(line + " .")
    return "\n".join(L) + "\n"


SHAPES = {
"layer1_structural.ttl": (PREFIXES + """
scen:ConditionAssertionShape a sh:NodeShape ; sh:targetClass scen:ConditionAssertion ;
  sh:property [ sh:path scen:assertedBy ; sh:minCount 1 ; sh:message "Assertion has no asserting register." ] ;
  sh:property [ sh:path scen:underScheme ; sh:minCount 1 ; sh:message "Assertion has no scheme version." ] ;
  sh:property [ sh:path scen:nativeCode ; sh:minCount 1 ; sh:message "Assertion has no native code." ] ;
  sh:property [ sh:path scen:observationDate ; sh:minCount 1 ; sh:datatype xsd:date ;
                sh:message "Assertion has no observation date; dated claims would collapse onto one node." ] ;
  sh:property [ sh:path scen:recordCount ; sh:minCount 1 ; sh:datatype xsd:integer ] .

scen:ExpressibilityAssertionShape a sh:NodeShape ; sh:targetClass scen:ExpressibilityAssertion ;
  sh:property [ sh:path scen:concernsScheme ; sh:minCount 1 ] ;
  sh:property [ sh:path scen:concernsConcept ; sh:minCount 1 ] ;
  sh:property [ sh:path scen:assessmentStatus ; sh:minCount 1 ; sh:datatype xsd:string ;
                sh:in ( "expressible" "inexpressible" "notAssessed" ) ;
                sh:message "Expressibility claim must state one of three answers, never two." ] ;
  sh:property [ sh:path scen:isExpressible ; sh:maxCount 1 ; sh:datatype xsd:boolean ] ;
  sh:property [ sh:path scen:observationDate ; sh:minCount 1 ; sh:datatype xsd:date ] .

# A boolean verdict is required exactly when the axis WAS assessed.
scen:AssessedNeedsVerdictShape a sh:NodeShape ; sh:targetClass scen:ExpressibilityAssertion ;
  sh:sparql [ sh:message "Assessed expressibility claim carries no boolean verdict." ;
    sh:select \"\"\"SELECT $this WHERE {
      $this <%(ns)sassessmentStatus> ?st .
      FILTER(?st != "notAssessed")
      FILTER NOT EXISTS { $this <%(ns)sisExpressible> ?v }
    }\"\"\" ] .
""" % {"ns": NS}),

"layer2_scheme.ttl": PREFIXES + """
# Closed-world check: every asserted native code must be declared in its scheme.
scen:CodeDeclaredShape a sh:NodeShape ; sh:targetClass scen:ConditionAssertion ;
  sh:sparql [ sh:message "Native code is not declared as a skos:Concept in its own scheme (closed-world vocabulary violation)." ;
    sh:select \"\"\"SELECT $this WHERE {
      $this <%(ns)snativeCode> ?c ; <%(ns)sunderScheme> ?s .
      FILTER NOT EXISTS { ?k <http://www.w3.org/2004/02/skos/core#inScheme> ?s ;
                             <http://www.w3.org/2004/02/skos/core#notation> ?c }
    }\"\"\" ] .

# A scheme must not claim exactMatch anywhere: no two registers carve these axes identically.
scen:NoExactMatchShape a sh:NodeShape ; sh:targetSubjectsOf skos:exactMatch ;
  sh:property [ sh:path skos:exactMatch ; sh:maxCount 0 ;
                sh:message "exactMatch asserted between national code and common concept; only close/broad/narrow are defensible." ] .
""" % {"ns": NS},

"layer3_crosssource.ttl": PREFIXES + """
# Inferred values must carry uncertainty. This is the challenge's own prohibition
# on hallucinating missing data without uncertainty representation.
scen:InferredNeedsUncertaintyShape a sh:NodeShape ; sh:targetClass scen:ConditionAssertion ;
  sh:sparql [ sh:message "Inferred assertion carries no uncertainty value." ;
    sh:select \"\"\"SELECT $this WHERE {
      $this <%(ns)sisInferred> true .
      FILTER NOT EXISTS { $this <%(ns)suncertainty> ?u }
    }\"\"\" ] .

# A non-atomic code (set expression in a code-typed field) must be flagged.
scen:NonAtomicCodeShape a sh:NodeShape ; sh:targetClass scen:ConditionAssertion ;
  sh:sparql [ sh:message "Code contains a set expression but is not flagged non-atomic." ;
    sh:select \"\"\"SELECT $this WHERE {
      $this <%(ns)snativeCode> ?c ; <%(ns)sisAtomicCode> true .
      FILTER(CONTAINS(STR(?c), "/"))
    }\"\"\" ] .

# Coverage has three colours, never two, and the third must be explained.
scen:CoverageThreeColourShape a sh:NodeShape ; sh:targetClass scen:CoverageObservation ;
  sh:property [ sh:path scen:coverageStatus ; sh:minCount 1 ; sh:datatype xsd:string ;
                sh:in ( "covered" "uncovered" "notAssessable" ) ;
                sh:message "Coverage must be covered, uncovered or notAssessable." ] ;
  sh:property [ sh:path scen:observationDate ; sh:minCount 1 ; sh:datatype xsd:date ] .

scen:NotAssessableNeedsReasonShape a sh:NodeShape ; sh:targetClass scen:CoverageObservation ;
  sh:sparql [ sh:message "A notAssessable coverage cell carries no reason, so it is indistinguishable from a real gap." ;
    sh:select \"\"\"SELECT $this WHERE {
      $this <%(ns)scoverageStatus> "notAssessable" .
      FILTER NOT EXISTS { $this <%(ns)scoverageReason> ?r }
    }\"\"\" ] .

# Inexpressibility must be explained, never left bare.
scen:InexpressibleNeedsReasonShape a sh:NodeShape ; sh:targetClass scen:ExpressibilityAssertion ;
  sh:sparql [ sh:message "Scheme declared unable to express a concept without a stated reason." ;
    sh:select \"\"\"SELECT $this WHERE {
      $this <%(ns)sisExpressible> false .
      FILTER NOT EXISTS { $this <%(ns)sinexpressibilityReason> ?r }
    }\"\"\" ] .
""" % {"ns": NS},
}


def main():
    os.makedirs(os.path.join(HERE, "ontology"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "shapes"), exist_ok=True)
    cache = os.path.join(DATA, "census.json")
    have_csv = os.path.exists(os.path.join(
        DATA, "dft-road-casualty-statistics-collision-last-5-years.csv"))
    if have_csv:
        print("censusing full population from source CSVs ...")
        cen = census()
        json.dump(cen, open(cache, "w"), indent=1)
    else:
        print("source CSVs absent; rebuilding from committed census cache ...")
        cen = json.load(open(cache))
    for sid, d in cen.items():
        print(f"  {sid:14s} n={d['n']:>9,}  fields={list(d['fields'])}")
    files = {
        "ontology/scenario.ttl": emit_core(),
        "ontology/schemes.ttl": emit_schemes(cen),
        "ontology/evidence.ttl": emit_evidence(cen),
    }
    for name, body in SHAPES.items():
        files["shapes/" + name] = body
    for path, body in files.items():
        with open(os.path.join(HERE, path), "w") as fh:
            fh.write(body)
        print(f"  wrote {path:34s} {len(body):>8,} bytes")


if __name__ == "__main__":
    main()
