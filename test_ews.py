# SPDX-FileCopyrightText: 2026 Olsi Selimi
# SPDX-License-Identifier: MIT
"""Offline checks for test data, sender not verified. Run with python -m unittest."""

import json
import random
import unittest
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import ews


def column_check(words):
    """Independent Table 68 reference, counting ones instead of XORing words."""
    data = [f"{words[i]:020b}" for i in (0, 1, 2, 3, 4, 5, 7)]
    parity = "".join(str(col.count("1") % 2) for col in zip(*data))
    return int(parity, 2)


def synthetic(payload):
    """Place bits at the one-based positions in Table 67, for tests only."""
    bits = ["0"] * 160
    bits[60:64] = "0101"
    positions = [*range(5, 61), *range(65, 121), *range(141, 151)]
    for position, bit in zip(positions, payload, strict=True):
        bits[position - 1] = bit
    parts = [int("".join(bits[i:i + 20]), 2) for i in range(0, 160, 20)]
    parts[6] = column_check(parts)
    return parts


class OfficialCheck(unittest.TestCase):
    # Fixed, synthetic positive control. No observed message passed Table 68.
    good = (0x01234, 0x56789, 0xABCDE, 0x5FEDC, 0xBA987, 0x65432, 0xD660A, 0xAAC00)

    def test_known_answer_and_bit_order(self):
        expected = f"{0x123456789ABCDEFEDCBA98765432:0112b}" + "1010101011"
        row = ews.decode(self.good, historical=True)
        self.assertTrue(row["icd_2_3"]["lrc_pass"])
        self.assertEqual(row["icd_2_3"]["mismatch_hex"], "00000")
        self.assertEqual(row["layout"], "2.3")
        self.assertEqual(row["camf_122_bits"], expected)
        self.assertEqual(row["notice"], "test data, sender not verified")

    def test_synthetic_round_trips(self):
        rng = random.Random(0)
        for _ in range(10_000):
            payload = f"{rng.getrandbits(122):0122b}"
            result = ews.decode(synthetic(payload))
            self.assertEqual(result["camf_122_bits"], payload)
            self.assertTrue(result["icd_2_3"]["lrc_pass"])

    def test_every_single_bit_error(self):
        for index in range(160):
            with self.subTest(index=index):
                parts = list(self.good)
                mask = 1 << (19 - index % 20)
                parts[index // 20] ^= mask
                self.assertEqual(ews.lrc_residual(parts), mask)
                if 60 <= index < 64:
                    with self.assertRaises(ValueError):
                        ews.decode(parts)
                else:
                    result = ews.decode(parts)
                    self.assertFalse(result["icd_2_3"]["lrc_pass"])
                    self.assertIsNone(result["decoded"])

    def test_two_flips_in_one_column_can_escape_detection(self):
        parts = list(self.good)
        parts[1] ^= 1
        parts[2] ^= 1
        self.assertTrue(ews.decode(parts)["icd_2_3"]["lrc_pass"])
        self.assertNotEqual(ews.decode(parts)["camf_122_bits"], ews.decode(self.good)["camf_122_bits"])

    def test_even_total_is_insufficient(self):
        parts = list(self.good)
        parts[1] ^= 3
        self.assertEqual(ews.decode(parts)["icd_2_3"]["failed_columns"], 2)

    def test_spares_count_for_parity_only(self):
        parts = list(self.good)
        parts[0] ^= 1 << 19
        parts[7] ^= 1
        parts[6] = column_check(parts)
        self.assertEqual(ews.decode(parts)["camf_122_bits"], ews.decode(self.good)["camf_122_bits"])

    def test_wrong_message_code_even_with_valid_parity(self):
        parts = list(self.good)
        parts[3] ^= 1 << 19
        parts[6] = column_check(parts)
        self.assertEqual(ews.lrc_residual(parts), 0)
        with self.assertRaisesRegex(ValueError, "0101"):
            ews.decode(parts, historical=True)

    def test_malformed_input(self):
        for parts in ([], [0] * 7, [0] * 9, [-1] * 8, [2**20] * 8, [True] * 8, [0.5] * 8):
            with self.assertRaises(ValueError):
                ews.decode(parts)
        for bad in ("1234", "012345", "xxxxx", "-1234", "0x123", "0_001", 10000):
            with self.assertRaises(ValueError):
                ews.parse_hex(["00000"] * 7 + [bad])
        for payload in ("", "1" * 121, "0" * 123, "2" * 122):
            with self.assertRaises(ValueError):
                ews.fields(payload)

    def test_camf_boundaries(self):
        def onset(code):
            return ews.fields("0" * 26 + f"{code:014b}" + "0" * 82)["onset"]
        self.assertIsNone(onset(0))
        self.assertEqual(onset(1), "Mon 00:00 UTC")
        self.assertEqual(onset(10080), "Sun 23:59 UTC")
        self.assertEqual(onset(10081), "reserved")
        low, high = ews.fields("0" * 122), ews.fields("1" * 122)
        self.assertEqual((low["lat"], low["lon"], low["azimuth_deg"]), (-90, -180, -90))
        self.assertEqual((high["lat"], high["lon"], high["azimuth_deg"]), (90, 180, 87.1875))
        self.assertEqual((low["semi_minor_km"], high["semi_major_km"]), (0.22, 2500))


class RecordedMessages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads(Path(__file__).with_name("messages.json").read_text(encoding="utf-8"))
        cls.rows = data["messages"]
        cls.by_id = {r["id"]: r for r in cls.rows}

    def parts(self, ident):
        return list(ews.parse_hex(self.by_id[ident]["parts_hex"]))

    def test_audit_rejects_incomplete_or_oversized_bundle(self):
        without_update = [r for r in self.rows if r["id"] != "ship-052"]
        for rows in (without_update, [], self.rows + [self.rows[0]]):
            with self.subTest(size=len(rows)), redirect_stdout(StringIO()) as output:
                with self.assertRaisesRegex(ValueError, f"92.*{len(rows)}"):
                    ews.audit(rows)
                self.assertEqual(output.getvalue(), "")

    def test_audit_rejects_replaced_id_even_at_correct_count(self):
        for replacement in ("ship-046", "ship-999"):
            rows = [dict(r, id=replacement) if r["id"] == "ship-052" else r for r in self.rows]
            with self.subTest(replacement=replacement), redirect_stdout(StringIO()) as output:
                with self.assertRaisesRegex(ValueError, "ship-052"):
                    ews.audit(rows)
                self.assertEqual(output.getvalue(), "")

    def test_audit_accepts_complete_bundle_in_any_order(self):
        with redirect_stdout(StringIO()) as output:
            ews.audit(self.rows[::-1])
        self.assertIn("0 of 92 bundled messages", output.getvalue())

    def test_distinct_counts_and_provenance(self):
        self.assertEqual(len(self.rows), 92)
        self.assertEqual(len(self.by_id), 92)
        self.assertEqual(len({tuple(self.parts(i)) for i in self.by_id}), 92)
        totals = Counter(r["source"] for r in self.rows)
        self.assertEqual(totals, {"laura-bassi": 89, "madrid": 2, "time-witness": 1})
        copies = Counter()
        for row in self.rows:
            self.assertGreaterEqual(row["copies"], row["satellites"])
            self.assertGreater(row["satellites"], 0)
            copies[row["source"]] += row["copies"]
        self.assertEqual(copies, {"laura-bassi": 19543, "madrid": 897, "time-witness": 50})
        self.assertEqual(self.by_id["ship-046"]["copies"], 258)
        self.assertEqual(self.by_id["vilnius"]["satellites"], 12)

    def test_every_record_against_independent_columns(self):
        frequencies = Counter()
        for row in self.rows:
            with self.subTest(ident=row["id"]):
                parts = self.parts(row["id"])
                self.assertEqual(parts[3] >> 16, 5)
                expected = column_check(parts)
                self.assertNotEqual(expected, parts[6])
                diff = f"{expected ^ parts[6]:020b}"
                frequencies[diff.count("1")] += 1
                result = ews.decode(parts)
                self.assertFalse(result["icd_2_3"]["lrc_pass"])
                self.assertIsNone(result["decoded"])
                self.assertEqual(result["icd_2_3"]["expected_part_7_hex"], f"{expected:05x}")
                self.assertEqual(result["icd_2_3"]["failed_columns"], diff.count("1"))
                for key, value in ews.decode(parts, historical=True).items():
                    self.assertEqual(row[key], value)
        self.assertEqual(frequencies, {6: 2, 8: 17, 10: 36, 12: 26, 14: 11})
        self.assertEqual(Counter(r["layout"] for r in self.rows), {"2025-07": 90, "2025-12": 2})

    def test_osor_pair(self):
        alert = ews.decode(self.parts("osor-alert"), historical=True)
        clear = ews.decode(self.parts("osor-all-clear"), historical=True)
        self.assertEqual(alert["icd_2_3"]["expected_part_7_hex"], "da4fc")
        self.assertEqual(alert["icd_2_3"]["mismatch_hex"], "684fc")
        self.assertEqual(alert["layout_check"], "overall-even")
        f = alert["decoded"]
        self.assertEqual((f["type"], f["country"], f["hazard"]), ("Alert", 208, 68))
        self.assertEqual((f["lat"], f["lon"], f["onset"]), (41.9835, 2.553, "Mon 09:14 UTC"))
        self.assertEqual(clear["decoded"], dict(f, type="All clear"))

    def test_july_padding_and_parity(self):
        parts = self.parts("osor-alert")
        parts[7] ^= 1
        self.assertIsNone(ews.decode(parts, historical=True)["decoded"])
        parts[7] ^= 2  # Even again, but the observed zero filler is gone.
        self.assertIsNone(ews.decode(parts, historical=True)["decoded"])

    def test_naples_messages(self):
        for ident, payload, kind, severity, mismatch, failed in (
            ("ship-046", 0x136004200020082E972295939C00000, "Alert", "Moderate", "0c939", 8),
            ("ship-052", 0x236004600020082E972295939C00000, "Update", "Extreme", "dc938", 10),
        ):
            with self.subTest(ident=ident):
                parts = self.parts(ident)
                strict = ews.decode(parts)
                self.assertIsNone(strict["camf_122_bits"])
                row = ews.decode(parts, historical=True)
                self.assertEqual(row["icd_2_3"], strict["icd_2_3"])
                self.assertFalse(row["icd_2_3"]["lrc_pass"])
                self.assertEqual(row["icd_2_3"]["mismatch_hex"], mismatch)
                self.assertEqual(row["icd_2_3"]["failed_columns"], failed)
                self.assertEqual(row["layout"], "2025-12")
                self.assertEqual(row["layout_check"], "overall-even")
                self.assertEqual(row["camf_122_bits"], f"{payload:0122b}")
                f = row["decoded"]
                self.assertEqual((f["type"], f["severity"]), (kind, severity))
                self.assertEqual((f["country"], f["provider"], f["hazard"]), (108, 0, 8))
                self.assertEqual((f["onset"], f["duration"]), (None, 2))
                self.assertEqual((f["instruction_a"], f["instruction_b"]), (1, 0))
                self.assertEqual((f["lat"], f["lon"]), (41.0359, 14.5364))

    def test_naples_padding_and_parity(self):
        for ident in ("ship-046", "ship-052"):
            for position in [*range(57, 61), *range(131, 160), 160]:
                with self.subTest(ident=ident, position=position):
                    parts = self.parts(ident)
                    if position != 160:
                        # Keep even parity so that only the padding is wrong.
                        part, bit = divmod(position - 1, 20)
                        parts[part] ^= 1 << (19 - bit)
                    parts[7] ^= 1
                    result = ews.decode(parts, historical=True)
                    self.assertEqual(result["layout_check"], "unmatched")
                    self.assertIsNone(result["camf_122_bits"])
                    self.assertIsNone(result["decoded"])

    def test_naples_payload_boundaries(self):
        parts = self.parts("ship-046")
        # Change both ends of each CAMF span without changing overall parity.
        for position in (1, 56, 65, 130):
            part, bit = divmod(position - 1, 20)
            parts[part] ^= 1 << (19 - bit)
        result = ews.decode(parts, historical=True)
        original = 0x136004200020082E972295939C00000
        expected = original ^ (1 << 121) ^ (1 << 66) ^ (1 << 65) ^ 1
        self.assertEqual(result["camf_122_bits"], f"{expected:0122b}")

    def test_retained_geography_and_october_message(self):
        for ident, expected in [
            ("ship-019", (204, 77.8077, 64.2142)),
            ("ship-024", (204, 46.3973, 14.6298)),
            ("vilnius", (126, 54.6674, 25.2591)),
        ]:
            f = ews.decode(self.parts(ident), historical=True)["decoded"]
            self.assertEqual((f["country"], f["lat"], f["lon"]), expected)


if __name__ == "__main__":
    unittest.main()
