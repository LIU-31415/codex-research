# Evidence and Reasoning

## Checkpoints for consequential claims

Follow the [evidence and completion checks](../SKILL.md#deliver-and-preserve-continuity) for the final wording. Use the criteria below to judge source–claim fit, reliability and inference. Reuse completed checks for unchanged evidence and wording.

When a prior summary or draft claim could determine the conclusion, check its decisive premise as an open question. For example, ask “Which data produced this figure, and did they also enter model fitting?” Read the primary material or reconstruct the calculation to answer it, then compare that result with the proposed claim. Revise the claims that depend on the answer.

### Brief source comparison

For appraisal or a material abstract/conclusion assertion, keep a pairing: source statement and locator → original result and locator → agreement, overreach, conflict, or unresolved → consequence. Separate assertions that need different checks, such as a number, its uncertainty, duration, transfer or mechanism. Compatible assertions with the same disposition can share one line.

Include this result beside the affected study judgment. For material conflict, give both statements and locators, the relevant conditions and the effect on the claim. For agreement, name the compared material and its relevant locators. Resolve extraction, version, rounding or definition differences before treating them as scientific conflict. Check the affected final text against the paired evidence so that the specific consequence stays visible.

If a material discrepancy warrants independent review and delegation is permitted, let a reviewer first identify source-grounded observations from the original materials without giving the draft or expected discrepancy. Compare afterward and verify proposed repairs against the source.

## Preserve evidence boundaries

- `SEARCH_HIT`: lead or snippet only.
- `METADATA_ONLY`: bibliographic details obtained.
- `ABSTRACT_READ`: explicit abstract read for screening or an attributed account.
- `FULLTEXT_FILE_AVAILABLE`: original asset accessible and matched to the target work/version.
- `FULLTEXT_TEXT_READ`: actual body text read within the recorded sections.
- `FULLTEXT_LOCATED`: decisive body passage, table, figure or equation read with its relevant context and locator.

Match title, authors, identifier when available, document type and version relationship before assigning any `FULLTEXT_*` state. An unidentified asset remains pending. Track article, versions and supplements separately when access differs. A claim-specific excerpt supports only what it contains. In supplied-material tasks, record the actual item and locator. Apply similar boundaries to data and code, including whether anything was run. Explicit human checking is a separate `HUMAN_VERIFIED` flag. Publication status and evidential quality are separate from access.

## Assess individual results

### Publication status

Check the publication record and linked notices for papers central to the conclusion. Reuse an authoritative status check already completed. For a standalone copy or an unclear publication record, search the DOI or exact title. Use one paper identifier per query and batch separate queries when supported. If a query fails to locate the paper, try its other identifier or a record with linked notices.

When a notice appears, read the passage that explains which result, figure, or table it changes. Switch sources if you have only a listing or the text leaves a material question open. Once the wording resolves the affected claim, apply the correction and retain the notice locator and original locators for the rest of the reasoning. Record the source, date, and affected claim. Exclude retracted or withdrawn findings from affirmative support. When an expression of concern affects the claim, identify the uncertainty and seek independent evidence. A supplied-material restriction leaves external status unchecked if the record is absent.

When a notice raises a material integrity concern, identify the affected result and attribute the reason to the notice. Describe fabrication as established only when an authoritative finding establishes it.

### Claim-specific relevance and support

For a decisive source–claim pairing, explain how the located observation supports the wording. The same paper may be direct evidence for a method and only context for an application. Split or narrow a partially supported factual statement.

#### Assess fit to the actual question

Check the actual object or population, relation studied, measured outcome and conditions required for this claim. Distinguish application motivation from the tested system, proxy from target outcome, and measurement validation from evidence of application performance. An abstract with missing decisive details leaves fit provisional. An in-scope null result is eligible.

#### Appraise reliability separately from relevance

Judge each result by what its design can establish. Check the comparator, definitions, controls or assumptions, independent units versus repeated observations, analysis choices, uncertainty and alternatives. State what a documented weakness or unknown changes about the judgment. Record whether available data or code were inspected or run before claiming reproduction.

When a numerical inconsistency, anomalous figure or unexplained reporting difference could change the judgment, check the original presentation, definitions and relevant versions or notices. Seek independent corroboration when it can resolve the concern. Set aside the affected result if the verified problem makes it unreliable for the claim. If the issue remains unresolved, report the concrete discrepancy and its effect on the evidence.

##### Publication and citation context after relevance

Use venue, publication status and citation context as auxiliary signals once fit is established. Verify counts and metrics when they matter, with source/date and an appropriate field, age or document-type comparison. Inspect citation use before treating influence as validation. Article-level methods, evidence and status govern the judgment.

#### Decide whether a result can become key evidence

Require matched identity, located original material, enough methods to assess the claim, and a justified role within its scope. Material conflicts must be reconciled or reflected in the judgment. Preserve usable findings when another component stays unsupported.

### Match evidence to the research question

Match appraisal to the claim. A theory depends on definitions, assumptions and proof. Simulations depend on calibration, model validation and sensitivity where material. Algorithm and system comparisons depend on datasets, baselines, metrics, evaluation conditions and leakage controls. Observational or qualitative work requires checking selection, context, competing accounts and what the design can distinguish.

### Fact checking

Trace decision-relevant numbers and methods to the original. Match each number to the analysis that produced it, including the sample, denominator, units, comparison and time window. When the study gives nested samples or several specifications, verify the result against its exact row or column and the corresponding methods or notes. Distinguish counts of participants from counts of observations. For time-dependent facts, keep the effective or checked date. When claims or values disagree within a paper, check time point, statistic, normalization, units, rounding, version and the rendered source if extraction is suspect. Preserve both locators for material differences, and keep the discrepancy visible if the values remain incompatible.

#### Experimental transfer

Identify source-reported conditions and results with a stable identifier and section, page, figure or table. State where a missing parameter was checked, including relevant supplements, before saying the article does not report it. Distinguish derived calculations, assumptions for scale changes, proposed adjustments and suspected failure causes from measured findings. Specify what observation would distinguish the plausible causes.

## Combine evidence and draw conclusions

### Claim types

Keep original findings and authors' explanations distinct from your synthesis, interpretation, extrapolation and hypothesis. For transfer, identify the changed condition and assumption required. For a hypothesis, state a prediction that could weaken it or distinguish it from an alternative.

### Warrant and inference distance

Derive the strongest conclusion the verified observations support through a comparison, calculation, established relation or justified premise. When combining A–B and B–C across studies, check whether the shared object, definition, conditions and relation allow the connection. A missing premise can motivate a hypothesis. It limits the dependent inference while leaving supported observations available. Report demonstrated performance even when mechanism or transfer remains open.

### Independence and corroboration

Trace publication → study → dataset, sample or implementation → evidence. Versions, derivative reviews and reused observations do not add independent replications. Shared authors or methods are clues, and independent samples may share a source of bias. Keep dependence unknown when unresolved.

Consistent, comparable results from independent, credible studies increase confidence. Assess the agreement against the studies' uncertainty and conditions. A well-designed single study can support a conclusion within its tested scope. Broader claims warrant a search for independent validation or credible contrary findings when either would change the judgment.

### Conflict handling

Compare designs, systems, conditions, endpoints, denominators, analyses and versions before calling results contradictory. Combine comparable independent evidence or stratify by the difference that matters. Weigh directness, reliability and independence. A well-supported contrary result can limit a conclusion even if more papers report the other direction. Preserve the effect of unresolved disagreement on the conclusion.

### Causal and mechanism claims

Use the design and identifying assumptions to judge causality. Check comparator or counterfactual, time order and plausible confounding or alternative paths. A compatible observation can support a proposed interpretation. A mechanism conclusion requires evidence that discriminates it from relevant alternatives.

### Research gaps

Use [gap-driven retrieval](search-strategy.md#gap-driven-retrieval). State the closest evidence, the relation or validation still open, and whether the limitation is one of coverage, access, design or conflicting findings. Match the proposed next observation to that uncertainty.

### Minimal evidence and claim contracts

Record enough to reconstruct a consequential judgment: source/version and access scope, observation and locator, relevant conditions and uncertainty, how it supports or limits the claim, and assumptions or alternatives that could change it. Use existing notes or an evidence index. Indicate shared or independent underlying evidence where it affects synthesis.

## Publication audit

For a formal draft, verify citation keys and bibliographic identity. Apply the [claim checks](#checkpoints-for-consequential-claims) to the final wording of key results and new synthesis. Keep the effect of any unresolved discrepancy or material gap with the affected claim. Reopen only affected evidence when wording, sources or publication status changes.

## Method inspirations

- [Toulmin argument structure](https://owl.purdue.edu/owl/general_writing/academic_writing/toulmin_argument.html)
- [Cochrane evidence certainty](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-14)
- [COPE retraction guidelines](https://doi.org/10.24318/cope.2019.1.4)
- [DORA assessment principles](https://sfdora.org/read/)
- [National Academies reproducibility and replicability](https://www.ncbi.nlm.nih.gov/books/NBK588337/)
