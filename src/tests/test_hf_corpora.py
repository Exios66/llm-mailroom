import pytest

"""Hugging Face corpus registry — docclass-merged lineage now resolves to the
v9 mailroom-dataset full corpus (the frozen v8 mailroom-corpus stays
resolvable via its Hub commit for historical traces)."""

from pipeline.hf_corpora import (
    FULL_CORPUS_ID,
    FULL_CORPUS_REVISION,
    FULL_CORPUS_SCHEMA,
    HUB_CLASSES,
    adapt_hub_row,
    example_for_class,
    example_rows,
    examples_by_class,
    hub_sample,
    pipeline_corpora,
    resolve_corpus,
    set_active_corpus,
)


def test_v8_full_corpus_is_docclass_merged():
    # hub#65: the docclass-merged slug resolves to the v9 mailroom-dataset
    # full corpus (3,302 rows) — the registry entry tracks the live lineage,
    # not the frozen v8 count.
    corp = resolve_corpus("v8")
    assert corp["id"] == FULL_CORPUS_ID
    assert corp["schema"] == FULL_CORPUS_SCHEMA == "v9"
    assert corp["revision"] == FULL_CORPUS_REVISION
    assert corp["n_docs"] == 3302
    assert corp["pipeline"] is True
    assert tuple(corp["classes"]) == HUB_CLASSES
    assert "merger_agreement" in corp["classes"]
    # v5/v7 aliases resolve to the same slug — the registry carries ONE full
    # corpus entry; the HUB-019 v7 freeze stays resolvable as a Hub commit
    # (bb57c5ad) for historical traces, not as a separate registry surface.
    assert resolve_corpus("v5")["slug"] == "docclass-merged"
    assert resolve_corpus("v7") is resolve_corpus("v8")


def test_pipeline_corpora_include_enron_and_claims():
    slugs = {c["slug"] for c in pipeline_corpora()}
    assert slugs == {
        "docclass-merged",
        "docclass-pilot",
        "enron-correspondence-dedup",
        "cms-desynpuf-insurance-claims",
        "mailroom-cuad-contracts-full",
        "mailroom-cuad-contracts",
    }
    enron = resolve_corpus("enron")
    assert enron["n_docs"] == 247523
    assert enron["classes"] == ("correspondence",)
    assert resolve_corpus("legalbench-full")["pipeline"] is False


def test_class_subclass_pack_covers_every_stratum():
    rows = example_rows()
    strata = {(r["expected"], r.get("expected_subclass") or "") for r in rows}
    assert len(strata) == 48
    by_class = examples_by_class()
    assert set(by_class) == set(HUB_CLASSES)
    merger = example_for_class("merger_agreement")
    assert merger["expected"] == "merger_agreement"
    assert merger["expected_subclass"] in {
        "all_cash", "all_stock", "mixed_cash_stock",
        "mixed_cash_stock_election", "other",
    }
    assert "AGREEMENT" in merger["doc_text"].upper() or "MERGER" in merger["doc_text"].upper()
    contract = example_for_class("contract")
    assert contract["filename"] != merger["filename"]
    sample = hub_sample(contract)
    assert sample["expected_hf_class"] == "contract"
    assert sample["text"]


def test_adapt_enron_and_cuad_rows():
    enron = adapt_hub_row(
        {"filename": "allen-p/_sent_mail/1.", "text": "Here is our forecast"},
        resolve_corpus("enron"),
    )
    assert enron["doc_text"] == "Here is our forecast"
    assert enron["expected"] == "correspondence"
    cuad = adapt_hub_row(
        {
            "id": "cuad-License Agreement",
            "input": '{"doc_text": "LICENSE AGREEMENT between Acme and Beta."}',
            "metadata": {"category": "License_Agreements"},
        },
        resolve_corpus("cuad"),
    )
    assert cuad["expected"] == "contract"
    assert "LICENSE AGREEMENT" in cuad["doc_text"]
    assert cuad["expected_subclass"] == "License_Agreements"


@pytest.mark.parametrize(
    ("statement", "outcome", "is_quality"),
    [
        ("APPROVED - this claim has been adjudicated and paid.", "approved", False),
        ("PARTIAL - some service lines were not covered and were not paid.", "partial", True),
        ("DENIED - no service line on this claim was covered or paid.", "denied", True),
    ],
)
def test_claims_corpus_v2_outcomes_reach_the_expected_fields(statement, outcome, is_quality):
    """v2.0 of the claims corpus is the first with partial and denied claims: each outcome
    must become gold, and only the others count for determination_consistency."""
    from observability.extraction_gt import build_expected_fields
    from observability.honest_gaps import determination_consistency_is_quality
    from scripts.run_hf_pilot import parse_hf_row

    claims = resolve_corpus("claims")
    assert claims["revision"] == "d5c93e68bd281e663fee0dbf9e0ee7e05194504d"  # Hub tag v2.0
    row = {
        "filename": "carrier:1.txt",
        "metadata": {"expected_doc_type": "insurance_claim", "expected_subclass": "carrier"},
        "doc_text": (
            "MEDICARE SUMMARY NOTICE -- PHYSICIAN/SUPPLIER CLAIM (Part B)\nNotice ID: 1\n\n"
            "ITEMIZED SERVICE LINES (1)\n"
            "   1. HCPCS 99212   allowed $0.00   paid $0.00   [Non-covered care]\n\n"
            "ADJUDICATION SUMMARY\n  Claim total paid by Medicare: $0.00\n\n"
            f"COVERAGE DETERMINATION: {statement}\n  Stated outcome (verbatim): {outcome}\n"
        ),
    }
    fields, _ = build_expected_fields(parse_hf_row(adapt_hub_row(row, claims)))
    assert fields["coverage_determination"] == outcome
    assert determination_consistency_is_quality(fields) is is_quality


def test_set_active_corpus_roundtrip():
    try:
        assert set_active_corpus("claims")["slug"] == "cms-desynpuf-insurance-claims"
        assert set_active_corpus("Lucius-Morningstar/docclass-pilot")["slug"] == "docclass-pilot"
    finally:
        set_active_corpus("docclass-merged")


# ---- DMR-061: unpinned corpora warn (live-or-loud) -----------------------

def test_unpinned_corpus_warns_once(caplog):
    """A pipeline corpus with revision: None floats on the Hub tip — the
    guard must warn (once per slug) so the next unpinned ingest is visible."""
    import copy

    import pipeline.hf_corpora as corpora

    corpora._UNPINNED_WARNED.clear()  # warn-once set may be seeded by earlier tests
    # Every pipeline corpus in CORPORA is pinned now (#196); the guard is
    # exercised on a synthetic unpinned entry.
    assert all(c.get("revision") for c in corpora.pipeline_corpora())
    probe = copy.deepcopy(next(c for c in corpora.CORPORA.values() if c.get("pipeline")))
    probe["revision"] = None
    with caplog.at_level("WARNING", logger="llm_mailroom.hf_corpora"):
        for _ in range(2):
            corpora.warn_unpinned(probe)
    assert len([r for r in caplog.records if "UNPINNED" in r.getMessage()]) == 1
    corpora._UNPINNED_WARNED.clear()  # keep other tests un-prefixed


def test_loader_dataset_sha_none_warns(caplog, monkeypatch):
    """dataset_sha() returning None (both API routes dead) must warn — a
    load whose provenance can't name the tip is a degraded load."""
    from pipeline import hf_corpus_loader as loader

    def _dead(url, **_):
        raise RuntimeError("network down")

    monkeypatch.setattr(loader, "_http_get_json", _dead)
    with caplog.at_level("WARNING", logger="llm_mailroom.hf_corpus_loader"):
        sha = loader.dataset_sha()
    assert sha is None
    assert any("hub tip sha" in r.getMessage() for r in caplog.records)


def test_rows_ladder_partial_fetch_raises(monkeypatch):
    """A mid-pagination fetch failure must RAISE — a truncated frame returned
    silently would score a subset of the corpus as if it were the whole."""
    from pipeline import hf_corpus_loader as loader

    calls = {"n": 0}

    def _flaky(url, **_):
        calls["n"] += 1
        if calls["n"] == 1:
            return {"rows": [{"row": {"id": str(i)}} for i in range(100)], "num_rows_total": 1000}
        raise RuntimeError("page fetch failed")

    monkeypatch.setattr(loader, "_http_get_json", _flaky)
    with pytest.raises(RuntimeError, match="TRUNCATED"):
        loader._rows_ladder("repo/x", "config", split="train", revision=None)
