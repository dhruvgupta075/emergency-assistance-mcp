"""RBAC and multi-tenancy tests for Emergency Assistance MCP Server."""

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
from emergency_assistance.errors import (
    AuthorizationError, AuthenticationError, NotFoundError,
)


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
    # Nonprofit 1
    np1 = Nonprofit(name="Nonprofit One")
    np2 = Nonprofit(name="Nonprofit Two")
    db_session.add_all([np1, np2])
    db_session.flush()

    # Staff NP1
    cw1 = Staff(nonprofit_id=np1.id, identity="np1_cw", role=StaffRole.CASE_WORKER, name="CW1")
    pm1 = Staff(nonprofit_id=np1.id, identity="np1_pm", role=StaffRole.PROGRAM_MANAGER, name="PM1")
    fs1 = Staff(nonprofit_id=np1.id, identity="np1_fs", role=StaffRole.FINANCE_STAFF, name="FS1")
    # Staff NP2
    cw2 = Staff(nonprofit_id=np2.id, identity="np2_cw", role=StaffRole.CASE_WORKER, name="CW2")
    pm2 = Staff(nonprofit_id=np2.id, identity="np2_pm", role=StaffRole.PROGRAM_MANAGER, name="PM2")
    fs2 = Staff(nonprofit_id=np2.id, identity="np2_fs", role=StaffRole.FINANCE_STAFF, name="FS2")
    db_session.add_all([cw1, pm1, fs1, cw2, pm2, fs2])
    db_session.flush()

    # Participants
    p1 = Participant(nonprofit_id=np1.id, name="Person One", email="p1@test.com", phone="555-0001")
    p2 = Participant(nonprofit_id=np2.id, name="Person Two", email="p2@test.com", phone="555-0002")
    db_session.add_all([p1, p2])
    db_session.flush()

    # Funds
    f1 = Fund(nonprofit_id=np1.id, name="Fund One", allocation_cents=200000, committed_cents=0, paid_cents=0)
    f2 = Fund(nonprofit_id=np2.id, name="Fund Two", allocation_cents=200000, committed_cents=0, paid_cents=0)
    db_session.add_all([f1, f2])
    db_session.commit()

    return {
        "np1": np1, "np2": np2,
        "cw1": cw1, "pm1": pm1, "fs1": fs1,
        "cw2": cw2, "pm2": pm2, "fs2": fs2,
        "p1": p1, "p2": p2,
        "f1": f1, "f2": f2,
    }


def make_service(session, identity, monkeypatch):
    monkeypatch.setenv("MCP_USER_IDENTITY", identity)
    auth = AuthService(session)
    return RequestService(session, auth)


# ---------------------------------------------------------------------------
class TestCaseWorkerPermissions:

    def test_can_create_request(self, db_session, seed, monkeypatch):
        svc = make_service(db_session, "np1_cw", monkeypatch)
        result = svc.create_request(seed["p1"].id, seed["f1"].id, "50.00", "Test")
        assert "request_id" in result

    def test_cannot_approve(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "np1_cw", monkeypatch)
        result = svc_cw.create_request(seed["p1"].id, seed["f1"].id, "50.00", "Test")
        request_id = result["request_id"]
        with pytest.raises(AuthorizationError):
            svc_cw.approve_request(request_id)

    def test_cannot_reject(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "np1_cw", monkeypatch)
        result = svc_cw.create_request(seed["p1"].id, seed["f1"].id, "50.00", "Test")
        request_id = result["request_id"]
        with pytest.raises(AuthorizationError):
            svc_cw.reject_request(request_id)

    def test_cannot_pay(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "np1_cw", monkeypatch)
        result = svc_cw.create_request(seed["p1"].id, seed["f1"].id, "50.00", "Test")
        request_id = result["request_id"]
        with pytest.raises(AuthorizationError):
            svc_cw.record_payment(request_id)

    def test_can_get_request(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "np1_cw", monkeypatch)
        result = svc_cw.create_request(seed["p1"].id, seed["f1"].id, "50.00", "Test")
        request_id = result["request_id"]
        fetched = svc_cw.get_request(request_id)
        assert fetched["request_id"] == request_id

    def test_can_list_requests(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "np1_cw", monkeypatch)
        result = svc_cw.list_requests()
        assert isinstance(result, list)


# ---------------------------------------------------------------------------
class TestProgramManagerPermissions:

    def _create_pending(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "np1_cw", monkeypatch)
        result = svc_cw.create_request(seed["p1"].id, seed["f1"].id, "50.00", "Test")
        return result["request_id"]

    def test_can_approve(self, db_session, seed, monkeypatch):
        request_id = self._create_pending(db_session, seed, monkeypatch)
        svc_pm = make_service(db_session, "np1_pm", monkeypatch)
        result = svc_pm.approve_request(request_id)
        assert result["state"] == "approved"

    def test_can_reject(self, db_session, seed, monkeypatch):
        request_id = self._create_pending(db_session, seed, monkeypatch)
        svc_pm = make_service(db_session, "np1_pm", monkeypatch)
        result = svc_pm.reject_request(request_id)
        assert result["state"] == "rejected"

    def test_cannot_create(self, db_session, seed, monkeypatch):
        svc_pm = make_service(db_session, "np1_pm", monkeypatch)
        with pytest.raises(AuthorizationError):
            svc_pm.create_request(seed["p1"].id, seed["f1"].id, "50.00", "Test")

    def test_cannot_pay(self, db_session, seed, monkeypatch):
        request_id = self._create_pending(db_session, seed, monkeypatch)
        svc_pm = make_service(db_session, "np1_pm", monkeypatch)
        svc_pm.approve_request(request_id)
        # Re-fetch as pm cannot pay
        svc_pm2 = make_service(db_session, "np1_pm", monkeypatch)
        with pytest.raises(AuthorizationError):
            svc_pm2.record_payment(request_id)

    def test_can_query_all(self, db_session, seed, monkeypatch):
        request_id = self._create_pending(db_session, seed, monkeypatch)
        svc_pm = make_service(db_session, "np1_pm", monkeypatch)
        svc_pm.get_request(request_id)
        svc_pm.list_requests()
        svc_pm.get_participant(seed["p1"].id)
        svc_pm.list_participants()
        svc_pm.get_fund(seed["f1"].id)
        svc_pm.list_funds()


# ---------------------------------------------------------------------------
class TestFinanceStaffPermissions:

    def _create_and_approve(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "np1_cw", monkeypatch)
        result = svc_cw.create_request(seed["p1"].id, seed["f1"].id, "50.00", "Test")
        request_id = result["request_id"]
        svc_pm = make_service(db_session, "np1_pm", monkeypatch)
        svc_pm.approve_request(request_id)
        return request_id

    def test_can_pay(self, db_session, seed, monkeypatch):
        request_id = self._create_and_approve(db_session, seed, monkeypatch)
        svc_fs = make_service(db_session, "np1_fs", monkeypatch)
        result = svc_fs.record_payment(request_id)
        assert result["state"] == "paid"

    def test_cannot_create(self, db_session, seed, monkeypatch):
        svc_fs = make_service(db_session, "np1_fs", monkeypatch)
        with pytest.raises(AuthorizationError):
            svc_fs.create_request(seed["p1"].id, seed["f1"].id, "50.00", "Test")

    def test_cannot_approve(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "np1_cw", monkeypatch)
        result = svc_cw.create_request(seed["p1"].id, seed["f1"].id, "50.00", "Test")
        request_id = result["request_id"]
        svc_fs = make_service(db_session, "np1_fs", monkeypatch)
        with pytest.raises(AuthorizationError):
            svc_fs.approve_request(request_id)

    def test_cannot_reject(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "np1_cw", monkeypatch)
        result = svc_cw.create_request(seed["p1"].id, seed["f1"].id, "50.00", "Test")
        request_id = result["request_id"]
        svc_fs = make_service(db_session, "np1_fs", monkeypatch)
        with pytest.raises(AuthorizationError):
            svc_fs.reject_request(request_id)

    def test_can_query_all(self, db_session, seed, monkeypatch):
        request_id = self._create_and_approve(db_session, seed, monkeypatch)
        svc_fs = make_service(db_session, "np1_fs", monkeypatch)
        svc_fs.get_request(request_id)
        svc_fs.list_requests()
        svc_fs.get_participant(seed["p1"].id)
        svc_fs.list_participants()
        svc_fs.get_fund(seed["f1"].id)
        svc_fs.list_funds()


# ---------------------------------------------------------------------------
class TestMultiTenancy:

    def test_cross_nonprofit_request_not_found(self, db_session, seed, monkeypatch):
        # Create a request under np1
        svc_cw1 = make_service(db_session, "np1_cw", monkeypatch)
        result = svc_cw1.create_request(seed["p1"].id, seed["f1"].id, "50.00", "Test")
        request_id = result["request_id"]

        # np2 manager tries to get np1's request
        svc_pm2 = make_service(db_session, "np2_pm", monkeypatch)
        with pytest.raises(NotFoundError):
            svc_pm2.get_request(request_id)

    def test_cross_nonprofit_participant_not_found(self, db_session, seed, monkeypatch):
        svc_cw2 = make_service(db_session, "np2_cw", monkeypatch)
        with pytest.raises(NotFoundError):
            svc_cw2.get_participant(seed["p1"].id)

    def test_cross_nonprofit_fund_not_found(self, db_session, seed, monkeypatch):
        svc_cw2 = make_service(db_session, "np2_cw", monkeypatch)
        with pytest.raises(NotFoundError):
            svc_cw2.get_fund(seed["f1"].id)

    def test_list_scoped_to_nonprofit(self, db_session, seed, monkeypatch):
        # Create request under np1
        svc_cw1 = make_service(db_session, "np1_cw", monkeypatch)
        svc_cw1.create_request(seed["p1"].id, seed["f1"].id, "50.00", "NP1 request")

        # Create request under np2
        svc_cw2 = make_service(db_session, "np2_cw", monkeypatch)
        svc_cw2.create_request(seed["p2"].id, seed["f2"].id, "75.00", "NP2 request")

        # np1 caseworker should only see np1 requests
        requests = svc_cw1.list_requests()
        assert len(requests) == 1
        assert requests[0]["nonprofit_id"] == seed["np1"].id


# ---------------------------------------------------------------------------
class TestAuthentication:

    def test_missing_identity(self, db_session, monkeypatch):
        monkeypatch.delenv("MCP_USER_IDENTITY", raising=False)
        auth = AuthService(db_session)
        svc = RequestService(db_session, auth)
        with pytest.raises(AuthenticationError):
            _ = auth.current_staff

    def test_unknown_identity(self, db_session, monkeypatch):
        monkeypatch.setenv("MCP_USER_IDENTITY", "nonexistent_user_xyz")
        auth = AuthService(db_session)
        with pytest.raises(AuthenticationError):
            _ = auth.current_staff
