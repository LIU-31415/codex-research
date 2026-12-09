# Search Strategy

## Search intent

Use exploratory searches for terminology and field branches, focused searches for a defined question, and `COVERAGE` when the user wants to reduce missed literature within stated source, date, language and publication-type bounds. For each substantial coverage query record exact query, source, run date, filters and sorting, requested limit, covered pages/cursors and any reported total or truncation. Record untested branches and failed sources. Claim a formal systematic or scoping review only if its required procedures were performed.

## Choose the search route

### Concept and query evolution

Define the relation to establish and which dimensions must match for direct evidence. Keep broader, narrower and adjacent concepts distinct from synonyms. Use older names, controlled vocabulary and free text where useful, checking what a mapped heading covers. For eligibility criteria absent from indexed fields, relax query constraints and screen the resulting records. Keep contrary and null findings eligible under the same criteria.

Translate queries to each endpoint's actual fields, syntax, filters and ranking. When hits share vocabulary but miss the question, diagnose which required dimension failed. Try a discriminating term, a better source, or expansion from a verified seed. Apply the same fit criteria after correction and check whether a new restriction hides a known eligible paper or branch. Consider terminology, indexing, source coverage or caps before inferring a gap from sparse results.

### Source selection

Choose sources by their role and actual coverage. Use authoritative sources for terminology and primary-source leads, suitable discipline or regional indexes when those branches matter, and original records for evidence. A failed source leaves a coverage limitation.

### Capability negotiation

Check whether available tools actually provide the needed discovery, metadata, abstracts, readable full text or citation links. Select tools by capability. Use [academic MCP retrieval](mcp-retrieval.md) for provider behavior and [source safety](source-safety.md#authorized-access) for acquisition constraints.

If a missing capability prevents the agreed result, explain the impact and offer connector setup or an explicitly bounded existing-tool route. Recommend one. Obtain the user's choice unless already made. Before approval, hold installation, configuration edits, authentication and credential requests. Verify approved setup with one harmless real call. If refused or unavailable, close that path, continue with already-authorized alternatives, and preserve the effect on the requested result. Cleanup needs authorization and applies to temporary files created by the attempted setup.

[paper-search-mcp upstream](https://github.com/openags/paper-search-mcp) is separately maintained.

## Screen and extend

### Evidence access states

Apply the [identity and access rules](evidence-reasoning.md#preserve-evidence-boundaries) to actual content. A field labeled `abstract` may contain a snippet. A default zero citation count may mean missing data.

### Candidate identity and deduplication

Match DOI or another stable identifier, or title, authors, year and provenance. Preserve preprint, conference, article, correction and repository relationships. Combine duplicates without treating versions or reports of one study as independent evidence.

### Screening decisions

Establish eligibility by question, system, comparison and evidence type. A title/abstract assigns provisional fit. Read the relevant body when eligibility is unresolved or the finding will support a claim. Distinguish direct evidence, contextual or method references, unresolved eligibility and exclusions. Record material exclusions or pending decisions with their reasons. If criteria change, revisit affected earlier decisions. Preserve actual record/report/study counts when a formal review requires them.

Use [claim-specific fit](evidence-reasoning.md#assess-fit-to-the-actual-question), [reliability](evidence-reasoning.md#appraise-reliability-separately-from-relevance) and [reading depth](fulltext-reading.md#choose-reading-depth) to promote a result to key evidence.

### Prioritizing papers for reading

Prioritize results most likely to change the answer, including well-matched contrary results and independent checks. Evaluate [publication and citation context](evidence-reasoning.md#publication-and-citation-context-after-relevance) after topical fit.

### Citation expansion

Use original references to trace findings or methods and forward citations for validation, corrections, counterexamples and transfer. Choose verified seeds across material branches. Verify what each consequential citing work actually contributes. An unavailable list or truncated citation branch limits coverage.

### Known-paper validation

Use already verified in-scope papers to diagnose recall when it could affect coverage or a proposed gap. A miss may reflect terminology, filters, indexing delay, result depth, identity mismatch or missing database coverage. Recovering a seed helps diagnose the route and leaves the overall coverage question open.

## Decide whether to continue

### Gap-driven retrieval

Update claims after important findings. Choose a targeted read, identity or independence check, or query for the missing observation, condition, comparison or alternative most likely to change the judgment. Before claiming a research gap, try to disconfirm it via the closest feasible evidence, such as adjacent terminology or fields, original studies behind reviews, later validation and contrary results. Future-work statements are leads. Distinguish unsearched literature and inaccessible reporting from a specific untested scientific relation.

### Stopping

For a focused task, stop when the requested judgment is supported or feasible evidence work leaves a specific unresolved part. For `COVERAGE`, complete the declared query families and source roles, address material expansion gaps, and check that successive batches add little independent, high-relevance evidence. A capped repeated result list cannot establish saturation. Paginate, change depth or use complementary queries where feasible. If access, truncation or an agreed limit prevents further coverage, report the affected branches and make any absence statement specific to searched sources, queries, dates and access.
