# Design Document

## Overview

The Emergency Assistance Funding MCP Server is a headless application that exposes emergency assistance request management capabilities through the Model Context Protocol (MCP). The system enables nonprofit staff to manage assistance requests, track fund balances, and record payments through MCP-compatible AI assistants and clients.

### Key Design Decisions

1. **FastMCP Framework**: Use FastMCP library for rapid MCP server development with decorator-based tool definitions
2. **SQLite + SQLAlchemy**: Leverage SQLite's ACID properties with SQLAlchemy ORM for data persistence and transaction management
3. **Integer Cents Storage**: Store all monetary values as integer cents to ensure exact arithmetic
4. **Environment-Based Identity**: Accept staff identity via environment variable to simulate trusted authentication
5. **Centralized Authorization**: Implement a dedicated AuthService for consistent permission checking across all tools
6. **Row-Level Locking**: Use SELECT FOR UPDATE during approval to prevent race conditions on fund balances

## Architecture

## Components and Interfaces

### Component Diagram

```
┌─────────────────────────────────────────────────┐
│          MCP Client (AI Assistant)              │
│            (stdio JSON-RPC)                     │
└─────────────────┬───────────────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────────────┐
│           FastMCP Server                        │
│  ┌───────────────────────────────────────────┐  │
│  │         MCP Tool Layer                    │  │
│  │  (create_request, approve_request, etc.)  │  │
│  └───────────────┬───────────────────────────┘  │
│                  │                               │
│  ┌───────────────▼───────────────────────────┐  │
│  │      Business Logic Layer                 │  │
│  │  ┌──────────────┐    ┌─────────────────┐ │  │
│  │  │ AuthService  │    │ RequestService  │ │  │
│  │  │              │    │                 │ │  │
│  │  │- check perms │    │- state machine  │ │  │
│  │  │- resolve     │    │- validations    │ │  │
│  │  │  identity    │    │- fund calcs     │ │  │
│  │  └──────────────┘    └─────────────────┘ │  │
│  └───────────────┬───────────────────────────┘  │
│                  │                               │
│  ┌───────────────▼───────────────────────────┐  │
│  │       Data Access Layer (ORM)             │  │
│  │  ┌──────────────────────────────────────┐ │  │
│  │  │  SQLAlchemy Models                   │ │  │
│  │  │  - Nonprofit, Staff, Participant     │ │  │
│  │  │  - Fund, Request                     │ │  │
│  │  └──────────────┬───────────────────────┘ │  │
│  └─────────────────┼───────────────────────────┘│
└────────────────────┼───────────────────────────┘
                     │
                     ▼
           ┌──────────────────┐
           │  SQLite Database │
           │   (local file)   │
           └──────────────────┘
```

### Request Flow Example

1. MCP Client sends `approve_request` tool call via stdio
2. FastMCP server routes to tool handler
3. Tool handler calls AuthService to verify permissions
4. If authorized, RequestService handles business logic:
   - Begin database transaction
   - Lock fund row (SELECT FOR UPDATE)
   - Check available balance
   - Update request state
   - Update fund committed amount
   - Commit transaction
5. Return success/error response to client

## Data Models

### Entity Relationship Diagram

```
┌─────────────────┐
│   Nonprofit     │
│─────────────────│
│ id (PK)         │
│ name            │
│ created_at      │
└────────┬────────┘
         │
         │ 1:N
         │
    ┌────┴─────────────────────────────────┐
    │                                       │
    │                                       │
┌───▼──────────┐  ┌──────────────┐  ┌──────▼─────────┐
│    Staff     │  │ Participant  │  │     Fund       │
│──────────────│  │──────────────│  │────────────────│
│ id (PK)      │  │ id (PK)      │  │ id (PK)        │
│ nonprofit_id │  │ nonprofit_id │  │ nonprofit_id   │
│ identity     │  │ name         │  │ name           │
│ role         │  │ email        │  │ allocation_    │
│ name         │  │ phone        │  │   cents        │
│ created_at   │  │ created_at   │  │ committed_     │
└──────────────┘  └──────┬───────┘  │   cents        │
                         │          │ paid_cents     │
                         │          │ created_at     │
                         │          └────────┬───────┘
                         │                   │
                         │ N:1          N:1  │
                         │                   │
                         └───────┐   ┐───────┘
                                 │   │
                              ┌──▼───▼──────────┐
                              │    Request      │
                              │─────────────────│
                              │ id (PK)         │
                              │ nonprofit_id    │
                              │ participant_id  │
                              │ fund_id         │
                              │ amount_cents    │
                              │ purpose         │
                              │ state           │
                              │ created_by_id   │
                              │ created_at      │
                              │ approved_by_id  │
                              │ approved_at     │
                              │ paid_by_id      │
                              │ paid_at         │
                              └─────────────────┘
```

### Entity Descriptions

#### Nonprofit
- Represents an organization using the system
- Root entity for multi-tenant data isolation
- All other entities belong to exactly one nonprofit

#### Staff
- System users with role-based permissions
- `identity`: Unique string identifier used in environment variable (e.g., "nonprofit1_caseworker")
- `role`: Enum of "case_worker", "program_manager", or "finance_staff"
- Belongs to one nonprofit

#### Participant
- Individuals receiving emergency assistance
- Belongs to one nonprofit
- Can have multiple assistance requests

#### Fund
- Grant-funded allocation for a nonprofit
- `allocation_cents`: Total fund allocation (immutable after creation)
- `committed_cents`: Sum of approved but unpaid request amounts
- `paid_cents`: Sum of paid request amounts
- `available_cents` (computed): allocation_cents - committed_cents - paid_cents

#### Request
- Assistance request for a participant funded by a specific fund
- `state`: Enum of "pending", "approved", "rejected", or "paid"
- `amount_cents`: Requested/approved amount in cents
- Tracks who created, approved, and paid the request with timestamps
- Immutable after creation (no edits to amount or fund)

### Database Constraints

- Foreign keys enforce referential integrity
- All nonprofit_id columns indexed for query performance
- Unique constraint on Staff.identity
- Check constraints ensure positive amounts
- SQLite foreign key enforcement enabled

## MCP Tool Interface

### Tool Catalog

#### Request Management Tools

**Validates: Requirements 10.1, 10.2, 10.3, 10.4**

##### `create_request`
- **Description**: Create a new assistance request for a participant
- **Authorization**: Case Worker only
- **Input Schema**:
  ```json
  {
    "participant_id": "integer (required)",
    "fund_id": "integer (required)",
    "amount_usd": "string (required, format: decimal with 2 places)",
    "purpose": "string (required, max 500 chars)"
  }
  ```
- **Output Schema**:
  ```json
  {
    "request_id": "integer",
    "state": "pending",
    "participant_id": "integer",
    "fund_id": "integer",
    "amount_usd": "string",
    "purpose": "string",
    "created_by": "string",
    "created_at": "ISO8601 timestamp"
  }
  ```
- **Side Effects**: Creates new request in Pending state
- **Errors**: 
  - ValidationError: Invalid amount, missing fields, participant/fund not found
  - AuthorizationError: Not a case worker or cross-nonprofit access

##### `approve_request`
- **Description**: Approve a pending assistance request and reserve funds
- **Authorization**: Program Manager only
- **Input Schema**:
  ```json
  {
    "request_id": "integer (required)"
  }
  ```
- **Output Schema**:
  ```json
  {
    "request_id": "integer",
    "state": "approved",
    "amount_usd": "string",
    "fund_id": "integer",
    "fund_available_usd": "string",
    "approved_by": "string",
    "approved_at": "ISO8601 timestamp"
  }
  ```
- **Side Effects**: 
  - Transitions request to Approved state
  - Increases fund committed_cents
  - Decreases fund available balance
- **Errors**:
  - StateError: Request not in Pending state
  - InsufficientFundsError: Fund available balance < request amount
  - AuthorizationError: Not a program manager or cross-nonprofit access

##### `reject_request`
- **Description**: Reject a pending assistance request
- **Authorization**: Program Manager only
- **Input Schema**:
  ```json
  {
    "request_id": "integer (required)"
  }
  ```
- **Output Schema**:
  ```json
  {
    "request_id": "integer",
    "state": "rejected",
    "rejected_by": "string",
    "rejected_at": "ISO8601 timestamp"
  }
  ```
- **Side Effects**: Transitions request to Rejected state (no fund changes)
- **Errors**:
  - StateError: Request not in Pending state
  - AuthorizationError: Not a program manager or cross-nonprofit access

##### `record_payment`
- **Description**: Record payment for an approved assistance request
- **Authorization**: Finance Staff only
- **Input Schema**:
  ```json
  {
    "request_id": "integer (required)"
  }
  ```
- **Output Schema**:
  ```json
  {
    "request_id": "integer",
    "state": "paid",
    "amount_usd": "string",
    "fund_id": "integer",
    "fund_committed_usd": "string",
    "fund_paid_usd": "string",
    "paid_by": "string",
    "paid_at": "ISO8601 timestamp"
  }
  ```
- **Side Effects**:
  - Transitions request to Paid state
  - Decreases fund committed_cents
  - Increases fund paid_cents
- **Errors**:
  - StateError: Request not in Approved state
  - AuthorizationError: Not finance staff or cross-nonprofit access

#### Query Tools

**Validates: Requirements 10.5, 10.6, 11.1-11.5**

##### `get_request`
- **Description**: Retrieve details for a specific request
- **Authorization**: All roles (read-only)
- **Input Schema**:
  ```json
  {
    "request_id": "integer (required)"
  }
  ```
- **Output Schema**: Full request object with participant and fund details

##### `list_requests`
- **Description**: List requests with optional filters
- **Authorization**: All roles (read-only)
- **Input Schema**:
  ```json
  {
    "state": "string (optional, one of: pending, approved, rejected, paid)",
    "participant_id": "integer (optional)",
    "fund_id": "integer (optional)"
  }
  ```
- **Output Schema**: Array of request objects

##### `get_participant`
- **Description**: Retrieve participant details
- **Authorization**: All roles (read-only)
- **Input Schema**:
  ```json
  {
    "participant_id": "integer (required)"
  }
  ```
- **Output Schema**: Participant object

##### `list_participants`
- **Description**: List all participants for the authenticated nonprofit
- **Authorization**: All roles (read-only)
- **Input Schema**: None
- **Output Schema**: Array of participant objects

##### `get_fund`
- **Description**: Retrieve fund details including balance information
- **Authorization**: All roles (read-only)
- **Input Schema**:
  ```json
  {
    "fund_id": "integer (required)"
  }
  ```
- **Output Schema**:
  ```json
  {
    "fund_id": "integer",
    "name": "string",
    "allocation_usd": "string",
    "committed_usd": "string",
    "paid_usd": "string",
    "available_usd": "string"
  }
  ```

##### `list_funds`
- **Description**: List all funds for the authenticated nonprofit
- **Authorization**: All roles (read-only)
- **Input Schema**: None
- **Output Schema**: Array of fund objects

##### `get_fund_summary`
- **Description**: Get aggregated statistics for a fund
- **Authorization**: All roles (read-only)
- **Input Schema**:
  ```json
  {
    "fund_id": "integer (required)"
  }
  ```
- **Output Schema**:
  ```json
  {
    "fund_id": "integer",
    "name": "string",
    "allocation_usd": "string",
    "committed_usd": "string",
    "paid_usd": "string",
    "available_usd": "string",
    "request_counts": {
      "pending": "integer",
      "approved": "integer",
      "rejected": "integer",
      "paid": "integer",
      "total": "integer"
    }
  }
  ```

## Authorization

### AuthService Design

**Validates: Requirements 2.1-2.5, 3.1-3.6**

The AuthService is a centralized component responsible for:

1. **Identity Resolution**: Read `MCP_USER_IDENTITY` environment variable and resolve to Staff record
2. **Permission Checking**: Validate if the authenticated staff can perform an operation
3. **Multi-Tenant Filtering**: Ensure all data access is scoped to the staff's nonprofit

#### Methods

```python
class AuthService:
    def __init__(self, db_session):
        self.session = db_session
        self.current_staff = self._resolve_identity()
    
    def _resolve_identity(self) -> Staff:
        """Load staff from environment variable"""
        # Raises AuthenticationError if not found
    
    def require_role(self, *allowed_roles: str):
        """Raise AuthorizationError if staff role not in allowed_roles"""
    
    def check_nonprofit_access(self, entity) -> bool:
        """Verify entity belongs to current staff's nonprofit"""
    
    def filter_by_nonprofit(self, query):
        """Add nonprofit_id filter to query"""
```

#### Permission Matrix

| Operation | Case Worker | Program Manager | Finance Staff |
|-----------|-------------|-----------------|---------------|
| create_request | ✅ | ❌ | ❌ |
| approve_request | ❌ | ✅ | ❌ |
| reject_request | ❌ | ✅ | ❌ |
| record_payment | ❌ | ❌ | ✅ |
| get_request | ✅ | ✅ | ✅ |
| list_requests | ✅ | ✅ | ✅ |
| get_participant | ✅ | ✅ | ✅ |
| list_participants | ✅ | ✅ | ✅ |
| get_fund | ✅ | ✅ | ✅ |
| list_funds | ✅ | ✅ | ✅ |
| get_fund_summary | ✅ | ✅ | ✅ |

## Business Logic

### Request State Machine

**Validates: Requirements 4.1-4.6, 5.1-5.5, 7.1-7.8**

```
                    ┌─────────┐
                    │ Pending │ (initial state)
                    └────┬────┘
                         │
              ┌──────────┴──────────┐
              │                     │
      approve_request        reject_request
              │                     │
              ▼                     ▼
        ┌──────────┐          ┌──────────┐
        │ Approved │          │ Rejected │ (terminal)
        └────┬─────┘          └──────────┘
             │
      record_payment
             │
             ▼
        ┌──────┐
        │ Paid │ (terminal)
        └──────┘
```

**Allowed Transitions**:
- Pending → Approved (requires sufficient funds)
- Pending → Rejected (no fund impact)
- Approved → Paid (moves committed → paid)

**Forbidden Transitions** (raise StateError):
- Any transition from Rejected or Paid states
- Approved → Rejected
- Direct Pending → Paid

### Fund Balance Logic

**Validates: Requirements 6.1-6.6, 7.3-7.6, 8.1-8.5**

#### Approval Flow

```python
def approve_request(request_id: int, auth: AuthService):
    with db.transaction():
        # 1. Lock fund row to prevent concurrent modifications
        fund = db.query(Fund).with_for_update().get(request.fund_id)
        
        # 2. Calculate available
        available = fund.allocation_cents - fund.committed_cents - fund.paid_cents
        
        # 3. Check sufficient funds
        if available < request.amount_cents:
            raise InsufficientFundsError(available, request.amount_cents)
        
        # 4. Update fund
        fund.committed_cents += request.amount_cents
        
        # 5. Update request
        request.state = "approved"
        request.approved_by_id = auth.current_staff.id
        request.approved_at = now()
        
        # 6. Commit transaction (releases lock)
        db.commit()
```

**Key Points**:
- `SELECT ... FOR UPDATE` prevents other transactions from reading/modifying the fund
- If two approvals race, one waits for the other's lock to release
- After first approval commits, second approval sees reduced available balance
- If insufficient, second approval fails and rolls back

#### Payment Flow

```python
def record_payment(request_id: int, auth: AuthService):
    with db.transaction():
        fund = db.query(Fund).get(request.fund_id)
        
        # Move from committed to paid (no change to available)
        fund.committed_cents -= request.amount_cents
        fund.paid_cents += request.amount_cents
        
        request.state = "paid"
        request.paid_by_id = auth.current_staff.id
        request.paid_at = now()
        
        db.commit()
```

**Invariant Check** (can be tested):
```python
assert fund.committed_cents + fund.paid_cents + available_cents == fund.allocation_cents
```

### Monetary Arithmetic

**Validates: Requirements 9.1-9.5**

#### Storage
- All amounts stored as `INTEGER` (cents) in SQLite
- Database column: `amount_cents`, `allocation_cents`, etc.

#### Conversion
```python
from decimal import Decimal, ROUND_HALF_UP

def usd_to_cents(amount_usd: str) -> int:
    """Convert "123.45" to 12345"""
    decimal_amount = Decimal(amount_usd)
    if decimal_amount <= 0:
        raise ValueError("Amount must be positive")
    return int(decimal_amount * 100)

def cents_to_usd(amount_cents: int) -> str:
    """Convert 12345 to "123.45" """
    decimal_amount = Decimal(amount_cents) / 100
    return str(decimal_amount.quantize(Decimal("0.01"), ROUND_HALF_UP))
```

#### Calculations
- All arithmetic done using `Decimal` in Python
- Results converted back to cents for storage
- Output formatted as strings with exactly 2 decimal places

## Error Handling

**Validates: Requirements 15.1-15.6**

### Error Types

```python
class MCPError(Exception):
    """Base class for all MCP tool errors"""
    code: str
    message: str

class ValidationError(MCPError):
    code = "validation_error"
    # Invalid input, missing required fields, format errors

class AuthenticationError(MCPError):
    code = "authentication_error"
    # Missing or unknown identity

class AuthorizationError(MCPError):
    code = "authorization_error"
    # Insufficient permissions or cross-nonprofit access

class StateError(MCPError):
    code = "state_error"
    # Invalid state transition

class InsufficientFundsError(MCPError):
    code = "insufficient_funds"
    # Not enough available balance

class NotFoundError(MCPError):
    code = "not_found"
    # Entity doesn't exist or cross-nonprofit access
```

### Error Response Format

```json
{
  "error": {
    "code": "insufficient_funds",
    "message": "Cannot approve request: Fund has $50.00 available but request is for $300.00",
    "details": {
      "fund_id": 1,
      "available_usd": "50.00",
      "requested_usd": "300.00"
    }
  }
}
```

### Atomicity Guarantee

- All state-changing operations wrapped in database transactions
- Failed operations automatically rolled back
- No partial state changes visible to other transactions
- Cross-nonprofit access attempts logged but don't leak data

## Testing Strategy

**Validates: Requirements 16.1-16.9**

### Test Organization

#### test_business_logic.py
- Request state machine transitions (valid and invalid)
- Fund balance calculations
- Monetary arithmetic conversions
- Edge cases: zero balances, exact amount approvals
- Budget invariant verification

#### test_authorization.py
- Role-based permission enforcement for each tool
- Cross-nonprofit access prevention
- Missing identity handling
- Invalid identity handling
- Multi-tenant data isolation

#### test_mcp_integration.py
- End-to-end workflow through MCP protocol
- Tool discovery and schema validation
- Concurrent approval test with threading
- Input validation
- Error response formats

### Concurrent Approval Test

**Validates: Requirement 6.5-6.6**

```python
def test_concurrent_approvals_prevent_overspending():
    # Setup: Fund with $1000, two pending requests for $600 each
    fund = create_fund(allocation_usd="1000.00")
    request1 = create_request(fund_id=fund.id, amount_usd="600.00")
    request2 = create_request(fund_id=fund.id, amount_usd="600.00")
    
    # Execute: Approve both requests concurrently in separate threads
    results = []
    threads = [
        Thread(target=lambda: results.append(approve_request(request1.id))),
        Thread(target=lambda: results.append(approve_request(request2.id)))
    ]
    for t in threads: t.start()
    for t in threads: t.join()
    
    # Verify: Exactly one succeeds, one fails with insufficient funds
    assert sum(1 for r in results if r.success) == 1
    assert sum(1 for r in results if r.error == "insufficient_funds") == 1
    
    # Verify: Fund balance is correct
    fund.refresh()
    assert fund.committed_cents == 60000  # Only one $600 approval
    assert fund.available_cents == 40000  # $1000 - $600
```

### End-to-End MCP Test

```python
def test_complete_workflow_through_mcp():
    # Setup: Start MCP server with case worker identity
    server = start_mcp_server(identity="nonprofit1_caseworker")
    
    # Create request
    response = server.call_tool("create_request", {
        "participant_id": 1,
        "fund_id": 1,
        "amount_usd": "300.00",
        "purpose": "Rent assistance"
    })
    request_id = response["request_id"]
    
    # Switch to program manager, approve
    server.set_identity("nonprofit1_manager")
    response = server.call_tool("approve_request", {"request_id": request_id})
    assert response["state"] == "approved"
    
    # Switch to finance staff, record payment
    server.set_identity("nonprofit1_finance")
    response = server.call_tool("record_payment", {"request_id": request_id})
    assert response["state"] == "paid"
    
    # Verify fund summary
    summary = server.call_tool("get_fund_summary", {"fund_id": 1})
    assert Decimal(summary["paid_usd"]) == Decimal("300.00")
```

## Production Security Considerations

**Note**: This section describes production OAuth integration architecture, which is explicitly out of scope for the implementation but required by the assessment specification.

### OAuth Integration Architecture

For a production HTTP-hosted MCP server, the system would integrate with an existing OAuth 2.0 authorization provider:

#### Authentication Flow

1. **Client Authentication**:
   - MCP client includes Bearer token in HTTP Authorization header
   - Token obtained from OAuth provider via standard OAuth 2.0 flows (Authorization Code, Client Credentials)

2. **Token Validation**:
   - Server validates token with OAuth provider's introspection endpoint
   - Verifies token signature, expiration, and audience claims
   - Caches validated tokens with short TTL to reduce provider calls

3. **Identity Resolution**:
   - Extract user identifier from token claims (e.g., `sub` claim)
   - Query Staff table using OAuth subject ID or email claim
   - Resolve to nonprofit affiliation and role

#### Authorization Architecture

```
┌─────────────┐
│ MCP Client  │
└──────┬──────┘
       │ 1. Request + Bearer Token
       ▼
┌─────────────────────────────────┐
│   HTTP MCP Server (SSE)         │
│  ┌───────────────────────────┐  │
│  │  Auth Middleware          │  │
│  │  - Validate token         │◄─┼── 2. Token validation
│  │  - Extract claims         │  │      (OAuth Provider)
│  │  - Load staff profile     │  │
│  └──────────┬────────────────┘  │
│             │ 3. Authenticated request
│             ▼                    │
│  ┌───────────────────────────┐  │
│  │  AuthService              │  │
│  │  - Check permissions      │  │
│  │  - Enforce multi-tenancy  │  │
│  └──────────┬────────────────┘  │
│             │                    │
│             ▼                    │
│  ┌───────────────────────────┐  │
│  │  Business Logic + DB      │  │
│  └───────────────────────────┘  │
└─────────────────────────────────┘
```

#### Token Claims Mapping

Required claims in OAuth access token:
```json
{
  "sub": "user-uuid-or-email",
  "email": "john@communitybridge.org",
  "scope": "mcp:assistance:read mcp:assistance:write",
  "nonprofit_id": "org-123",
  "role": "program_manager"
}
```

Mapping strategy:
- `sub` or `email` → Staff.identity or Staff.email
- Custom claims (`nonprofit_id`, `role`) → validated against Staff record
- OAuth scopes → additional permission layer (read vs. write)

#### Security Controls

1. **Token Security**:
   - Short-lived access tokens (15-60 minutes)
   - Refresh tokens for long-lived sessions
   - Token revocation support

2. **Multi-Tenancy**:
   - Nonprofit ID in token claims validated against Staff.nonprofit_id
   - Prevents token manipulation attacks
   - Defense-in-depth with database-level nonprofit filtering

3. **Rate Limiting**:
   - Per-token rate limits on approval/payment operations
   - Prevents abuse even with valid credentials

4. **Audit Logging**:
   - Log all state-changing operations with token subject
   - Immutable audit trail for compliance

5. **TLS Requirements**:
   - HTTPS required for all HTTP-based MCP servers
   - Token transmission encrypted in transit

## Open Questions and Assumptions

### Open Questions for Business

1. **Rejected Request Handling**: Can rejected requests be resubmitted with modifications, or must case workers create entirely new requests?
   - **Assumption**: New request required (simpler state machine)

2. **Fund Exhaustion**: What is the user experience when a fund is fully committed? Should the system send notifications or prevent new request submissions?
   - **Assumption**: Allow request creation; approval fails with clear error

3. **Audit Trail**: What level of audit detail is required? Should we track all state transition attempts (including failures)?
   - **Assumption**: Track successful state changes only; failed attempts logged to application logs

4. **Request Purpose**: Are there predefined categories for request purposes (rent, utilities, transportation) or free text?
   - **Assumption**: Free text with length limit

5. **Multi-Fund Requests**: Can a single assistance request be funded by multiple sources?
   - **Assumption**: No, one request = one fund (simplifies atomicity)

6. **Partial Availability**: If a fund has $50 available and request is $300, should system suggest reducing amount?
   - **Assumption**: No, approval simply fails; case worker can create new request

### Technical Assumptions

1. **Concurrency**: Low to moderate concurrent approval load (< 100 simultaneous approvals)
2. **Data Volume**: Thousands of requests per nonprofit, manageable in SQLite
3. **Deployment**: Single-instance stdio MCP server (no distributed concerns)
4. **Locale**: US-based nonprofits, USD only, US date formats
5. **Identity**: Fixed fixture identities sufficient for demonstration; no identity CRUD operations needed

## Implementation Notes

### Technology Stack

- **Language**: Python 3.11+
- **MCP Framework**: FastMCP
- **Database**: SQLite 3.35+ (with foreign key support)
- **ORM**: SQLAlchemy 2.0+
- **Testing**: pytest with pytest-asyncio
- **Dependencies Management**: pip with requirements.txt (pinned versions)

### Project Structure

```
emergency_assistance/
├── __init__.py
├── server.py           # FastMCP server and tool definitions
├── models.py           # SQLAlchemy ORM models
├── database.py         # Database session management
├── auth.py             # AuthService implementation
├── services.py         # Business logic (RequestService, etc.)
├── utils.py            # Monetary conversion utilities
└── seed_data.py        # Reset command and fixture data
```

### Development Workflow

1. Create SQLAlchemy models with proper constraints
2. Implement AuthService with identity resolution
3. Build business logic services with transaction management
4. Define FastMCP tools with schema validation
5. Implement seed data script
6. Write tests (unit → integration → e2e)
7. Create MCP client demonstration script

### Verification Gates

- [ ] All models have proper foreign keys and constraints
- [ ] AuthService correctly resolves fixture identities
- [ ] State transitions follow state machine exactly
- [ ] Fund balance invariant holds after all operations
- [ ] Concurrent approval test passes consistently
- [ ] All tools discoverable via MCP protocol
- [ ] Cross-nonprofit access consistently blocked
- [ ] End-to-end workflow completes successfully

This design provides a complete blueprint for implementing the Emergency Assistance Funding MCP Server according to the requirements specification.
