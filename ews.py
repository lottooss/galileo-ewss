# SPDX-FileCopyrightText: 2026 Olsi Selimi
# SPDX-License-Identifier: MIT
"""Offline Galileo EWSS decoder for recorded test data. Does not verify the sender."""

import argparse
import json
import re
from collections import Counter
from functools import reduce
from operator import xor
from pathlib import Path


NOTICE = "test data, sender not verified"
DATA = Path(__file__).with_name("messages.json")
BUNDLED_IDS = {"osor-alert", "osor-all-clear", "vilnius"} | {f"ship-{i:03d}" for i in range(1, 90)}
WIDTHS = (2, 9, 5, 7, 2, 1, 14, 2, 1, 3, 10, 16, 17, 5, 5, 6, 2, 15)


def parse_hex(words):
    """Read eight five-digit words, preserving the 20-bit boundaries."""
    if isinstance(words, (str, bytes)):
        raise ValueError("Supply eight separate hexadecimal words")
    words = tuple(words)
    if len(words) != 8 or any(
        not isinstance(w, str) or not re.fullmatch(r"[0-9a-fA-F]{5}", w)
        for w in words
    ):
        raise ValueError("Expected eight words of five hexadecimal digits each")
    return tuple(int(w, 16) for w in words)


def lrc_residual(parts):
    """Table 68. Each set bit marks a column with odd parity, MSB first."""
    parts = tuple(parts)
    if len(parts) != 8 or any(type(p) is not int or not 0 <= p < 2**20 for p in parts):
        raise ValueError("Expected eight unsigned 20-bit integers")
    return reduce(xor, parts)


def _onset(code):
    if code == 0:
        return None
    if code > 10080:
        return "reserved"
    day, minute = divmod(code - 1, 1440)
    weekday = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[day]
    return f"{weekday} {minute // 60:02d}:{minute % 60:02d} UTC"


def _axis(code):
    return round(0.216 * (2500 / 0.216) ** (code / 31), 2)


def fields(payload):
    """Interpret CAMF 1.2 fields A1-A18. Keep instructions and extensions as codes."""
    if not isinstance(payload, str) or not re.fullmatch(r"[01]{122}", payload):
        raise ValueError("Expected exactly 122 binary digits")
    values = []
    start = 0
    for width in WIDTHS:
        values.append(int(payload[start:start + width], 2))
        start += width
    (kind, country, provider, hazard, severity, week, onset, duration,
     library, version, instruction, lat, lon, major, minor, azimuth,
     setting, detail) = values
    return {
        "type": ("Test", "Alert", "Update", "All clear")[kind],
        "country": country,
        "provider": provider,
        "hazard": hazard,
        "severity": ("Unknown", "Moderate", "Severe", "Extreme")[severity],
        "next_week": bool(week),
        "onset": _onset(onset),
        "duration": duration,
        "library": [library, version],
        "instruction_a": instruction >> 5,
        "instruction_b": instruction & 31,
        "lat": round(-90 + 180 * lat / 65535, 4),
        "lon": round(-180 + 360 * lon / 131071, 4),
        "semi_major_km": _axis(major),
        "semi_minor_km": _axis(minor),
        "azimuth_deg": -90 + azimuth * 180 / 64,
        "specific": [setting, detail],
    }


def _extract(bits, lrc_pass, historical):
    # OS SIS ICD 2.3, Table 67. Keep spare bits in the LRC, outside the CAMF.
    if bits[60:64] != "0101":
        raise ValueError("Expected EWSS code 0101 at bits 61-64")
    if lrc_pass:
        return bits[4:60] + bits[64:120] + bits[140:150], "2.3", "lrc-20"
    if not historical:
        return None, None, "lrc-failed"

    # Count all 160 bits, including the code. Bit 160 completes even parity.
    if bits.count("1") % 2 == 0:
        if bits[:21] == "0" * 21 and bits[147:159] == "0" * 12:
            return bits[21:60] + bits[64:147], "2025-07", "overall-even"
        # Algafix's GalileoSARlib CAMF positions, with ones at 131-159 in the ship data.
        if bits[56:60] == "0000" and bits[130:159] == "1" * 29:
            return bits[:56] + bits[64:130], "2025-12", "overall-even"
    return None, None, "unmatched"


def decode(parts, *, historical=False):
    """Decode eight integers in reception order. Historical layouts require opt-in."""
    parts = tuple(parts)
    residual = lrc_residual(parts)
    bits = "".join(f"{p:020b}" for p in parts)
    payload, layout, check = _extract(bits, residual == 0, historical)
    return {
        "notice": NOTICE,
        "icd_2_3": {
            "lrc_pass": residual == 0,
            "expected_part_7_hex": f"{parts[6] ^ residual:05x}",
            "mismatch_hex": f"{residual:05x}",
            "failed_columns": residual.bit_count(),
        },
        "layout": layout,
        "layout_check": check,
        "camf_122_bits": payload,
        "decoded": fields(payload) if payload is not None else None,
    }


def audit(rows):
    """Check that the entire bundle is present before reporting any results."""
    if len(rows) != len(BUNDLED_IDS):
        raise ValueError(f"Expected {len(BUNDLED_IDS)} bundled messages, found {len(rows)}")
    missing = BUNDLED_IDS.difference(row["id"] for row in rows)
    if missing:
        raise ValueError(f"Missing message IDs: {', '.join(sorted(missing))}")

    seen = set()
    counts = Counter()
    layouts = Counter()
    for row in rows:
        parts = parse_hex(row["parts_hex"])
        if parts in seen:
            raise ValueError(f"Duplicate message at {row['id']}")
        seen.add(parts)
        result = decode(parts, historical=True)
        if any(row[key] != value for key, value in result.items()):
            raise ValueError(f"Stored result differs at {row['id']}")
        counts[result["icd_2_3"]["failed_columns"]] += 1
        layouts[result["layout"] or "unmatched"] += 1
    print(NOTICE)
    print(f"ICD 2.3 LRC passed for {counts[0]} of {len(seen)} bundled messages.")
    print(f"Recorded copies: {sum(row['copies'] for row in rows):,}")
    print("Failed columns -> messages:", dict(sorted(counts.items())))
    print("Layouts including inferred patterns:", dict(layouts))


def main():
    parser = argparse.ArgumentParser(description=f"{NOTICE}. Audit the dataset or decode one message.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--id", help="message ID in messages.json")
    group.add_argument("--parts", nargs=8, metavar="HEX", help="eight 20-bit data words")
    parser.add_argument("--historical", action="store_true", help="try inferred layouts after LRC failure")
    args = parser.parse_args()
    try:
        if args.parts is not None:
            words = args.parts
        else:
            rows = json.loads(DATA.read_text(encoding="utf-8"))["messages"]
            if args.id is None:
                if args.historical:
                    parser.error("--historical requires --id or --parts")
                audit(rows)
                return
            words = next((r["parts_hex"] for r in rows if r["id"] == args.id), None)
            if words is None:
                parser.error("unknown message ID")
        result = decode(parse_hex(words), historical=args.historical)
        print(json.dumps(result, indent=2))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
