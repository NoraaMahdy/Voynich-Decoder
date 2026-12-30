# batch-b — no-ISO dialects/families/languages, new sources (langfeed6-2003)

Registry base: `langfeed5-1906/upload/data/language_registry/language_corpus_coverage.csv`
(28849 records, 3655 indexed, 19190 no-ISO not-yet-indexed).
No dialect/family/language excluded by category. Only not-yet-indexed, no-ISO
records filed; `iso` column is empty for every row.

## Result

- **283 records fed**, each file `corpora/<record_id with ':' -> '_'>.txt`,
  documented in `manifest.csv`
  (key,name,iso,source,period,license,url,words,bytes,sha256,corpus_file,
  distinct_forms,sentence_words,note).
- Total **162115 words** (files capped at 10000 words). Hashes/bytes/word
  counts re-verified against files after writing: 0 mismatches.
- Eligibility (strict, same spirit as langfeed5): distinct forms +
  example-sentence words >= 100. 15 records with >=100 total words only via
  multiword/tone-letter tokens (e.g. Proto-Mienic 53 forms, Classical
  Armenian 64 forms) were **not** filed; they are in `failures.csv`.
- 850 further records were touched by these sources but stayed below the
  strict threshold; listed in `failures.csv` with counts, not filed.
  19190 - 283 = **18907 no-ISO records still uncovered** by this batch
  (other batches may cover some).

## Method — name matching with Glottolog verification

Exact-glottocode matching was already exhausted by langfeed5 (965 fed,
462 below-100). The new step here: doculects in ASJP / ABVD / IDSsegmented /
CLICS4 / NorthEuraLex / Lexibank datasets whose **name exactly matches** a
no-ISO registry dialect/family node, accepted only when Glottolog
classification supports it: doculect glottocode is an ancestor of the
registry node (319 ASJP cases), registry node is an ancestor of the
doculect glottocode (family node), no glottocode in source, coordinates
within 1 degree + same family, or langlist exact name. Ambiguous name
matches (different family, e.g. Fang Cameroon vs Fang dialect) rejected
and counted in `failures.csv`. Match relation per doculect is in the
manifest `note` column.

Forms from all sources for one record are pooled and deduplicated by exact
string. The same underlying wordlist can therefore appear in more than one
transcription (e.g. ABVD orthography + CLICS4 IPA + lexibank-analysed
segmented). This is documented per record in `source`/`note`; distinct-form
counts are not concept counts.

Exact-glottocode forms from langfeed5 below-100 Lexibank datasets are pooled
as a supplement and labelled as such in `source`. Without that supplement,
153 records already reached >=100 words from the new sources alone.

## Sources used (records touched in final manifest; overlaps exist)

- ASJP v21 name-matched doculects: 99 records (474 doculects accepted).
- CLICS4 name-matched doculects: 94 records (0 exact no-ISO doculects).
- lexibank-analysed aggregate (incl. IDSsegmented = IDS, heathdogon,
  servamalagasy, hattorijaponic, gaotb and other analysed-only datasets):
  131 records.
- ABVD name-matched doculects: 25 records. ABVD direct site = lexibank/abvd.
- NorthEuraLex: 1 record (Northern Khanty).
- Lexibank datasets not used in langfeed5 because GitHub licence metadata
  was NOASSERTION/None/GPL/MIT: actual LICENSE files are mostly
  CC-BY-NC-4.0 — kitchensemitic, grollemundbantu, listcognatebenchmark,
  wheelerutoaztecan, mixezoqueanvoices (11 records), zhangrgyalrong,
  nashcolorterms, hayniecolorterms, peirosst, amazonianvoices,
  sawkatokaleya, papuanvoices, hruschkaturkic, plus kaufmanpmed
  (CC-BY-4.0, 9 records) and lindseypahotuririver. **47 manifest rows carry
  a CC-BY-NC licence** — noncommercial use only, flagged in `license`.
- ValPaL example sentences + verb forms: 5 records (CC-BY-3.0).
- WALS IGT examples: 10 records; APiCS examples: 10; eWAVE examples: 29
  (English-dialect and creole example sentences).
- Kaikki French Wiktionary dialect entries: 11 records (Angevin, Champenois,
  Franc-Comtois, Gallo, Lorrain Roman, Poitevin-Saintongeais, Sicilian
  Galloitalian, Cargese, Griko, Maore, Pidgin Chinook Jargon).
  English-Wiktionary Kaikki exact no-ISO names are exhausted (0 remain).
- Dictionaria: 3 records (Sanzhi dialect dictionary -> sanz1248,
  Imbabura Media Lengua dictionary -> imba1242, Tseltal Cancuc-dialect
  subset -> chan1320). Other 15 dictionaries are ISO-coded/indexed;
  7 not-yet-indexed ISO dictionaries are listed in `failures.csv` as
  candidates for the ISO batch.
- Wikisource: Matinata Griko poem as supplement to apul1237.

## Honest limits

- **Most material is lexical, not connected prose.** 65/283 records contain
  example sentences, 52 with >=100 sentence words (APiCS/eWAVE/ValPaL/
  Dictionaria/Kaikki examples, WALS IGT). The rest are wordlist forms in
  source transcription (often IPA, sometimes proto-reconstructions for
  family nodes, e.g. Mayan, Mixe-Zoque, Karenic), not native-script prose.
- Griko Kaikki entries are filed under Griko (Apulian Greek) apul1237;
  Griko is also spoken in Calabria, so that attribution is approximate.
- Langlist records (7) may duplicate Glottolog language nodes that are
  already indexed under another record_id; they are filed because the
  langlist record itself was not-yet-indexed.
- Period is `not_dated_in_extracted_metadata` for most Lexibank wordlists;
  dataset citations are in Lexibank / manifest `url`.

## Sources checked and not used (detail in failures.csv)

- ELAR: terms prohibit including materials in datasets / AI training
  without documented community consent; not used.
- Glottolog doculect examples: no example corpus exists; classification
  and bibliography only (classification used for match verification).
- WALS/Grambank/PHOIBLE/SAILS/AFBO feature values: not words; only
  example sentences used where present.
- Lexibank luangthongkumkaren (CC-BY-NC-ND), wustphylogenies and
  williamsonbenuecongo and huismanjaponic (licence unstated),
  powerma sign-language glosses: excluded, counts in failures.csv.
- Internet Archive / Wikisource dialect books: mostly books *about* a
  dialect, dictionaries with Italian/German glosses, in-copyright, or no
  registry node (Tarantino, Salentino); Rime di Argia Sbolenfi is Italian,
  not Bolognese. Detail in failures.csv.
- IDS direct = idssegmented in analysed aggregate; ABVD direct =
  lexibank/abvd. No additional doculects in direct dumps.

No Pachat post, no GitHub upload in this batch.
