# M9: Documentation - Requirements

- **Status:** Agreed
- **Traces to:** CAP-13, CAP-14, CAP-15
- **Related ADRs:** ADR-0001 to ADR-0013

## Problem

The documents so far were written while building, for whoever builds next. A project
manager, a scientist and an engineer each need something different, and none of them
should have to read the others'.

## Requirements

### M9-REQ-01: A document for each reader
- **a** A user guide for project managers: what each page and figure is for, how to use it
  in a weekly routine, how to ask the assistant, and when to check it.
- **b** One page for scientists: what the figures rest on, what they do not say about
  data quality, and how a forecast is made. No code.
- **c** An architecture document for engineers: the parts, the path of a question, where
  each guarantee is enforced, and how to extend it.

### M9-REQ-02: Shared reference
- **a** A glossary explains the terms of the field and this project's own. It covers every
  phase, assay type, milestone kind and status that the code knows. Every data problem is
  in `docs/data-standards.md`, which it links to.
- **b** One page of limitations gathers what is spread over the other documents, and links
  to the evidence.

### M9-REQ-03: The README
- **a** A visitor finds in the first screen what this is, a link to the demo and a picture
  of it.
- **b** It leads each reader to their document, and is shorter than it was.
- **c** The pictures are of the pages as they are, with the synthetic data.

### M9-REQ-04: It stays true
- **a** Tests fail when a link between documents leads nowhere, when a `bpa` command in a
  document does not exist, and when the glossary misses a term in the code.
- **b** Every figure quoted in a new document is in the data or in a results document.

## Out of scope

A recorded video, translations, and training material.
