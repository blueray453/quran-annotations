# Quranic Arabic Learning Platform
## Consolidated Feature Specification

**Version:** 0.1  
**Date:** 2026-12-03  
**Status:** Draft for product and architecture planning  
**Basis:** Review of the uploaded project archive, especially `quran-annotations-bangla-full-1`, `quran-annotations-bangla-full-claude-final`, `Quranic_Arabic_Phrase_Chunk_Dataset`, and `Quranic_Arabic_Reproducible_Analysis`.

---

## 1. Product purpose

Build a new Quranic Arabic learning and research platform from selected capabilities in the existing projects. Do **not** merge the old applications or preserve their internal implementations. Reuse their validated concepts, schemas, source mappings, rules, reports, and useful datasets where licensing permits.

The platform should connect four kinds of knowledge without confusing them:

1. **Quran text and word identity** — the canonical text, ayah positions, written words, word glosses, and source editions.
2. **Translation and phrase segmentation** — meaningful Arabic chunks aligned to English and Bangla fragments.
3. **Source grammar** — word morphology, sentence syntax, dependencies, constituents, and source-provided grammatical annotations.
4. **Learning and analysis** — teaching constructions, repeated lexical material, curriculum links, frequency, coverage, and review status.

The central product outcome is that a learner or researcher can move from an ayah to a phrase, word, root/lemma, grammatical relationship, recurring example, and relevant learning concept while always being able to see where the information came from and how certain it is.

## 2. Product goals

- Present Quranic Arabic through aligned Arabic, English, and Bangla content.
- Preserve accurate word-level identity and source text; derived layers must not rewrite the Quran text.
- Provide small, meaningful phrase chunks, rather than forcing clause-sized units or word-by-word glosses.
- Make morphology and syntax explorable at both word and sentence level.
- Connect grammar evidence to a carefully defined teaching curriculum.
- Support Quran-wide frequency and repeated-pattern analysis without mixing incompatible datasets or counting units.
- Allow AI-generated content to be validated, audited, reviewed, corrected, and regenerated reproducibly.
- Keep source data, generated data, human decisions, and AI provenance distinguishable.

## 3. Out of scope for the first release

- Rebuilding every historical AI/model variant.
- Treating a model output as authoritative grammar or a final answer key without review.
- Automatically inventing missing morphology, case, definiteness, syntax, or translation data.
- Treating every repeated word sequence as a grammatical phrase.
- Combining QAC, QUL, and MASAQ frequencies into one denominator or total.
- Reproducing or redistributing books or source datasets whose permissions are unclear or non-commercial.
- Full course authoring, exams, social features, payments, or a public API marketplace unless later prioritised.

## 4. Users and permissions

These roles are proposed product roles; the source projects mainly provide CLI pipelines and datasets rather than a complete multi-user permission system.

| Role | Main needs | Permissions |
|---|---|---|
| Learner | Read ayahs, explore words and chunks, study grammar and vocabulary | Read published/reviewed content; save personal progress if later enabled |
| Teacher / Arabic reviewer | Inspect phrase boundaries, grammar mappings, candidates, and explanations | Review, approve, reject, comment, and request correction |
| Annotator | Create or correct English/Bangla chunks | Edit assigned annotation records; submit for review |
| Researcher | Query source layers, run analyses, inspect provenance and source differences | Read data, create reproducible analysis runs, export permitted outputs |
| Administrator / data steward | Manage source editions, users, pipelines, licenses, and releases | Configure sources, permissions, publication, and data retention |

For an initial single-user/local release, these can be represented as workflow states rather than a full account system.

## 5. Foundational data and interpretation rules

These rules are mandatory because the source projects explicitly rely on them.

### 5.1 Quran text is an immutable source layer

- Store each text edition as a named, versioned source (for example, IndoPak/Nastaleeq or Uthmani).
- Preserve original spelling and diacritics. Normalised forms are additional fields, never replacements.
- Give each written word a stable identifier tied to source edition, surah, ayah, and real word position.
- Keep ayah-end markers separate from real written-word positions. The archive documents that some source files count the marker as a keyed entry while annotations and recitation positions use real words.
- Store source version, file hashes, provenance, license metadata, and import date.
- Never silently repair source text. Record source differences as explicit alignment or issue records.

### 5.2 Distinguish written words, morphology segments, syntax nodes, and chunks

They are different units:

- A **written word** is the position shown in the selected Quran text edition.
- A **morphology segment** is a prefix, stem, or suffix analysis within a written word.
- A **syntax node** is a Treebank token/node; implicit nodes may have no written-word position.
- A **phrase chunk** is a contiguous span of one or more complete written words selected for translation and reading.
- A **source constituent** is a Treebank span.
- A **repeated lexical chunk** is a repeated contiguous text sequence.

Do not use one unit's ID, count, or boundary as if it were another unit.

### 5.3 Translation chunk boundaries are decided from Arabic

- Segment each ayah into the smallest meaningful contiguous Arabic syntactic-semantic chunks.
- Do not create a clause hierarchy for the new annotation format.
- Chunks must follow Arabic word order and cover every real source word exactly once.
- English and Bangla fragments translate the exact same Arabic span.
- English fluency or Bangla fluency must not determine Arabic boundaries.
- Keep an orthographic Arabic word intact; attached prefixes and pronouns are not separate written-word positions.
- A chunk can contain several words where splitting would break a necessary local dependency or expression. Do not optimise mechanically for one-word chunks.
- The archived Al-Mulk average chunk size is a reference profile, not a quota.

### 5.4 Keep the language overlay aligned

- One shared segmentation record owns the word span.
- English and Bangla are language-specific translations of that same span.
- A Bangla-only correction must not be allowed to change segmentation.
- In the new data model, store one chunk record and linked translation records, even if export files remain language-separated for compatibility.

### 5.5 Preserve source and derived grammar separately

- Store source Treebank/QAC annotations without overwriting them.
- Store computed/derived conveniences under explicitly marked derived fields.
- Keep secondary dictionary databases (for example QUL root/lemma/stem mappings) as separate evidence when they disagree with the Treebank.
- Missing source values remain missing. `UNMARKED` is not a grammatical value and must not be inferred as masculine, singular, definite, or indefinite.
- Preserve source anomalies and expose them in audit reports rather than silently normalising them away.

### 5.6 Separate grammar dimensions

- POS, morphological features, sentence relations, constituent tags, sentence roles, phrase constructions, and lexical repetition are distinct dimensions.
- Ism case is Raf'/Nasb/Jarr; Mudari' verb mood is Raf'/Nasb/Jazm. Do not classify Jussive as an Ism case or Sukoon as an extra Ism case.
- Six teaching phrase constructions are internal phrase structures. MASAQ-style phrase function / word role is a different dimension.
- Repetition does not prove grammatical phrase status.

## 6. Functional modules

### 6.1 Quran Corpus and Source Registry — foundational

**Purpose:** Maintain the trusted text and imported annotation sources on which every other module depends.

Features:

- Import and version Quran text editions and word-by-word gloss datasets.
- Store surah, ayah, real-word, written form, normalised form, diacritised form, and source identifiers.
- Store English and Bangla whole-ayah translations and word-by-word glosses when available.
- Store optional recitation alignment windows as word/time references. The existing builder can join recitation windows; it does not establish that a complete audio player already exists.
- Register grammar datasets and lexicons, including source name, version, file hash, license, attribution, and permitted use.
- Validate source hashes before processing.
- Record known missing gloss positions and source-specific exceptions explicitly.
- Support source edition alignment where two corpora tokenise a written expression differently.

**Acceptance criteria:** A source import is reproducible from its manifest; text values remain unchanged; all alignment exceptions are visible and testable.

### 6.2 Quran Reader and Word Explorer — core user experience

**Purpose:** Make the content navigable at ayah, phrase, and word level.

Features:

- Browse by surah and ayah.
- Display Arabic text with word-level selection/highlighting.
- Display English and Bangla phrase translations aligned to the same Arabic spans.
- Toggle language overlays without changing segmentation.
- Show word-by-word glosses alongside phrase fragments.
- Display phrase boundaries and each chunk's source word positions.
- Open a word detail panel for Arabic spelling, normalised form, gloss, root, lemma, POS, morphology, and source provenance when those fields exist.
- Navigate from a chunk to its member words, source sentence, related grammar nodes, repeated instances, and curriculum concepts.
- Optionally show recitation timing/highlight windows when a compatible recitation alignment source is available.

**Acceptance criteria:** A selected chunk highlights exactly its referenced Arabic words; switching EN/BN does not move the highlights; a selected word opens the correct source record.

### 6.3 AI Phrase Annotation Engine — core content production

**Purpose:** Generate and maintain English/Bangla phrase chunks with strict structure and traceable model provenance.

Features:

- Generate flat ordered chunk lists for selected ayahs or surah ranges.
- Model output uses one-based source-word positions (single index or inclusive span); the application reconstructs Arabic from the pinned source instead of trusting copied Arabic text.
- Prompt context may include Arabic words, English/Bangla word glosses, whole-ayah translations, and the approved annotation conventions.
- Do not expose Treebank chunk boundaries, syntax labels, chunker results, or mined phrase statistics to the model when it is making segmentation decisions. This preserves an independent annotation path and reduces circular confirmation.
- Generate English and Bangla fragments for identical spans.
- Permit a translation-only repair (for example, missing Bangla) while freezing the existing word spans.
- Store model/provider/model-version, prompt version, source hashes, timestamp, request ID, token usage, cost, raw response, parsed response, retries, and final accepted output.
- Support dry-run prompt inspection, small pilots, selected ayah ranges, stratified sampling by ayah word length, resumable runs, and per-run output folders.
- Support provider/model configuration without hard-coding a single provider.
- Provide optional batching and model routing as performance optimisations. These are experimental workflow ideas from the pilot; correctness must not depend on batching or model selection.
- Retry malformed or invalid output with bounded retry policies. Preserve every attempt.
- Optional independent semantic/syntactic audit of fixed spans. The audit may flag meaning omission, duplication, dependency breaks, translation errors, Bangla alignment, or terminology; it must not silently rewrite accepted spans.

**Default recommendation:** Start with one ayah per segmentation request for traceability and simple retry behaviour. Evaluate batching only after a stable quality baseline exists.

**Acceptance criteria:** Every accepted annotation passes structural QA; every failed or retried attempt remains traceable; a translation-only repair cannot alter chunk boundaries.

### 6.4 Annotation Review and Quality Assurance — core trust layer

**Purpose:** Prevent structurally valid but linguistically weak model output from becoming trusted learning content.

Features:

- Annotation status: `auto`, `needs_human`, `reviewed` (or equivalent controlled enum).
- Separate review state for each language translation where necessary, while keeping one shared segmentation state.
- Review queue filtered by ayah, surah, chunk length, missing gloss, script violation, terminology issue, model confidence, audit severity, and source discrepancy.
- Human comparison of Arabic span, English, Bangla, whole-ayah reference, word glosses, and prior versions.
- Approve, reject, edit, flag, and add reviewer notes.
- Require reviewer identity/time and preserve previous versions for each accepted change.
- Rule-based checks for exact coverage, contiguous spans, ordering, overlap, omissions, duplicate words, non-empty translations, and source hashes.
- English terminology rules from the conventions: use Allah/Rabb/ilah for the corresponding Arabic terms; prohibit generic replacements specified in the conventions.
- Bangla script and terminology checks; preserve the chosen listener-address register within an ayah and respectful forms for Allah as specified in the conventions.
- Export evidence showing numbered Arabic source words, word glosses, reference translations, and final chunk-to-source alignment.
- Chunker reports and boundary hints are diagnostic/review aids only, not authoritative boundary constraints.

**Acceptance criteria:** QA is a hard gate for structural failures; semantic flags are review candidates, not automatic claims of correctness; every reviewed change is auditable.

### 6.5 Morphology and Lexicon Engine — core research/learning capability

**Purpose:** Expose source word morphology and lexical relationships.

Features:

- Store source morphology segments per written word, including prefix, stem, suffix, raw source tags, POS, and available feature values.
- Show root, lemma, stem, and dictionary/lexicon links when supported by the source.
- Keep alternate or secondary lexicon mappings separate from primary Treebank annotations.
- Query word features: POS, segments, verb form, tense/aspect, person, gender, number, case, mood, and other source-supported values.
- Query a root family and list words/occurrences connected to it.
- Query a lemma/stem and show surface forms and occurrences.
- Support derived-noun, participle, verbal-noun, pronoun, affix, function-word, proper-noun, and hapax study tables where source data permits.
- Display annotation coverage and explicit missing/unmarked values.

**Acceptance criteria:** All displayed grammar properties link to a source or a labelled derivation; no absent value is auto-filled.

### 6.6 Syntax and Sentence Explorer — core research/learning capability

**Purpose:** Make sentence-level syntax and dependencies queryable and visible.

Features:

- Store sentence records separately from ayahs; one sentence may cross ayah boundaries.
- Store syntax nodes, source token order, head/dependency links, relation names (including Arabic labels where provided), constituent spans, and source sentence IDs.
- Support implicit/unwritten nodes with explicit anchors before/after a written word; do not fabricate written-word IDs for them.
- Display dependency trees and word relations.
- Show sentence boundaries, subject/object/other role candidates, governing particles, verb valency, preposition usage, possessive pairs, adjective-noun pairs, and implicit elements where supported.
- Expose source issue reports for words split across sentences, prefix-only fragments, merged tokenisation, and source POS disagreements.
- Provide queries for word relations, sentence elements, dependency tree, sentence boundaries, and particle-government patterns.
- Do not generate explanations of why a case applies or what a particle means unless a separate reviewed explanation layer is explicitly authored. The grammar source files do not contain all such explanations.

**Acceptance criteria:** Every syntax view can be traced back to source nodes and relations; cross-ayah sentences and implicit nodes are represented without forcing a one-ayah/one-sentence assumption.

### 6.7 Phrase, Chunk, and Curriculum Engine — core learning capability

**Purpose:** Connect evidence-backed Arabic constructions and occurrences to the learning curriculum.

Use the archived ILMHUB 3–2–6 spine as the default reference framework:

- Three word classes: Ism, Fi'l, Harf.
- Two principal sentence types: nominal and verbal.
- Six core phrase constructions: Tawsifi, Idafi, Jarri, Ishari, Atfi, and Badali candidate.

Features:

- Extract source constituents and selected relation-derived teaching chunks.
- Store each occurrence with stable occurrence ID, source sentence, location, ordered member word IDs, span, source tag/relation, head/dependent references, and crossing-ayah information.
- Preserve chunk family, construction type, chunk level, source type, evidence/certainty class, review-required flag, and reason.
- Map occurrences to curriculum concepts using a many-to-many link table.
- Maintain a teacher-review queue for ambiguous candidates.
- Keep Badali/apposition as a candidate pending teacher review; do not treat every `App` relation as a confirmed Badali answer.
- Treat source constituent labels (`NS`, `VS`, `SC`, `CS`, etc.), sentence roles (`Fa'il`, `Maf'ul Bih`, `Mubtada`, etc.), clause concepts, and the six phrase constructions as different layers.
- Treat strict span containment as a navigation hierarchy only; containment alone does not prove grammatical dependency.
- Preserve explicit evidence for each curriculum mapping and its confidence/review status.
- Keep Sarf morphology as a parallel learning strand rather than folding it into Nahw phrase categories.
- Support curriculum sequence/reference mapping; do not silently redesign the supplied Bayyinah/ILMHUB course order.

**Acceptance criteria:** A learner-facing confirmed construction must have an evidence rule and review status; unreviewed candidates must be labelled as candidates and excluded from authoritative answer keys.

### 6.8 Repeated Lexical Chunk and Pattern Engine — high value

**Purpose:** Find recurring Quranic strings and grammatical patterns for recognition, study, and memorisation.

Features:

- Find repeated contiguous multiword lexical sequences.
- Store normalised matching and exact-diacritic matching as separate modes.
- Store phrase type separately from each occurrence.
- Link each occurrence to member words, ayah/surah locations, and any grammar/teaching tags supported by independent evidence.
- Compute POS and function-label sequences within sentence boundaries.
- Keep sequence length, count, stand-alone occurrence count, and coverage metadata.
- Provide memorisation-order lists using a documented greedy coverage method (newly covered items per unit cost), with tie-breaking and denominator rules recorded.
- Never label a repeated n-gram as a grammatical phrase merely because it recurs.

**Acceptance criteria:** Repeated lexical sequences and grammar-derived constructions are separate queryable families; normalised and exact-diacritic results are not conflated.

### 6.9 Corpus Analytics and Reproducible Reporting — high value

**Purpose:** Produce reliable frequency, coverage, and research outputs from versioned data.

Features:

- QUL-based surface, lemma, stem, and root frequency tables using their respective mapping populations.
- QAC-based POS, verb morphology, Ism feature, dependency-relation, and constituent distributions.
- MASAQ-based word/segment role and Ism-family/case/marker distributions where source permissions and source identity are clear.
- Verb form, aspect/tense, person, gender, number, voice, and mood tables where the source supplies those fields.
- Ism property distributions for definiteness evidence, gender, number, and I'rab/case, including explicit unmarked and marked-subset reporting.
- Phrase construction, source constituent, dependency role, repeated lexical phrase, vocabulary coverage, and curriculum coverage summaries.
- Source-population comparison and compatibility reports.
- CSV exports, JSON summaries, DOCX/PDF reports, and machine-readable data dictionaries.
- Generate reports from CSV outputs separately from source extraction so a report can be rebuilt without recalculating corpus data.
- Every statistic must state source, version, row unit, denominator, filter, and caveat.

**Non-negotiable analysis safeguards:**

- Never add QAC, QUL, and MASAQ occurrence counts together as if they came from the same population.
- Never confuse word/segment role counts with phrase-span function counts.
- Never treat `UNMARKED` as a value such as masculine, singular, definite, or indefinite.
- Do not teach `JUSSIVE` as a noun case or `SUKUN` as an additional noun case.
- Keep source snapshot/profile uncertainty visible; the archived MASAQ CSV does not fully reconcile with the cited publication profile.

**Acceptance criteria:** Every report is reproducible from fixed source versions; tables include row unit and denominator; validation reconciles generated tables with their source layers.

### 6.10 Query and Retrieval Service — core capability

Provide structured queries across all published data modules. The archived grammar project already demonstrates 23 command-line question scripts; the new product should provide the same underlying questions through reusable service functions and a learner-friendly UI.

Initial query catalog:

1. Word meaning/gloss.
2. Root, lemma, and POS.
3. Word construction: prefix, stem, suffix.
4. Word features.
5. Verb form and morphology.
6. Phrase membership.
7. Word relations, head, and dependents.
8. Case and its available source evidence.
9. Sentence boundaries.
10. Sentence elements and roles.
11. Dependency tree.
12. Implicit elements.
13. Particles in a sentence.
14. Frequencies.
15. Examples of a construction.
16. Verb-form statistics.
17. Derived nouns.
18. Repeated sequences.
19. Occurrences.
20. Source issues.
21. Root family.
22. Verb patterns.
23. Ayah vocabulary and difficulty.

Where the source does not contain a requested explanation, return the available evidence and say that an explanation is not present in the source layer.

## 7. Proposed user journeys

### Journey A — Read and understand an ayah

1. Select a surah and ayah.
2. Read Arabic with English or Bangla phrase fragments.
3. Select a phrase to highlight its exact Arabic words.
4. Select a word to inspect its gloss and morphology.
5. Open the relevant sentence structure or related phrase construction.
6. Browse repeated occurrences and linked learning concepts.

### Journey B — Review an AI-generated annotation

1. Run a pilot on a selected ayah set.
2. Inspect the prompt and source inputs before sending model requests.
3. Generate chunk spans and translations.
4. Validate hard structural constraints and save all attempts.
5. Run optional independent audit on fixed spans.
6. Put flagged items into the review queue.
7. Human reviewer approves or edits the content.
8. Publish a versioned annotation release and regenerate reader data.

### Journey C — Explore a grammar question

1. Search for a word, root, lemma, or ayah.
2. View the morphology and lexical mapping with source labels.
3. Open the sentence and its dependency tree.
4. Inspect the phrase/construction occurrence if one is mapped.
5. Compare examples elsewhere in the Quran.
6. Follow the associated curriculum concept.

### Journey D — Produce a research report

1. Select source versions and population definitions.
2. Run deterministic extraction and validation.
3. Inspect coverage, unmarked values, discrepancies, and source issues.
4. Generate CSV tables and JSON summaries.
5. Generate DOCX/PDF reports from the validated CSVs.
6. Archive source manifests, hashes, script versions, and run metadata.

## 8. Core data model (logical, not implementation-specific)

| Entity | Purpose / minimum fields |
|---|---|
| `SourceEdition` | Source name, edition/version, language/script, license, attribution, hash, import metadata |
| `Surah`, `Ayah` | Canonical surah/ayah keys and source order |
| `Word` | Stable word ID, ayah ID, real word index, source text, normalised text, exact text, source references |
| `WordGloss` | Word ID, language, gloss, source, status, provenance |
| `Sentence` | Source sentence ID, first/last word, ayah membership, cross-ayah flag |
| `MorphologySegment` | Word ID, segment order/type, source token/location, POS, raw features, derived features |
| `SyntaxNode` | Sentence ID, token ID, optional word/segment reference, relation, head reference, implicit flag, anchor |
| `Constituent` | Source span, tag, source sentence, member words, evidence metadata |
| `ChunkOccurrence` | Stable occurrence ID, ayah, ordered word IDs, span, family, type, source method, certainty, review state |
| `ChunkTranslation` | Chunk ID, language, fragment, punctuation, status, provenance |
| `LexicalPattern` | Pattern ID, matching mode, normalised/exact-diacritic form, word length |
| `PatternOccurrence` | Pattern ID, word IDs, location, source/matching details |
| `CurriculumConcept` | Concept ID, taxonomy, parent, lesson/order, teaching description, references |
| `ChunkConceptLink` | Chunk occurrence, curriculum concept, evidence, certainty, reviewer decision |
| `ReviewItem` | Target record, issue type, severity, reviewer, state, notes, resolution |
| `ModelRun` / `ModelAttempt` | Provider/model, prompt version, input hashes, response, token/cost, retry, timestamps |
| `AnalysisRun` | Source manifest, code version, parameters, population/denominator definitions, output hashes |

The logical model should support stable identifiers and exact provenance. JSON/CSV exports may remain available, but should not be the only way to query relationships across layers.

## 9. Non-functional requirements

### Accuracy and provenance
- Never silently overwrite source annotations with derived values.
- Every imported or generated layer must identify its source and version.
- Every AI result must be traceable to prompt, model, input hashes, and raw attempt.
- Every inferred or curriculum-mapped label must identify its method and evidence status.

### Reproducibility
- Deterministic steps should produce the same outputs from identical inputs and code versions.
- Source files should be hash-locked.
- Keep validation reports and source issue lists with each release.
- Reports must include data population and denominator notes.

### Performance and scale
- At minimum, support the archived source snapshot of 6,236 ayahs and 77,432 real written-word positions, plus the associated grammar/analysis records.
- Index word IDs, roots, lemmas, surah/ayah locations, syntax relations, and pattern IDs for responsive lookup.
- Stream or page large CSV tables rather than requiring all rows in memory.

### Maintainability
- Build a modular monolith first; use clear package boundaries for corpus, annotations, grammar, curriculum, analytics, and review.
- Keep pipeline stages independently executable and testable.
- Keep data schemas versioned and provide explicit migrations.
- Separate source imports, derived datasets, and presentation/report generation.

### Privacy and security
- Keep API keys outside source code and version control.
- Avoid logging secrets in prompts or run logs.
- Restrict editing/publishing capabilities to authorised roles when multi-user access is introduced.

## 10. Validation and acceptance-test catalogue

The first production release should not be considered complete until these gates pass.

### Corpus and source integrity
- Source manifest hashes match imported source files.
- Every displayed word maps to one source edition and one real word position.
- Known differences in tokenisation are explicitly represented, not silently discarded.
- Ayah-end markers are excluded from real-word annotation coverage and recitation word numbering.

### Translation chunk integrity
- Every chunk contains one or more complete contiguous source word positions.
- Chunks are ordered and tile all real ayah words exactly once: no gap, overlap, omission, duplication, or reordering.
- Reconstructed Arabic comes from source text, not an LLM response.
- English and Bangla translations share the exact same word spans.
- A Bangla edit cannot change the chunk boundaries.
- Mandatory English/Bangla terminology and script rules pass.
- Chunk length is a review signal, not a hard segmentation quota.

### Grammar and syntax integrity
- Source morphology rows reconcile to source inputs.
- Sentence nodes preserve token order and source relation/head references.
- Implicit nodes are represented without fake written-word positions.
- Cross-ayah sentences and words with segments in adjacent sentences are supported.
- Secondary dictionary disagreement is retained as separate evidence.
- Missing or unmarked grammar is not inferred.

### Curriculum and phrase integrity
- Six core construction labels remain separate from sentence roles, clauses, and source constituent labels.
- Badali/apposition candidates stay in review until explicitly approved.
- Containment hierarchy is not presented as proof of dependency.
- Repeated lexical patterns do not automatically get grammar labels.

### Analytics integrity
- Every table declares the row unit, source population, and denominator.
- QAC, QUL, and MASAQ counts remain separate unless a formally documented compatible crosswalk is supplied.
- Unmarked values remain visible.
- Validation reconciles all generated summaries to the underlying source records.
- Re-running with the same source versions and code produces reproducible outputs.

### Review and audit
- Structural failures block publication.
- Semantic audits create review candidates and do not silently mutate annotations.
- All reviewer actions and generated revisions are recorded.
- Previous approved versions can be inspected and restored.

## 11. Delivery phases

### Phase 0 — Data contract and source clearance
- Confirm canonical text edition(s) and word-ID policy.
- Define the unified logical schema and versioning rules.
- Register source provenance and licensing constraints.
- Import a small test fixture (Al-Mulk) and validate text/word identity.

### Phase 1 — Reader and aligned annotations (MVP)
- Corpus registry and source integrity checks.
- Quran reader with word selection.
- Flat Arabic phrase chunks and aligned English/Bangla translations.
- Annotation run logging, retry, QA, human review, and reader-data builder.
- Offline test suite and small live annotation pilot.

### Phase 2 — Grammar and lexicon explorer
- Import the two canonical morphology/syntax layers.
- Word feature panel, root/lemma queries, sentence browser, dependency tree, implicit nodes.
- Source issue reports and provenance display.

### Phase 3 — Phrase and curriculum explorer
- Extract source constituents and relation-derived units.
- Implement six-construction crosswalk with evidence and review labels.
- Repeated lexical chunk search and curriculum mapping.
- Teacher review queue and memorisation-order reports.

### Phase 4 — Research analytics
- Reproducible QUL/QAC/MASAQ analysis adapters.
- Vocabulary, morphology, syntax, phrase, and curriculum frequency reports.
- Source population and compatibility checks.
- CSV/JSON/DOCX/PDF exports.

### Phase 5 — Learning experience enhancements
- Curriculum progression, lesson pages, practice/review, saved learning state, and optional recitation playback/highlighting.
- Multi-user roles and publishing workflow if required.

## 12. Open decisions before implementation

1. **Primary display text:** Is IndoPak Nastaleeq the primary reader edition, with Uthmani retained for source comparison, or should the reader support both equally?
2. **Bangla scope:** Is Bangla required in the first release for every phrase and word gloss, or should English be the first production language with Bangla completed per ayah?
3. **Annotation approach:** Should the initial engine use one model request per ayah (recommended for traceability) or pilot batch requests for cost efficiency?
4. **Grammar data authority:** Which QAC version/export is authoritative when the raw morphology and convenience export disagree?
5. **MASAQ usage:** Is the supplied MASAQ snapshot cleared for the intended use, and is its exact version known?
6. **Audience:** Is the initial interface primarily a learner's reading/study app, a research tool, or an annotation workbench? The data core can support all three, but MVP screens should prioritise one.
7. **Deployment:** Local/offline single-user first, or hosted multi-user from the beginning?
8. **Explanations:** Will grammar explanations be written and reviewed as a new content layer, or will the first release expose source tags and relationships only?

## 13. Source evidence and limitations

This specification consolidates documented capabilities from the uploaded archive. The main source documents reviewed were:

- `quran-annotations-bangla-full-1/README.md`, `annotations/SCHEMA.md`, `CONVENTIONS.md`, and `TESTED.md`.
- `quran-annotations-bangla-full-claude-final/README.md`, `docs/SCHEMA.md`, `docs/QUESTIONS.md`, and `docs/plain-language-guide.md`.
- `Quranic_Arabic_Phrase_Chunk_Dataset/README.md` and `docs/CHUNK_SCHEMA.md`.
- `Quranic_Arabic_Reproducible_Analysis/README.md`, `SOURCES_AND_LICENSES.md`, and its methodology/limitations notes.
- `quran-annotations-bangla-full-pilot/README.md` for optional batching, routing, escalation, and review workflow ideas.

The existing projects are documented command-line pipelines and dataset/report generators, not a fully implemented unified user-facing application. Reader screens, role permissions, saved progress, and a shared service/API are therefore proposed requirements, not claims about existing functionality.

### Licensing and release gate

The archive's own licensing notes identify material requiring review before redistribution or commercial deployment: QAC morphology carries a GNU GPL notice and attribution requirements; relevant Quran text includes Tanzil terms, including a CC BY-ND 3.0 notice; the cited MASAQ V6 record lists CC BY-NC 3.0 but the exact supplied CSV profile is not fully reconciled to the publication; QUL resources can have resource-specific terms. The archive also notes that certain supplied book PDFs are personal-use-only and are excluded from the reproducible analysis package. Obtain and record rights/attribution decisions for each source before packaging a public or commercial release.

---

**Product direction:** Build one coherent platform around immutable Quran text, shared word IDs, aligned phrase translations, separate source grammar layers, carefully qualified curriculum mappings, and reproducible analysis. Reuse data contracts and algorithms selectively; do not merge the old codebases wholesale.
