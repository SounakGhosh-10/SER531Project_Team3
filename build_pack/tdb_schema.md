# TDB PFAS rows: columns

Source: EPA Drinking Water Treatability Database (https://tdb.epa.gov/tdb), contaminant "Per- and Polyfluoroalkyl Substances", pulled November 2026.

There are 3,783 rows. Each row reports one removal result: one compound, one treatment process, one study and one removal value. The loader reads all rows. `tdb_sample_rows.csv` shows 20 of them.

| Column | Meaning | Values |
|---|---|---|
| `row_id` | Row identifier, added for loading | `r0001` … `r3783`, unique |
| `treatmentProcess` | Treatment process studied | 23 values (listed below) |
| `form_of_contaminant` | The PFAS compound, as the TDB writes it | 79 names, mostly acronyms (`PFOS`, `PFOA`, `GenX`, `FtS 6:2`), some isomers (`PFOS (branched)`). Blank in 14 rows. See `substance_crosswalk.csv`. |
| `removal_raw` | Removal exactly as the TDB shows it | A number (`93`), a number with a qualifier (`>99`), a range (`89 to 99#`), any of these with a trailing `#`, or blank (501 rows) |
| `removal_qualifier` | `>` or `<` when `removal_raw` starts with one | `>` 480, `<` 13, blank 3,290 |
| `removal_value` | The number in `removal_raw` when it is a single number, without qualifier or `#` | Decimal, can be negative. Blank in 767 rows (ranges and blanks). |
| `removal_type` | What `removal_value` measures | `Percent Removal` 3,473, blank 310 |
| `scale` | Scale of the study | `Bench` 2,193; `Full` 802; `Pilot` 499; `Other: Described in the Comments Field` 90; blank 199 |
| `water` | Type of water treated | `Ground Water` 1,061; `Lab Water` 1,025; `Modified Water: Described in the Comments Field` 669; `Surface Water` 649; `Other: Described in the Comments Field` 256; `Ground Water under the influence of a Surface Water` 3; blank 120 |
| `reference_number` | TDB identifier of the study (publication) | 176 distinct |
| `author` | Authors of the study | Free text |
| `year` | Publication year | 2004 to 2022 |

## Treatment processes (rows)

Granular Activated Carbon 1,079 · Adsorptive Media 732 · Ion Exchange 542 · Membrane Separation 312 · Conventional Treatment 212 · GAC Isotherm 189 · Ozone 149 · Powdered Activated Carbon 117 · Ultraviolet Irradiation 112 · Ozone and Hydrogen Peroxide 110 · Membrane Filtration 59 · Other Treatment 42 · Chlorine 40 · Biological Filtration 17 · Biological Treatment 16 · Ultraviolet Irradiation and Hydrogen Peroxide 16 · Permanganate 11 · Aeration and Air Stripping 10 · Chlorine Dioxide 8 · Slow Sand Filtration 5 · Chemical Treatment 3 · Chloramine 1 · Hydrogen Peroxide 1

## Notes

- `removal_type` was written three ways in the TDB ("Percent Removal", "Percent", "percent"). All three appear here as "Percent Removal".
- One study usually has many rows (several compounds, processes or runs).
- In `substance_crosswalk.csv`, `sawgraph_substances` can list two IRIs for one TDB compound: SAWGraph records the acid and its anion as separate substances. It is blank for compounds that SAWGraph's Maine data doesn't contain.
