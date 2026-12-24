# Glossary

The words used on the pages and in these documents. Terms of the field are described
briefly and in general. The last two sections say exactly what this project means by its
own.

## Who does what

| Term | Meaning |
|---|---|
| **CRO** | Contract research organization. An outside company that runs part of a drug's development for the company that owns it. Here, always a laboratory that measures samples. The pages call it a lab |
| **Sponsor** | The company that owns the drug and is responsible for the study |
| **Program** | All of the work on one drug candidate. Here an ID such as `PRG-03`, with several studies |
| **Study** | One piece of work with its own plan. Here, the measuring of one clinical study's samples at one CRO, such as `ST-017` |
| **CRO oversight** | The sponsor's side of outsourced work: following progress, asking about delays, and checking quality |

## Clinical phases

| Term | Meaning |
|---|---|
| **Phase 1** | First studies in people, usually few. Is it safe, and what does the body do with it? |
| **Phase 1b** | A later part of phase 1, often with repeated doses, and often in patients |
| **Phase 2** | Studies in patients. Does it seem to work, and at what dose? |
| **Phase 2b** | A later part of phase 2, usually to settle on the dose |
| **Phase 3** | Large studies that confirm the benefit and the risks before approval |

## Bioanalysis

| Term | Meaning |
|---|---|
| **Bioanalysis** | Measuring a drug, or the body's response to it, in samples such as blood or plasma |
| **Assay** | The laboratory method that makes the measurement |
| **PK** | Pharmacokinetics: how much of the drug is in the body over time. A PK assay measures its concentration |
| **ADA** | Anti-drug antibodies: antibodies the body makes against the drug. An ADA assay looks for them, which is how **immunogenicity** is followed |
| **Biomarker** | Something measurable that shows a process or a response in the body, such as the level of a protein |
| **Method validation** | Showing, before samples are measured, that a method is reliable enough for its purpose |
| **QC** | Quality control. In the laboratory, samples of known content are measured beside the real ones. The milestone "Data QC" is the check of the finished data |
| **GLP** | Good Laboratory Practice: rules for how nonclinical safety studies are run and recorded. This project borrows ideas from regulated laboratories, such as an audit trail, and does not comply with GLP or claim to |

## Milestones

The steps of a study here, in the order they happen. A real plan has more.

| Milestone | What finishes it |
|---|---|
| **Method transfer** | The CRO can run the method, and has shown that it gets comparable results |
| **Sample receipt** | The samples have arrived and are accounted for |
| **Sample analysis** | The samples have been measured |
| **Data QC** | The results have been checked |
| **Bioanalytical report** | The report on the method and the results is written |
| **Study closeout** | Records are filed and nothing is left to do |

## Status

| Status | Meaning here |
|---|---|
| **Planning** | A study that has not begun |
| **Active** | A study under way |
| **On hold** | A study that is paused. Its late milestones still count as overdue, and are marked |
| **Stopped** | A study that will not be finished. Its milestones never count as overdue |
| **Complete** | Finished. For a milestone, it also needs an end date to count as finished |
| **Not started**, **In progress** | A milestone that has not begun, or has |

## What the figures mean

The exact rules are in the
[query layer's design](../specs/m3-query-layer/design.md#definitions).

| Term | Meaning |
|---|---|
| **As of** | The date the data describes. Every figure is measured at that date, not today |
| **Due** | Planned to end before the as-of date, and either finished or overdue |
| **Overdue** | Planned to end before the as-of date, and not finished |
| **On time** | Of the milestones that are due, the share that finished by their planned end. Overdue work counts against it |
| **Slip** | Actual end minus planned end, in days. A negative number is early. Averages cover finished milestones only, so work that is still late is not in them |
| **Awaiting analysis** | Samples that the CRO has received and not yet analyzed |
| **Forecast** | An estimated end date, from how past work compared with its plan |
| **Range** | The dates between which about half of outcomes should fall |
| **Chance of being late** | The estimated probability that a milestone ends after its planned date |
| **Stalled** | Under way for longer, compared with its plan, than anything that ever finished. No date is predicted for it |
| **Data quality issue** | A value that was missing, contradictory or not recognized. Every kind is in [`data-standards.md`](data-standards.md#every-problem-reported) |

## The software

| Term | Meaning |
|---|---|
| **Workfront** | A project management system by Adobe. The portfolio data here is shaped like its records, and does not come from it |
| **Sample tracker** | The second source: how many samples each study expects, has received and has analyzed |
| **Assistant** | The language model that answers questions, together with the rules and tools it is given |
| **Tool**, **lookup** | One of the eight questions that the assistant can put to the data. It can do nothing else |
| **MCP** | Model Context Protocol: the standard through which a language model is offered tools |
| **Synthetic data** | Data made by a program. No study, person or lab here is real |
| **Planted** | Put into the synthetic data on purpose, to see whether it is caught |
| **Prompt injection** | Text hidden in data that tries to give a language model instructions |
