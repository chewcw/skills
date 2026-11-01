# Document preparation assessment

Keep the existing form writer. Add a reviewed extraction step before it. This example illustrates the reader format and does not describe an implemented system.

## Scope

The proposed workflow accepts a source document, prepares records for review and writes a draft report. An engineer confirms the records before generation.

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
