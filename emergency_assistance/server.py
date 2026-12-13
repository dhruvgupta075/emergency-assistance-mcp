"""FastMCP server for Emergency Assistance MCP Server."""

import logging
import sys

from fastmcp import FastMCP

from emergency_assistance.database import get_session, create_tables
from emergency_assistance.auth import AuthService
from emergency_assistance.services import RequestService
from emergency_assistance.errors import MCPError, format_error

# Log to stderr only — stdout is MCP protocol channel
logging.basicConfig(stream=sys.stderr, level=logging.INFO)
logger = logging.getLogger(__name__)

mcp = FastMCP("Emergency Assistance")

# Ensure tables exist on import
create_tables()


@mcp.tool()
def create_request(
    participant_id: int, fund_id: int, amount_usd: str, purpose: str
) -> dict:
    """Create a new emergency assistance request."""
    session = get_session()
    try:
        auth = AuthService(session)
        service = RequestService(session, auth)
        return service.create_request(participant_id, fund_id, amount_usd, purpose)
    except MCPError as e:
        return format_error(e)
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        return {"error": {"code": "internal_error", "message": "An internal error occurred", "details": {}}}
    finally:
        session.close()


@mcp.tool()
def approve_request(request_id: int) -> dict:
    """Approve a pending emergency assistance request."""
    session = get_session()
    try:
        auth = AuthService(session)
        service = RequestService(session, auth)
        return service.approve_request(request_id)
    except MCPError as e:
        return format_error(e)
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        return {"error": {"code": "internal_error", "message": "An internal error occurred", "details": {}}}
    finally:
        session.close()


@mcp.tool()
def reject_request(request_id: int) -> dict:
    """Reject a pending emergency assistance request."""
    session = get_session()
    try:
        auth = AuthService(session)
        service = RequestService(session, auth)
        return service.reject_request(request_id)
    except MCPError as e:
        return format_error(e)
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        return {"error": {"code": "internal_error", "message": "An internal error occurred", "details": {}}}
    finally:
        session.close()


@mcp.tool()
def record_payment(request_id: int) -> dict:
    """Record payment for an approved emergency assistance request."""
    session = get_session()
    try:
        auth = AuthService(session)
        service = RequestService(session, auth)
        return service.record_payment(request_id)
    except MCPError as e:
        return format_error(e)
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        return {"error": {"code": "internal_error", "message": "An internal error occurred", "details": {}}}
    finally:
        session.close()


@mcp.tool()
def get_request(request_id: int) -> dict:
    """Get details of a specific emergency assistance request."""
    session = get_session()
    try:
        auth = AuthService(session)
        service = RequestService(session, auth)
        return service.get_request(request_id)
    except MCPError as e:
        return format_error(e)
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        return {"error": {"code": "internal_error", "message": "An internal error occurred", "details": {}}}
    finally:
        session.close()


@mcp.tool()
def list_requests(
    state: str = None, participant_id: int = None, fund_id: int = None
) -> dict:
    """List emergency assistance requests, optionally filtered."""
    session = get_session()
    try:
        auth = AuthService(session)
        service = RequestService(session, auth)
        return {"requests": service.list_requests(state=state, participant_id=participant_id, fund_id=fund_id)}
    except MCPError as e:
        return format_error(e)
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        return {"error": {"code": "internal_error", "message": "An internal error occurred", "details": {}}}
    finally:
        session.close()


@mcp.tool()
def get_participant(participant_id: int) -> dict:
    """Get details of a specific participant."""
    session = get_session()
    try:
        auth = AuthService(session)
        service = RequestService(session, auth)
        return service.get_participant(participant_id)
    except MCPError as e:
        return format_error(e)
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        return {"error": {"code": "internal_error", "message": "An internal error occurred", "details": {}}}
    finally:
        session.close()


@mcp.tool()
def list_participants() -> dict:
    """List all participants for the current nonprofit."""
    session = get_session()
    try:
        auth = AuthService(session)
        service = RequestService(session, auth)
        return {"participants": service.list_participants()}
    except MCPError as e:
        return format_error(e)
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        return {"error": {"code": "internal_error", "message": "An internal error occurred", "details": {}}}
    finally:
        session.close()


@mcp.tool()
def get_fund(fund_id: int) -> dict:
    """Get details of a specific fund."""
    session = get_session()
    try:
        auth = AuthService(session)
        service = RequestService(session, auth)
        return service.get_fund(fund_id)
    except MCPError as e:
        return format_error(e)
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        return {"error": {"code": "internal_error", "message": "An internal error occurred", "details": {}}}
    finally:
        session.close()


@mcp.tool()
def list_funds() -> dict:
    """List all funds for the current nonprofit."""
    session = get_session()
    try:
        auth = AuthService(session)
        service = RequestService(session, auth)
        return {"funds": service.list_funds()}
    except MCPError as e:
        return format_error(e)
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        return {"error": {"code": "internal_error", "message": "An internal error occurred", "details": {}}}
    finally:
        session.close()


@mcp.tool()
def get_fund_summary(fund_id: int) -> dict:
    """Get a fund summary including request counts by state."""
    session = get_session()
    try:
        auth = AuthService(session)
        service = RequestService(session, auth)
        return service.get_fund_summary(fund_id)
    except MCPError as e:
        return format_error(e)
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        return {"error": {"code": "internal_error", "message": "An internal error occurred", "details": {}}}
    finally:
        session.close()


if __name__ == "__main__":
    create_tables()
    mcp.run()
