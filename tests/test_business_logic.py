"""Tests for state machine transitions and fund balance invariants."""

import os
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from emergency_assistance.database import Base
from emergency_assistance.models import (
    Nonprofit, Staff, StaffRole, Participant, Fund, Request, RequestState,
)
from emergency_assistance.auth import AuthService
from emergency_assistance.services import RequestService
from emergency_assistance.errors import StateError, InsufficientFundsError, ValidationError
from emergency_assistance.utils import cents_to_usd


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def set_pragma(conn, rec):
        conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture
def seed(db_session, monkeypatch):
    np = Nonprofit(name="Test Nonprofit")
    db_session.add(np)
    db_session.flush()

    cw = Staff(nonprofit_id=np.id, identity="test_caseworker", role=StaffRole.CASE_WORKER, name="Case Worker")
    pm = Staff(nonprofit_id=np.id, identity="test_manager", role=StaffRole.PROGRAM_MANAGER, name="Program Manager")
    fs = Staff(nonprofit_id=np.id, identity="test_finance", role=StaffRole.FINANCE_STAFF, name="Finance Staff")
    db_session.add_all([cw, pm, fs])
    db_session.flush()

    p = Participant(nonprofit_id=np.id, name="Test Person", email="test@example.com", phone="555-0001")
    db_session.add(p)
    db_session.flush()

    f = Fund(nonprofit_id=np.id, name="Test Fund", allocation_cents=100000, committed_cents=0, paid_cents=0)
    db_session.add(f)
    db_session.commit()

    return {"nonprofit": np, "caseworker": cw, "manager": pm, "finance": fs, "participant": p, "fund": f}


def make_service(db_session, identity, monkeypatch):
    monkeypatch.setenv("MCP_USER_IDENTITY", identity)
    auth = AuthService(db_session)
    return RequestService(db_session, auth)


# ---------------------------------------------------------------------------
class TestStateMachineValidTransitions:

    def test_pending_to_approved(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, seed["fund"].id, "50.00", "Test purpose")
        request_id = result["request_id"]

        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        approved = svc_pm.approve_request(request_id)
        assert approved["state"] == RequestState.APPROVED.value

    def test_pending_to_rejected(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, seed["fund"].id, "50.00", "Test purpose")
        request_id = result["request_id"]

        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        rejected = svc_pm.reject_request(request_id)
        assert rejected["state"] == RequestState.REJECTED.value

    def test_approved_to_paid(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, seed["fund"].id, "50.00", "Test purpose")
        request_id = result["request_id"]

        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        svc_pm.approve_request(request_id)

        svc_fs = make_service(db_session, "test_finance", monkeypatch)
        paid = svc_fs.record_payment(request_id)
        assert paid["state"] == RequestState.PAID.value


# ---------------------------------------------------------------------------
class TestStateMachineInvalidTransitions:

    def _create_and_approve(self, db_session, seed, monkeypatch, amount="50.00"):
        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, seed["fund"].id, amount, "Test")
        request_id = result["request_id"]
        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        svc_pm.approve_request(request_id)
        return request_id

    def test_approved_to_rejected(self, db_session, seed, monkeypatch):
        request_id = self._create_and_approve(db_session, seed, monkeypatch)
        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        with pytest.raises(StateError):
            svc_pm.reject_request(request_id)

    def test_paid_to_approved(self, db_session, seed, monkeypatch):
        request_id = self._create_and_approve(db_session, seed, monkeypatch)
        svc_fs = make_service(db_session, "test_finance", monkeypatch)
        svc_fs.record_payment(request_id)
        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        with pytest.raises(StateError):
            svc_pm.approve_request(request_id)

    def test_rejected_to_approved(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, seed["fund"].id, "50.00", "Test")
        request_id = result["request_id"]
        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        svc_pm.reject_request(request_id)
        with pytest.raises(StateError):
            svc_pm.approve_request(request_id)

    def test_paid_to_rejected(self, db_session, seed, monkeypatch):
        request_id = self._create_and_approve(db_session, seed, monkeypatch)
        svc_fs = make_service(db_session, "test_finance", monkeypatch)
        svc_fs.record_payment(request_id)
        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        with pytest.raises(StateError):
            svc_pm.reject_request(request_id)

    def test_double_approve(self, db_session, seed, monkeypatch):
        request_id = self._create_and_approve(db_session, seed, monkeypatch)
        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        with pytest.raises(StateError):
            svc_pm.approve_request(request_id)


# ---------------------------------------------------------------------------
class TestFundBalanceAfterApproval:

    def test_committed_increases(self, db_session, seed, monkeypatch):
        fund = seed["fund"]
        assert fund.committed_cents == 0

        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, fund.id, "100.00", "Test")
        request_id = result["request_id"]

        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        svc_pm.approve_request(request_id)

        db_session.refresh(fund)
        assert fund.committed_cents == 10000

    def test_available_decreases(self, db_session, seed, monkeypatch):
        fund = seed["fund"]
        initial_available = fund.available_cents

        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, fund.id, "100.00", "Test")
        request_id = result["request_id"]

        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        svc_pm.approve_request(request_id)

        db_session.refresh(fund)
        assert fund.available_cents == initial_available - 10000

    def test_fund_invariant_after_approval(self, db_session, seed, monkeypatch):
        fund = seed["fund"]

        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, fund.id, "100.00", "Test")
        request_id = result["request_id"]

        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        svc_pm.approve_request(request_id)

        db_session.refresh(fund)
        assert fund.committed_cents + fund.paid_cents + fund.available_cents == fund.allocation_cents


# ---------------------------------------------------------------------------
class TestFundBalanceAfterPayment:

    def _create_approve(self, db_session, seed, monkeypatch, amount="100.00"):
        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, seed["fund"].id, amount, "Test")
        request_id = result["request_id"]
        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        svc_pm.approve_request(request_id)
        return request_id

    def test_committed_decreases_on_payment(self, db_session, seed, monkeypatch):
        fund = seed["fund"]
        request_id = self._create_approve(db_session, seed, monkeypatch)
        db_session.refresh(fund)
        committed_after_approval = fund.committed_cents

        svc_fs = make_service(db_session, "test_finance", monkeypatch)
        svc_fs.record_payment(request_id)

        db_session.refresh(fund)
        assert fund.committed_cents == committed_after_approval - 10000

    def test_paid_increases_on_payment(self, db_session, seed, monkeypatch):
        fund = seed["fund"]
        request_id = self._create_approve(db_session, seed, monkeypatch)

        svc_fs = make_service(db_session, "test_finance", monkeypatch)
        svc_fs.record_payment(request_id)

        db_session.refresh(fund)
        assert fund.paid_cents == 10000

    def test_available_unchanged_on_payment(self, db_session, seed, monkeypatch):
        fund = seed["fund"]
        initial_available = fund.available_cents
        request_id = self._create_approve(db_session, seed, monkeypatch)

        svc_fs = make_service(db_session, "test_finance", monkeypatch)
        svc_fs.record_payment(request_id)

        db_session.refresh(fund)
        assert fund.available_cents == initial_available - 10000

    def test_fund_invariant_after_payment(self, db_session, seed, monkeypatch):
        fund = seed["fund"]
        request_id = self._create_approve(db_session, seed, monkeypatch)

        svc_fs = make_service(db_session, "test_finance", monkeypatch)
        svc_fs.record_payment(request_id)

        db_session.refresh(fund)
        assert fund.committed_cents + fund.paid_cents + fund.available_cents == fund.allocation_cents


# ---------------------------------------------------------------------------
class TestInsufficientFunds:

    def test_approval_fails_no_funds(self, db_session, seed, monkeypatch):
        # Fund has $1000 allocation; request $20 more than allocation
        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, seed["fund"].id, "1100.00", "Too expensive")
        request_id = result["request_id"]

        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        with pytest.raises(InsufficientFundsError):
            svc_pm.approve_request(request_id)

    def test_request_stays_pending_on_failure(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, seed["fund"].id, "1100.00", "Too expensive")
        request_id = result["request_id"]

        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        try:
            svc_pm.approve_request(request_id)
        except InsufficientFundsError:
            pass

        request = db_session.get(Request, request_id)
        assert request.state == RequestState.PENDING

    def test_fund_unchanged_on_failure(self, db_session, seed, monkeypatch):
        fund = seed["fund"]
        original_committed = fund.committed_cents
        original_paid = fund.paid_cents

        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, fund.id, "1100.00", "Too expensive")
        request_id = result["request_id"]

        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        try:
            svc_pm.approve_request(request_id)
        except InsufficientFundsError:
            pass

        db_session.refresh(fund)
        assert fund.committed_cents == original_committed
        assert fund.paid_cents == original_paid


# ---------------------------------------------------------------------------
class TestRejectionLeavesBalancesUnchanged:

    def test_reject_no_fund_changes(self, db_session, seed, monkeypatch):
        fund = seed["fund"]
        original_committed = fund.committed_cents
        original_paid = fund.paid_cents

        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, fund.id, "50.00", "Test rejection")
        request_id = result["request_id"]

        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        svc_pm.reject_request(request_id)

        db_session.refresh(fund)
        assert fund.committed_cents == original_committed
        assert fund.paid_cents == original_paid


# ---------------------------------------------------------------------------
class TestMonetaryConversion:

    def test_usd_to_cents_roundtrip(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "test_caseworker", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, seed["fund"].id, "12.34", "Roundtrip test")
        request_id = result["request_id"]

        svc_pm = make_service(db_session, "test_manager", monkeypatch)
        svc_pm.approve_request(request_id)

        # get_request returns amount_usd
        fetched = svc_pm.get_request(request_id)
        assert fetched["amount_usd"] == "12.34"

    def test_cents_to_usd_format(self, db_session, seed, monkeypatch):
        assert cents_to_usd(100000) == "1000.00"
