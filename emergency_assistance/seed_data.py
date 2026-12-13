"""Seed data for Emergency Assistance MCP Server development and testing."""

import sys
from datetime import datetime

from emergency_assistance.database import drop_tables, create_tables, get_session
from emergency_assistance.models import (
    Nonprofit,
    Staff,
    StaffRole,
    Participant,
    Fund,
    Request,
    RequestState,
)


def reset_database() -> None:
    """Drop all tables, recreate them, and seed with realistic demo data."""
    drop_tables()
    create_tables()

    session = get_session()
    try:
        # ------------------------------------------------------------------ nonprofits
        nonprofit1 = Nonprofit(name="Community Bridge")
        nonprofit2 = Nonprofit(name="Helping Hands")
        session.add_all([nonprofit1, nonprofit2])
        session.flush()

        # ------------------------------------------------------------------ staff
        # Nonprofit 1
        cw1 = Staff(
            nonprofit_id=nonprofit1.id,
            identity="nonprofit1_caseworker",
            role=StaffRole.CASE_WORKER,
            name="Alice Johnson",
        )
        pm1 = Staff(
            nonprofit_id=nonprofit1.id,
            identity="nonprofit1_manager",
            role=StaffRole.PROGRAM_MANAGER,
            name="Bob Smith",
        )
        fs1 = Staff(
            nonprofit_id=nonprofit1.id,
            identity="nonprofit1_finance",
            role=StaffRole.FINANCE_STAFF,
            name="Carol White",
        )

        # Nonprofit 2
        cw2 = Staff(
            nonprofit_id=nonprofit2.id,
            identity="nonprofit2_caseworker",
            role=StaffRole.CASE_WORKER,
            name="David Lee",
        )
        pm2 = Staff(
            nonprofit_id=nonprofit2.id,
            identity="nonprofit2_manager",
            role=StaffRole.PROGRAM_MANAGER,
            name="Eva Martinez",
        )
        fs2 = Staff(
            nonprofit_id=nonprofit2.id,
            identity="nonprofit2_finance",
            role=StaffRole.FINANCE_STAFF,
            name="Frank Brown",
        )
        session.add_all([cw1, pm1, fs1, cw2, pm2, fs2])
        session.flush()

        # ------------------------------------------------------------------ participants (5 per nonprofit)
        participants1 = [
            Participant(nonprofit_id=nonprofit1.id, name="Maria Garcia", email="maria.garcia@email.com", phone="555-0101"),
            Participant(nonprofit_id=nonprofit1.id, name="James Wilson", email="james.wilson@email.com", phone="555-0102"),
            Participant(nonprofit_id=nonprofit1.id, name="Linda Chen", email="linda.chen@email.com", phone="555-0103"),
            Participant(nonprofit_id=nonprofit1.id, name="Robert Davis", email="robert.davis@email.com", phone="555-0104"),
            Participant(nonprofit_id=nonprofit1.id, name="Susan Taylor", email="susan.taylor@email.com", phone="555-0105"),
        ]
        participants2 = [
            Participant(nonprofit_id=nonprofit2.id, name="Michael Brown", email="michael.brown@email.com", phone="555-0201"),
            Participant(nonprofit_id=nonprofit2.id, name="Jennifer Lopez", email="jennifer.lopez@email.com", phone="555-0202"),
            Participant(nonprofit_id=nonprofit2.id, name="William Anderson", email="william.anderson@email.com", phone="555-0203"),
            Participant(nonprofit_id=nonprofit2.id, name="Patricia Thomas", email="patricia.thomas@email.com", phone="555-0204"),
            Participant(nonprofit_id=nonprofit2.id, name="Charles Jackson", email="charles.jackson@email.com", phone="555-0205"),
        ]
        session.add_all(participants1 + participants2)
        session.flush()

        # ------------------------------------------------------------------ funds (3-4 per nonprofit)
        # Nonprofit 1 funds
        fund1a = Fund(nonprofit_id=nonprofit1.id, name="Emergency Rent Assistance", allocation_cents=500000, committed_cents=0, paid_cents=0)
        fund1b = Fund(nonprofit_id=nonprofit1.id, name="Utility Relief Fund", allocation_cents=300000, committed_cents=0, paid_cents=0)
        fund1c = Fund(nonprofit_id=nonprofit1.id, name="Food Security Grant", allocation_cents=200000, committed_cents=0, paid_cents=0)
        fund1d = Fund(nonprofit_id=nonprofit1.id, name="Healthcare Assistance", allocation_cents=400000, committed_cents=0, paid_cents=0)

        # Nonprofit 2 funds
        fund2a = Fund(nonprofit_id=nonprofit2.id, name="Housing Stability Fund", allocation_cents=600000, committed_cents=0, paid_cents=0)
        fund2b = Fund(nonprofit_id=nonprofit2.id, name="Crisis Intervention Fund", allocation_cents=250000, committed_cents=0, paid_cents=0)
        fund2c = Fund(nonprofit_id=nonprofit2.id, name="Job Training Support", allocation_cents=350000, committed_cents=0, paid_cents=0)

        session.add_all([fund1a, fund1b, fund1c, fund1d, fund2a, fund2b, fund2c])
        session.flush()

        now = datetime.utcnow()

        # ------------------------------------------------------------------ requests for nonprofit 1
        # Request 1: PENDING
        req1_1 = Request(
            nonprofit_id=nonprofit1.id,
            participant_id=participants1[0].id,
            fund_id=fund1a.id,
            amount_cents=75000,  # $750
            purpose="Two months back rent assistance",
            state=RequestState.PENDING,
            created_by_id=cw1.id,
            created_at=now,
        )
        session.add(req1_1)

        # Request 2: REJECTED
        req1_2 = Request(
            nonprofit_id=nonprofit1.id,
            participant_id=participants1[1].id,
            fund_id=fund1b.id,
            amount_cents=15000,  # $150
            purpose="Electric bill payment",
            state=RequestState.REJECTED,
            created_by_id=cw1.id,
            created_at=now,
            approved_by_id=pm1.id,
            approved_at=now,
        )
        session.add(req1_2)

        # Request 3: APPROVED — fund1a gets committed
        req1_3 = Request(
            nonprofit_id=nonprofit1.id,
            participant_id=participants1[2].id,
            fund_id=fund1a.id,
            amount_cents=100000,  # $1000
            purpose="Security deposit for new apartment",
            state=RequestState.APPROVED,
            created_by_id=cw1.id,
            created_at=now,
            approved_by_id=pm1.id,
            approved_at=now,
        )
        fund1a.committed_cents += 100000
        session.add(req1_3)

        # Request 4: PAID — fund1c: out of committed, into paid
        req1_4 = Request(
            nonprofit_id=nonprofit1.id,
            participant_id=participants1[3].id,
            fund_id=fund1c.id,
            amount_cents=12000,  # $120
            purpose="Groceries for family of four",
            state=RequestState.PAID,
            created_by_id=cw1.id,
            created_at=now,
            approved_by_id=pm1.id,
            approved_at=now,
            paid_by_id=fs1.id,
            paid_at=now,
        )
        fund1c.paid_cents += 12000
        session.add(req1_4)

        # Request 5: PENDING
        req1_5 = Request(
            nonprofit_id=nonprofit1.id,
            participant_id=participants1[4].id,
            fund_id=fund1d.id,
            amount_cents=25000,  # $250
            purpose="Prescription medication for chronic condition",
            state=RequestState.PENDING,
            created_by_id=cw1.id,
            created_at=now,
        )
        session.add(req1_5)

        # ------------------------------------------------------------------ requests for nonprofit 2
        # Request 1: PENDING
        req2_1 = Request(
            nonprofit_id=nonprofit2.id,
            participant_id=participants2[0].id,
            fund_id=fund2a.id,
            amount_cents=90000,  # $900
            purpose="First and last month rent for new housing",
            state=RequestState.PENDING,
            created_by_id=cw2.id,
            created_at=now,
        )
        session.add(req2_1)

        # Request 2: APPROVED — fund2b gets committed
        req2_2 = Request(
            nonprofit_id=nonprofit2.id,
            participant_id=participants2[1].id,
            fund_id=fund2b.id,
            amount_cents=50000,  # $500
            purpose="Emergency mental health counseling sessions",
            state=RequestState.APPROVED,
            created_by_id=cw2.id,
            created_at=now,
            approved_by_id=pm2.id,
            approved_at=now,
        )
        fund2b.committed_cents += 50000
        session.add(req2_2)

        # Request 3: PAID — fund2c: into paid
        req2_3 = Request(
            nonprofit_id=nonprofit2.id,
            participant_id=participants2[2].id,
            fund_id=fund2c.id,
            amount_cents=30000,  # $300
            purpose="Job training course enrollment fee",
            state=RequestState.PAID,
            created_by_id=cw2.id,
            created_at=now,
            approved_by_id=pm2.id,
            approved_at=now,
            paid_by_id=fs2.id,
            paid_at=now,
        )
        fund2c.paid_cents += 30000
        session.add(req2_3)

        # Request 4: REJECTED
        req2_4 = Request(
            nonprofit_id=nonprofit2.id,
            participant_id=participants2[3].id,
            fund_id=fund2a.id,
            amount_cents=200000,  # $2000
            purpose="Down payment on home purchase",
            state=RequestState.REJECTED,
            created_by_id=cw2.id,
            created_at=now,
            approved_by_id=pm2.id,
            approved_at=now,
        )
        session.add(req2_4)

        # Request 5: PENDING
        req2_5 = Request(
            nonprofit_id=nonprofit2.id,
            participant_id=participants2[4].id,
            fund_id=fund2b.id,
            amount_cents=10000,  # $100
            purpose="Transportation assistance for job interviews",
            state=RequestState.PENDING,
            created_by_id=cw2.id,
            created_at=now,
        )
        session.add(req2_5)

        session.commit()
        print("Database seeded successfully.", file=sys.stderr)

    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    reset_database()
