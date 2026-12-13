"""Error hierarchy for Emergency Assistance MCP Server."""


class MCPError(Exception):
    code: str  # class-level attribute

    def __init__(self, message: str, details: dict = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class ValidationError(MCPError):
    code = "validation_error"


class AuthenticationError(MCPError):
    code = "authentication_error"


class AuthorizationError(MCPError):
    code = "authorization_error"


class StateError(MCPError):
    code = "state_error"


class InsufficientFundsError(MCPError):
    code = "insufficient_funds"


class NotFoundError(MCPError):
    code = "not_found"


def format_error(e: MCPError) -> dict:
    return {"error": {"code": e.code, "message": e.message, "details": e.details}}
