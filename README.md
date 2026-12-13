# Emergency Assistance Funding MCP Server

A Model Context Protocol (MCP) server that enables nonprofit organizations to manage emergency assistance requests, track fund balances, and record payments through MCP-compatible AI assistants and clients.

## Overview

This system provides a headless MCP server for nonprofit staff to:
- Submit assistance requests for participants needing emergency funding
- Approve or reject pending requests based on fund availability
- Record payments for approved requests
- Track fund allocation, committed, and paid amounts
- Query requests, participants, and fund balances

The server implements role-based access control for three staff roles (Case Worker, Program Manager, Finance Staff) and enforces multi-tenant data isolation between nonprofit organizations.

## Features

- **Multi-tenant data isolation**: Complete data separation between nonprofit organizations
- **Role-based authorization**: Three staff roles with specific permissions
- **Atomic budget reservations**: Prevents fund overspending with database locking
- **State-based workflow**: Request lifecycle (Pending → Approved/Rejected → Paid)
- **Exact monetary arithmetic**: Cent-precise calculations using integer storage
- **MCP protocol compliance**: JSON-RPC over stdio with tool discovery
- **Persistent storage**: SQLite database with SQLAlchemy ORM
- **Comprehensive testing**: Unit, integration, and end-to-end tests including concurrency

## Requirements

- Python 3.11 or higher
- uv (fast Python package manager - https://github.com/astral-sh/uv)
- SQLite 3.35+ (usually included with Python)

## Installation

1. **Install uv** (if not already installed):
   ```bash
   # On macOS/Linux:
   curl -LsSf https://astral.sh/uv/install.sh | sh
   
   # On Windows:
   powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

2. **Clone or download the repository**:
   ```bash
   cd emergency-assistance-mcp
   ```

3. **Install dependencies** (uv automatically creates and manages the virtual environment):
   ```bash
   uv sync
   ```

4. **Initialize the database with seed data**:
   ```bash
   uv run python -m emergency_assistance.seed_data
   ```

   This creates:
   - Two nonprofit organizations
   - Three staff members per nonprofit (one per role)
   - Five participants per nonprofit
   - 3-4 funds per nonprofit with varied allocations
   - 3-5 sample requests in various states

## Running the Server

The MCP server communicates over stdio using JSON-RPC. You must set the `MCP_USER_IDENTITY` environment variable to authenticate as a specific staff member.

### Start the server as a case worker:
```bash
MCP_USER_IDENTITY=nonprofit1_caseworker uv run python -m emergency_assistance.server
```

### Available fixture identities:
- `nonprofit1_caseworker` - Case Worker at Community Bridge
- `nonprofit1_manager` - Program Manager at Community Bridge
- `nonprofit1_finance` - Finance Staff at Community Bridge
- `nonprofit2_caseworker` - Case Worker at Helping Hands
- `nonprofit2_manager` - Program Manager at Helping Hands
- `nonprofit2_finance` - Finance Staff at Helping Hands

### Connecting with an MCP client:

The server is designed to work with MCP-compatible clients like Claude Desktop or custom MCP clients. Configure your MCP client to connect via stdio and set the `MCP_USER_IDENTITY` environment variable.

Example MCP client configuration (e.g., for Claude Desktop):
```json
{
  "mcpServers": {
    "emergency-assistance": {
      "command": "uv",
      "args": ["run", "python", "-m", "emergency_assistance.server"],
      "env": {
        "MCP_USER_IDENTITY": "nonprofit1_caseworker"
      }
    }
  }
}
```

## Running Tests

### Run all tests:
```bash
uv run pytest
```

### Run specific test modules:
```bash
uv run pytest tests/test_business_logic.py
uv run pytest tests/test_authorization.py
uv run pytest tests/test_mcp_integration.py
```

### Run with verbose output:
```bash
uv run pytest -v
```

### Run with coverage report:
```bash
uv run pytest --cov=emergency_assistance --cov-report=html
```

## Running the Demo

A demonstration script is provided to showcase the complete workflow:

```bash
uv run python -m emergency_assistance.demo_client
```

This demo:
1. Connects to the MCP server
2. Discovers available tools
3. Creates a new assistance request (as case worker)
4. Approves the request (as program manager)
5. Records payment (as finance staff)
6. Displays fund summary and final state

## Available MCP Tools

### Request Management Tools

- **`create_request`** - Create a new assistance request (Case Worker only)
  - `participant_id`: Integer ID of participant
  - `fund_id`: Integer ID of funding source
  - `amount_usd`: Amount as decimal string (e.g., "150.00")
  - `purpose`: Description of assistance need

- **`approve_request`** - Approve a pending request (Program Manager only)
  - `request_id`: Integer ID of request to approve

- **`reject_request`** - Reject a pending request (Program Manager only)
  - `request_id`: Integer ID of request to reject

- **`record_payment`** - Record payment for approved request (Finance Staff only)
  - `request_id`: Integer ID of request to pay

### Query Tools

- **`get_request`** - Get details for a specific request
  - `request_id`: Integer ID of request

- **`list_requests`** - List requests with optional filters
  - `state` (optional): Filter by state (pending, approved, rejected, paid)
  - `participant_id` (optional): Filter by participant
  - `fund_id` (optional): Filter by fund

- **`get_participant`** - Get participant details
  - `participant_id`: Integer ID of participant

- **`list_participants`** - List all participants for authenticated nonprofit

- **`get_fund`** - Get fund details including balances
  - `fund_id`: Integer ID of fund

- **`list_funds`** - List all funds for authenticated nonprofit

- **`get_fund_summary`** - Get aggregated fund statistics
  - `fund_id`: Integer ID of fund

## Architecture

### Components

```
MCP Client (AI Assistant)
        ↓
FastMCP Server (stdio transport)
        ↓
MCP Tool Layer
        ↓
Business Logic Layer
  - AuthService (permissions)
  - RequestService (state machine)
        ↓
Data Access Layer (SQLAlchemy)
        ↓
SQLite Database
```

### Key Design Decisions

- **FastMCP Framework**: Uses FastMCP for rapid MCP server development
- **SQLite + SQLAlchemy**: ACID-compliant persistence with ORM
- **Integer Cents Storage**: Exact monetary arithmetic
- **Environment-Based Identity**: Simulates trusted authentication via `MCP_USER_IDENTITY`
- **Row-Level Locking**: `SELECT FOR UPDATE` prevents race conditions on fund balances

### Request State Machine

```
Pending → Approved → Paid
   ↓
Rejected (terminal)
```

**Allowed transitions:**
- Pending → Approved (requires sufficient funds)
- Pending → Rejected (no fund impact)
- Approved → Paid (moves committed → paid)

**Forbidden transitions** (raise StateError):
- Any transition from Rejected or Paid states
- Approved → Rejected
- Direct Pending → Paid

### Fund Balance Calculations

- **Allocation**: Total fund amount (immutable)
- **Committed**: Sum of approved but unpaid requests
- **Paid**: Sum of paid requests
- **Available**: Allocation - Committed - Paid

**Invariant**: `committed + paid + available = allocation`

## Role Permissions

| Operation | Case Worker | Program Manager | Finance Staff |
|-----------|-------------|-----------------|---------------|
| create_request | ✅ | ❌ | ❌ |
| approve_request | ❌ | ✅ | ❌ |
| reject_request | ❌ | ✅ | ❌ |
| record_payment | ❌ | ❌ | ✅ |
| Query tools | ✅ | ✅ | ✅ |

## Database Reset

To reset the database and reload seed data:

```bash
uv run python -m emergency_assistance.seed_data
```

This command:
- Drops all existing tables
- Recreates the schema
- Loads fresh seed data with consistent fixture data

**Warning**: This deletes all existing data. Only use in development/testing.

## Error Handling

The server returns structured error responses with specific error codes:

- **`validation_error`**: Invalid input or missing required fields
- **`authentication_error`**: Missing or unknown identity
- **`authorization_error`**: Insufficient permissions or cross-nonprofit access
- **`state_error`**: Invalid state transition
- **`insufficient_funds`**: Not enough available balance
- **`not_found`**: Entity doesn't exist

Example error response:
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

## Development

### Project Structure

```
emergency_assistance/
├── __init__.py
├── server.py           # FastMCP server and tool definitions
├── models.py           # SQLAlchemy ORM models
├── database.py         # Database session management
├── auth.py             # AuthService implementation
├── services.py         # Business logic services
├── utils.py            # Monetary conversion utilities
├── seed_data.py        # Reset command and fixture data
└── demo_client.py      # MCP client demonstration script

tests/
├── test_business_logic.py      # State machine and fund balance tests
├── test_authorization.py       # Permission and access control tests
└── test_mcp_integration.py     # End-to-end and concurrency tests
```

### Adding New Tools

1. Define the tool function in `server.py` using `@mcp.tool()` decorator
2. Add authorization check using `auth.require_role()`
3. Implement business logic in appropriate service class
4. Add error handling for validation and business rules
5. Write tests covering success and error cases

### Running Linting

```bash
uv run flake8 emergency_assistance tests
```

### Running Type Checking

```bash
uv run mypy emergency_assistance
```

## Testing Strategy

### Business Logic Tests (`test_business_logic.py`)
- Request state machine transitions
- Fund balance calculations
- Monetary arithmetic conversions
- Edge cases: zero balances, exact amount approvals
- Budget invariant verification

### Authorization Tests (`test_authorization.py`)
- Role-based permission enforcement
- Cross-nonprofit access prevention
- Missing/invalid identity handling
- Multi-tenant data isolation

### MCP Integration Tests (`test_mcp_integration.py`)
- End-to-end workflow through MCP protocol
- Tool discovery and schema validation
- Concurrent approval test with threading
- Input validation
- Error response formats

### Concurrent Approval Test

The system includes a critical test that verifies atomic budget reservation under race conditions:

```python
def test_concurrent_approvals_prevent_overspending():
    # Setup: Fund with $1000, two pending requests for $600 each
    # Execute: Approve both requests concurrently in separate threads
    # Verify: Exactly one succeeds, one fails with insufficient funds
    # Verify: Fund balance is correct (only one $600 approval)
```

This test ensures that `SELECT FOR UPDATE` row-level locking prevents overspending when multiple approvals compete for the same fund.

## Production Considerations

**Note**: This implementation is designed for demonstration and testing. For production use, consider:

### Security
- Implement OAuth 2.0 authentication with token validation
- Use HTTPS for HTTP-based MCP servers
- Add rate limiting on approval/payment operations
- Implement comprehensive audit logging

### Scalability
- Migrate from SQLite to PostgreSQL or MySQL for production workloads
- Add database connection pooling
- Implement caching for read-heavy operations
- Consider read replicas for query tools

### Monitoring
- Add structured logging with log levels
- Implement metrics collection (request counts, error rates, latency)
- Set up alerting for critical errors
- Monitor database performance and lock contention

### Data Management
- Implement database migrations with Alembic
- Add backup and recovery procedures
- Implement soft deletes for audit trail preservation
- Add data retention policies

## Troubleshooting

### Server won't start
- Verify Python version: `python --version` (should be 3.11+)
- Check dependencies installed: `pip list`
- Verify virtual environment is activated
- Check database file permissions

### Authentication errors
- Verify `MCP_USER_IDENTITY` environment variable is set
- Check identity matches seed data fixtures
- Run database reset if seed data is corrupted

### Tests failing
- Reset database: `uv run python -m emergency_assistance.seed_data`
- Clear pytest cache: `uv run pytest --cache-clear`
- Check for database file locks: Close any other connections

### Concurrent approval test flaky
- Ensure database is using WAL mode (default in SQLite 3.7+)
- Check for other processes locking the database
- Increase thread sleep time if running on slow hardware

## License

This project is provided as-is for evaluation purposes.

## Support

For questions or issues with this implementation, please refer to the design and requirements documents in the `.kiro/specs/emergency-assistance-mcp/` directory.
