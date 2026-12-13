"""Database configuration and session management for Emergency Assistance MCP Server.

This module provides:
- SQLAlchemy declarative base for ORM models
- SQLite engine configuration
- Session factory and management
- Database initialization

Validates Requirements 12.1, 12.2, 12.4, 12.5
"""

import os
from pathlib import Path
from typing import Generator, Optional, Union

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session

# SQLAlchemy declarative base for ORM models
Base = declarative_base()

# Default database location
DEFAULT_DB_PATH = Path.home() / ".emergency_assistance" / "database.db"


def get_database_url(db_path: Optional[Union[str, Path]] = None) -> str:
    """Get the SQLite database URL.
    
    Args:
        db_path: Optional path to database file. If None, uses DEFAULT_DB_PATH
                 from environment variable DB_PATH or default location.
    
    Returns:
        SQLite database URL string
    """
    if db_path is None:
        db_path = os.getenv("DB_PATH", str(DEFAULT_DB_PATH))
    
    db_path = Path(db_path)
    
    # Create parent directory if it doesn't exist
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    return f"sqlite:///{db_path}"


@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_conn, connection_record):
    """Enable foreign key constraints for SQLite connections.
    
    SQLite has foreign keys disabled by default. This event listener
    ensures they are enabled for all connections to maintain referential
    integrity (Requirement 12.5).
    """
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


# Global engine instance (created on first use)
_engine: Optional[Engine] = None
_SessionFactory: Optional[sessionmaker] = None


def init_engine(db_path: Optional[Union[str, Path]] = None, echo: bool = False) -> Engine:
    """Initialize the SQLAlchemy engine.
    
    Args:
        db_path: Optional path to database file
        echo: If True, log all SQL statements (useful for debugging)
    
    Returns:
        Configured SQLAlchemy engine
    """
    global _engine, _SessionFactory
    
    database_url = get_database_url(db_path)
    
    _engine = create_engine(
        database_url,
        echo=echo,
        # Connection pool settings for SQLite
        pool_pre_ping=True,  # Verify connections before use
        connect_args={"check_same_thread": False},  # Allow multi-threaded access
    )
    
    _SessionFactory = sessionmaker(
        bind=_engine,
        autocommit=False,
        autoflush=False,
    )
    
    return _engine


def get_engine() -> Engine:
    """Get the global engine instance, initializing if necessary.
    
    Returns:
        SQLAlchemy engine
    """
    global _engine
    if _engine is None:
        init_engine()
    return _engine


def create_tables():
    """Create all database tables defined in the ORM models.
    
    This function should be called after all models are imported.
    It creates tables that don't already exist (idempotent operation).
    
    Validates Requirement 12.4 (automatic schema initialization)
    """
    engine = get_engine()
    Base.metadata.create_all(bind=engine)


def drop_tables():
    """Drop all database tables.
    
    WARNING: This is a destructive operation used for testing and reset.
    All data will be lost.
    """
    engine = get_engine()
    Base.metadata.drop_all(bind=engine)


def get_session() -> Session:
    """Create and return a new database session.
    
    Returns:
        SQLAlchemy Session instance
    
    Usage:
        with get_session() as session:
            # Perform database operations
            session.commit()
    
    Note: Caller is responsible for closing the session.
    For automatic cleanup, use session as a context manager.
    """
    global _SessionFactory
    if _SessionFactory is None:
        init_engine()
    return _SessionFactory()


def get_session_context() -> Generator[Session, None, None]:
    """Context manager that provides a database session with automatic cleanup.
    
    Yields:
        SQLAlchemy Session instance
    
    Usage:
        from emergency_assistance.database import get_session_context
        
        with get_session_context() as session:
            # Perform database operations
            session.add(model_instance)
            session.commit()
    
    The session is automatically closed when the context exits.
    If an exception occurs, changes are rolled back.
    """
    session = get_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
