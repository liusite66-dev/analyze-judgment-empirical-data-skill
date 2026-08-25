# Evaluation: analyze-judgment-empirical-data-skill

## Binary checks

- Every accepted document is converted to an individual Markdown artifact before analysis.
- Cloud preparation without privacy confirmation exits before reading.
- Duplicate files are excluded from primary document statistics but retained in the audit index.
- Low-confidence thematic codes are marked `待复核` and excluded from primary counts.
- XLSX and offline HTML use the same deterministic summary values.

## Golden cases

1. Two TXT judgment samples and one duplicate produce two primary documents and one case group.
2. A thematic code below 0.90 is excluded from the main cross-tab.
3. A ZIP path traversal entry is rejected. `split: test`
