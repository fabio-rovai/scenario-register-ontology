# Defect report 1: the Road Safety Data guide link on data.gov.uk returns 404

Status: **drafted, not yet sent.**
Reported by: Fabio Rovai, The Tesseract Academy, fabio@thetesseractacademy.com
First observed: 25 August 2026. Re-verified the same day.

## Summary

The official data.gov.uk record for **Road Safety Data**, dataset
`cb7ae6f0-4be6-4935-9277-47e5ce24a11f`, publishes a resource named
**"Road Safety Open Data Guide - 2024"** whose URL returns HTTP 404. That guide is
the only document defining the code lists for the entire STATS19 open dataset,
so the catalogue currently points at a dead link for the file a new user needs
first.

## Reproduction

```
$ curl -sIL "https://ckan.publishing.service.gov.uk/api/3/action/package_show?id=cb7ae6f0-4be6-4935-9277-47e5ce24a11f"
# resource "Road Safety Open Data Guide - 2024" ->
#   https://data.dft.gov.uk/road-accidents-safety-data/dft-road-casualty-statistics-road-safety-open-dataset-data-guide-2024.xlsx

$ curl -sL -A "Mozilla/5.0" -o out.bin -w "%{http_code} %{size_download}\n" \
    "https://data.dft.gov.uk/road-accidents-safety-data/dft-road-casualty-statistics-road-safety-open-dataset-data-guide-2024.xlsx"
404 1

$ curl -sL -A "Mozilla/5.0" -o out.bin -w "%{http_code} %{size_download}\n" \
    "https://data.dft.gov.uk/road-accidents-safety-data/dft-road-casualty-statistics-road-safety-open-dataset-data-guide-2025.xlsx"
200 81378
```

The 2025 edition is live at the same path pattern. The catalogue record was last
modified 25 September 2025 and still advertises the 2024 filename.

## Suggested fix

Update the resource URL on the data.gov.uk record to the 2025 guide, or restore
the 2024 file if it is still meant to be available for users working with
earlier extracts.

## A second, smaller issue on the same host

`data.dft.gov.uk` responds to `HEAD` requests, and to some plain `GET` requests,
with a one byte body and `content-length: 25`, including for URLs that do not
exist. A client that checks only the status code of a `HEAD`, or that writes
whatever body arrives without checking its size, will treat a missing file as a
successful empty download. We hit this while building a harvester and only caught
it because a downstream parser rejected a one byte spreadsheet.

Sending a browser `User-Agent` and checking the transferred byte count is a
reliable workaround, but a correct `404` on `HEAD` would spare other users the
same silent failure.

## Why we were looking

We are building an openly licensed model of European collision registers for
scenario-based validation of automated driving, at
https://github.com/fabio-rovai/scenario-register-ontology. STATS19 is one of
three national registers in it, used under the Open Government Licence v3.0. The
code lists in the data guide are the substrate for the whole harmonisation layer,
which is how the dead link surfaced immediately.

We are happy to supply the harvester and the extracted code list as a
reproducible test case if that is useful to the team maintaining the dataset.
