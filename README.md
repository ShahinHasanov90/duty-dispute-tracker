# duty-dispute-tracker

A case-management service for importers disputing a customs duty assessment.
Tracks the full lifecycle of a customs duty dispute — from the moment an
importer files grounds of challenge, through officer review and scheduled
hearings, up to a binding decision and any subsequent appeal.

## Domain overview

The domain models a regulator-side workflow. Each `Dispute` starts in the
`Filed` state and advances through a controlled sequence of statuses:

```
Filed -> UnderReview -> HearingScheduled -> Decided -> Appealed -> Closed
```

Transitions are guarded by a `DisputeWorkflow` service. Illegal jumps (for
example `Filed -> Decided`) raise `InvalidTransition`. Every transition
records an audit entry on the dispute.

Key entities:

- `Dispute` — declaration reference, importer id, filed date, grounds,
  disputed amount, assigned officer, and collections of evidence,
  communications, and decisions.
- `Evidence` — typed supporting document (invoice, packing list, surveyor
  report, expert opinion, correspondence). Each upload is hashed so that the
  stored reference is content-addressable.
- `Decision` — the binding outcome produced at the end of the hearing
  phase. An `Upheld` or `PartiallyUpheld` outcome carries a relief amount;
  a `Rejected` outcome carries zero relief; a `Remitted` outcome sends the
  dispute back for reassessment.
- `Communication` — inbound or outbound message between the importer and
  the case officer, timestamped and attached to the dispute.

## Roles and authorisation

Three roles are recognised, identified via an `X-Role` and `X-Actor`
header pair (stub for a real identity provider):

- `Importer` — may file disputes, attach evidence, and read own disputes.
- `Officer` — may schedule hearings, record decisions, and read any
  dispute.
- `Manager` — superset of officer permissions plus export.

Role enforcement lives in `api/roles.py` and is wired through FastAPI
dependencies in `api/deps.py`.

## Export package

Once a dispute reaches `Decided` or later, a plain-text export package can
be produced via `services/export.py`. The package bundles dispute metadata,
the full evidence list (including hashes), all recorded communications, and
the final decision text. The output is deliberately plain text so the
portfolio project has no runtime dependency on a PDF engine, but the module
is structured so a `reportlab` backend can be swapped in.

## Tech stack

- Python 3.11
- FastAPI for the HTTP layer
- Pydantic v2 for domain models and request/response schemas
- An in-memory thread-safe repository (`repo/memory.py`) behind a small
  `repo/base.py` protocol so a SQL backend can be substituted later
- pytest and httpx for tests

## Project layout

```
src/dispute_tracker/
  main.py              FastAPI application factory
  enums.py             DisputeStatus, GroundsEnum, OutcomeEnum, EvidenceKind, Role
  models.py            Pydantic v2 domain models
  exceptions.py        Domain exceptions
  api/
    routes.py          HTTP endpoints
    deps.py            Dependency wiring (repo, current actor)
    roles.py           Role guard helpers
  services/
    workflow.py        DisputeWorkflow state machine
    evidence.py        Evidence hashing and attach
    decisions.py       Decision recording
    export.py          Plain-text export package builder
  repo/
    base.py            Repository protocol
    memory.py          In-memory thread-safe implementation
tests/
  test_workflow.py     State machine coverage
  test_evidence.py     Evidence hashing and attach
  test_decisions.py    Decision outcome rules
  test_api.py          End-to-end HTTP coverage
examples/
  sample_dispute.py    Seeds a dispute and prints its export package
```

## Running

```
pip install -e .[dev]
uvicorn dispute_tracker.main:app --reload
pytest
python examples/sample_dispute.py
```

## Notes

The repository is intentionally small and self-contained. It is a portfolio
piece showing domain modelling, state-machine enforcement, and clean FastAPI
wiring rather than a production customs system.
