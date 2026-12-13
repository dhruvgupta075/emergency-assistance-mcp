"""SQLAlchemy ORM models for Emergency Assistance MCP Server.

This module defines the database schema using SQLAlchemy declarative models:
- Nonprofit: Root entity for multi-tenant data isolation
- Staff: System users with role-based permissions
- Participant: Individuals receiving emergency assistance
- Fund: Grant-funded allocations for nonprofits
- Request: Assistance requests tracking through state machine

Validates Requirements 1.1, 1.2, 4.1-4.6, 8.1-8.4, 9.1, 12.3-12.5
"""

from datetime import datetime
from enum import Enum as PyEnum
from typing import Optional

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    Enum,
    CheckConstraint,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import relationship

from emergency_assistance.database import Base


# Enums for type-safe field values
class StaffRole(str, PyEnum):
    """Staff role types for role-based access control.
    
    Validates Requirement 3.1
    """
    CASE_WORKER = "case_worker"
    PROGRAM_MANAGER = "program_manager"
    FINANCE_STAFF = "finance_staff"


class RequestState(str, PyEnum):
    """Request lifecycle states.
    
    State transitions (Requirement 5.5):
    - Pending → Approved (requires sufficient funds)
    - Pending → Rejected (no fund impact)
    - Approved → Paid (moves committed → paid)
    
    Terminal states: Rejected, Paid
    """
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    PAID = "paid"


class Nonprofit(Base):
    """Represents an organization using the system.
    
    Root entity for multi-tenant data isolation (Requirement 1.1, 1.2).
    All other entities belong to exactly one nonprofit.
    """
    __tablename__ = "nonprofits"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    
    # Relationships
    staff = relationship("Staff", back_populates="nonprofit", cascade="all, delete-orphan")
    participants = relationship("Participant", back_populates="nonprofit", cascade="all, delete-orphan")
    funds = relationship("Fund", back_populates="nonprofit", cascade="all, delete-orphan")
    requests = relationship("Request", back_populates="nonprofit", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<Nonprofit(id={self.id}, name='{self.name}')>"


class Staff(Base):
    """System users with role-based permissions.
    
    Validates Requirements 2.1-2.5, 3.1-3.6
    
    Fields:
    - identity: Unique string identifier used in MCP_USER_IDENTITY environment variable
    - role: One of case_worker, program_manager, or finance_staff
    - nonprofit_id: Belongs to exactly one nonprofit
    """
    __tablename__ = "staff"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    nonprofit_id = Column(Integer, ForeignKey("nonprofits.id", ondelete="CASCADE"), nullable=False)
    identity = Column(String(255), nullable=False, unique=True)
    role = Column(Enum(StaffRole), nullable=False)
    name = Column(String(255), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    
    # Relationships
    nonprofit = relationship("Nonprofit", back_populates="staff")
    created_requests = relationship("Request", foreign_keys="Request.created_by_id", back_populates="created_by")
    approved_requests = relationship("Request", foreign_keys="Request.approved_by_id", back_populates="approved_by")
    paid_requests = relationship("Request", foreign_keys="Request.paid_by_id", back_populates="paid_by")
    
    # Indexes
    __table_args__ = (
        Index("idx_staff_nonprofit_id", "nonprofit_id"),
        UniqueConstraint("identity", name="uq_staff_identity"),
    )
    
    def __repr__(self) -> str:
        return f"<Staff(id={self.id}, identity='{self.identity}', role={self.role.value})>"


class Participant(Base):
    """Individuals receiving emergency assistance.
    
    Validates Requirement 1.2 (multi-tenant entity)
    
    Belongs to exactly one nonprofit and can have multiple assistance requests.
    """
    __tablename__ = "participants"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    nonprofit_id = Column(Integer, ForeignKey("nonprofits.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    
    # Relationships
    nonprofit = relationship("Nonprofit", back_populates="participants")
    requests = relationship("Request", back_populates="participant", cascade="all, delete-orphan")
    
    # Indexes
    __table_args__ = (
        Index("idx_participants_nonprofit_id", "nonprofit_id"),
    )
    
    def __repr__(self) -> str:
        return f"<Participant(id={self.id}, name='{self.name}')>"


class Fund(Base):
    """Grant-funded allocation for a nonprofit.
    
    Validates Requirements 6.1-6.6, 8.1-8.5
    
    Fields:
    - allocation_cents: Total fund allocation (immutable after creation)
    - committed_cents: Sum of approved but unpaid request amounts
    - paid_cents: Sum of paid request amounts
    - available_cents (computed): allocation_cents - committed_cents - paid_cents
    
    Invariant: committed_cents + paid_cents + available_cents == allocation_cents
    """
    __tablename__ = "funds"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    nonprofit_id = Column(Integer, ForeignKey("nonprofits.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(255), nullable=False)
    allocation_cents = Column(Integer, nullable=False)
    committed_cents = Column(Integer, nullable=False, default=0)
    paid_cents = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    
    # Relationships
    nonprofit = relationship("Nonprofit", back_populates="funds")
    requests = relationship("Request", back_populates="fund", cascade="all, delete-orphan")
    
    # Constraints and indexes
    __table_args__ = (
        CheckConstraint("allocation_cents > 0", name="ck_fund_allocation_positive"),
        CheckConstraint("committed_cents >= 0", name="ck_fund_committed_non_negative"),
        CheckConstraint("paid_cents >= 0", name="ck_fund_paid_non_negative"),
        Index("idx_funds_nonprofit_id", "nonprofit_id"),
    )
    
    @property
    def available_cents(self) -> int:
        """Calculate available amount: allocation - committed - paid.
        
        Validates Requirement 8.1
        """
        return self.allocation_cents - self.committed_cents - self.paid_cents
    
    def __repr__(self) -> str:
        return f"<Fund(id={self.id}, name='{self.name}', available={self.available_cents})>"


class Request(Base):
    """Assistance request for a participant funded by a specific fund.
    
    Validates Requirements 4.1-4.6, 5.1-5.5, 7.1-7.8, 9.1
    
    Fields:
    - state: One of pending, approved, rejected, paid
    - amount_cents: Requested/approved amount in integer cents
    - purpose: Text description of assistance need
    - nonprofit_id: Belongs to exactly one nonprofit
    - participant_id: Foreign key to Participant
    - fund_id: Foreign key to Fund
    - created_by_id: Staff member who created the request
    - created_at: Timestamp of request creation
    - approved_by_id: Staff member who approved/rejected (nullable)
    - approved_at: Timestamp of approval/rejection (nullable)
    - paid_by_id: Staff member who recorded payment (nullable)
    - paid_at: Timestamp of payment recording (nullable)
    
    State Machine:
    - Initial state: Pending
    - Allowed transitions: Pending→Approved, Pending→Rejected, Approved→Paid
    - Immutable after creation (no edits to amount or fund)
    """
    __tablename__ = "requests"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    nonprofit_id = Column(Integer, ForeignKey("nonprofits.id", ondelete="CASCADE"), nullable=False)
    participant_id = Column(Integer, ForeignKey("participants.id", ondelete="CASCADE"), nullable=False)
    fund_id = Column(Integer, ForeignKey("funds.id", ondelete="CASCADE"), nullable=False)
    
    # Request details
    amount_cents = Column(Integer, nullable=False)
    purpose = Column(Text, nullable=False)
    state = Column(Enum(RequestState), nullable=False, default=RequestState.PENDING)
    
    # Audit trail: creation
    created_by_id = Column(Integer, ForeignKey("staff.id", ondelete="RESTRICT"), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    
    # Audit trail: approval/rejection
    approved_by_id = Column(Integer, ForeignKey("staff.id", ondelete="RESTRICT"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    
    # Audit trail: payment
    paid_by_id = Column(Integer, ForeignKey("staff.id", ondelete="RESTRICT"), nullable=True)
    paid_at = Column(DateTime, nullable=True)
    
    # Relationships
    nonprofit = relationship("Nonprofit", back_populates="requests")
    participant = relationship("Participant", back_populates="requests")
    fund = relationship("Fund", back_populates="requests")
    created_by = relationship("Staff", foreign_keys=[created_by_id], back_populates="created_requests")
    approved_by = relationship("Staff", foreign_keys=[approved_by_id], back_populates="approved_requests")
    paid_by = relationship("Staff", foreign_keys=[paid_by_id], back_populates="paid_requests")
    
    # Constraints and indexes
    __table_args__ = (
        CheckConstraint("amount_cents > 0", name="ck_request_amount_positive"),
        Index("idx_requests_nonprofit_id", "nonprofit_id"),
        Index("idx_requests_participant_id", "participant_id"),
        Index("idx_requests_fund_id", "fund_id"),
        Index("idx_requests_state", "state"),
    )
    
    def __repr__(self) -> str:
        return f"<Request(id={self.id}, state={self.state.value}, amount_cents={self.amount_cents})>"
