# Galileo emergency warning test messages

**Olsi Selimi** · Version 1.0.0 · [Citation file](CITATION.cff)

**test data, sender not verified**

These are recorded tests of the Galileo Emergency Warning Satellite Service (EWSS).
Use them for offline research only. Never use them for real alerts or transmit them.

**0 of 94 distinct recorded test messages passed the December 2026 Galileo error check.**
All recordings predate the specification. The result describes this sample and says
nothing about later service performance. See the [two-page note](note.pdf).

[KU Leuven's GalileoSARlib](https://github.com/Algafix/GalileoSARlib/commit/5f44b1d444fe33357edbd8ce7e27c1188bbef1e7)
had already decoded the Osor alert on 8 October 2025.

AI tools helped with the research, code and writing.

## Reproduce the public result

Run these commands in this directory with Python 3.10 or newer. No installation
or network connection is needed beyond Python.

~~~sh
python ews.py
python -m unittest -v
~~~

The first command recalculates the results from the eight data words in each
[dataset](messages.json) entry. Expect **0 of 92** distinct messages to pass.
Those messages account for 20,490 recorded copies.
The tests count ones by column independently and include synthetic passing controls.

Before the ship analysis, the study required at least one message received after
1 January 2026 with a valid country code and location and all 20 parity columns
correct. At least two satellites had to carry it, with at least two copies in
total. **No message met this rule.**

Two more messages contributed to the 94-message analysis. Their source recordings
are **link only** because of licensing. The public tests cover the 92 bundled messages.

- [Tallinn · OSNMAlib](https://github.com/Algafix/OSNMA/blob/09608c5fd97c23e208cc627888d5bfab4490e6c2/tests/test_corner_cases/WT10_change_mid_subframe_E5b/WT10_change_mid_subframe_E5b.sbf)
- [Delft · gnss-js](https://github.com/MiguelPuntoEs/gnss-js/blob/b57d76ce178f16bf65765b17de1596568f6f61ef/test-fixtures/dlf500_osnma_e1b.sbf)

## Inspect one message

~~~sh
python ews.py --id osor-alert
python ews.py --id osor-alert --historical
python ews.py --parts 00000 2d00c 4c115 58011 5ddac 0e858 b2000 b0000 --historical
~~~

The default decoder returns no payload on LRC failure. Adding `--historical`
tries two inferred layouts and preserves the LRC result. For the Osor alert,
part 7 is `b2000` and the expected value is `da4fc`. Ten columns disagree.
Both commands with `--historical` recover the same candidate fields.

## Read a record

Each row represents one distinct 160-bit sequence. The `source` key links to
credits, licence and time scale in `sources`. The `first` and `last` fields
give reception times as recorded. Madrid uses Galileo System Time and
time-witness uses GPS time. The ship extract lacks a stated time scale.
A missing end time is `null`. The `copies` and `satellites` counts describe
the selected recordings. Receptions in different recordings can overlap.

- `parts_hex` holds eight 20-bit words in reception order, most significant bit first.
  The two signalling bits per part are already removed. Bits 61-64 must be `0101`.
- `icd_2_3` records the longitudinal redundancy check (LRC). XOR parts 1-6 and 8
  to predict part 7. XOR all eight to get `mismatch_hex`. Each set bit marks
  one failed column. Only `00000` passes. The check includes the code and spare bits.
- `layout` and `layout_check` describe extraction. For issue 2.3 the payload
  occupies bits 5-60, 65-120 and 141-150. The historical rules below use
  one-based positions **after** removing bits 61-64.
- `camf_122_bits` and `decoded` hold a candidate Common Alert Message Format
  payload and its fields. Country, provider, hazard, duration and instructions
  are numeric codes. `library` holds A9 and A10 as encoded, so [0, 0] means
  international version 1. `specific` preserves A17 and A18 without applying
  refinements. Coordinates describe the basic target ellipse, in degrees.
  Azimuth starts at east and increases towards north. Onset uses UTC.

| Recorded pattern | Rows | Interpretation |
|---|---:|---|
| `2025-07` | 90 | 21 zeros, 122 payload bits, 12 zeros, one bit for even parity across the message. |
| `2025-12` | 1 | Join bits 1-11 and 16-126. Require zeros at 12-15 and 30 final ones. No parity rule is known. |
| `null` | 1 | `ship-052` fits neither pattern. The payload and decoded fields stay null. |

The two historical rules come from inspecting the recorded bits. The dates
name examples of each pattern. The single parity bit alone accepts half of random inputs.
The location in `ship-019` is in the Arctic despite country code 204 (Slovenia).
The record remains unchanged.

## Citation and licences

Selimi, Olsi. *Galileo emergency warning test messages*. Version 1.0.0.
[Zenodo DOI 10.5281/zenodo.25640666](https://doi.org/10.5281/zenodo.25640666)

The [citation metadata](CITATION.cff) covers the dataset, decoder and note.

Copyright © 2026 Olsi Selimi.

- The [decoder](ews.py) and [tests](test_ews.py) use the [MIT License](LICENSE-MIT.txt).
- The [note](note.pdf) and Olsi Selimi's original contributions to [the dataset](messages.json)
  use [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
  These contributions include the selection and arrangement, parity results and
  inferred field interpretations. The [full licence text](LICENSE-CC-BY-4.0.txt)
  is included for offline use.

The original recordings and third-party material retain their own terms.
Credit the relevant sources below when reusing their material.

## Recording sources

The dataset keeps the warning words, combines identical observations, and adds
counts, check results and field interpretations. The following terms apply to
the respective source material.

- [Aljaž Blatnik, Blaz Bertalanic and Franc Dimc, *A Comprehensive GNSS Dataset from the 41st Laura Bassi Expedition to Antarctica*, v1.1](https://doi.org/10.5281/zenodo.23955369)
  · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The 89 ship records include Naples once, using only the ship's 258 copies.
- [Daniel Estévez, *Galileo INAV data for OSNMA chain renewal test in July 2025*](https://doi.org/10.5281/zenodo.15869591)
  · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The Madrid receiver captured the Osor alert and all clear.
- [Parth Mauria Saxena, *time-witness*](https://github.com/machine-native/time-witness/tree/5812d50e1400d0c667820363eef3cd94d09806b7/live)
  · [Apache 2.0 licence](third_party/time-witness/LICENSE) and [notice](third_party/time-witness/NOTICE).
  Four extracts contain the same Vilnius message. The 12 satellites are the union across the four files.

The decoder follows the European Union's [Galileo OS SIS ICD, issue 2.3, December 2026](https://www.gsc-europa.eu/sites/default/files/sites/all/files/Galileo_OS_SIS_ICD_in_force.pdf#page=64),
§4.3.8.1.2, Tables 66-68, and §5.4. Field interpretation follows the European Union
and Japan Cabinet Office's [EWSS CAMF, issue 1.2, March 2026](https://www.gsc-europa.eu/sites/default/files/sites/all/files/EWSS-CAMF_in_force.pdf),
§3. The document links follow the current editions. Use the stated issues to
repeat this analysis. This is an independent study with no official endorsement.
