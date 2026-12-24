# M9: Documentation - Results

- **Status:** Done
- **Capabilities:** CAP-13, CAP-14, CAP-15

## Outcome

T = `tests/test_documents.py`.

| Requirement | Met | Evidence |
|---|---|---|
| M9-REQ-01a | yes | `docs/user-guide.md` |
| M9-REQ-01b | yes | `docs/for-scientists.md`, about 500 words |
| M9-REQ-01c | yes | `docs/architecture.md`. The tests it names were looked up in the suite, and its table of packages was compared with their imports |
| M9-REQ-02a | yes | `docs/glossary.md`; T `test_the_glossary_explains_every_term_the_code_knows`, `test_every_data_problem_is_explained` |
| M9-REQ-02b | yes | `docs/limitations.md` |
| M9-REQ-03a, c | yes | `README.md`; screenshots taken from the public demo on 2026-12-24 |
| M9-REQ-03b | yes | About 1,220 words, from 1,820. The setup in it was run in a new environment on Windows |
| M9-REQ-04a | yes | T `test_every_link_between_documents_leads_somewhere`, `test_every_command_in_a_document_exists` |
| M9-REQ-04b | in part | Compared by hand with the results documents. No test does it |

## Where the plan changed

- **The table of decisions left the README.** The records are listed in
  `docs/traceability.md` and in their folder.

## Known gaps

- No project manager, scientist or other engineer has read these documents yet.
- The descriptions of the field are general and were not reviewed by a bioanalytical
  scientist.
- The screenshots are taken by hand, and nothing notices when the pages change.
- Links to other sites are not checked.
