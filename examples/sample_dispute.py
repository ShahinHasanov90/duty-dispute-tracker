"""Seeds a sample dispute end-to-end and prints the generated export package."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from dispute_tracker.enums import EvidenceKind, GroundsEnum, OutcomeEnum
from dispute_tracker.models import FileDisputeRequest
from dispute_tracker.repo.memory import InMemoryDisputeRepository
from dispute_tracker.services.decisions import DecisionService
from dispute_tracker.services.evidence import EvidenceService
from dispute_tracker.services.export import ExportService
from dispute_tracker.services.workflow import DisputeWorkflow


def main() -> None:
    repo = InMemoryDisputeRepository()
    workflow = DisputeWorkflow(repo)
    evidence = EvidenceService(repo)
    decisions = DecisionService(repo, workflow)
    exporter = ExportService(repo)

    req = FileDisputeRequest(
        declaration_ref="DCL-2026-PORTFOLIO-001",
        importer_id="IMP-PORTFOLIO",
        filed_on=date.today(),
        grounds=GroundsEnum.INCORRECT_VALUATION,
        disputed_amount=Decimal("4250.00"),
    )
    dispute = workflow.file_dispute(req, actor="user:importer")
    print(f"Filed dispute {dispute.id} ({dispute.status.value})")

    evidence.attach(
        dispute_id=dispute.id,
        kind=EvidenceKind.INVOICE,
        file_ref="s3://disputes/2026/001/invoice.pdf",
        content="supplier-invoice-usd-4250",
        description="Commercial invoice from supplier",
    )
    evidence.attach(
        dispute_id=dispute.id,
        kind=EvidenceKind.SURVEYOR_REPORT,
        file_ref="s3://disputes/2026/001/surveyor.pdf",
        content="surveyor-report-valuation-ok",
        description="Independent surveyor valuation",
    )

    workflow.start_review(dispute.id, officer_id="OFF-42", actor="user:officer")
    future = datetime.now(timezone.utc) + timedelta(days=10)
    workflow.schedule_hearing(dispute.id, future, "OFF-42", actor="user:officer")

    decisions.record(
        dispute_id=dispute.id,
        outcome=OutcomeEnum.PARTIALLY_UPHELD,
        reasoning_text=(
            "The invoice supports the declared value but freight adjustments "
            "were not applied correctly; relief granted on the differential."
        ),
        decided_by="officer@agency",
        relief_amount=Decimal("1500.00"),
        actor="user:officer",
    )

    workflow.close(dispute.id, actor="user:officer", note="Accepted by importer")

    print(exporter.build_package(dispute.id))


if __name__ == "__main__":
    main()
