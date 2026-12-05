# Quranic Arabic Learning App
## Consolidated Feature Specification

**Version:** 0.3  
**Date:** 2026-12-03  
**Status:** Revised after product decisions  
**Product:** Local, offline-first, single-user Quranic Arabic reading and study application  
**MVP audience:** Individual learner  
**Reference projects:** `quran-annotations-bangla-full-1`, `quran-annotations-bangla-full-claude-final`, `Quranic_Arabic_Phrase_Chunk_Dataset`, and `Quranic_Arabic_Reproducible_Analysis`

---

## 1. Product definition

Build a new, local-first Quranic Arabic reading and study application. Reuse useful data contracts, validation rules, algorithms, and licensed datasets from the existing projects, but do not merge their applications or preserve their historical architecture wholesale.

The MVP is a learner's reading/study tool, not an annotation workbench, hosted service, multi-user classroom, or research portal.

The learner should be able to:

- Read the Quran in the selected primary Arabic text edition.
- Read English translations and phrase-level study material.
- Browse available source grammar tags and relationships.
- See which source records are present, missing, ambiguous, or not connected to the selected Quran text.
- Inspect the provenance of a tag, relationship, translation, or dataset.
- Use the application without an internet connection after installation and data import.

The application must be careful about what it knows. It should show source data and relationships without inventing explanations, forcing cross-source matches, or silently repairing text.

## 2. Confirmed product decisions

| Topic | Decision | Specification consequence |
|---|---|---|
| Primary Quran text | Imla'i | Imla'i is the single canonical reader edition for Release 1. Do not use Uthmani as a competing or fallback primary text. Uthmani may be considered later as a separately identified reference edition. |
| IndoPak | Drop | Do not make IndoPak/Nastaleeq a primary or required supported edition in the MVP. |
| Bangla | Not required in Release 1 | English-only translation/annotation experience in the MVP. Keep the data model extensible for later language additions. |
| Annotation request size | One model request per ayah | No multi-ayah batching, model routing, or escalation in the initial engine. |
| Grammar authority | Use the latest available version | Import the latest approved release of each selected grammar source, record exact version and hashes, and do not silently combine snapshots. |
| MASAQ | Use MASAQ V6 as the initial target | Treat V6 as the selected baseline; verify the delivered package's identity, release metadata, and license before freezing the import. Do not claim it is the newest release without checking source metadata. |
| MVP user | Learner reading/study app | Reader and study navigation take priority over annotation tooling and research dashboards. |
| Deployment | Local/offline, single-user first | No accounts, hosted backend, collaboration, or required remote service for normal reading/study. |
| Grammar presentation | Expose source tags and relationships only | Show raw source labels, values, and links. Do not author or generate grammar explanations in Release 1. |
| Arabic alignment | Do not perform Quran Arabic word-level alignment | Do not force model chunks or grammar tokens onto Quran word positions. Report material that is not aligned, with evidence and status. |

### 2.1 Canonical script: Imla'i

Imla'i is the canonical Quran text edition for the reader and all ayah-level content in Release 1. Select and pin one specific Imla'i source package/version in the corpus manifest, including its provenance, file hash, license, attribution, and import date.

Uthmani is not a second canonical source and is not required in the MVP. It may be considered later as an optional, separately identified reference edition; it must never silently replace or modify Imla'i text. IndoPak is excluded from the MVP because its source support is not considered strong enough for this product.

### 2.2 Meaning of “no Arabic word-level alignment”

This is a deliberate product constraint:

- Do not tokenize the Quran display text and assign canonical word IDs for the purpose of aligning AI-generated chunks.
- Do not require model output to return Quran word indices or word-position spans.
- Do not create a forced mapping between AI chunk text, Quran display words, and grammar-source tokens.
- Do not move, split, merge, or rewrite source Quran text to make an annotation fit.
- Retain the original AI-produced Arabic chunk text, if present, and compare it at phrase/text level with the selected ayah text.
- Report exact matches, matches under an explicitly named normalization, partial matches, ambiguous matches, and unmatched content.
- Preserve native identifiers and positions inside imported grammar datasets, but do not imply that these are aligned to the reader's Quran edition unless a reliable source mapping is explicitly available.
- When a source relation cannot be connected reliably to the reader's ayah text, display it as source-native or unlinked and include it in the non-alignment report.

The application reports alignment status; it does not manufacture alignment.

## 3. Goals

1. Provide a dependable offline Quran reading and study experience.
2. Use Imla'i as the single canonical Arabic text edition for the primary display.
3. Present English phrase-level translations/annotations without requiring word-by-word Arabic alignment.
4. Expose the latest selected grammar-source tags and relationships transparently.
5. Make missing, ambiguous, or non-aligned content visible rather than hiding it.
6. Keep imported source records distinct from AI-generated and user-created records.
7. Preserve source version, licensing, and provenance information.
8. Keep the architecture small enough for a single-user local application while allowing future language and feature expansion.

## 4. Non-goals for Release 1

- Bangla translations or Bangla phrase annotations.
- IndoPak/Nastaleeq as a primary or required secondary edition.
- Arabic Quran word-level alignment.
- Automatic matching of Quran display words to grammar-source tokens.
- Forced alignment of AI Arabic chunks to Quran word positions.
- Automatic correction of unmatched AI Arabic text.
- Grammar explanations, generated tafsir, or authored teaching explanations.
- Multi-user accounts, roles, classroom management, sharing, or collaboration.
- Hosted/cloud-first deployment.
- Multi-ayah model batching, model routing, escalation, or parallel annotation requests.
- Full authoring and publishing workflow for teachers or annotators.
- Payment, social, community, or public API features.
- Combining frequency counts from incompatible source populations.
- Redistributing source material where the license does not permit it.

## 5. Source and content policy

### 5.1 Quran text source

- Use Imla'i as the canonical display edition.
- Keep the imported source text unchanged.
- Store source name, release/version, file hash, license, attribution, and import date.
- Do not treat normalized text as canonical display text.
- Any normalization used for diagnostics must be named and reproducible.
- Keep ayah boundaries and source identifiers from the selected source.
- Do not introduce Quran word-level IDs for AI annotation alignment.
- Uthmani or another secondary text edition may be imported in a later release only as a separately identified source. It must not be silently merged into or substituted for Imla'i.

### 5.2 Grammar data authority

- Use the latest available approved release of each chosen grammar dataset at the time of the import.
- Freeze the exact release/version, source URL or acquisition reference, file hash, license, and import date.
- “Latest” must be verified from source release metadata at implementation time; do not infer it from a folder name or old project timestamp.
- Keep QAC, QUL, and MASAQ as separate source families. A later version of one does not automatically supersede the others.
- Use MASAQ V6 as the initial MASAQ baseline, subject to checking that the supplied files are in fact V6 and that the license covers the intended local use.
- Preserve raw source tags, relation labels, token identifiers, and source positions.
- Do not overwrite source tags with translated or interpreted labels.
- When sources disagree, expose the competing source values and provenance rather than selecting a winner silently.

### 5.3 Source-native data versus reader text

Grammar datasets may use tokenization, segmentation, sentence boundaries, implicit nodes, or identifiers that differ from the selected reader text edition.

Therefore:

- Keep each dataset in its own source-native coordinate system.
- Preserve its original token IDs, segment IDs, sentence IDs, relation IDs, and positions.
- Link a source-native record to a reader ayah only when the source provides a reliable reference.
- Do not create a Quran word mapping to make navigation appear complete.
- If the link is unknown or uncertain, mark it `unlinked`, `ambiguous`, or `not_checked` and include it in diagnostics.
- A grammar relationship can still be browsed in its source-native view even if it is not connected to the main reader text.

### 5.4 Distinguish the units

Do not conflate:

- **Ayah:** the reader's canonical Quran passage unit.
- **AI phrase chunk:** a phrase/text segment returned by the annotation engine.
- **Grammar source token:** a token as defined by a particular grammar dataset.
- **Morphology segment:** a prefix/stem/suffix unit within a source token.
- **Syntax node:** a node in a source syntax/dependency structure; it may be implicit.
- **Source constituent:** a source-defined span or phrase node.
- **Repeated lexical pattern:** a recurring text sequence.
- **Curriculum concept:** a learning label or topic.

These units may be related, but a relationship must be explicit and evidenced. Similar names or text are not enough.

## 6. MVP functional requirements

### 6.1 Local Quran reader

**Priority:** P0

Features:

- Browse by surah and ayah.
- Display the selected primary Arabic edition.
- Display English ayah translation and English phrase-level study content where available.
- Navigate to previous/next ayah and surah.
- Search surah/ayah references and available text fields.
- Provide a readable layout for Arabic text and English content.
- Work offline without a network connection.
- Display the source edition and source version used by the reader.
- Make unavailable data explicit; do not show placeholders as if they were source content.

Not required in the MVP:

- Word-level selection and highlighting tied to a universal word ID.
- Word-by-word Arabic/English alignment.
- Audio playback or recitation timing alignment.
- Bangla overlay.
- Multi-edition synchronized reader.

**Acceptance criteria:**

- Every displayed ayah identifies its source edition and ayah key.
- The displayed Arabic text matches the imported source exactly.
- The reader continues to work with network access disabled.
- The UI does not imply word-level alignment where none exists.

### 6.2 English phrase annotation engine

**Priority:** P0 for generating the initial content; optional to run after the corpus is imported.

Features:

- Process one ayah per model request.
- Each request receives the ayah's Arabic text and the selected supporting context, such as the English ayah translation, word-by-word gloss material if available, and annotation conventions.
- Ask the model for ordered phrase-level segments and English phrase translations.
- The model may return Arabic phrase text as part of each chunk, but it must not be asked to invent or depend on Quran word indices.
- Preserve exact raw model response and parsed response.
- Store provider, model, model version, prompt version, request time, token usage/cost where available, input text hash, and attempt number.
- Save each ayah result independently so an interrupted run can resume without reprocessing successful ayahs.
- Retry only the failed ayah request, using bounded retry rules.
- Provide a dry-run mode to inspect the prompt without sending it.
- Keep model configuration and API credentials outside source code.
- Allow annotation generation to be disabled entirely; the reader must still work with already-imported content.

Explicitly excluded from the initial engine:

- Multiple ayahs in one request.
- Automatic model routing.
- Long-ayah escalation to another model.
- Multi-model consensus.
- A model-driven word alignment step.
- Automatic rewriting of source Quran text.

**Acceptance criteria:**

- One request corresponds to exactly one ayah.
- Each request/result is independently auditable and retryable.
- Raw model output is retained.
- The engine does not create or require Quran word-position spans.
- Failure to match Arabic chunk text is reported, not silently fixed.

### 6.3 Phrase-level non-alignment diagnostics

**Priority:** P0

This replaces the previous word-alignment requirement.

Purpose: show where AI-produced Arabic phrase text, grammar-source records, or other imported materials cannot be reliably connected to the selected Quran reader text.

For each AI-generated Arabic phrase chunk:

1. Retain the original chunk string exactly as returned.
2. Compare it with the selected ayah's source text.
3. Record the comparison method and normalization profile.
4. Report one of:
   - `exact_match`
   - `normalized_match`
   - `partial_match`
   - `ambiguous_match`
   - `unmatched`
   - `not_checked`
5. Do not assign word positions or claim word-level alignment.
6. Do not silently edit either side to produce a match.

For imported grammar sources:

- Keep source-native token, sentence, and relation references.
- Record whether a reliable ayah-level link exists.
- Report source records with missing, ambiguous, or unsupported reader links.
- Do not infer a link from matching Arabic strings alone if the match is not unique or reliable.

Diagnostic views:

- Ayahs with one or more unmatched phrase chunks.
- Chunks with exact, normalized, partial, ambiguous, or no match.
- Grammar-source records with no reader-ayah link.
- Records with conflicting candidate ayah links.
- Source text that appears omitted from annotation output, where this can be determined safely.
- Summary counts by source version, surah, ayah, and status.

Each report row should contain, where applicable:

- Source edition and version.
- Surah and ayah reference.
- Exact original Arabic phrase/chunk string.
- Exact source ayah text.
- Match status.
- Comparison/normalization method.
- Candidate matches, if any.
- Diagnostic reason.
- Timestamp and software version.

**Important:** A `normalized_match` is only a text comparison result. It is not a claim that the phrase has been aligned to Quran words.

**Acceptance criteria:**

- Every non-exact match is visible in a report.
- No record is silently forced into a match.
- Results can be regenerated deterministically from the same inputs and comparison profile.
- A user can distinguish exact text matches from normalized or ambiguous matches.
- The application never displays word-level alignment as a result of this diagnostic.

### 6.4 Grammar source browser

**Priority:** P0 for source data browsing; P1 for advanced query features

Features:

- Import the latest approved source release for each selected grammar dataset.
- Use MASAQ V6 as the initial MASAQ data source, after package/version/license verification.
- Show source name, source release/version, raw tag, raw feature value, raw relation label, and native source identifiers.
- Show source-native links between syntax nodes, heads, dependents, morphology segments, sentences, and constituents where the source defines them.
- Display the original source label alongside any optional short UI label.
- Display raw source records even if they are not aligned to the reader edition.
- Distinguish `linked`, `unlinked`, `ambiguous`, and `not_checked` cross-source status.
- Provide basic filtering by source, surah/ayah reference where available, POS/tag, relation, root/lemma where supplied, and sentence/node identifiers.
- Provide a source provenance panel for every record.

Do not provide in Release 1:

- Generated grammar explanations.
- Generated tafsir or semantic interpretations.
- Teacher-authored lesson explanations.
- An inferred grammatical answer where the source is silent.
- A unified cross-source word ID created by fuzzy matching.

**Acceptance criteria:**

- A displayed grammar tag can be traced to an exact source record and version.
- Source relationships are represented as supplied.
- Unlinked source records remain discoverable.
- Raw and derived fields are visually distinguishable.

### 6.5 Source relationships explorer

**Priority:** P1

Purpose: let the learner inspect connections present in a grammar source without creating explanatory content.

Features:

- Browse source-defined head/dependent relationships.
- Show dependency links and relation labels.
- Browse source sentence and constituent structure.
- Show morphology segment groupings within a source token where supplied.
- Show root/lemma relations where supplied by the imported source.
- Display implicit nodes as source-native nodes, not as written Quran words.
- Show relationship direction and native identifiers.
- Provide a plain source-record view for every graph/table item.

The relationship explorer must not translate raw tags into unsupported grammar explanations. It can expose a tag label and the records it connects; it must not claim why the relationship exists.

### 6.6 Local study utilities

**Priority:** P1, kept deliberately small

Features:

- Local bookmarks or saved ayah references.
- Personal notes attached to surah/ayah references.
- Recently viewed surahs/ayahs.
- Local study history, with a clear option to clear it.
- No account or sync requirement.

This data remains on the local device. Export/backup may be added as a simple local file operation.

### 6.7 Basic search

**Priority:** P1

Features:

- Search surah and ayah references.
- Search Arabic text in the selected source edition.
- Search English translation and phrase text.
- Search source tag names and relation labels.
- Filter grammar records by source and raw tag.

Search must not imply that two similar Arabic strings are the same word or grammatical unit. Results should show their source and location.

## 7. Later capabilities (not MVP commitments)

These are candidates for later releases, not requirements for the first release:

- Bangla translations and phrase annotations.
- Additional Arabic script editions, if supported by reliable sources and licensing.
- Audio/recitation playback and timing links.
- More detailed phrase and curriculum construction layer.
- Repeated n-gram and lexical pattern analysis.
- Vocabulary frequency and memorisation ordering.
- Rich grammar explanation authored and reviewed by qualified people.
- Teacher/annotator review workflow.
- Multi-user, classroom, or hosted service.
- Batch annotation and model routing after quality and cost evaluation.
- Advanced reproducible research reports and export formats.
- Cross-edition comparison tools.

The application architecture should not block these features, but they should not delay the MVP.

## 8. Logical data model

The MVP should use a modest local database with explicit source provenance. It should not introduce a universal Arabic word table solely to force cross-source alignment.

| Entity | Purpose / key fields |
|---|---|
| `SourceManifest` | Source family, name, release/version, hash, license, attribution, import date, source location/reference |
| `AyahText` | Source edition ID, surah, ayah, exact Arabic text, optional declared normalized text |
| `AyahTranslation` | Ayah source ID, language, translation text, translation source, provenance |
| `AnnotationRun` | Provider/model, model version, prompt version, run settings, created time |
| `AnnotationAttempt` | Run ID, surah/ayah, raw request/response, parsed response, error, token/cost metadata, attempt number |
| `PhraseChunk` | Ayah ID, sequence order, exact model-returned Arabic phrase text, status, annotation attempt |
| `PhraseTranslation` | Phrase chunk ID, language, translated phrase, provenance, review status |
| `PhraseMatchDiagnostic` | Phrase chunk ID, source ayah ID, match status, method/profile, candidate info, diagnostic reason |
| `GrammarSourceRecord` | Source manifest ID, native record ID, native token/sentence/node IDs, raw payload or structured raw fields |
| `GrammarRelation` | Source manifest ID, native relation ID, head/dependent native IDs, raw relation label, raw attributes |
| `SourceAyahLink` | Source record ID, ayah ID if known, status (`linked`, `unlinked`, `ambiguous`, `not_checked`), evidence/method |
| `Bookmark` | Local ayah reference, created time, optional label |
| `StudyNote` | Local ayah reference, note text, created/updated time |

### Data model rules

- Store Arabic text as delivered by each source. Never overwrite it with a normalized form.
- Normalized comparison text is derived and versioned by normalization profile.
- Phrase chunks are text records ordered within an ayah; they do not require word-position spans.
- Source grammar identifiers remain native to their dataset.
- A link between a source record and an ayah is a separate, evidence-bearing record.
- Avoid a global `Word` entity in the MVP unless a later, independently justified feature requires it.
- Preserve raw source payloads or a lossless representation so future schema changes do not discard source information.
- Use explicit schema versions and migrations.

## 9. Local/offline architecture

Recommended implementation: a local modular application with an embedded database and static/local content assets.

Logical components:

1. **Reader UI** — surah/ayah browsing and study display.
2. **Local content service** — fetches ayah text, translations, phrase chunks, and grammar source records.
3. **Source importers** — one importer per source family/version.
4. **Annotation runner** — one ayah per model request; optional and not required for reading.
5. **Non-alignment diagnostics** — deterministic phrase-level comparison and source-link status reports.
6. **Local database** — imported source records, annotations, diagnostics, notes, and bookmarks.
7. **Source manifest and licensing registry** — records exact versions, hashes, and use restrictions.

Offline requirements:

- The reader, imported annotations, grammar browser, and local notes work offline.
- No remote service is required to open or browse existing content.
- Annotation generation may require either a locally installed model or a configured external model endpoint. This is a content-production operation, not a dependency of the reading app.
- API keys, if used, stay outside the database export and source repository.
- The app must clearly indicate when an operation would require network access.

No account system or synchronization service is required in Release 1.

## 10. User journeys

### Journey A — Read and study an ayah

1. Open a surah and select an ayah.
2. Read the canonical Arabic source text.
3. Read its English translation and phrase-level English study segments.
4. Open the available grammar source records for that ayah, where reliable links exist.
5. Inspect raw tags and source relationships.
6. See any unmatched or unlinked content in the diagnostics panel.
7. Save a bookmark or local note.

### Journey B — Inspect phrase annotation

1. Open the annotation record for an ayah.
2. See the Arabic phrase strings and their English phrase translations.
3. See the comparison status for each Arabic phrase string.
4. For unmatched/ambiguous results, inspect the original chunk and source ayah text side by side.
5. Do not receive a forced word mapping or automatic correction.

### Journey C — Explore grammar source data

1. Open a grammar record from an ayah where a source link exists.
2. View the source/version and raw tag.
3. Open its source-native head/dependent or morphology relationships.
4. Navigate to related source-native records.
5. If no reliable reader-text link exists, see the record as unlinked rather than being shown at a guessed Quran word.

### Journey D — Check source coverage

1. Open the data status page.
2. Select a source and version.
3. Review imported record totals and missing fields.
4. Review linked, unlinked, ambiguous, and not-checked ayah references.
5. Review AI phrase chunks that are exact, normalized, partial, ambiguous, or unmatched.
6. Export a diagnostic report if needed.

## 11. Validation and acceptance tests

### 11.1 Quran text integrity

- Imported ayah text matches the selected source files exactly.
- The source edition and version are shown in the application.
- Normalized text never replaces canonical display text.
- IndoPak is not required for any MVP workflow.

### 11.2 Annotation integrity

- Each model request handles exactly one ayah.
- Raw request and response are retained.
- Phrase chunks preserve their returned Arabic strings.
- English translations attach to phrase records, not invented Quran word positions.
- A failed request can be retried independently.
- No word-level alignment is generated.

### 11.3 Non-alignment diagnostics

- Exact and normalized matching use documented comparison methods.
- Partial, ambiguous, and unmatched chunks are visible.
- All unlinked/ambiguous source records are reportable.
- No fuzzy match is promoted to a confirmed link without a separately defined and reviewable rule.
- The report identifies source edition/version, source record, ayah, method, status, and diagnostic details.
- Re-running diagnostics on the same inputs and normalization profile gives the same result.
- Diagnostics do not alter source text or model output.

### 11.4 Grammar provenance

- Every source tag and relation shows its dataset and version.
- Latest selected release metadata and file hashes are stored.
- MASAQ import identifies itself as V6 only after package verification.
- Source-native IDs remain unchanged.
- Conflicting source values remain visible as separate source records.
- No missing grammar feature is filled by inference.
- No grammar explanation is generated or presented as source fact.

### 11.5 Offline operation

- Reader and imported content work with network access disabled.
- Grammar source browsing works offline.
- Bookmarks and notes persist locally.
- Annotation generation clearly indicates whether it requires a local model or network endpoint.
- Normal reading does not require an API key.

## 12. Delivery plan

### Phase 0 — Source verification and data contract

- Select and verify the exact Imla'i source package/version, then record its hash, license, and provenance.
- Exclude IndoPak from the MVP.
- Verify exact latest grammar source releases and pin their hashes.
- Verify the supplied MASAQ package is V6 and review the license.
- Define normalization profiles for phrase-level non-alignment diagnostics.
- Define the local database schema and source manifest.
- Build a small fixture and validate exact Quran text import.

### Phase 1 — Reader MVP

- Local application shell and embedded database.
- Surah/ayah navigation.
- Primary Arabic edition.
- English ayah translation.
- Offline operation.
- Source/version display.

### Phase 2 — Phrase annotation and diagnostics

- One-model-request-per-ayah annotation runner.
- English phrase translation records.
- Raw request/response logging.
- Phrase-level exact/normalized/partial/ambiguous/unmatched diagnostics.
- Report for non-aligned phrase content.
- No Quran word-level alignment.

### Phase 3 — Grammar source browser

- Import latest approved grammar source releases.
- Import MASAQ V6 after verification.
- Display source tags and raw values.
- Display source-native relationships.
- Add source provenance and unlinked/ambiguous record reports.
- Do not add grammar explanations.

### Phase 4 — Study utilities and polish

- Local bookmarks and notes.
- Basic search and filters.
- Data status and diagnostics screens.
- Backup/export of local user data.
- Performance and offline tests.

### Later phases

Consider Bangla, audio, curriculum, repeated phrase analysis, authored explanations, advanced analytics, and multi-user support only after the learner MVP is stable.

## 13. Licensing and release gate

Before redistributing any source data, record its license, attribution, and permitted use. The earlier project documentation identifies restrictions requiring attention for Quran text, Quranic Arabic Corpus (QAC), QUL, MASAQ, and supplied books. In particular:

- Verify the exact license attached to the selected Imla'i text package.
- Review QAC attribution and license requirements for the imported grammar data.
- Review resource-specific QUL terms.
- Verify the MASAQ V6 license and whether the intended local use is permitted.
- Do not bundle personal-use-only books or restricted materials in the application distribution.
- Keep source manifests and attribution notices with the imported data.

A source being present in the archive does not itself grant redistribution rights.

## 14. Decisions deliberately deferred

The canonical text decision is settled: Imla'i is primary. These remaining items are not blockers to the product direction, but must be resolved before the relevant implementation:

1. Exact Imla'i source package/version and its source/license verification.
2. Exact normalization rules permitted for phrase-level comparison (for example, whether specific orthographic marks may be ignored). Exact match must always remain separately visible.
3. Exact latest release identifiers for each grammar source at import time.
4. Verification of MASAQ V6 package identity and license.
5. Whether phrase annotation generation will use a local model or a configured remote model endpoint. The reader itself must remain offline-capable.
6. Whether local notes/bookmarks are required in the first usable build or can follow the reader.

---

## Product direction summary

Build a local, offline-first Quranic Arabic reading and study app for one learner. Use Imla'i as the single canonical Quran text edition; Uthmani may be considered only as a separately identified optional reference in a later release; drop IndoPak. English is the only required translation language in Release 1. The annotation engine processes one ayah per model request. Grammar imports use the latest verified releases, with MASAQ V6 as the initial target. Release 1 exposes source tags and source-defined relationships, not grammar explanations. Do not perform Arabic Quran word-level alignment: retain phrase/source material and report what is exact, normalized, partial, ambiguous, unlinked, or unmatched. Never force a match.
