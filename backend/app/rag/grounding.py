"""Sentence-level grounding check (a PROXY for faithfulness, not an entailment judgement).

A claim sentence counts as *supported* when, for at least one of the chunks it cites (or, for an uncited sentence,
any chunk of the context):
  * max cosine(sentence, chunk / chunk sentence / adjacent sentence pair) >= GROUNDING_SIM_THRESHOLD  (semantic closeness), AND
  * lexical overlap >= GROUNDING_LEX_THRESHOLD  (share of the sentence's content words found in the chunk).
faithfulness = supported sentences / checked sentences.  It detects off-topic or invented content well and subtle
contradictions poorly; see docs/EVALUATION.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

from app.nlp.sentences import split_sentences
from app.rag.citations import MARKER_RE, attach_trailing_markers, extract_refs
from app.rag.context import Source

_STOP = set(
    ["the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "by", "from", "at", "as", "is", "are", "was", "were", "be", "been", "being", "this", "that", "these", "those", "it", "its", "their", "there", "which", "who", "whom", "whose", "what", "when", "where", "how", "than", "then", "also", "can", "could", "may", "might", "will", "would", "should", "not", "no", "nor", "but", "if", "into", "over", "under", "between", "among", "about", "above", "below", "using", "used", "use", "based", "such", "more", "most", "less", "least", "very", "our", "we", "they", "them", "paper", "study"]
)
_NO_CLAIM = re.compile(r"(not reported|do not provide enough evidence|does not provide enough evidence|no evidence|insufficient evidence)", re.I)
_WORD = re.compile(r"[a-z0-9][a-z0-9\-]{2,}")


def content_words(text: str) -> set[str]:
    return {w.rstrip("s") if len(w) > 4 else w for w in _WORD.findall(text.lower()) if w not in _STOP}


def lexical_overlap(sentence: str, chunk_texts: list[str]) -> float:
    words = content_words(sentence)
    if not words:
        return 0.0
    pool: set[str] = set()
    for t in chunk_texts:
        pool |= content_words(t)
    return len(words & pool) / len(words)


def claim_sentences(text: str) -> list[tuple[str, list[str]]]:
    """[(sentence without markers, cited refs)] for sentences that make a checkable claim."""
    out: list[tuple[str, list[str]]] = []
    for raw in re.split(r"\n+", text):
        line = re.sub(r"^\s*(?:[-*•]|\d+[.)]|#+)\s*", "", raw).strip()
        if not line:
            continue
        line = attach_trailing_markers(re.sub(r"\*\*|__", "", line))
        for sent, _, _ in split_sentences(line):
            refs = extract_refs(sent)
            clean = re.sub(r"\s+", " ", MARKER_RE.sub("", sent)).strip()
            if len(clean.split()) < 6 or clean.endswith("?") or _NO_CLAIM.search(clean):
                continue
            out.append((clean, refs))
    return out


@dataclass
class SentenceVerdict:
    sentence: str
    refs: list[str]
    supported: bool
    sim: float
    lexical: float
    per_ref: dict[str, bool] = field(default_factory=dict)


@dataclass
class GroundingResult:
    checked: int = 0
    supported: int = 0
    verdicts: list[SentenceVerdict] = field(default_factory=list)

    @property
    def unsupported(self) -> int:
        return self.checked - self.supported

    @property
    def faithfulness(self) -> float | None:
        return round(self.supported / self.checked, 4) if self.checked else None

    def merge(self, other: GroundingResult) -> None:
        self.checked += other.checked
        self.supported += other.supported
        self.verdicts.extend(other.verdicts)


class GroundingChecker:
    def __init__(self, embedder, docs_repo, sim_threshold: float, lex_threshold: float):
        self.embedder, self.docs, self.sim_t, self.lex_t = embedder, docs_repo, sim_threshold, lex_threshold
        self._windows: dict[int, np.ndarray] = {}

    def _chunk_windows(self, src: Source) -> np.ndarray:
        """Embeddings of every sentence and adjacent sentence pair of a chunk (claims are compared at that granularity,
        because a one-sentence claim is naturally far from the mean embedding of a 200-token chunk)."""
        if src.chunk_id not in self._windows:
            sents = [s for s, _, _ in split_sentences(src.text)] or [src.text]
            wins = sents + [f"{a} {b}" for a, b in zip(sents, sents[1:], strict=False)]
            self._windows[src.chunk_id] = self.embedder.encode_documents(wins)
        return self._windows[src.chunk_id]

    def check(self, text: str, sources: dict[str, Source], context_refs: list[str] | None = None) -> GroundingResult:
        """`sources` = every Source that may be cited; `context_refs` = refs visible to this text (default: all)."""
        result = GroundingResult()
        sentences = claim_sentences(text)
        if not sentences:
            return result
        visible = [r for r in (context_refs if context_refs is not None else list(sources)) if r in sources]
        if not visible:
            result.checked = len(sentences)
            result.verdicts = [SentenceVerdict(s, r, False, 0.0, 0.0) for s, r in sentences]
            return result
        vecs = self.docs.get_vectors([sources[r].chunk_id for r in visible])
        sent_vecs = self.embedder.encode_documents([s for s, _ in sentences])
        for (sent, refs), sv in zip(sentences, sent_vecs, strict=True):
            cited = [r for r in refs if r in sources] or visible
            per_ref: dict[str, bool] = {}
            best_sim, best_lex, ok = 0.0, 0.0, False
            for r in cited:
                v = vecs.get(sources[r].chunk_id)
                sim = float(np.dot(sv, v)) if v is not None else 0.0
                sim = max(sim, float((self._chunk_windows(sources[r]) @ sv).max()))
                lex = lexical_overlap(sent, [sources[r].text])
                good = sim >= self.sim_t and lex >= self.lex_t
                per_ref[r] = good
                if good:
                    ok = True
                if sim + lex > best_sim + best_lex:
                    best_sim, best_lex = sim, lex
            result.checked += 1
            result.supported += int(ok)
            result.verdicts.append(SentenceVerdict(sent, refs, ok, round(best_sim, 3), round(best_lex, 3), per_ref))
        return result

    def attribute(self, text: str, sources: dict[str, Source], visible: list[str]) -> str:
        """Code-side citation attribution for structured steps: a sentence the model left uncited is kept only if it is
        grounded in a visible chunk, and then cited with the best-supporting chunk. Unsupported uncited sentences are dropped.
        Cited sentences are left untouched (the validator and the faithfulness proxy judge those)."""
        out: list[str] = []
        pending = [(raw, ln) for raw in re.split(r"\n+", text) for ln in [raw.strip()] if ln]
        for _raw, line in pending:
            for sent, _, _ in split_sentences(attach_trailing_markers(line)):
                if extract_refs(sent):
                    out.append(sent)
                    continue
                clean = re.sub(r"\s+", " ", sent).strip()
                if len(clean.split()) < 4 or not visible:
                    continue
                sv = self.embedder.encode_documents([clean])[0]
                best_ref, best = None, 0.0
                for r in visible:
                    sim = float((self._chunk_windows(sources[r]) @ sv).max())
                    lex = lexical_overlap(clean, [sources[r].text])
                    if sim >= self.sim_t and lex >= self.lex_t and sim + lex > best:
                        best_ref, best = r, sim + lex
                if best_ref:
                    out.append(re.sub(r"([.!?])?\s*$", f" [{best_ref}]\\1", clean, count=1))
        return " ".join(out)
