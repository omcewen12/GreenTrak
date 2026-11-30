# GreenTrak

A climate evidence checker for listed companies, by OSH Ventures.

GreenTrak takes a list of companies and rates what public evidence exists for their climate claims. It uses only real published data: the Science Based Targets initiative (SBTi) target dashboard and the Transition Pathway Initiative (TPI) assessments. It ships with no company data. Until you supply the files, it shows an "add your files" screen and nothing else.

## What it does

For each company it rates four dimensions Red, Amber or Green:

| Dimension | Source | Green | Amber | Red |
|---|---|---|---|---|
| Target commitment | SBTi | Validated near term target | Committed only, validated at a weaker class, or not in SBTi | Target removed or lapsed |
| Climate governance | TPI Management Quality | Level 4 or 5 | Level 3 | Level 0 to 2 |
| Emissions pathway | TPI Carbon Performance | Aligned to 1.5C or below 2C | Paris or national pledges aligned, or no disclosure | Not aligned |
| Evidence coverage | All three measures | SBTi, TPI governance and TPI pathway all present | Two present | Fewer than two |

The overall rating is the worst rated dimension. A missing measure is shown as NA and is never counted as a pass.

You can also pick a claim, such as "has science based targets" or "is aligned with Paris", and GreenTrak returns a verdict for each company: Supported, Partly supported, Contradicted or Untestable.

Results can be downloaded as CSV, Markdown or JSON.

## Getting the data

1. SBTi target dashboard (free Excel download): https://sciencebasedtargets.org/target-dashboard
2. TPI company data (free download): https://www.transitionpathwayinitiative.org

Upload them in the sidebar, or place them in `data/` with names starting `sbti` and `tpi`. Check each publisher's terms before redistributing the files.

## Your company list

Upload a CSV or Excel file, or paste lines such as `Shell plc, 8.4` or an ISIN. If every company has a weight, shares can be weighted.

Matching runs in this order: ISIN, LEI, exact cleaned name, then close name match. Close matches are marked "needs check". If two candidates are equally close, GreenTrak declines to guess.

## Matching, and what needs your confirmation

Real files name companies differently ("Reckitt" in an index list, "Reckitt Benckiser Group plc" in the SBTi file), so GreenTrak matches in layers:

1. ISIN, then LEI, then exact name after cleaning (legal suffixes, "group", brackets and possessives are ignored).
2. A very close name (similarity of 92% or more) is used but labelled "needs check".
3. A partial name, where one name is the start of the other, is only a suggestion. Its evidence is not used until you tick Accept in the Coverage tab.
4. If several companies fit, GreenTrak declines to guess and asks for an ISIN.

An ISIN column in your list avoids almost all of this.

## Comparing indexes

Under "Compare several lists" in the sidebar, upload one file per index or portfolio. GreenTrak rates each against the same evidence files and shows validated, committed, lapsed and missing shares side by side. GreenTrak ships no index membership, so use constituent lists you are entitled to use.

## Optional identifier lookup

Tick "Fill missing LEIs and names from GLEIF and OpenFIGI" in the sidebar and GreenTrak looks up companies that have an ISIN.

- GLEIF (open data, no key) supplies the LEI and its registration status.
- OpenFIGI supplies a security name and ticker. It works without a key at 25 requests a minute with 10 ISINs per request. A free key raises that to 100 ISINs per request. To use one, add `OPENFIGI_API_KEY = "your key"` under Settings, Secrets on Streamlit Community Cloud. Never put it in the repository.
- Only blanks are filled and only ISINs are looked up, never names, so a wrong guess cannot attach another company's evidence. Every added identifier is labelled with its source in the export.
- If a service is unreachable, GreenTrak says so and carries on with what you supplied.

## Run it

```
pip install -r requirements.txt
streamlit run app.py
```

Tests:

```
pip install -r requirements-dev.txt
pytest -q
```

To deploy on Streamlit Community Cloud, point it at this repository with `app.py` as the main file.

## Limits

- SBTi and TPI cover different companies. Absence from a source is a gap in evidence, not proof of bad practice.
- The ratings are judgement calls, documented in the Method tab. They are not investment advice and not a greenwashing finding.
- Name matching can be wrong. Check anything marked "needs check".
- The files are snapshots. Always read the vintage shown in the app.

## Notes on Climate TRACE (not built yet)

Climate TRACE publishes asset level emissions with ownership trees, but only for 18 emissions intensive subsectors such as power stations, steel and refineries. Ownership is documented as CSV downloads and names owners without LEIs or ISINs, so using it needs a name matching step with the same "needs check" rules. Its API is in beta and the data is licensed CC BY 4.0. The likely first use is a cross check for high emitting companies, loaded from the ownership CSVs rather than called live.

## Roadmap

An optional AI layer for extracting claims from company disclosures, with every output tied to a source quote and checked against hand labelled examples. Numbers will always be computed in code.

MIT licence.
