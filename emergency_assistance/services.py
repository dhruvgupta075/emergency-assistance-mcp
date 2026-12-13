"""Business logic services for Emergency Assistance MCP Server."""

from datetime import datetime

from sqlalchemy import select, update

from emergency_assistance.models import Participant, Fund, Request, RequestState, StaffRole
from emergency_assistance.utils import usd_to_cents, cents_to_usd, validate_amount
from emergency_assistance.errors import (
    MCPError,
    ValidationError,
    AuthorizationError,
    StateError,
    InsufficientFundsError,
    NotFoundError,
)


class RequestService:
    def __init__(self, session, auth):
        self._session = session
        self._auth = auth

    # ------------------------------------------------------------------ helpers

    def _request_dict(self, request: Request) -> dict:
        # Access relationship attributes while session is still active
        created_by_identity = request.created_by.identity if request.created_by_id and request.created_by else None
        approved_by_identity = request.approved_by.identity if request.approved_by_id and request.approved_by else None
        paid_by_identity = request.paid_by.identity if request.paid_by_id and request.paid_by else None
        return {
            "request_id": request.id,
            "nonprofit_id": request.nonprofit_id,
            "participant_id": request.participant_id,
            "fund_id": request.fund_id,
            "amount_usd": cents_to_usd(request.amount_cents),
            "purpose": request.purpose,
            "state": request.state.value,
            "created_by": created_by_identity,
            "created_at": request.created_at.isoformat() if request.created_at else None,
            "approved_by": approved_by_identity,
            "approved_at": request.approved_at.isoformat() if request.approved_at else None,
            "paid_by": paid_by_identity,
            "paid_at": request.paid_at.isoformat() if request.paid_at else None,
        }

    def _fund_dict(self, fund: Fund) -> dict:
        return {
            "fund_id": fund.id,
            "nonprofit_id": fund.nonprofit_id,
            "name": fund.name,
            "allocation_usd": cents_to_usd(fund.allocation_cents),
            "committed_usd": cents_to_usd(fund.committed_cents),
            "paid_usd": cents_to_usd(fund.paid_cents),
            "available_usd": cents_to_usd(fund.available_cents),
            "created_at": fund.created_at.isoformat() if fund.created_at else None,
        }

    def _participant_dict(self, participant: Participant) -> dict:
        return {
            "participant_id": participant.id,
            "nonprofit_id": participant.nonprofit_id,
            "name": participant.name,
            "email": participant.email,
            "phone": participant.phone,
            "created_at": participant.created_at.isoformat() if participant.created_at else None,
        }

    def _get_request_checked(self, request_id: int) -> Request:
        request = self._session.get(Request, request_id)
        if request is None:
            raise NotFoundError(f"Request {request_id} not found")
        self._auth.check_nonprofit_access(request)
        return request

    def _get_fund_for_update(self, fund_id: int) -> Fund:
        result = self._session.execute(
            select(Fund).where(Fund.id == fund_id).with_for_update()
        )
        fund = result.scalar_one_or_none()
        if fund is None:
            raise NotFoundError(f"Fund {fund_id} not found")
        return fund

    # ------------------------------------------------------------------ write ops

    def create_request(
        self, participant_id: int, fund_id: int, amount_usd: str, purpose: str
    ) -> dict:
        try:
            self._auth.require_role("case_worker")

            try:
                validate_amount(amount_usd)
            except ValueError as exc:
                raise ValidationError(str(exc))

            amount_cents = usd_to_cents(amount_usd)

            participant = self._session.get(Participant, participant_id)
            if participant is None:
                raise NotFoundError(f"Participant {participant_id} not found")
            self._auth.check_nonprofit_access(participant)

            fund = self._session.get(Fund, fund_id)
            if fund is None:
                raise NotFoundError(f"Fund {fund_id} not found")
            self._auth.check_nonprofit_access(fund)

            request = Request(
                nonprofit_id=self._auth.current_staff.nonprofit_id,
                participant_id=participant_id,
                fund_id=fund_id,
                amount_cents=amount_cents,
                purpose=purpose,
                state=RequestState.PENDING,
                created_by_id=self._auth.current_staff.id,
                created_at=datetime.utcnow(),
            )
            self._session.add(request)
            self._session.commit()
            return self._request_dict(request)
        except Exception:
            self._session.rollback()
            raise

    def approve_request(self, request_id: int) -> dict:
        try:
            self._auth.require_role("program_manager")
            request = self._get_request_checked(request_id)

            if request.state != RequestState.PENDING:
                raise StateError(
                    f"Cannot transition request from {request.state.value} to approved"
                )

            # Read current fund state for the balance check.
            fund = self._get_fund_for_update(request.fund_id)

            if fund.available_cents < request.amount_cents:
                raise InsufficientFundsError(
                    f"Insufficient funds: available {cents_to_usd(fund.available_cents)}, "
                    f"requested {cents_to_usd(request.amount_cents)}",
                    details={
                        "available_cents": fund.available_cents,
                        "requested_cents": request.amount_cents,
                    },
                )

            # Atomic conditional UPDATE: only succeeds if the fund still has enough room.
            result = self._session.execute(
                update(Fund)
                .where(
                    Fund.id == request.fund_id,
                    Fund.allocation_cents - Fund.committed_cents - Fund.paid_cents
                    >= request.amount_cents,
                )
                .values(committed_cents=Fund.committed_cents + request.amount_cents)
            )
            if result.rowcount == 0:
                self._session.expire(fund)
                raise InsufficientFundsError(
                    f"Insufficient funds: available {cents_to_usd(fund.available_cents)}, "
                    f"requested {cents_to_usd(request.amount_cents)}",
                    details={
                        "available_cents": fund.available_cents,
                        "requested_cents": request.amount_cents,
                    },
                )

            request.state = RequestState.APPROVED
            request.approved_by_id = self._auth.current_staff.id
            request.approved_at = datetime.utcnow()
            self._session.commit()
            self._session.refresh(fund)
            d = self._request_dict(request)
            d["fund_available_usd"] = cents_to_usd(fund.available_cents)
            return d
        except Exception:
            self._session.rollback()
            raise

    def reject_request(self, request_id: int) -> dict:
        try:
            self._auth.require_role("program_manager")
            request = self._get_request_checked(request_id)

            if request.state != RequestState.PENDING:
                raise StateError(
                    f"Cannot transition request from {request.state.value} to rejected"
                )

            request.state = RequestState.REJECTED
            request.approved_by_id = self._auth.current_staff.id
            request.approved_at = datetime.utcnow()
            self._session.commit()
            d = self._request_dict(request)
            d["rejected_by"] = request.approved_by.identity if request.approved_by else None
            d["rejected_at"] = request.approved_at.isoformat() if request.approved_at else None
            return d
        except Exception:
            self._session.rollback()
            raise

    def record_payment(self, request_id: int) -> dict:
        try:
            self._auth.require_role("finance_staff")
            request = self._get_request_checked(request_id)

            if request.state != RequestState.APPROVED:
                raise StateError(
                    f"Cannot transition request from {request.state.value} to paid"
                )

            fund = self._get_fund_for_update(request.fund_id)
            fund.committed_cents -= request.amount_cents
            fund.paid_cents += request.amount_cents

            request.state = RequestState.PAID
            request.paid_by_id = self._auth.current_staff.id
            request.paid_at = datetime.utcnow()
            self._session.commit()
            self._session.refresh(fund)
            # Capture fund values before session may be closed by caller
            fund_committed_usd = cents_to_usd(fund.committed_cents)
            fund_paid_usd = cents_to_usd(fund.paid_cents)
            d = self._request_dict(request)
            d["fund_committed_usd"] = fund_committed_usd
            d["fund_paid_usd"] = fund_paid_usd
            return d
        except Exception:
            self._session.rollback()
            raise

    # ------------------------------------------------------------------ read ops

    def get_request(self, request_id: int) -> dict:
        request = self._get_request_checked(request_id)
        return self._request_dict(request)

    def list_requests(
        self, state: str = None, participant_id: int = None, fund_id: int = None
    ) -> list:
        query = self._auth.filter_by_nonprofit(self._session.query(Request))
        if state is not None:
            query = query.filter(Request.state == state)
        if participant_id is not None:
            query = query.filter(Request.participant_id == participant_id)
        if fund_id is not None:
            query = query.filter(Request.fund_id == fund_id)
        return [self._request_dict(r) for r in query.all()]

    def get_participant(self, participant_id: int) -> dict:
        participant = self._session.get(Participant, participant_id)
        if participant is None:
            raise NotFoundError(f"Participant {participant_id} not found")
        self._auth.check_nonprofit_access(participant)
        return self._participant_dict(participant)

    def list_participants(self) -> list:
        query = self._auth.filter_by_nonprofit(self._session.query(Participant))
        return [self._participant_dict(p) for p in query.all()]

    def get_fund(self, fund_id: int) -> dict:
        fund = self._session.get(Fund, fund_id)
        if fund is None:
            raise NotFoundError(f"Fund {fund_id} not found")
        self._auth.check_nonprofit_access(fund)
        return self._fund_dict(fund)

    def list_funds(self) -> list:
        query = self._auth.filter_by_nonprofit(self._session.query(Fund))
        return [self._fund_dict(f) for f in query.all()]

    def get_fund_summary(self, fund_id: int) -> dict:
        fund_data = self.get_fund(fund_id)

        # Count requests by state for this fund
        counts = {s.value: 0 for s in RequestState}
        requests = (
            self._session.query(Request)
            .filter(Request.fund_id == fund_id)
            .all()
        )
        for r in requests:
            counts[r.state.value] += 1

        total = sum(counts.values())
        fund_data["request_counts"] = {
            "pending": counts[RequestState.PENDING.value],
            "approved": counts[RequestState.APPROVED.value],
            "rejected": counts[RequestState.REJECTED.value],
            "paid": counts[RequestState.PAID.value],
            "total": total,
        }
        return fund_data
