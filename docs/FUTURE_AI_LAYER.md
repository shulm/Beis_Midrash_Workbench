# Future AI Layer

No AI calls are implemented in the current workbench.

The current stage only prepares clean structures that a later AI layer can use safely:

- refs resolved through imported corpus data
- Sefaria CSV links preserved as trusted `sefaria_original`
- structural commentary links kept separate
- user notes attached to refs
- sugya source packets exported as bounded JSON

## Rules For Later AI Work

- AI-generated links must be candidates, never trusted facts.
- Candidate statuses should remain explicit:
  - `citation_candidate`
  - `ai_candidate`
  - `approved`
  - `rejected`
- Sefaria original links should keep `status = sefaria_original`.
- Structural marker links should keep `status = structural`.
- AI side chat should answer only from retrieved current sources and cite refs.
- AI should not silently expand beyond the current sugya/source packet.

## Suggested Later Modules

- citation extraction from imported text
- candidate link review queue
- source-packet summarization
- retrieval over selected sugyot
- optional embeddings for local search, after deterministic search remains stable

## Deterministic Boundary

The following should remain deterministic and testable:

- import/ref repair
- exact Hebrew search
- link status assignment
- note CRUD
- recent/favorite persistence
- sugya packet export

AI may help review logs and propose candidate links, but it should not be the only oracle for correctness.
