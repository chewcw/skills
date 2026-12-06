# Document preparation assessment

Keep the existing form writer. Add a reviewed extraction step before it. This example illustrates the reader format and does not describe an implemented system.

## Scope

The proposed workflow accepts a source document, prepares records for review and writes a draft report. An engineer confirms the records before generation.

## Glossary

| Preferred term | Meaning in this report | Acronym or permitted alias |
|---|---|---|
| Source document | The engineering document from which records are prepared. | None |
| Extraction | Reading a source document and mapping its information into records. | None |
| Reviewed records | Values confirmed by an engineer before generation. | None |
| Form writer | The existing software that writes confirmed values into the supported form. | None |
| Draft report | The generated document containing the confirmed values. | None |

## Proposed flow

![Proposed document preparation flow: source, reviewed records and draft report](flow.svg)

[Editable figure source](flow.svg)

| ID | Name and responsibility |
|---|---|
| SOURCE | Source document. Supplies the engineering information. |
| REVIEW | Reviewed records. Holds the values confirmed by an engineer. |
| DRAFT | Draft report. Presents the confirmed values in the selected form. |

## Change assessment

| Part | Action | Reason |
|---|---|---|
| Form writer | Keep | It already writes the supported form. |
| Extraction | Add | Documents must be mapped to the record structure. |
| Review | Add | An engineer must resolve missing values. |

## Checks

A generated report must contain the confirmed identifiers and values. Layout checks do not establish source accuracy.

[Return to scope](#scope)

## Terminology consistency validation

This review covers the title, headings, prose, tables, figure alt text, component legend and visible text in `flow.svg`. The SVG is also the editable figure source.

| Check | Result | Evidence or remaining issue |
|---|---|---|
| Glossary coverage | Pass | The glossary defines the source document, extraction, reviewed records, form writer and draft report. |
| Preferred terms and aliases | Pass | The body and change assessment use the glossary terms with the same meanings. No aliases are introduced. |
| Acronym meanings | Not applicable | This example introduces no acronyms. SOURCE, REVIEW and DRAFT are diagram identifiers defined in the legend. |
| Prose and figure agreement | Pass | The figure labels and legend use source document, reviewed records and draft report for the same steps described in the scope. |
