"""Lucius-Morningstar Hugging Face corpora the mailroom pipeline can ingest.

``Lucius-Morningstar/mailroom-dataset`` (v1, canonically **v9**) is the
targeted full corpus (3,302 documents: CUAD contracts + SEC EDGAR EX-10,
MAUD merger agreements, SEC EDGAR S-1/8-K corporate records, Enron
correspondence sample, CMS insurance claims + the v8 synthetic LOB
expansion — GNOTHEIA property, BDR auto — + INSURBIAS auto narratives).
v9 builds on the v8 base (2,000 rows, frozen as ``mailroom-corpus``) with
the §84 hardened evaluation-contract columns (identity, provenance, matter)
on the `ground_truth` config.
The five-class live taxonomy is unchanged (docs/README.md).

Class × subclass examples come from ``docclass-pilot`` (a deterministic
stratified slice of that parent — every type and every subtype stratum).
Other published Lucius-Morningstar datasets are first-class pipeline inputs
too, including the 247k-row Enron correspondence corpus.

The five-class live taxonomy is final: no retired doc-class remnants are
configured in the taxonomy, dispatch, or prompt surface. Court/DD are
retired.
"""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

_log = logging.getLogger("llm_mailroom.hf_corpora")

_UNPINNED_WARNED: set[str] = set()

ORG = "Lucius-Morningstar"
FULL_CORPUS_SCHEMA = "v9"
# Renamed 2026-09-02 per human directive: the Hub repo was `docclass-merged`
# ("docclass" was always a placeholder) — then `mailroom-corpus` (v8, frozen
# baseline). The v9 build (2026-09-12) publishes the standalone successor
# `mailroom-dataset`; the internal corpus SLUG below stays `docclass-merged`
# (historical traces carry the immutable `source-docclass-merged` tag;
# slug/aliases are plumbing, not identity).
FULL_CORPUS_ID = f"{ORG}/mailroom-dataset"
# Hub tag v9.3 → ccd040f6a1b6b414bdefd161cdc622b68f6dacf8 (2026-11-09; also the
# Hub `main` that day). Rows, document_ids and text are unchanged from v9.1
# (3,302 rows; configs default / ground_truth / bundles / streams / fixtures,
# each with train and test). Ground-truth changes: v9.2 has six
# annotation_method regimes, sec_edgar annotation_source for 91 EX-10
# contracts, related_document_ids on 23 rows, and drops the `_published`
# column (ground_truth is 35 columns); v9.2.1/v9.3 repair corporate labels
# (entity_name, record_type, subject_matter, keywords; 12 records
# re-subclassed), add per-subclass corporate gt_presence keys (37 keys) and
# set merger agreements' expected_specialist to merger_agreement_specialist
# (it was contracts_specialist). The v9.3 tag was re-pointed once on its
# release day, so the pin is the commit itself, not the movable tag (the tag
# object ff4ca546 still resolves to this commit; Hub `main` was also this
# commit on 2026-11-10). Loads record the resolved commit as provenance
# `revision_resolved` (hf_corpus_loader.load_revision_frame).
# Previous pin: tag v9.1 (data commit ed7576b6; the tag now resolves to the
# docs commit bc9eab28 on top of it).
# Pinned per the corpus plan §44 — never evaluate against unpinned main.
FULL_CORPUS_REVISION = "ccd040f6a1b6b414bdefd161cdc622b68f6dacf8"  # Hub tag v9.3
EXAMPLES_ID = f"{ORG}/docclass-pilot"

# Hub HF classes present in mailroom-dataset (v9) — identical to the canonical
# five-class live taxonomy (docs/README.md).
HUB_CLASSES: tuple[str, ...] = (
    "contract",
    "merger_agreement",
    "corporate_record",
    "correspondence",
    "insurance_claim",
)

_REPO = Path(__file__).resolve().parents[2]
_EXAMPLES_JSON = (
    _REPO / "notebooks" / "fixtures" / "huggingface" / "class_subclass_examples.json"
)

CORPORA: dict[str, dict[str, Any]] = {
    "docclass-merged": {
        "slug": "docclass-merged",
        "id": FULL_CORPUS_ID,
        "revision": FULL_CORPUS_REVISION,
        "schema": FULL_CORPUS_SCHEMA,
        "role": "full_corpus",
        "pipeline": True,
        "n_docs": 3302,
        "classes": HUB_CLASSES,
        "gt_config": "ground_truth",
        "row_shape": "docclass",
        "text_field": "doc_text",
        "source_tag": "source-docclass-merged",
    },
    "docclass-pilot": {
        "slug": "docclass-pilot",
        "id": EXAMPLES_ID,
        "revision": "c37469e86b3eec2cdbd0bb205820bddce502af3e",
        "schema": FULL_CORPUS_SCHEMA,
        "role": "class_subclass_examples",
        "pipeline": True,
        "n_docs": 138,
        "n_strata": 48,
        "classes": HUB_CLASSES,
        "gt_config": "ground_truth",
        "row_shape": "docclass",
        "text_field": "doc_text",
        "source_tag": "source-docclass-pilot",
    },
    "enron-correspondence-dedup": {
        "slug": "enron-correspondence-dedup",
        "id": f"{ORG}/enron-correspondence-dedup",
        "revision": "993919b4387f017b2fcff5902102de609ad41464",
        "schema": None,
        "role": "correspondence_full",
        "pipeline": True,
        "n_docs": 247523,
        "classes": ("correspondence",),
        "default_class": "correspondence",
        "gt_config": "ground_truth",
        "row_shape": "enron",
        "text_field": "text",
        "source_tag": "source-enron-correspondence",
    },
    "cms-desynpuf-insurance-claims": {
        "slug": "cms-desynpuf-insurance-claims",
        "id": f"{ORG}/cms-desynpuf-insurance-claims",
        # Hub tag v2.0 (2026-12-30): a new sample of 400 claims (359 train / 41 test),
        # none of them in v1.0 or in mailroom-dataset, so scores do not compare across
        # the pin change. Outcomes are 385 approved, 12 partial and 3 denied; v1.0
        # labelled every claim approved, 4 of them wrongly. Previous pin: tag v1.0
        # (commit 875da3aa1c4cf0220be7e3fe11e489ec7490e840).
        "revision": "d5c93e68bd281e663fee0dbf9e0ee7e05194504d",
        "schema": None,
        "role": "insurance_claims",
        "pipeline": True,
        "n_docs": 400,
        "classes": ("insurance_claim",),
        "default_class": "insurance_claim",
        "gt_config": None,
        "row_shape": "cms_inline",
        "text_field": "doc_text",
        "source_tag": "source-cms-desynpuf",
    },
    "mailroom-cuad-contracts-full": {
        "slug": "mailroom-cuad-contracts-full",
        "id": f"{ORG}/mailroom-cuad-contracts-full",
        "revision": "e69afe340b48133b7173d74b8ad220fcd28a1a6e",
        "schema": None,
        "role": "cuad_contracts",
        "pipeline": True,
        "n_docs": 510,
        "classes": ("contract",),
        "default_class": "contract",
        "gt_config": None,
        "row_shape": "braintrust_mirror",
        "text_field": "input",
        "source_tag": "source-cuad-full",
    },
    "mailroom-cuad-contracts": {
        "slug": "mailroom-cuad-contracts",
        "id": f"{ORG}/mailroom-cuad-contracts",
        "revision": "efdd23644bd70305f44a524953bd60cdeba0a11f",
        "schema": None,
        "role": "cuad_contracts_sample",
        "pipeline": True,
        "n_docs": 50,
        "classes": ("contract",),
        "default_class": "contract",
        "gt_config": None,
        "row_shape": "braintrust_mirror",
        "text_field": "input",
        "source_tag": "source-cuad-sample",
    },
    "legalbench-full": {
        "slug": "legalbench-full",
        "id": f"{ORG}/legalbench-full",
        "revision": "1a13e8f63fb0448b2888d49d9a9d9cadffdeb287",
        "schema": None,
        "role": "legalbench_tasks",
        "pipeline": False,
        "n_docs": None,
        "classes": (),
        "gt_config": None,
        "row_shape": "legalbench_tasks",
        "text_field": None,
        "source_tag": "source-legalbench-full",
        "note": "LegalBench task pack (contract_qa / family_classification), not a "
        "document-pipeline ingest corpus. Run via python -m legalbench.cli.",
    },
}

_ALIASES = {
    "v5": "docclass-merged",
    "v7": "docclass-merged",
    "v8": "docclass-merged",
    "full": "docclass-merged",
    "merged": "docclass-merged",
    # renamed 2026-09-02: Hub repo mailroom-corpus (formerly docclass-merged);
    # 2026-09-12 the v9 successor is published as mailroom-dataset (same shape)
    "corpus": "docclass-merged",
    "mailroom-corpus": "docclass-merged",
    "mailroom-dataset": "docclass-merged",
    "v9": "docclass-merged",
    "examples": "docclass-pilot",
    "pilot": "docclass-pilot",
    "enron": "enron-correspondence-dedup",
    "correspondence": "enron-correspondence-dedup",
    "claims": "cms-desynpuf-insurance-claims",
    "insurance": "cms-desynpuf-insurance-claims",
    "cuad": "mailroom-cuad-contracts-full",
    "cuad-full": "mailroom-cuad-contracts-full",
}

_ACTIVE_SLUG = "docclass-merged"


def warn_unpinned(corpus: dict[str, Any]) -> None:
    """Live-or-loud (DMR-061): a pipeline corpus with ``revision: None`` floats
    on the Hub tip — the next upstream publish silently changes what the next
    run ingests. Warn once per slug; the fix is a pin in ``CORPORA``."""
    slug = str(corpus.get("slug") or "")
    if corpus.get("revision") or slug in _UNPINNED_WARNED:
        return
    _UNPINNED_WARNED.add(slug)
    _log.warning(
        "pipeline corpus %r is UNPINNED (revision: None) — loads float on the "
        "Hub tip and the next upstream publish silently changes the dataset "
        "future runs ingest; pin a revision sha in hf_corpora.py CORPORA",
        slug,
    )


def pipeline_corpora() -> list[dict[str, Any]]:
    return [c for c in CORPORA.values() if c.get("pipeline")]


def resolve_corpus(name: str | None) -> dict[str, Any]:
    """Resolve a slug, alias, or ``Lucius-Morningstar/<slug>`` id."""
    raw = (name or "docclass-merged").strip()
    if raw.startswith(f"{ORG}/"):
        raw = raw.split("/", 1)[1]
    slug = _ALIASES.get(raw, raw)
    if slug not in CORPORA:
        known = ", ".join(sorted(CORPORA))
        raise KeyError(f"unknown Hugging Face corpus {name!r}; known: {known}")
    corpus = CORPORA[slug]
    warn_unpinned(corpus)
    return corpus


def set_active_corpus(name: str | None) -> dict[str, Any]:
    global _ACTIVE_SLUG
    corp = resolve_corpus(name)
    _ACTIVE_SLUG = corp["slug"]
    return corp


def active_corpus() -> dict[str, Any]:
    corp = CORPORA[_ACTIVE_SLUG]
    warn_unpinned(corp)
    return corp


def adapt_hub_row(row: dict[str, Any], corpus: dict[str, Any] | None = None) -> dict[str, Any]:
    """Normalize a Hub row into the mailroom-dataset shape parse_hf_row expects."""
    corp = corpus or active_corpus()
    shape = corp.get("row_shape") or "docclass"
    data = dict(row or {})
    if shape == "braintrust_mirror":
        text = ""
        raw_in = data.get("input") or data.get("doc_text") or ""
        if isinstance(raw_in, str) and raw_in.lstrip().startswith("{"):
            try:
                parsed = json.loads(raw_in)
                if isinstance(parsed, dict):
                    text = str(parsed.get("doc_text") or "")
            except json.JSONDecodeError:
                text = raw_in
        elif isinstance(raw_in, str):
            text = raw_in
        meta = data.get("metadata")
        if isinstance(meta, str):
            try:
                meta = json.loads(meta)
            except json.JSONDecodeError:
                meta = {}
        if not isinstance(meta, dict):
            meta = {}
        family = (
            meta.get("expected_subclass")
            or meta.get("category")
            or (meta.get("applicable_categories") or [None])[0]
            or ""
        )
        if isinstance(family, list):
            family = family[0] if family else ""
        data["filename"] = str(data.get("filename") or data.get("id") or "cuad.txt")
        data["doc_text"] = text
        data["expected"] = data.get("expected") if str(data.get("expected") or "") in HUB_CLASSES else "contract"
        data["expected_subclass"] = str(family or "")
        return data
    if shape == "enron":
        data.setdefault("doc_text", data.get("text") or "")
        if not data.get("expected"):
            data["expected"] = corp.get("default_class") or "correspondence"
        return data
    if shape == "cms_inline":
        data.setdefault("expected", "insurance_claim")
        return data
    field = corp.get("text_field") or "doc_text"
    if field != "doc_text" and not data.get("doc_text"):
        data["doc_text"] = data.get(field) or ""
    if not data.get("expected") and corp.get("default_class"):
        data["expected"] = corp["default_class"]
    return data


@lru_cache(maxsize=1)
def load_example_pack() -> dict[str, Any]:
    """Committed Dataset Viewer snapshot of docclass-pilot class×subclass rows."""
    if not _EXAMPLES_JSON.exists():
        raise FileNotFoundError(
            f"missing Hub example pack {_EXAMPLES_JSON} — class/subtype "
            "examples must come from Lucius-Morningstar/docclass-pilot"
        )
    return json.loads(_EXAMPLES_JSON.read_text(encoding="utf-8"))


def example_rows() -> list[dict[str, Any]]:
    pack = load_example_pack()
    return list(pack.get("examples") or [])


def example_for_class(doc_class: str, *, subclass: str | None = None) -> dict[str, Any]:
    """One Hub example for a class (optionally a specific subclass)."""
    rows = example_rows()
    if subclass:
        want = str(subclass).strip()
        hits = [
            r for r in rows
            if r.get("expected") == doc_class and str(r.get("expected_subclass") or "") == want
        ]
        if hits:
            return hits[0]
    for row in rows:
        if row.get("expected") == doc_class:
            return row
    raise KeyError(f"no Hub example for class {doc_class!r} subclass={subclass!r}")


def examples_by_class() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in example_rows():
        cls = str(row.get("expected") or "")
        if cls and cls not in out:
            out[cls] = row
    return out


def hub_sample(row: dict[str, Any]) -> dict[str, Any]:
    """Shape a pack row into the HF-pilot sample dict."""
    text = str(row.get("doc_text") or "")
    return {
        "filename": str(row.get("filename") or "doc.txt"),
        "text": text,
        "expected_hf_class": str(row.get("expected") or ""),
        "expected_subclass": str(row.get("expected_subclass") or ""),
        "chars": int(row.get("chars") or len(text)),
    }
