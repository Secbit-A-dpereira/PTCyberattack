#!/usr/bin/env python3
"""Parity and payload size verification tests for index-data.json and base-contracts.json."""
import gzip
import importlib.util
import json
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

ALLOWED_TOP_KEYS = {"updatedAt", "incidents"}
ALLOWED_INCIDENT_KEYS = {
    "id", "entity", "occurredOn", "dateLabel", "sector", "district", "region",
    "attackType", "status", "summary", "sourceName", "sourceUrl", "baseGov",
}
UNUSED_TOP_KEYS = {"resumo", "geography", "baseGov", "source", "title", "year"}
UNUSED_INCIDENT_KEYS = {
    "actor", "dataExposure", "defacement", "disclosedOn",
    "updatedOn", "sources", "timeline",
}


def load_gerar_resumo():
    spec = importlib.util.spec_from_file_location(
        "gerar_resumo", BASE_DIR / "gerar-resumo.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestIndexData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data_raw = (BASE_DIR / "data.json").read_bytes()
        cls.index_raw = (BASE_DIR / "index-data.json").read_bytes()
        cls.contracts_raw = (BASE_DIR / "base-contracts.json").read_bytes()
        cls.data = json.loads(cls.data_raw.decode("utf-8"))
        cls.index_data = json.loads(cls.index_raw.decode("utf-8"))
        cls.base_contracts = json.loads(cls.contracts_raw.decode("utf-8"))
        cls.mod = load_gerar_resumo()

    def test_zero_unused_top_level_keys(self):
        self.assertEqual(set(self.index_data.keys()), ALLOWED_TOP_KEYS)
        self.assertTrue(UNUSED_TOP_KEYS.isdisjoint(self.index_data.keys()))

    def test_updated_at_and_incident_count_parity(self):
        self.assertEqual(self.index_data["updatedAt"], self.data["updatedAt"])
        self.assertEqual(
            len(self.index_data["incidents"]),
            len(self.data["incidents"]),
        )

    def test_incident_field_parity_and_zero_unused_keys(self):
        for orig, slim in zip(self.data["incidents"], self.index_data["incidents"]):
            slim_keys = set(slim.keys())
            self.assertTrue(
                slim_keys.issubset(ALLOWED_INCIDENT_KEYS),
                f"Unexpected keys in incident {orig['id']}: {slim_keys - ALLOWED_INCIDENT_KEYS}",
            )
            self.assertTrue(
                UNUSED_INCIDENT_KEYS.isdisjoint(slim_keys),
                f"Unused keys leaked in incident {orig['id']}: {slim_keys & UNUSED_INCIDENT_KEYS}",
            )
            for k in ALLOWED_INCIDENT_KEYS:
                if k not in orig:
                    self.assertNotIn(k, slim)
                    continue
                if k == "baseGov":
                    orig_bg = orig["baseGov"]
                    slim_bg = slim["baseGov"]
                    self.assertNotIn("contracts", slim_bg)
                    expected_bg = {bk: bv for bk, bv in orig_bg.items() if bk != "contracts"}
                    self.assertEqual(slim_bg, expected_bg)
                else:
                    self.assertEqual(slim[k], orig[k])

    def test_base_contracts_parity(self):
        expected = {}
        for inc in self.data["incidents"]:
            bg = inc.get("baseGov")
            if isinstance(bg, dict) and bg.get("count", 0) > 0:
                expected[str(inc["id"])] = bg["contracts"]
        self.assertEqual(set(self.base_contracts.keys()), set(expected.keys()))
        total_contracts = 0
        for inc_id, contracts in expected.items():
            self.assertEqual(self.base_contracts[inc_id], contracts)
            total_contracts += len(contracts)
        self.assertEqual(total_contracts, self.data["baseGov"]["contracts"])

    def test_files_match_generator_output_and_are_minified(self):
        expected_index = json.dumps(
            self.mod.build_index_data(self.data),
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        expected_contracts = json.dumps(
            self.mod.build_base_contracts(self.data),
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        self.assertEqual(self.index_raw, expected_index)
        self.assertEqual(self.contracts_raw, expected_contracts)

    def test_raw_and_gzip9_size_reductions(self):
        data_raw_len = len(self.data_raw)
        index_raw_len = len(self.index_raw)
        data_gz_len = len(gzip.compress(self.data_raw, 9))
        index_gz_len = len(gzip.compress(self.index_raw, 9))

        raw_savings = 1.0 - (index_raw_len / data_raw_len)
        gz_savings = 1.0 - (index_gz_len / data_gz_len)

        self.assertGreaterEqual(
            raw_savings, 0.65,
            f"Expected >=65% raw savings, got {raw_savings:.2%} ({index_raw_len} vs {data_raw_len} B)",
        )
        self.assertGreaterEqual(
            gz_savings, 0.55,
            f"Expected >=55% gzip-9 savings, got {gz_savings:.2%} ({index_gz_len} vs {data_gz_len} B)",
        )

    def test_canonical_data_json_intact(self):
        for key in ("resumo", "geography", "baseGov", "incidents"):
            self.assertIn(key, self.data)
        self.assertTrue(
            any("timeline" in inc and "sources" in inc for inc in self.data["incidents"])
        )
        self.assertTrue(
            any(
                isinstance(inc.get("baseGov"), dict) and inc["baseGov"].get("contracts")
                for inc in self.data["incidents"]
            )
        )


if __name__ == "__main__":
    unittest.main()
