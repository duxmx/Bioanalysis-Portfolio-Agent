# User guide

For project managers who follow studies at outside labs (CROs). It needs no technical
knowledge. The [demo](https://duxmx.github.io/Bioanalysis-Portfolio-Agent/) has the same
pages, so you can follow along there.

Everything here is a demonstration on made-up data. Terms are explained in the
[glossary](glossary.md).

## What it helps with

- Seeing how every lab is doing without exporting and filtering by hand.
- Spotting work that is likely to be late before it is.
- Finding records that are wrong or missing, which would otherwise distort both.

It shows and never changes. Updates still go into the project system.

## The pages

| Page | Go there to |
|---|---|
| **Overview** | See the state of the whole portfolio, and decide where to look |
| A lab's page | Prepare for a call with that lab |
| **Studies** | Find a study by ID, program, assay, lab or status |
| A study's page | See its milestones, samples, forecasts and problems in one place |
| **Data quality** | See which records need to be corrected, and at which source |
| **Ask the assistant** | Ask in your own words, from any page |

## A weekly routine

1. **Start with "Overdue now" on the overview.** Work marked **Stalled** has run further
   past its plan than anything that ever finished. The plan no longer says when it will
   end, so ask the lab.
2. **Look at "Likely to be late soon".** These still have time. Put the top few on the
   agenda of the next call.
3. **Compare the labs.** Open the one that stands out, and see which type of milestone
   goes wrong there.
4. **Check "Data quality".** Send each record to whoever can correct it.
   [`data-standards.md`](data-standards.md) says what would prevent each kind.

![A lab's page: its on-time rate with the count beside it, average slip, overdue milestones, and the same by type of milestone](images/lab.png)

## Reading the figures

**On time.** Of the milestones that should be done by now, the share that finished by
their planned date. Work that is late and still open counts against it. Look at the count
beside it as well: 1 of 13 is a weak basis for a judgment about a lab.

**Average slip.** How late finished milestones were. It leaves out work that is still
open, so a lab with a small slip and much overdue is doing worse than the slip suggests.

**Predicted end.** An estimate from how past work went, with the dates between which about
half of outcomes should fall. The other half falls outside, so do not pass it on as a
commitment.

**Chance of being late.** Good for deciding what to ask about first. It is not much
better than a flat guess, so do not act on it alone. On real clinical trials, sorting by the
nearest planned date did as well or better.

**Unknown.** The source has no value, or one that could not be recognized. It does not mean
zero, and it does not mean fine.

## Asking the assistant

Press **Ask the assistant** in the corner of any page. An answer usually takes a few
seconds, and you can keep using the page while you wait.

The public demo replays recorded answers to a list of questions. In the full version you
can write your own, for example:

- Which lab needs a check-in, and why?
- What is overdue at Quillon Bioanalysis?
- Which milestones due this month are likely to be late, and what is that based on?
- Which studies have no sample record?

**It works best when you** name the lab, study or milestone, ask one thing at a time, and
follow up. It remembers the conversation until you start a new one.

**It will not** change a record, send a message, or answer questions about other subjects.
On the last one it sometimes slips.

**Check it before you rely on it.** In testing it got 41 of 45 questions right
([the results](evaluation.md)). Open "Based on ... lookups" under an answer to see what it
looked up, and compare with the page about that lab or study. Always check before a figure
goes into a report or an email.

It can also write a weekly brief, from the command line. Treat it as a first draft:
[a real one](sample-brief.md) had no wrong figure and still left out the lab with the
largest average slip.

## When something looks wrong

| You see | It usually means |
|---|---|
| A study is missing | Its record could not be used. Look on the data quality page |
| "Lab not known" | The lab's name was not recognized. It is not guessed, so that a wrong guess cannot hide |
| "No forecast" or "No date predicted" | There is a reason beside it, such as a missing date or stalled work |
| A date you know has changed | The data is a snapshot. The date is at the top of the page |
| "The assistant is not available" | It has not been set up on this computer. Everything else still works |

To run it on your own computer, see the [README](../README.md#running-it).
