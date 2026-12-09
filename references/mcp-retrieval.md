# Academic MCP retrieval in practice

## Verify the route before depending on it

Inspect the session's live tool descriptions. For unified paper-search-mcp `search_papers`, select `sources` explicitly and compare them with `sources_used`, `source_results` and `errors`. Missing providers, timeouts, blocked responses or missing credentials leave a search branch uncovered. A zero can conceal a provider failure. Check relevant diagnostics or try a small source-native query when the distinction affects the answer.

## Match each source to its actual function

| Source family | What to check |
|---|---|
| OpenAlex, Crossref, Semantic Scholar | Some `read_*` tools return only metadata. Search fields, query syntax and available citation links differ. |
| PubMed, Europe PMC, PMC | PubMed discovery and repository full text cover different sets. Match PMID, PMCID or DOI when switching copies. |
| bioRxiv, medRxiv | A category/date listing can silently accept an invalid category and return recent records from all fields. Check actual support for free text, category, interval or DOI. |
| CORE, OpenAIRE, DOAJ, HAL, Zenodo | Links may resolve to a landing page, dataset or different asset. Check the returned item. |
| SSRN and ACM metadata tools | An OpenAlex/Crossref-backed route does not represent independent coverage of the native index. |
| Google Scholar, CiteSeerX, BASE | Challenges, registration and harvesting/local filtering can limit use and ranking. |
| Unpaywall | Resolves open-access copies by DOI, with a configured contact email. |
| Scopus, Web of Science, IEEE | Metadata API credentials, source selection and full-text rights are separate. Some routes can be unavailable in a unified bundle. |

## Build a search that can find more than one branch

Translate the query to supported fields and filters. A PubMed field-tag query and a free-text endpoint may select different records. Check filters on returned records or through a source-specific search. In some unified implementations `year` applies only to Semantic Scholar, so it cannot establish cross-source date coverage. [Correct the route](search-strategy.md#concept-and-query-evolution) before raising retrieval depth for a noisy batch.

## Expand and account for truncation

`max_results` or `max_results_per_source` can cap the list without a cursor. `total` or `raw_total` may count only retrieved records. If supported, paginate or increase depth, use complementary partitions or expand from verified seeds. Use `get_referenced_papers` and `get_citing_papers` where exposed. Check their page, request and time budgets and returned errors. Match the seed's identifier and version because graph records may mix identities. For a missing consequential branch, check the original bibliography or another verified graph. Report material caps that remain under the [coverage stopping conditions](search-strategy.md#stopping).

## Obtain and verify original material

Follow [authorized access](source-safety.md#authorized-access). For `download_with_fallback`, pass the verified identifiers and an absolute task-specific save directory, with `use_scihub=false`. Verify the returned content and identity. Some reader tools download or cache files, which can require approval.

Where exposed, `fetch_paper_text` is an in-memory alternative for a verified arXiv ID or PMCID. Inspect `source`, `paper_id`, page/character limits, the returned URL and truncation. The `pmc` and `europepmc` routes can use the same Europe PMC XML endpoint. An `extract_sections` result is bounded by its requested sections and page/character limits. Use [full-text reading](fulltext-reading.md) to determine whether the relevant original evidence was actually read.
