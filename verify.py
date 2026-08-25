"""Dual-path verification. Exits non-zero if the two paths disagree.

Path A: set-based, straight from the source CSVs.
Path B: SPARQL over the emitted graph.

Every headline number in the write-up must survive both. This is the check that
has caught a real bug on every prior vertical, so it runs before anything ships.
"""

import csv
import collections
import os
import sys
from rdflib import Graph

csv.field_size_limit(10_000_000)
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
NS = "https://gov.tesseract.academy/def/scenario#"

failures = []
CACHE = os.path.join(DATA, "census.json")
HAVE_CSV = os.path.exists(os.path.join(
    DATA, "dft-road-casualty-statistics-collision-last-5-years.csv"))


def check(name, a, b, tol=0):
    ok = abs(a - b) <= tol
    print(f"  {'PASS' if ok else 'FAIL'}  {name:52s} csv={a:<10,} sparql={b:<10,}")
    if not ok:
        failures.append(name)


# ---------------------------------------------------------------- Path A: CSV
# Locally this reads the source CSVs. In CI the CSVs are absent (they are
# regenerable, not committed), so it falls back to the committed census cache.
# The cache validates the EMITTER, not the census step; the full source-to-SPARQL
# run is what happens locally and is what the build report quotes.
if HAVE_CSV:
    uk_light = collections.Counter()
    n_uk = 0
    with open(os.path.join(DATA, "dft-road-casualty-statistics-collision-last-5-years.csv"),
              encoding="utf-8", errors="replace") as fh:
        for row in csv.DictReader(fh):
            n_uk += 1
            uk_light[row["light_conditions"].strip()] += 1

    fr_lum = collections.Counter()
    fr_atm = collections.Counter()
    n_fr = 0
    with open(os.path.join(DATA, "FR_Caract_2024.csv"), encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter=";"):
            n_fr += 1
            fr_lum[row["lum"].strip()] += 1
            fr_atm[row["atm"].strip()] += 1

    be_light = collections.Counter()
    n_be = 0
    with open(os.path.join(DATA, "OPENDATA_MAP_2017-2024.txt"), encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh, delimiter="|"):
            n_be += 1
            be_light[row["CD_LIGHT_CONDITION"].strip()] += 1
    print("path A: source CSVs\n")
else:
    import json as _json
    c = _json.load(open(CACHE))
    uk_light = collections.Counter(c["stats19-2024"]["fields"]["light_conditions"])
    fr_lum = collections.Counter(c["baac-2024"]["fields"]["lum"])
    fr_atm = collections.Counter(c["baac-2024"]["fields"]["atm"])
    be_light = collections.Counter(c["statbel-2017"]["fields"]["CD_LIGHT_CONDITION"])
    n_uk, n_fr, n_be = c["stats19-2024"]["n"], c["baac-2024"]["n"], c["statbel-2017"]["n"]
    print("path A: committed census cache (CSVs absent)\n")

# ------------------------------------------------------------- Path B: SPARQL
g = Graph()
for f in ("ontology/scenario.ttl", "ontology/schemes.ttl", "ontology/evidence.ttl",
          "ontology/reference.ttl"):
    g.parse(os.path.join(HERE, f))
print(f"graph: {len(g):,} triples\n")

Q_CONCEPT = """
PREFIX scen: <%s>
SELECT (SUM(?n) AS ?total) WHERE {
  ?a a scen:ConditionAssertion ; scen:underScheme ?s ;
     scen:mapsToConcept scen:%%s ; scen:recordCount ?n .
  FILTER(CONTAINS(STR(?s), "%%s"))
}""" % NS


def sparql_concept(concept, scheme):
    for row in g.query(Q_CONCEPT % (concept, scheme)):
        return int(row[0]) if row[0] is not None else 0
    return 0


print("=== Headline: the twilight gap ===")
check("FR twilight collisions 2024", fr_lum.get("2", 0),
      sparql_concept("Twilight", "baac-2024"))
check("BE twilight collisions 2017-2024", be_light.get("2", 0),
      sparql_concept("Twilight", "statbel-2017"))
check("UK twilight collisions (scheme cannot express)", 0,
      sparql_concept("Twilight", "stats19-2024"))

print("\n=== Headline: the glare gap ===")
check("FR dazzling-light collisions 2024", fr_atm.get("7", 0),
      sparql_concept("DazzlingLight", "baac-2024"))
check("UK dazzling-light (scheme cannot express)", 0,
      sparql_concept("DazzlingLight", "stats19-2024"))
check("BE dazzling-light (scheme cannot express)", 0,
      sparql_concept("DazzlingLight", "statbel-2017"))

print("\n=== Control: daylight is expressible everywhere ===")
check("UK daylight", uk_light.get("1", 0), sparql_concept("Daylight", "stats19-2024"))
check("FR daylight", fr_lum.get("1", 0), sparql_concept("Daylight", "baac-2024"))
check("BE daylight", be_light.get("1", 0), sparql_concept("Daylight", "statbel-2017"))

# --------------------------------------------- inexpressibility, stated as data
print("\n=== Inexpressibility assertions in the graph ===")
q = """
PREFIX scen: <%s>
SELECT ?scheme ?concept WHERE {
  ?e a scen:ExpressibilityAssertion ; scen:concernsScheme ?scheme ;
     scen:concernsConcept ?concept ; scen:isExpressible false .
} ORDER BY ?scheme ?concept""" % NS
rows = list(g.query(q))
bysch = collections.defaultdict(list)
for s, c in rows:
    bysch[str(s).split("#")[-1]].append(str(c).split("#")[-1])
for s in sorted(bysch):
    print(f"  {s:16s} cannot express {len(bysch[s]):2d}: {', '.join(sorted(bysch[s]))}")

# known-answer regression: twilight must be inexpressible in UK and expressible elsewhere
ka_ok = ("Twilight" in bysch.get("stats19-2024", [])
         and "Twilight" not in bysch.get("baac-2024", [])
         and "Twilight" not in bysch.get("statbel-2017", []))
print(f"\n  {'PASS' if ka_ok else 'FAIL'}  known-answer case: twilight inexpressible in UK only")
if not ka_ok:
    failures.append("known-answer twilight")

# ---------------------------------------------------------- non-atomic codes
q2 = """
PREFIX scen: <%s>
SELECT (COUNT(?a) AS ?n) (SUM(?c) AS ?rows) WHERE {
  ?a a scen:ConditionAssertion ; scen:isAtomicCode false ; scen:recordCount ?c .
}""" % NS
for r in g.query(q2):
    n_codes, n_rows = int(r[0]), int(r[1] or 0)
print(f"\n=== Non-atomic (set-valued) codes: {n_codes} distinct codes, {n_rows:,} rows "
      f"({100*n_rows/n_be:.2f}% of BE) ===")

# --------------------------------- Component 3: three-colour coverage, dual path
print("\n=== Component 3 coverage, recomputed independently ===")
import importlib
_b = importlib.import_module("build")
_cen = __import__("json").load(open(CACHE))
LIGHT_FIELD = {"stats19-2024": "light_conditions", "baac-2024": "lum",
               "statbel-2017": "CD_LIGHT_CONDITION"}
ALL_LIGHT = ["Daylight", "Twilight", "DarknessStreetlightsLit",
             "DarknessStreetlightsUnlit", "DarknessNoStreetlights",
             "DarknessLightingUnknown"]
py_tally = collections.Counter()
py_cells = {}
for concept in ALL_LIGHT:
    for sid, meta in _b.SCHEMES.items():
        field = LIGHT_FIELD[sid]
        mapping = meta["fields"][field][1]
        codes = [c for c, t in mapping.items() if any(x[1] == concept for x in t)]
        n = sum(int(_cen[sid]["fields"][field].get(c, 0)) for c in codes)
        st = "notAssessable" if not codes else ("uncovered" if n == 0 else "covered")
        py_tally[st] += 1
        py_cells[(sid, concept)] = st

qc = """
PREFIX scen: <%s>
SELECT ?st (COUNT(?o) AS ?n) WHERE {
  ?o a scen:CoverageObservation ; scen:coverageStatus ?st .
} GROUP BY ?st""" % NS
sp_tally = {str(r[0]): int(r[1]) for r in g.query(qc)}
for st in ("covered", "uncovered", "notAssessable"):
    check(f"coverage cells, {st}", py_tally[st], sp_tally.get(st, 0))

qk = """
PREFIX scen: <%s>
SELECT ?st WHERE {
  ?o a scen:CoverageObservation ; scen:concernsScheme scheme:stats19-2024 ;
     scen:concernsConcept scen:Twilight ; scen:coverageStatus ?st .
}""" % NS
g.bind("scheme", "https://gov.tesseract.academy/def/scenario/scheme#")
uk_tw = [str(r[0]) for r in g.query(qk)]
ok = uk_tw == ["notAssessable"]
print(f"  {'PASS' if ok else 'FAIL'}  known-answer: UK twilight coverage is notAssessable, "
      f"not a false gap  (got {uk_tw})")
if not ok:
    failures.append("UK twilight coverage colour")

qr = """
PREFIX scen: <%s>
SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE {
  ?o a scen:CoverageObservation ; scen:concernsConcept ?c ;
     scen:representedInReference true .
}""" % NS
n_ref = [int(r[0]) for r in g.query(qr)][0]
print(f"  reference catalogue represents {n_ref} of {len(ALL_LIGHT)} ambient-light conditions")

print()
if failures:
    print(f"DISAGREEMENT on {len(failures)}: {failures}")
    sys.exit(1)
print("All dual-path checks agree.")
