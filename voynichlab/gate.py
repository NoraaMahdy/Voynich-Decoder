"""Known-answer gate for Decoder.

Design from Claude's known_cipher_fixed_solver.py (symbol -> one distinct
letter, trigram model, pairwise-swap hill climbing), with the declared
defects fixed:
  - relative paths (resolved from this file's location, no /tmp, no cwd deps)
  - no letter-inventory leak: the inventory comes from the training half only;
    test units unseen in training are dropped and counted, never leaked
  - multiple key seeds and multiple solver restarts per seed
  - success threshold declared in LOCK.md before running

Usage:
  python -m voynichlab.cli gate            # inverted solver, 4 languages x 5 seeds
  python -m voynichlab.cli gate --current  # current many-to-one solver, same ciphers
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import random
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent  # repository root
from .compare import SPACE, source_tokens  # noqa: E402

LANGUAGES = ["epo", "rus", "ell", "kat"]
SEEDS = [1, 2, 3, 4, 5]
TEST_CAP = 13000
RESTARTS = 3


def load_split(lang: str):
    path = BASE / "prepared" / "corpora" / lang / f"{lang}.txt"
    raw = path.read_bytes()
    text = raw.decode("utf-8", errors="replace").lower()
    tokens = source_tokens(text)
    half = len(tokens) // 2
    return path, hashlib.sha256(raw).hexdigest(), tokens[:half], tokens[half:]


def make_cipher(train, test, seed):
    """Encrypt test 1:1 with a seeded key. Inventory from train only."""
    letters = [SPACE] + [c for c, _ in collections.Counter(
        t for t in train if t != SPACE).most_common()]
    known = set(letters)
    kept, dropped = [], 0
    for t in test:
        if t in known:
            kept.append(t)
        else:
            dropped += 1
    kept = kept[:TEST_CAP]
    present = sorted({t for t in kept if t != SPACE})
    rng = random.Random(seed)
    symbols = [f"X{i:03d}" for i in range(len(present))]
    rng.shuffle(symbols)
    key = dict(zip(present, symbols))  # letter -> symbol
    enc = [SPACE if t == SPACE else key[t] for t in kept]
    return letters, key, kept, enc, dropped


def solve_inverted(train, letters, enc, seed):
    """Symbol -> distinct letter, trigram score, pairwise-swap hill climbing."""
    L = {c: i for i, c in enumerate(letters)}
    n = len(letters)
    C = np.full((n, n, n), 0.01)
    idx = [L[t] for t in train if t in L]
    for a, b, c in zip(idx, idx[1:], idx[2:]):
        C[a, b, c] += 1
    P = np.log(C / C.sum(2, keepdims=True))

    syms = [SPACE] + [s for s, _ in collections.Counter(
        t for t in enc if t != SPACE).most_common()]
    S = {s: i for i, s in enumerate(syms)}
    enc_idx = [S[t] for t in enc]
    grams = collections.Counter(zip(enc_idx, enc_idx[1:], enc_idx[2:]))
    I = np.array(list(grams)).T
    W = np.array(list(grams.values()), dtype=float)

    def score(m):
        return float(W @ P[m[I[0]], m[I[1]], m[I[2]]])

    best = None
    for restart in range(RESTARTS):
        rng = random.Random(seed * 1000 + restart)
        m = np.arange(n)
        if restart > 0:  # restart 0 = frequency matching; others shuffled
            tail = list(range(1, n))
            rng.shuffle(tail)
            m[1:] = tail
        cur = score(m)
        improved = True
        while improved:
            improved = False
            for i in range(1, len(syms)):
                for j in range(i + 1, n):
                    m[i], m[j] = m[j], m[i]
                    s = score(m)
                    if s > cur + 1e-9:
                        cur = s
                        improved = True
                    else:
                        m[i], m[j] = m[j], m[i]
        if best is None or cur > best[0]:
            best = (cur, m.copy())
    m = best[1]
    return {sym: letters[m[S[sym]]] for sym in syms if sym != SPACE}


def measure(key, plain, enc, symbol_to_letter):
    inv = {v: k for k, v in key.items()}
    ok = tot = 0
    for t in enc:
        if t != SPACE:
            tot += 1
            ok += symbol_to_letter.get(t) == inv[t]
    key_ok = sum(1 for s, letter in inv.items()
                 if symbol_to_letter.get(s) == letter)
    return {
        "char_recovery": ok / tot if tot else 0.0,
        "key_recovery": key_ok / len(inv) if inv else 0.0,
        "test_units": tot,
        "distinct_symbols": len(inv),
    }


def run_inverted():
    rows = []
    for lang in LANGUAGES:
        path, sha, train, test = load_split(lang)
        for seed in SEEDS:
            letters, key, plain, enc, dropped = make_cipher(train, test, seed)
            mapping = solve_inverted(train, letters, enc, seed)
            r = measure(key, plain, enc, mapping)
            r.update(lang=lang, seed=seed, inventory=len(letters) - 1,
                     dropped_unseen=dropped, corpus_sha256=sha)
            rows.append(r)
            print(lang, seed, f"char={r['char_recovery']:.4f}",
                  f"key={r['key_recovery']:.4f}", flush=True)
    return rows


def run_current():
    """Current many-to-one solver (fit_language_mapping) on the same ciphers."""
    from .compare import fit_language_mapping
    rows = []
    work = BASE / "results" / "gate-current-work"
    work.mkdir(parents=True, exist_ok=True)
    for lang in LANGUAGES:
        path, sha, train, test = load_split(lang)
        seed = SEEDS[0]
        letters, key, plain, enc, dropped = make_cipher(train, test, seed)
        # glyph_sequences.csv: lines of 100 units, pages of 10 lines
        csv_path = work / f"{lang}-known.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["page_id", "line_id", "sequence"])
            lines = [enc[i:i + 100] for i in range(0, len(enc), 100)]
            for i, line in enumerate(lines):
                w.writerow([f"p{i // 10:03d}", f"l{i:04d}", " ".join(line)])
        train_path = work / f"{lang}-train.txt"
        train_path.write_text(
            " ".join(" " if t == SPACE else t for t in train), encoding="utf-8")
        report = fit_language_mapping(lang, [train_path], csv_path,
                                      work / f"out-{lang}", steps=2000,
                                      seed=20261226)
        # mapping csv: source_grapheme -> target_glyph_id; correct if it
        # equals the true key symbol for that letter
        letter_to_symbol = {}
        with open(report["mapping_csv"], encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                letter_to_symbol[row["source_grapheme"]] = row["target_glyph_id"]
        ok = tot = 0
        for t in plain:
            if t != SPACE:
                tot += 1
                ok += letter_to_symbol.get(t) == key[t]
        key_ok = sum(1 for letter, sym in key.items()
                     if letter_to_symbol.get(letter) == sym)
        r = {"lang": lang, "seed": seed, "char_recovery": ok / tot,
             "key_recovery": key_ok / len(key), "test_units": tot,
             "distinct_symbols": len(key), "dropped_unseen": dropped,
             "held_out_js": report["held_out_js_divergence"],
             "corpus_sha256": sha}
        rows.append(r)
        print(lang, "current", f"char={r['char_recovery']:.4f}",
              f"key={r['key_recovery']:.4f}", flush=True)
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--current", action="store_true")
    ap.add_argument("--output-dir", default=str(BASE / "results"))
    args = ap.parse_args(argv)
    rows = run_current() if args.current else run_inverted()
    name = "gate-results-current.json" if args.current else "gate-results-inverted.json"
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / name).write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                            encoding="utf-8")
    print("wrote", out / name)
    return rows


if __name__ == "__main__":
    main()
