# M9: Documentation - Design

## Approach

| File | Reader |
|---|---|
| `docs/user-guide.md` | project managers |
| `docs/for-scientists.md` | scientists, one page |
| `docs/architecture.md` | engineers |
| `docs/glossary.md`, `docs/limitations.md` | everyone |
| `docs/images/` | screenshots of the demo |
| `tests/test_documents.py` | the checks of M9-REQ-04 |

The README keeps what a visitor needs and hands the rest to these.

## Decisions

- **Each document stands alone.** A term is explained where it is first used, and the
  glossary is there for the rest.
- **Definitions are stated once in the glossary** and agree with the query layer's
  (`specs/m3-query-layer/design.md`), which stays the authority.
- **Screenshots and no animation.** The demo is one click away and shows more than a
  recording would.

## Alternatives considered

| Option | Why not |
|---|---|
| A documentation site | A second thing to build and host, for files that GitHub already renders |
| Screenshots taken by CI | A browser in CI for three pictures. They are taken by hand, and may fall behind |
