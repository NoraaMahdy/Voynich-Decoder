# Corpora prepared for Voynich-Decoder (2026-12-26)

Source selection: grade A only, from `VERIFY-V*-result.csv` records in the language-inventory verify-script folder. No invented text: every file below was fetched live from the URL in `data/corpus_sources.csv`. Wikipedia texts are multiple random-article plain-text extracts via the MediaWiki API (`generator=random`, `prop=extracts`, `explaintext=1`), accumulated until roughly 2,600 whitespace words where possible (Chinese stopped by character count because whitespace word counting undercounts it). DCAD-2000 texts are the `text` fields of the first JSONL records from the recorded Hugging Face file (range fetch). eBible text is stripped chapter HTML.

Successful languages: **29**. Failed/too-short candidates: **0**. Total bytes (ok): **1572762**. Total whitespace words (ok): **91703**.

| iso | language | intended script | recorded top_script | source | bytes | words | sha256 (first 12) | status |
|---|---|---|---|---|---:|---:|---|---|
| epo | Esperanto | Latn | Latn | Wikipedia (eo.wikipedia.org) random article extracts via MediaWiki API | 23089 | 3618 | 2df63c75654f | ok |
| uig | Uighur | Arab | Arab | Wikipedia (ug.wikipedia.org) random article extracts via MediaWiki API | 38183 | 2657 | 349034a9f84f | ok |
| rus | Russian | Cyrl | Cyrl | Wikipedia (ru.wikipedia.org) random article extracts via MediaWiki API | 34916 | 2832 | a2ce92b3e267 | ok |
| ell | Modern Greek | Grek | Grek | Wikipedia (el.wikipedia.org) random article extracts via MediaWiki API | 30857 | 2674 | d0f2e8130724 | ok |
| heb | Modern Hebrew | Hebr | Hebr | Wikipedia (he.wikipedia.org) random article extracts via MediaWiki API | 26150 | 2616 | 39a956a5d526 | ok |
| san | Sanskrit | Deva | Deva | DCAD-2000 (Hugging Face openbmb/DCAD-2000) | 89462 | 4093 | 3448ca14d02c | ok |
| tir | Tigrinya | Ethi | Ethi | Wikipedia (ti.wikipedia.org) random article extracts via MediaWiki API | 35596 | 3148 | f38512926fe1 | ok |
| kat | Georgian | Geor | Latn | Wikipedia (ka.wikipedia.org) random article extracts via MediaWiki API | 78289 | 3776 | fc3f7a1f18e1 | ok |
| hye | Eastern Armenian | Armn | Armn | Wikipedia (hy.wikipedia.org) random article extracts via MediaWiki API | 41436 | 3021 | 8cf40addda9c | ok |
| cmn | Mandarin Chinese | Hani | Hani | Wikipedia (zh.wikipedia.org) random article extracts via MediaWiki API | 22826 | 958 | 605d4899cbf9 | ok |
| kor | Korean | Hang | Hang | Wikipedia (ko.wikipedia.org) random article extracts via MediaWiki API | 25938 | 2745 | 7cef0033cd9c | ok |
| bzi | Bisu | Thai | Thai | DCAD-2000 (Hugging Face openbmb/DCAD-2000) | 53342 | 3368 | 49b5214aedae | ok |
| ben | Bengali | Beng | Beng | Wikipedia (bn.wikipedia.org) random article extracts via MediaWiki API | 54314 | 2831 | ce0d6bb278af | ok |
| tam | Tamil | Taml | Taml | Wikipedia (ta.wikipedia.org) random article extracts via MediaWiki API | 55801 | 2676 | e6b67f3917e4 | ok |
| tel | Telugu | Telu | Telu | Wikipedia (te.wikipedia.org) random article extracts via MediaWiki API | 64919 | 3522 | 05c6573ec96c | ok |
| kan | Kannada | Knda | Knda | Wikipedia (kn.wikipedia.org) random article extracts via MediaWiki API | 56549 | 2656 | b0278d54b04b | ok |
| guj | Gujarati | Gujr | Gujr | Wikipedia (gu.wikipedia.org) random article extracts via MediaWiki API | 51304 | 3220 | 324f000ee304 | ok |
| mya | Burmese | Mymr | Mymr | DCAD-2000 (Hugging Face openbmb/DCAD-2000) | 83348 | 3208 | bb083b24b88c | ok |
| dzo | Dzongkha | Tibt | Tibt | Wikipedia (dz.wikipedia.org) random article extracts via MediaWiki API | 172090 | 2677 | 7bc09bee43f3 | ok |
| div | Dhivehi | Thaa | Thaa | Wikipedia (dv.wikipedia.org) random article extracts via MediaWiki API | 45183 | 2803 | 99aa0579c042 | ok |
| nqo | N'Ko | Nkoo | Nkoo | Wikipedia (nqo.wikipedia.org) random article extracts via MediaWiki API | 30105 | 3026 | 23ce97e60f25 | ok |
| chr | Cherokee | Cher | Cher | DCAD-2000 (Hugging Face openbmb/DCAD-2000) | 60813 | 4927 | c5d7b9a2a43f | ok |
| cop | Coptic | Copt | Copt | DCAD-2000 (Hugging Face openbmb/DCAD-2000) | 53296 | 3321 | d93393a7c737 | ok |
| aii | Assyrian Neo-Aramaic | Syrc | Syrc | DCAD-2000 (Hugging Face openbmb/DCAD-2000) | 51941 | 3525 | 5bad9288bbf9 | ok |
| crk | Plains Cree | Cans | Cans | DCAD-2000 (Hugging Face openbmb/DCAD-2000) | 67897 | 3743 | 097d027f842b | ok |
| mvf | Peripheral Mongolian | Mong | Mong | DCAD-2000 (Hugging Face openbmb/DCAD-2000) | 57636 | 3276 | dfcb9e92bd6b | ok |
| brb | Brao | Khmr | Khmr | DCAD-2000 (Hugging Face openbmb/DCAD-2000) | 42538 | 3841 | 5164005bc077 | ok |
| kjg | Khmu | Laoo | Laoo | DCAD-2000 (Hugging Face openbmb/DCAD-2000) | 49079 | 3357 | 75452daeeb28 | ok |
| juy | Juray | Orya | Orya | eBible.org | 75865 | 3588 | ff74bf63d8ba | ok |

## Notes / failures

- `kat` (Georgian): the VERIFY sample's recorded `top_script` was `Latn` (that random sample), but the language is grade A in the records and the fetched text is from ka.wikipedia.org; check the file's dominant script in the fetch log / file itself before treating the recorded top_script as the corpus script.
- Japanese (`jpn`, Hani/Jpan), Thai (`tha`), Hindi (`hin`), Amharic (`amh`) and Central Khmer (`khm`) are grade B in the records, so they were not used; Thai-script and Khmer-script coverage instead comes from grade-A `bzi` and `brb` via DCAD-2000, Deva from `san`, Ethi from `tir`.
- Licenses: Wikipedia = CC BY-SA (per task instruction); DCAD-2000 and eBible rows say 'see source' rather than asserting a license not verified here.
- Word counts are whitespace-token counts of the saved file; they undercount Chinese/Thai/Lao/Khmer-type scripts without regular word spacing.
- No candidate failed in this run.

## Files

- `corpora/<iso>/<iso>.txt` — one folder per language.
- `data/corpus_sources.csv` — language_id, corpus_name, url, license, source_name, bytes, words, sha256, status.
- `fetch_corpora.py` — the exact fetch script used (re-running fetches new random Wikipedia articles, so hashes will differ).
