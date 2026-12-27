# Galileo emergency warning test messages

**Olsi Selimi** · Version 1.0.1 · [Citation file](CITATION.cff)

**test data, sender not verified**

These are recorded tests of the Galileo Emergency Warning Satellite Service (EWSS).
Use them for offline research only. Never use them for real alerts or transmit them.

**0 of 94 distinct recorded test messages passed the December 2026 Galileo error check.**
All recordings predate the specification. The result describes this sample and says
nothing about later service performance. See the [two-page note](note.pdf).

[KU Leuven's GalileoSARlib](https://github.com/Algafix/GalileoSARlib/commit/5f44b1d444fe33357edbd8ce7e27c1188bbef1e7)
had already decoded the Osor alert on 8 October 2025.

AI tools helped with the research, code and writing.

## What changed in 1.0.1

[Algafix identified the CAMF bit positions in GalileoSARlib](https://github.com/Algafix/GalileoSARlib/blob/2ba1ab4f4739ed1694867059d10f8ec30c7150c5/galileosarlib/ewss.py#L4-L12).
Applying those positions to the original words corrects `ship-046` and gives
`ship-052` a candidate payload for the first time in this dataset. Both point
to 41.0359° N, 14.5364° E near Naples. The recorded words and every LRC result
are unchanged.

| Message | Candidate type | Severity | Hazard code | Failed LRC columns |
|---|---|---|---:|---:|
| `ship-046` | Alert | Moderate | 8 | 8 of 20 |
| `ship-052` | Update | Extreme | 8 | 10 of 20 |

Both messages encode zero in the onset field (A7), so the decoder reports
`onset: null`. [CAMF 1.2, §§3.3.1 and 3.4](https://www.gsc-europa.eu/sites/default/files/sites/all/files/EWSS-CAMF_in_force.pdf#page=24)
uses onset time as part of the alert identifier. The type field in `ship-052`
reads “Update”, but we cannot establish that it updates `ship-046`.

The old decoder skipped bits 12-15 inside the payload and required 30 final
ones. Both recordings have 29 ones at bits 131-159, where GalileoSARlib's
December 2026 example has zeros. Bit 160 is 1 in `ship-046` and 0 in `ship-052`.
Each complete message contains 64 ones.

## Reproduce the public result

Run these commands in this directory with Python 3.10 or newer. No installation
or network connection is needed beyond Python.

~~~sh
python ews.py
python -m unittest -v
~~~

The first command checks that the [dataset](messages.json) contains each
of the 92 expected message IDs exactly once. Missing, extra or duplicate
records stop the audit with a nonzero exit code before it reports results.
It recalculates the LRC from each message's eight data words.
Expect **0 of 92** distinct messages to pass.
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

To inspect the two corrected records, run

~~~sh
python ews.py --id ship-046 --historical
python ews.py --id ship-052 --historical
~~~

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
- `layout` and `layout_check` describe extraction. All positions count from 1
  in the full 160-bit message, including bits 61-64. Issue 2.3 places the
  payload at bits 5-60, 65-120 and 141-150.
- `camf_122_bits` and `decoded` hold a candidate Common Alert Message Format
  payload and its fields. Country, provider, hazard, duration and instructions
  are numeric codes. `library` holds A9 and A10 as encoded, so [0, 0] means
  international version 1. `specific` preserves A17 and A18 without applying
  refinements. Coordinates describe the basic target ellipse, in degrees.
  Azimuth starts at east and increases towards north. Onset uses UTC.

| Inferred pattern | Rows | CAMF bits, in order | Required padding |
|---|---:|---|---|
| `2025-07` | 90 | 22-60 and 65-147 | Zeros at 1-21 and 148-159 |
| `2025-12` | 2 | 1-56 and 65-130 | Zeros at 57-60 and ones at 131-159 |

The dates label examples of each pattern. Both require even parity across
all 160 bits (`overall-even`). Bit 160 completes this check. Even parity alone
accepts half of random inputs. The official LRC requires even parity in each
of 20 separate columns. A historical match never changes that result.

The location in `ship-019` is in the Arctic despite country code 204 (Slovenia).
The record remains unchanged.

## Citation and licences

Selimi, Olsi. *Galileo emergency warning test messages*. Version 1.0.1.
[Zenodo DOI 10.5281/zenodo.25640666](https://doi.org/10.5281/zenodo.25640666) (all versions).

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
  · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). For `ship-046`, also present in another recording, the dataset counts only the ship's 258 copies. The ship recorded `ship-052` once.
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
