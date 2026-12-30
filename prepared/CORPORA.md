# Corpora prepared for Voynich-Decoder (updated 2026-12-30, langfeed-1606)

Purpose (Nora's instruction): the code compares the book's letters with other
languages and its goal is solving the manuscript and language; it must contain
the languages from the beginning, not 29 only. This update feeds real,
source-documented corpora for as many registry languages as legally available
bulk catalogues provide, so a run does not stop because languages are missing.

## Counts (verified by running index-corpora)
- Before: 29 languages with corpora.
- New files added: 2072 (24559698 bytes, 3228898 whitespace words).
- New languages (iso639_3): 2055; total covered iso639_3: 2084.
- index-corpora on the merged tree: indexed_files=2106, languages_with_corpora=2089 registry records, registry_languages_total=27761.
- Registry iso639_3 unique: 8327; uncovered iso639_3: 6243 (see data/corpus_uncovered.csv for per-language reason).

## Sources
- DCAD-2000 (Hugging Face openbmb/DCAD-2000): 1961 files. Catalogue has 2001 iso codes; 1991 in registry. Text = `text` fields of first JSONL records (range fetch), target >=1200 words; 49 short files kept and marked ok_short.
- UDHR translations (unicode-org/udhr, 533 files): 68 new languages not in DCAD.
- Wikipedia (MediaWiki API random extracts, CC BY-SA): 13 new languages not in DCAD/UDHR. Sitematrix: 348 open editions.
- Ancient/historical texts: 30 documented texts (see ANCIENT-CORPORA.md), added as `<iso>-ancient.txt` where a modern corpus already covers the iso, else `<iso>.txt`. Period per file in data/corpus_manifest.csv.
- Full per-file documentation (source, URL, license, period, script, bytes, words, sha256): data/corpus_manifest.csv. corpus_sources.csv keeps the original 29 rows plus all new rows.

## Limits (declared)
- Most corpora are modern web/translation text, not period-matched to the 15th century; ancient texts cover 30 languages only.
- Some DCAD texts are transliterations or mixed-script web text; script column records the catalogue script chosen (non-Latn preferred).
- compare-all now counts all fed languages; full run time scales with language count (subset test: 40 languages, steps=5, 28s). Steps/parallelism tuning is a separate run decision.
- Uncovered languages have no legally available bulk corpus in the searched catalogues (DCAD-2000, UDHR, Wikipedia sitematrix); each is listed with its reason in data/corpus_uncovered.csv. Absence was checked against catalogue listings, not a single search.
