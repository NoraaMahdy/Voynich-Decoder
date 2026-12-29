from __future__ import annotations

import csv
import json
import math
import random
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

import regex as unicode_regex

SPACE = "<SPACE>"
OTHER = "<UNMAPPED>"


def graphemes(text: str) -> list[str]:
    """Split Unicode text into extended grapheme clusters (not bytes/code units)."""
    return unicode_regex.findall(r"\X", unicodedata.normalize("NFC", text))


def source_tokens(text: str) -> list[str]:
    tokens: list[str] = []
    for cluster in graphemes(text):
        if cluster.isspace():
            if not tokens or tokens[-1] != SPACE:
                tokens.append(SPACE)
            continue
        # Punctuation is treated as a word boundary; letters, marks, and digits are retained.
        categories = [unicodedata.category(ch)[0] for ch in cluster]
        if categories and all(c in {"P", "Z", "C"} for c in categories):
            if not tokens or tokens[-1] != SPACE:
                tokens.append(SPACE)
        else:
            tokens.append(cluster)
    while tokens and tokens[-1] == SPACE:
        tokens.pop()
    return tokens


def read_text_files(paths: Iterable[str | Path]) -> list[list[str]]:
    sequences: list[list[str]] = []
    for raw_path in paths:
        path = Path(raw_path)
        text = path.read_text(encoding="utf-8", errors="replace")
        tokens = source_tokens(text)
        # Keep separate files separate to prevent artificial cross-file n-grams.
        if tokens:
            sequences.append(tokens)
    if not sequences:
        raise ValueError("لا توجد نصوص رقمية قابلة للقراءة للمجموعة المختارة.")
    return sequences


def read_glyph_sequences(path: str | Path) -> dict[str, list[list[str]]]:
    """Read neutral glyph IDs produced from manually reviewed image crops."""
    grouped: dict[str, list[tuple[int, list[str]]]] = defaultdict(list)
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"page_id", "line_id", "sequence"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("glyph_sequences.csv must contain page_id,line_id,sequence")
        for row in reader:
            page = (row.get("page_id") or "").strip()
            line = (row.get("line_id") or "").strip()
            raw = (row.get("sequence") or "").strip()
            if not page or not raw:
                continue
            tokens = raw.split()
            grouped[page].append((len(grouped[page]), tokens))
    return {page: [tokens for _, tokens in sorted(lines)] for page, lines in grouped.items()}


def _ngrams(sequences: list[list[str]], order: int) -> Counter:
    counter: Counter = Counter()
    for seq in sequences:
        if len(seq) < order:
            continue
        for i in range(len(seq) - order + 1):
            gram = tuple(seq[i:i + order])
            if any(t == OTHER for t in gram):
                continue
            counter[gram] += 1
    return counter


def _map_counter(counter: Counter, mapping: dict[str, str]) -> Counter:
    result: Counter = Counter()
    for gram, count in counter.items():
        converted = tuple(SPACE if token == SPACE else mapping.get(token, OTHER) for token in gram)
        if OTHER not in converted:
            result[converted] += count
    return result


def _js_divergence(a: Counter, b: Counter) -> float:
    total_a, total_b = sum(a.values()), sum(b.values())
    if total_a == 0 or total_b == 0:
        return 1.0
    keys = sorted(set(a) | set(b), key=repr)  # deterministic: set order made scores non-reproducible
    divergence = 0.0
    for key in keys:
        p = a.get(key, 0) / total_a
        q = b.get(key, 0) / total_b
        m = (p + q) / 2
        if p:
            divergence += 0.5 * p * math.log2(p / m)
        if q:
            divergence += 0.5 * q * math.log2(q / m)
    return divergence


def _score(mapping: dict[str, str], source_ng: dict[int, Counter], target_ng: dict[int, Counter]) -> float:
    weights = {1: 0.15, 2: 0.35, 3: 0.50}
    score = 0.0
    total_weight = 0.0
    for order, weight in weights.items():
        if not source_ng.get(order) or not target_ng.get(order):
            continue
        mapped = _map_counter(source_ng[order], mapping)
        score += weight * _js_divergence(mapped, target_ng[order])
        total_weight += weight
    return score / total_weight if total_weight else 1.0


def _target_split(pages: dict[str, list[list[str]]]) -> tuple[list[list[str]], list[list[str]], list[str], list[str]]:
    ids = sorted(pages)
    if len(ids) < 2:
        return [line for page in ids for line in pages[page]], [], ids, []
    # Deterministic held-out pages, not random line fragments from the same page.
    test_ids = [page for i, page in enumerate(ids) if (i % 5) == 0]
    if len(test_ids) == len(ids):
        test_ids = [ids[-1]]
    train_ids = [page for page in ids if page not in set(test_ids)]
    return ([line for page in train_ids for line in pages[page]],
            [line for page in test_ids for line in pages[page]], train_ids, test_ids)


def _build_ngram_sets(sequences: list[list[str]], max_unique: int = 20000) -> dict[int, Counter]:
    result = {}
    for order in (1, 2, 3):
        counts = _ngrams(sequences, order)
        if len(counts) > max_unique:
            counts = Counter(dict(counts.most_common(max_unique)))
        result[order] = counts
    return result


def _fit_one(source_ng: dict[int, Counter], target_ng: dict[int, Counter], source_vocab: list[str],
             glyph_ids: list[str], steps: int, seed: int) -> tuple[dict[str, str], float]:
    rng = random.Random(seed)
    mapping = {token: rng.choice(glyph_ids) for token in source_vocab}
    current = _score(mapping, source_ng, target_ng)
    best_map, best_score = dict(mapping), current
    # Random-restart simulated annealing on n-gram distribution distance.
    for step in range(max(1, steps)):
        token = rng.choice(source_vocab)
        old = mapping[token]
        proposal = rng.choice(glyph_ids)
        if proposal == old:
            continue
        mapping[token] = proposal
        score = _score(mapping, source_ng, target_ng)
        progress = step / max(1, steps - 1)
        temperature = 0.035 * (1.0 - progress) + 0.001
        accept = score < current or rng.random() < math.exp(min(0.0, (current - score) / temperature))
        if accept:
            current = score
        else:
            mapping[token] = old
        if current < best_score:
            best_score, best_map = current, dict(mapping)
    return best_map, best_score


def fit_language_mapping(language_id: str, corpus_paths: list[str | Path], glyph_sequences_csv: str | Path,
                         output_dir: str | Path, steps: int = 600, max_source_symbols: int = 128,
                         seed: int = 20261226) -> dict:
    """Fit a grapheme-to-glyph many-to-one mapping, with page-level holdout.

    This is one step in a tool whose goal is solving the manuscript and its language.
    It tests one explicit model class (logographic, abugida, syllabic, mixed, and
    multi-symbol encodings need their own model classes). What it produces is a
    distributional divergence score, and that score is what ranks the candidate
    languages on the way to a reading; zero words are read so far.
    """
    source_sequences = read_text_files(corpus_paths)
    source_frequency = Counter(token for seq in source_sequences for token in seq if token != SPACE)
    vocab = [token for token, _ in source_frequency.most_common(max_source_symbols)]
    if len(vocab) < 2:
        raise ValueError("النص المصدر لا يحتوي عددًا كافيًا من وحدات كتابية مختلفة.")

    pages = read_glyph_sequences(glyph_sequences_csv)
    train_lines, test_lines, train_pages, test_pages = _target_split(pages)
    all_glyphs = sorted({g for lines in pages.values() for line in lines for g in line if g != SPACE})
    if len(all_glyphs) < 2:
        raise ValueError("لم تُعثر على رمزين بصريين محايدين على الأقل في تسلسل الصور المُراجع.")

    source_ng = _build_ngram_sets(source_sequences)
    train_ng = _build_ngram_sets(train_lines)
    mapping, train_score = _fit_one(source_ng, train_ng, vocab, all_glyphs, steps, seed)
    test_score = None
    if test_lines:
        test_ng = _build_ngram_sets(test_lines)
        test_score = _score(mapping, source_ng, test_ng)

    # Random mapping baseline is diagnostic only; it is NOT a significance test.
    baseline_scores = []
    for i in range(20):
        rng = random.Random(seed + i + 1)
        random_map = {token: rng.choice(all_glyphs) for token in vocab}
        baseline_scores.append(_score(random_map, source_ng, _build_ngram_sets(test_lines or train_lines)))
    baseline = sum(baseline_scores) / len(baseline_scores)

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    map_path = output / f"mapping_{language_id.replace(':', '_')}.csv"
    with map_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["source_grapheme", "target_glyph_id", "source_frequency", "model"])
        writer.writeheader()
        for token in vocab:
            writer.writerow({"source_grapheme": token, "target_glyph_id": mapping[token],
                             "source_frequency": source_frequency[token],
                             "model": "grapheme_to_glyph_many_to_one"})
    total_chars = sum(source_frequency.values())
    mapped_chars = sum(source_frequency[token] for token in vocab)
    report = {
        "language_id": language_id,
        "model": "grapheme_to_glyph_many_to_one",
        "source_files": [str(Path(p)) for p in corpus_paths],
        "source_grapheme_types_total": len(source_frequency),
        "source_grapheme_types_mapped": len(vocab),
        "source_token_coverage": mapped_chars / total_chars if total_chars else 0,
        "target_glyph_inventory": len(all_glyphs),
        "target_pages_total": len(pages),
        "training_pages": train_pages,
        "held_out_pages": test_pages,
        "training_js_divergence": train_score,
        "held_out_js_divergence": test_score,
        "random_untrained_mapping_baseline_mean": baseline,
        "random_baseline_note": "Diagnostic only; not a p-value and not a matched optimized null model.",
        "mapping_csv": str(map_path),
        "interpretation_warning": "خطوة قياس في أداة هدفها حل المخطوطة واللغة: نموذج إحلال حرف/عنقود كتابي إلى رمز مخطوط، والرقم مقياس تباعد توزيعات بيترتب بيه اللغات المرشحة في طريق القراءة؛ صفر كلمات مقروءة لحد دلوقتي.",
    }
    report_path = output / f"comparison_{language_id.replace(':', '_')}.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
