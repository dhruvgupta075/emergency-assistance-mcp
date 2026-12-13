"""Authentication and authorization service for Emergency Assistance MCP Server."""

import os

from emergency_assistance.models import Staff, StaffRole
from emergency_assistance.errors import AuthenticationError, AuthorizationError, NotFoundError


class AuthService:
    def __init__(self, session):
        self._session = session
        self._staff = None

    def _resolve_identity(self) -> Staff:
        identity = os.environ.get("MCP_USER_IDENTITY")
        if not identity:
            raise AuthenticationError("MCP_USER_IDENTITY environment variable not set")
        staff = self._session.query(Staff).filter_by(identity=identity).first()
        if staff is None:
            raise AuthenticationError(f"Unknown identity: {identity}")
        return staff

    @property
    def current_staff(self) -> Staff:
        if self._staff is None:
            self._staff = self._resolve_identity()
        return self._staff

    def require_role(self, *allowed_roles: str) -> None:
        staff = self.current_staff
        if staff.role.value not in allowed_roles:
            raise AuthorizationError(
                f"Role '{staff.role.value}' is not authorized. Required one of: {list(allowed_roles)}",
                details={"current_role": staff.role.value, "required_roles": list(allowed_roles)},
            )

    def check_nonprofit_access(self, entity) -> bool:
        staff = self.current_staff
        if entity.nonprofit_id != staff.nonprofit_id:
            raise NotFoundError("Resource not found")
        return True

    def filter_by_nonprofit(self, query):
        staff = self.current_staff
        return query.filter_by(nonprofit_id=staff.nonprofit_id)
