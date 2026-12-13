"""Extraction, cleaning, metadata, sections, tokenization, chunking."""

from __future__ import annotations

import pytest

from app.core.errors import IngestionError
from app.nlp import metadata as md
from app.nlp.chunking import chunk_paragraphs
from app.nlp.cleaning import clean_document, normalize_text
from app.nlp.extraction import extract_pdf
from app.nlp.references import split_references
from app.nlp.sections import canonical_heading, segment
from app.nlp.sentences import split_sentences

# ------------------------------------------------------------------ extraction


def test_extract_pages_and_text(pdfs):
    ex = extract_pdf(pdfs["plant"])
    assert ex.page_count == 3 and len(ex.pages) == 3
    assert [p.number for p in ex.pages] == [1, 2, 3]
    assert "PlantLite" in ex.text and "Related Work" in ex.text
    assert not ex.used_ocr


def test_two_column_reading_order(pdfs):
    ex = extract_pdf(pdfs["legal"])
    text = ex.pages[0].text
    # left column finishes (Related Work paragraph) before the right column starts ("3 Methods" lives in the right column)
    assert text.index("2 Related Work") < text.index("sparse patterns") < text.index("3 Methods")
    # headers/footers are kept at the page edges, not in the middle of the body
    assert text.index("Journal of Offline Research") < text.index("Transformer-Based")
    assert text.rstrip().endswith("1")  # footer "Proc. LegalNLP 2023 - 1" is last


def test_encrypted_pdf_fails_with_code(pdfs):
    with pytest.raises(IngestionError) as e:
        extract_pdf(pdfs["encrypted"])
    assert e.value.code == "encrypted_pdf"


def test_corrupted_pdf_fails_with_code(pdfs):
    with pytest.raises(IngestionError) as e:
        extract_pdf(pdfs["corrupted"])
    assert e.value.code == "corrupted_pdf"


def test_empty_pdf_never_ready(pdfs):
    with pytest.raises(IngestionError) as e:
        extract_pdf(pdfs["empty"])
    assert e.value.code == "no_extractable_text"


def test_scanned_pdf_without_ocr_explains_how_to_enable(pdfs):
    with pytest.raises(IngestionError) as e:
        extract_pdf(pdfs["scanned"], ocr=None)
    assert e.value.code == "ocr_unavailable"
    assert "OCR_ENABLED" in e.value.message and "tesseract" in e.value.message.lower()


class StubOcrEngineForTests:
    """TEST-ONLY stand-in for Tesseract: exercises the OCR code path of the extractor (not Tesseract itself)."""

    usable = True
    languages = "eng"

    def ocr_page(self, page) -> str:
        return "Recognised text of a scanned research paper about plant disease detection with convolutional networks."


def test_scanned_pdf_with_working_ocr_engine_is_extracted(pdfs):
    ex = extract_pdf(pdfs["scanned"], ocr=StubOcrEngineForTests())
    assert ex.used_ocr and ex.ocr_pages == [1] and ex.pages[0].ocr and "scanned research paper" in ex.text


def test_ocr_that_recognises_nothing_fails_as_no_text(pdfs):
    class Blank(StubOcrEngineForTests):
        def ocr_page(self, page) -> str:
            return "  "

    with pytest.raises(IngestionError) as e:
        extract_pdf(pdfs["scanned"], ocr=Blank())
    assert e.value.code == "no_extractable_text"


def test_ocr_engine_error_is_ocr_failed(pdfs):
    class Broken(StubOcrEngineForTests):
        def ocr_page(self, page) -> str:
            raise RuntimeError("tesseract crashed")

    with pytest.raises(IngestionError) as e:
        extract_pdf(pdfs["scanned"], ocr=Broken())
    assert e.value.code == "ocr_failed"


def test_ocr_availability_is_detected_not_assumed(monkeypatch):
    from app.nlp.ocr import OcrEngine

    eng = OcrEngine(enabled=True, tesseract_cmd="/definitely/not/tesseract")
    st = eng.status()
    assert st.enabled and not st.available and st.error
    assert not eng.usable


# ------------------------------------------------------------------ cleaning


def test_normalize_ligatures_and_soft_hyphen():
    assert normalize_text("eﬃcient ﬁne con­trol") == "efficient fine control"


def test_cleaning_removes_repeated_headers_footers_and_dehyphenates(pdfs):
    ex = extract_pdf(pdfs["plant"])
    cd = clean_document(ex.pages)
    assert "Journal of Offline Research" not in cd.full_text
    assert not any(line.strip().startswith("Page ") for line in cd.full_text.splitlines())
    assert cd.stats.headers_footers_removed >= 6  # header + footer on 3 pages
    assert cd.stats.hyphenations_fixed >= 5
    assert "convolutional" in cd.full_text and "convo-" not in cd.full_text
    assert "classification" in cd.full_text and "classifi-" not in cd.full_text
    assert cd.stats.chars_after < cd.stats.chars_before


def test_cleaning_keeps_page_mapping(pdfs):
    ex = extract_pdf(pdfs["plant"])
    cd = clean_document(ex.pages)
    assert [p for p, _, _ in cd.page_spans] == [1, 2, 3]
    off = cd.full_text.index("Limitations")
    assert cd.page_at(off) == 3 or cd.page_at(off) == 2
    assert cd.page_at(0) == 1


# ------------------------------------------------------------------ metadata & sections


def test_metadata_title_authors_year_keywords(pdfs):
    ex = extract_pdf(pdfs["plant"])
    title, idx = md.title_from_layout(ex)
    assert title.startswith("Lightweight") and title.endswith("Mobile Devices")
    assert md.authors_from_layout(ex, idx) == ["Anika Rahman", "Daniel Okafor", "Mei Lin Zhou"]
    assert md.extract_year(ex) == 2023
    kws = md.explicit_keywords("Abstract\n\nblah\n\nKeywords: plant disease detection, convolutional neural networks, mobile deployment\n\nIntro")
    assert kws == ["plant disease detection", "convolutional neural networks", "mobile deployment"]


def test_authors_never_invented_when_absent():
    assert md._parse_names("Department of Computer Science") is None
    assert md._parse_names("The model reaches high accuracy") is None
    assert md.authors_from_layout(type("E", (), {"pages": []})(), -1) == []


def test_sane_pdf_title():
    assert md.sane_pdf_title("Microsoft Word - paper.docx") is None
    assert md.sane_pdf_title("untitled") is None
    assert md.sane_pdf_title("A Study of Offline Retrieval Systems") == "A Study of Offline Retrieval Systems"


def test_sections_abstract_and_references(pdfs):
    cd = clean_document(extract_pdf(pdfs["plant"]).pages)
    paras, spans = segment(cd)
    names = [s.name for s in spans]
    for expected in ("Abstract", "Introduction", "Related Work", "Methods", "Experiments", "Results", "Limitations", "Conclusion", "References"):
        assert expected in names
    assert names[-1] == "References"
    abstract = md.extract_abstract(paras)
    assert abstract and abstract.startswith("Early detection of plant diseases") and "Keywords" not in abstract
    refs = split_references(paras)
    assert len(refs) == 4 and refs[0].startswith("K. He")


def test_heading_detection_rules():
    assert canonical_heading("1 Introduction") == "Introduction"
    assert canonical_heading("RELATED WORK") == "Related Work"
    assert canonical_heading("4.2 Experimental Setup") == "Experiments"
    assert canonical_heading("Conclusion and Future Work") == "Conclusion"
    assert canonical_heading("Results show that the model works well in practice and beyond") is None
    assert canonical_heading("the results") is None


def test_tfidf_keywords_are_extracted_terms(pdfs):
    cd = clean_document(extract_pdf(pdfs["plant"]).pages)
    paras, _ = segment(cd)
    kws = md.tfidf_keywords([p.text for p in paras if p.section != "References"])
    body = cd.full_text.lower()
    assert kws and all(any(w in body for w in k.split()) for k in kws)


def test_sentence_splitter_protects_abbreviations():
    s = [x[0] for x in split_sentences("Smith et al. showed this (see Fig. 3). A second sentence follows. The end.")]
    assert len(s) == 3 and s[0].startswith("Smith et al. showed")


# ------------------------------------------------------------------ tokenization & chunking


def test_tokenizer_counts_and_samples(embedder):
    counts = embedder.count_tokens(["hello world", "Tokenization of research papers"])
    assert counts[0] == 2 and counts[1] >= 4
    sample = embedder.tokenize_sample("Unbelievably convolutional networks", 48)
    assert sample and all(isinstance(t, str) for t in sample)
    assert any(t.startswith("##") for t in sample)  # real wordpieces


def _chunks(pdfs, key, embedder, size=120, overlap=30):
    cd = clean_document(extract_pdf(pdfs[key]).pages)
    paras, _ = segment(cd)
    return cd, chunk_paragraphs(paras, cd.full_text, embedder.count_tokens, size, overlap)


def test_chunk_size_never_exceeded_and_traceable(pdfs, embedder):
    cd, chunks = _chunks(pdfs, "plant", embedder)
    assert chunks
    for c in chunks:
        assert 0 < c.token_count <= 120
        assert c.text == cd.full_text[c.char_start : c.char_end]
        assert 1 <= c.page_start <= c.page_end <= 3
        assert c.page_start == cd.page_at(c.char_start)
        assert c.section != "References"
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_chunk_overlap_is_sentence_aligned_and_real(pdfs, embedder):
    _, chunks = _chunks(pdfs, "plant", embedder, size=80, overlap=30)
    overlapped = 0
    for a, b in zip(chunks, chunks[1:], strict=False):
        if a.section == b.section and b.char_start < a.char_end:
            overlapped += 1
            shared = a.text[b.char_start - a.char_start :]
            assert b.text.startswith(shared)
            assert embedder.count_tokens([shared])[0] <= 30
    assert overlapped >= 1


def test_chunks_do_not_cross_sections_and_exclude_references(pdfs, embedder):
    cd, chunks = _chunks(pdfs, "legal", embedder, size=200, overlap=40)
    assert "Kornilova" not in " ".join(c.text for c in chunks)
    assert {c.section for c in chunks} >= {"Abstract", "Introduction", "Methods", "Conclusion"}


def test_chunking_splits_long_paragraph_on_sentences(embedder):
    from app.nlp.sections import Paragraph

    sent = "This sentence talks about neural networks and training data in some detail. "
    text = sent * 30
    paras = [Paragraph(text.strip(), 0, len(text.strip()), 1, "Methods")]
    chunks = chunk_paragraphs(paras, text.strip(), embedder.count_tokens, 64, 16)
    assert len(chunks) > 3
    assert all(c.token_count <= 64 for c in chunks)
    assert all(c.text.strip().endswith(".") for c in chunks)  # cut on sentence boundaries


def test_chunking_overlap_validation(embedder):
    with pytest.raises(ValueError):
        chunk_paragraphs([], "", embedder.count_tokens, 50, 50)
