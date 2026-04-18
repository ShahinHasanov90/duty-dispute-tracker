from __future__ import annotations

from io import StringIO
from uuid import UUID

from ..enums import DisputeStatus
from ..exceptions import NotFound, ValidationError
from ..repo.base import DisputeRepository


_EXPORTABLE = {DisputeStatus.DECIDED, DisputeStatus.APPEALED, DisputeStatus.CLOSED}


class ExportService:
    def __init__(self, repo: DisputeRepository) -> None:
        self._repo = repo

    def build_package(self, dispute_id: UUID) -> str:
        dispute = self._repo.get(dispute_id)
        if dispute is None:
            raise NotFound(f"dispute {dispute_id} not found")
        if dispute.status not in _EXPORTABLE:
            raise ValidationError(
                "export is only available once a decision has been recorded"
            )
        buf = StringIO()
        self._write_header(buf, dispute)
        self._write_parties(buf, dispute)
        self._write_evidence(buf, dispute)
        self._write_communications(buf, dispute)
        self._write_decisions(buf, dispute)
        self._write_audit(buf, dispute)
        return buf.getvalue()

    @staticmethod
    def _write_header(buf: StringIO, dispute) -> None:
        buf.write("DUTY DISPUTE BINDING-DECISION EXPORT PACKAGE\n")
        buf.write("=" * 60 + "\n\n")
        buf.write(f"Dispute ID         : {dispute.id}\n")
        buf.write(f"Declaration Ref    : {dispute.declaration_ref}\n")
        buf.write(f"Grounds            : {dispute.grounds.value}\n")
        buf.write(f"Disputed Amount    : {dispute.disputed_amount}\n")
        buf.write(f"Filed On           : {dispute.filed_on.isoformat()}\n")
        buf.write(f"Current Status     : {dispute.status.value}\n\n")

    @staticmethod
    def _write_parties(buf: StringIO, dispute) -> None:
        buf.write("PARTIES\n")
        buf.write("-" * 60 + "\n")
        buf.write(f"Importer           : {dispute.importer_id}\n")
        buf.write(f"Assigned Officer   : {dispute.assigned_officer_id or 'n/a'}\n\n")

    @staticmethod
    def _write_evidence(buf: StringIO, dispute) -> None:
        buf.write(f"EVIDENCE ({len(dispute.evidence)})\n")
        buf.write("-" * 60 + "\n")
        for i, ev in enumerate(dispute.evidence, start=1):
            buf.write(
                f"{i}. {ev.kind.value} | ref={ev.file_ref} | sha256={ev.hash[:16]}...\n"
            )
            buf.write(f"   uploaded_on={ev.uploaded_on.isoformat()}\n")
            if ev.description:
                buf.write(f"   note: {ev.description}\n")
        buf.write("\n")

    @staticmethod
    def _write_communications(buf: StringIO, dispute) -> None:
        buf.write(f"COMMUNICATIONS ({len(dispute.communications)})\n")
        buf.write("-" * 60 + "\n")
        for c in dispute.communications:
            buf.write(f"[{c.sent_on.isoformat()}] {c.direction} from {c.author}\n")
            buf.write(f"  {c.body}\n")
        buf.write("\n")

    @staticmethod
    def _write_decisions(buf: StringIO, dispute) -> None:
        buf.write(f"DECISIONS ({len(dispute.decisions)})\n")
        buf.write("-" * 60 + "\n")
        for d in dispute.decisions:
            buf.write(
                f"- {d.outcome.value} | relief={d.relief_amount} "
                f"| by {d.decided_by} on {d.decided_on.isoformat()}\n"
            )
            buf.write(f"  reasoning: {d.reasoning_text}\n")
        buf.write("\n")

    @staticmethod
    def _write_audit(buf: StringIO, dispute) -> None:
        buf.write("AUDIT TRAIL\n")
        buf.write("-" * 60 + "\n")
        for a in dispute.audit:
            from_s = a.from_status.value if a.from_status else "-"
            buf.write(
                f"{a.at.isoformat()} | {a.actor} | {from_s} -> {a.to_status.value}"
            )
            if a.note:
                buf.write(f" | {a.note}")
            buf.write("\n")
