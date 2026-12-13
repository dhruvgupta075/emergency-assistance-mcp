"""End-to-end and concurrency tests for Emergency Assistance MCP Server."""

import os
import threading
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
    MCPError, StateError, InsufficientFundsError, ValidationError,
    NotFoundError, format_error,
)
from emergency_assistance.utils import cents_to_usd


# ---------------------------------------------------------------------------
# In-memory fixture (for most tests)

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

    cw = Staff(nonprofit_id=np.id, identity="int_cw", role=StaffRole.CASE_WORKER, name="Case Worker")
    pm = Staff(nonprofit_id=np.id, identity="int_pm", role=StaffRole.PROGRAM_MANAGER, name="Program Manager")
    fs = Staff(nonprofit_id=np.id, identity="int_fs", role=StaffRole.FINANCE_STAFF, name="Finance Staff")
    db_session.add_all([cw, pm, fs])
    db_session.flush()

    p = Participant(nonprofit_id=np.id, name="Test Person", email="test@example.com", phone="555-0001")
    db_session.add(p)
    db_session.flush()

    f = Fund(nonprofit_id=np.id, name="Test Fund", allocation_cents=200000, committed_cents=0, paid_cents=0)
    db_session.add(f)
    db_session.commit()

    return {"nonprofit": np, "caseworker": cw, "manager": pm, "finance": fs, "participant": p, "fund": f}


def make_service(session, identity, monkeypatch):
    monkeypatch.setenv("MCP_USER_IDENTITY", identity)
    auth = AuthService(session)
    return RequestService(session, auth)


# ---------------------------------------------------------------------------
class TestFullWorkflow:

    def test_create_approve_pay_fund_summary(self, db_session, seed, monkeypatch):
        # 1. Create request as caseworker
        svc_cw = make_service(db_session, "int_cw", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, seed["fund"].id, "100.00", "Emergency rent")
        request_id = result["request_id"]
        assert result["state"] == "pending"

        # 2. Approve as manager
        svc_pm = make_service(db_session, "int_pm", monkeypatch)
        approved = svc_pm.approve_request(request_id)
        assert approved["state"] == "approved"

        # 3. Record payment as finance
        svc_fs = make_service(db_session, "int_fs", monkeypatch)
        paid = svc_fs.record_payment(request_id)
        assert paid["state"] == "paid"

        # 4. Get fund summary
        summary = svc_fs.get_fund_summary(seed["fund"].id)

        # 5. Assertions
        assert paid["state"] == "paid"
        assert paid["amount_usd"] == "100.00"
        assert summary["paid_usd"] == "100.00"
        assert "fund_id" in summary
        assert summary["request_counts"]["paid"] == 1


# ---------------------------------------------------------------------------
class TestRepeatedTransitions:

    def test_double_approve_raises_state_error(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "int_cw", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, seed["fund"].id, "50.00", "Test")
        request_id = result["request_id"]

        svc_pm = make_service(db_session, "int_pm", monkeypatch)
        svc_pm.approve_request(request_id)

        with pytest.raises(StateError):
            svc_pm.approve_request(request_id)

    def test_double_pay_raises_state_error(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "int_cw", monkeypatch)
        result = svc_cw.create_request(seed["participant"].id, seed["fund"].id, "50.00", "Test")
        request_id = result["request_id"]

        svc_pm = make_service(db_session, "int_pm", monkeypatch)
        svc_pm.approve_request(request_id)

        svc_fs = make_service(db_session, "int_fs", monkeypatch)
        svc_fs.record_payment(request_id)

        with pytest.raises(StateError):
            svc_fs.record_payment(request_id)


# ---------------------------------------------------------------------------
class TestConcurrentApproval:

    def test_concurrent_approval_race(self):
        """Exactly one of two concurrent approvals should succeed when fund is insufficient."""
        db_path = "/tmp/test_concurrent_approval.db"

        # Clean up before
        if os.path.exists(db_path):
            os.remove(db_path)

        try:
            for iteration in range(3):
                # Fresh DB for each iteration
                if os.path.exists(db_path):
                    os.remove(db_path)

                engine = create_engine(
                    f"sqlite:///{db_path}",
                    connect_args={"check_same_thread": False},
                )

                @event.listens_for(engine, "connect")
                def set_pragma(conn, rec):
                    conn.execute("PRAGMA foreign_keys=ON")

                Base.metadata.create_all(engine)
                Session = sessionmaker(bind=engine)

                # Seed
                setup_session = Session()
                try:
                    np = Nonprofit(name="Concurrent NP")
                    setup_session.add(np)
                    setup_session.flush()

                    pm = Staff(nonprofit_id=np.id, identity="concurrent_pm", role=StaffRole.PROGRAM_MANAGER, name="PM")
                    cw = Staff(nonprofit_id=np.id, identity="concurrent_cw", role=StaffRole.CASE_WORKER, name="CW")
                    setup_session.add_all([pm, cw])
                    setup_session.flush()

                    p = Participant(nonprofit_id=np.id, name="Person", email="p@test.com", phone="555-0000")
                    setup_session.add(p)
                    setup_session.flush()

                    # Fund with $1000 — not enough for two $600 requests
                    f = Fund(nonprofit_id=np.id, name="Fund", allocation_cents=100000, committed_cents=0, paid_cents=0)
                    setup_session.add(f)
                    setup_session.flush()

                    # Two requests of $600 each
                    r1 = Request(
                        nonprofit_id=np.id, participant_id=p.id, fund_id=f.id,
                        amount_cents=60000, purpose="Request 1",
                        state=RequestState.PENDING, created_by_id=cw.id,
                    )
                    r2 = Request(
                        nonprofit_id=np.id, participant_id=p.id, fund_id=f.id,
                        amount_cents=60000, purpose="Request 2",
                        state=RequestState.PENDING, created_by_id=cw.id,
                    )
                    setup_session.add_all([r1, r2])
                    setup_session.commit()

                    r1_id = r1.id
                    r2_id = r2.id
                    fund_id = f.id
                finally:
                    setup_session.close()

                results = []
                errors = []

                def approve_request_thread(request_id):
                    thread_session = Session()
                    try:
                        os.environ["MCP_USER_IDENTITY"] = "concurrent_pm"
                        auth = AuthService(thread_session)
                        svc = RequestService(thread_session, auth)
                        result = svc.approve_request(request_id)
                        results.append(("success", request_id))
                    except InsufficientFundsError:
                        errors.append(("insufficient_funds", request_id))
                    except Exception as e:
                        errors.append(("error", request_id, str(e)))
                    finally:
                        thread_session.close()

                t1 = threading.Thread(target=approve_request_thread, args=(r1_id,))
                t2 = threading.Thread(target=approve_request_thread, args=(r2_id,))
                t1.start()
                t2.start()
                t1.join()
                t2.join()

                # Exactly one success, one failure
                assert len(results) == 1, f"Expected 1 success, got {results} and errors {errors}"
                assert len(errors) == 1, f"Expected 1 failure, got {results} and errors {errors}"
                assert errors[0][0] == "insufficient_funds", f"Expected InsufficientFundsError, got {errors}"

                # Re-query fund: committed_cents == 60000
                verify_session = Session()
                try:
                    fund = verify_session.get(Fund, fund_id)
                    assert fund.committed_cents == 60000, (
                        f"Iteration {iteration}: committed_cents={fund.committed_cents}, expected 60000"
                    )
                finally:
                    verify_session.close()

                Base.metadata.drop_all(engine)
                engine.dispose()

        finally:
            if os.path.exists(db_path):
                os.remove(db_path)


# ---------------------------------------------------------------------------
class TestInputValidation:

    def test_invalid_amount_string(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "int_cw", monkeypatch)
        with pytest.raises(ValidationError):
            svc_cw.create_request(seed["participant"].id, seed["fund"].id, "not_a_number", "Test")

    def test_zero_amount(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "int_cw", monkeypatch)
        with pytest.raises(ValidationError):
            svc_cw.create_request(seed["participant"].id, seed["fund"].id, "0.00", "Test")

    def test_negative_amount(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "int_cw", monkeypatch)
        with pytest.raises(ValidationError):
            svc_cw.create_request(seed["participant"].id, seed["fund"].id, "-10.00", "Test")

    def test_too_many_decimals(self, db_session, seed, monkeypatch):
        svc_cw = make_service(db_session, "int_cw", monkeypatch)
        with pytest.raises(ValidationError):
            svc_cw.create_request(seed["participant"].id, seed["fund"].id, "10.001", "Test")


# ---------------------------------------------------------------------------
class TestErrorResponseFormat:

    def test_mcp_error_format(self, db_session, seed, monkeypatch):
        try:
            raise NotFoundError("Resource not found")
        except NotFoundError as e:
            result = format_error(e)
            assert "error" in result
            assert "code" in result["error"]
            assert "message" in result["error"]

    def test_state_error_format(self, db_session, seed, monkeypatch):
        try:
            raise StateError("Cannot transition")
        except StateError as e:
            result = format_error(e)
            assert result["error"]["code"] == "state_error"

    def test_insufficient_funds_format(self, db_session, seed, monkeypatch):
        try:
            raise InsufficientFundsError("Not enough funds")
        except InsufficientFundsError as e:
            result = format_error(e)
            assert result["error"]["code"] == "insufficient_funds"
