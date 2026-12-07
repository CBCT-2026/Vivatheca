---
name: "vivatheca-cite-source"
description: "Use when adding or checking a citation on Vivatheca (page text, model decision, student guide or video script), so every source is real, high quality and shown visibly."
---

# Cite a source on Vivatheca

## Choose the source
- Accept: peer-reviewed papers, systematic reviews, specialty society guidelines (AAP/EFP, AAPD, AAE, AAOMS, NCCN and similar), government or formally approved resources.
- Reject: blogs, unsourced pages, AI output, product marketing. If nothing good exists, remove the claim or label it unverified.
- Prefer recent systematic reviews and guidelines over single studies.

## Verify it (never cite from memory)
1. Find the paper on PubMed (PubMed connector) or Crossref by DOI.
2. Confirm authors, year, title, journal and DOI match exactly.
3. Read at least the abstract and confirm it supports the exact claim, number or dimension.
4. Check it is not retracted or corrected (PubMed notices, Crossref update data).
5. Run `pnpm check:dois`: it checks every DOI on the site exists, is not retracted or withdrawn, and that the first author and year appear within 4 lines of the DOI.

## Show it
- Numbered superscript marker in the text and a Sources list on the same page: author, year, title or organisation, and DOI or official URL.
- Student guides: `[n]` markers in dictionary text, source entries in `app/learn/sources.ts`.
- Say plainly when evidence is uncertain or conflicting, and where the model simplifies it.
- Plain-language rewrites keep every citation and must not change what the source says.

## Model decisions
Every anatomy or dimension choice in a model needs a cited figure. List each value and its source at the top of the build script, and show it on the page. Never use a self-chosen figure.