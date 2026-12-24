# M8: Web front end - Requirements

- **Status:** Agreed
- **Traces to:** CAP-03, CAP-06, CAP-08, CAP-10
- **Related ADRs:** ADR-0001, ADR-0002, ADR-0003, ADR-0007, ADR-0011, ADR-0012,
  ADR-0013

## Problem

Everything so far is behind a command line. A project manager will not use one, and a
reviewer cannot see the work without installing it.

## Requirements

### M8-REQ-01: The portfolio pages
- **a** An overview shows, for the data's date: totals, each CRO's on-time rate, slip,
  overdue work and sample backlog, the overdue milestones, the milestones most likely to
  become late, and how many data problems there are.
- **b** Each CRO and each study has a page, and the data problems have one.
- **c** Every figure comes from the query layer. A page computes nothing.
- **d** An unknown value is shown as unknown, never as zero.
- **e** They need no key and no network.

### M8-REQ-02: The assistant
- **a** A question goes to the assistant of M6, with its tools, limits and log. A
  follow-up continues the conversation until a new one is started.
- **b** An answer is shown with the tool calls behind it, their arguments and outcome,
  and the model. An incomplete answer is said to be one.
- **c** Without a key or the SDK, the page says the assistant is not available and offers
  no form. The terminal says what is missing.
- **d** One question at a time. The server stops asking when a total is reached, which is
  1.00 USD unless it is started with another.
- **e** It opens over any page, from a button that is always in the same place, and stays
  open from page to page with its conversation. On a phone it fills the screen.
- **f** From the moment a question is sent until its answer is there, the panel shows that
  it is working, on screen and to a screen reader, and takes no second question.
- **g** Without the script it is a page of its own that does the same.

### M8-REQ-03: Safety
- **a** The pages read through the read-only connection. The only thing that writes is
  the assistant's log.
- **b** Text from the data or from a model cannot become markup, a link, an image or a
  script. The only script is our own file, and the content security policy refuses
  any other (ADR-0013).
- **c** The server listens on this computer only, and refuses another host name.
- **d** A question from another site's page is refused before anything is asked, because
  it would be billed.

### M8-REQ-04: The demo
- **a** One command writes the portfolio pages as files that any static host can serve.
- **b** It has every recorded answer of both test runs, wrong ones included, each marked
  right or wrong, and says that they are recorded.
- **c** It has no form and no key, and every link in it leads to a file that exists.
- **d** It goes online only after the author approves it.
- **e** Its assistant panel offers the recorded questions and shows the recorded answers.
  It never pretends to be answering live.

### M8-REQ-05: Use
- **a** Every page works by keyboard, at phone width, and in light and dark. Meaning is
  never carried by color alone.
- **b** The pages are written for a visitor who has never seen the project: terms are
  explained where they are used, and setup, keys and cost are left to the terminal and
  the docs.
- **c** The list of studies can be searched and filtered.

## Out of scope

Accounts, any change to the data, and a live chat on the internet.
