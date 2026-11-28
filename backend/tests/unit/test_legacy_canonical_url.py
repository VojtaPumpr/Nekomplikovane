"""Data loaded before the canonical base moved to mezi-radky.duckdns.org must still be read."""

import json

from cdc_harness.case import CANONICAL_BASE, LEGACY_BASES, canonical_url, case_from_bundle


def test_canonical_url_maps_legacy_base():
    assert canonical_url(LEGACY_BASES[0] + "/sid/pseudonym") == CANONICAL_BASE + "/sid/pseudonym"
    assert canonical_url("http://loinc.org") == "http://loinc.org"
    assert canonical_url(None) == ""


def test_bundle_with_legacy_urls_reads_the_same(syn1_bundle):
    legacy = json.loads(json.dumps(syn1_bundle).replace(CANONICAL_BASE, LEGACY_BASES[0]))
    new, old = case_from_bundle(syn1_bundle), case_from_bundle(legacy)
    assert old.case_id == new.case_id == "SYN-0001"
    assert [(d.id, d.rel_time, d.content) for d in old.documents] == [(d.id, d.rel_time, d.content) for d in new.documents]
    assert old.op_start == new.op_start and old.admission == new.admission
