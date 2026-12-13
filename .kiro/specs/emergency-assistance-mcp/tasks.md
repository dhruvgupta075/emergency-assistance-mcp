# Implementation Plan

## Overview

This implementation plan breaks down the Emergency Assistance Funding MCP Server into 15 major tasks organized into 9 dependency waves. The plan is designed for a 3-hour implementation constraint, prioritizing core functionality and critical tests.

The implementation follows a bottom-up approach: infrastructure → data layer → business logic → API layer → testing → documentation.

## Tasks

### 1. Project Setup and Infrastructure

_Requirements: 12.1, 12.2, 14.2_

- [x] 1.1 Initialize Python project structure with emergency_assistance package
- [x] 1.2 Create requirements.txt with pinned dependencies (FastMCP, SQLAlchemy, pytest)
- [x] 1.3 Set up .gitignore for Python, SQLite databases, and virtual environments
- [x] 1.4 Create README.md with setup, run, and test instructions

### 2. Database Models and Schema

_Requirements: 1.1, 1.2, 4.1-4.6, 8.1-8.4, 9.1, 12.3-12.5_

- [x] 2.1 Implement SQLAlchemy Base and engine configuration in database.py
- [ ] 2.2 Create Nonprofit model with id, name, created_at fields
- [ ] 2.3 Create Staff model with identity, role enum, and nonprofit foreign key
- [ ] 2.4 Create Participant model with nonprofit foreign key
- [ ] 2.5 Create Fund model with allocation_cents, committed_cents, paid_cents fields
- [ ] 2.6 Create Request model with state enum, amount_cents, audit fields (created_by, approved_by, paid_by)
- [ ] 2.7 Add database constraints (foreign keys, check constraints for positive amounts)
- [ ] 2.8 Add indexes on nonprofit_id columns and unique constraint on Staff.identity
- [ ] 2.9 Implement database initialization function that creates tables on first run

### 3. Monetary Utilities

_Requirements: 9.1-9.5_

- [x] 3.1 Implement usd_to_cents() conversion function with Decimal validation
- [x] 3.2 Implement cents_to_usd() conversion function with proper formatting
- [x] 3.3 Add validation for positive amounts and proper decimal places
- [x] 3.4 Write unit tests for monetary conversions and edge cases

### 4. Authentication Service

_Requirements: 2.1-2.5_

- [ ] 4.1 Implement AuthService class in auth.py
- [ ] 4.2 Add _resolve_identity() method to read MCP_USER_IDENTITY environment variable
- [ ] 4.3 Add staff lookup by identity with proper error handling for missing/unknown identities
- [ ] 4.4 Implement get_current_staff() method returning Staff object
- [ ] 4.5 Add authentication error handling for missing environment variable
- [ ] 4.6 Write unit tests for identity resolution with valid/invalid identities

### 5. Authorization Service

_Requirements: 1.3-1.5, 3.1-3.6_

- [ ] 5.1 Add require_role() method to AuthService with allowed roles parameter
- [ ] 5.2 Implement check_nonprofit_access() method for entity validation
- [ ] 5.3 Add filter_by_nonprofit() method for query filtering
- [ ] 5.4 Create authorization error classes with proper error codes
- [ ] 5.5 Write unit tests for role checking and cross-nonprofit access prevention

### 6. Request Business Logic

_Requirements: 4.1-4.6, 5.1-5.5, 6.1-6.6, 7.1-7.8, 8.1-8.5_

- [ ] 6.1 Create RequestService class in services.py
- [ ] 6.2 Implement create_request() with validation and initial Pending state
- [ ] 6.3 Implement approve_request() with SELECT FOR UPDATE locking
- [ ] 6.4 Add fund availability check in approve_request()
- [ ] 6.5 Implement fund balance updates (committed_cents increment) in approve_request()
- [ ] 6.6 Implement reject_request() with state validation (no fund changes)
- [ ] 6.7 Implement record_payment() with committed → paid fund balance transfer
- [ ] 6.8 Add state transition validation for all operations
- [ ] 6.9 Implement audit trail updates (created_by, approved_by, paid_by timestamps)
- [ ] 6.10 Write unit tests for state machine transitions

### 7. Query Services

_Requirements: 10.5, 10.6, 11.1-11.5_

- [ ] 7.1 Implement get_request() with nonprofit access check
- [ ] 7.2 Implement list_requests() with optional state, participant_id, fund_id filters
- [ ] 7.3 Implement get_participant() with nonprofit access check
- [ ] 7.4 Implement list_participants() scoped to current nonprofit
- [ ] 7.5 Implement get_fund() with balance calculation (available_cents)
- [ ] 7.6 Implement list_funds() scoped to current nonprofit
- [ ] 7.7 Implement get_fund_summary() with request count aggregation by state
- [ ] 7.8 Write unit tests for query filtering and nonprofit scoping

### 8. MCP Tool Definitions

_Requirements: 10.1-10.8, 11.1-11.5, 14.1-14.5, 15.1-15.6_

- [ ] 8.1 Set up FastMCP server in server.py with stdio transport
- [ ] 8.2 Define create_request tool with input schema and case worker authorization
- [ ] 8.3 Define approve_request tool with input schema and program manager authorization
- [ ] 8.4 Define reject_request tool with input schema and program manager authorization
- [ ] 8.5 Define record_payment tool with input schema and finance staff authorization
- [ ] 8.6 Define get_request tool with input schema (all roles)
- [ ] 8.7 Define list_requests tool with optional filter parameters (all roles)
- [ ] 8.8 Define get_participant tool with input schema (all roles)
- [ ] 8.9 Define list_participants tool (all roles)
- [ ] 8.10 Define get_fund tool with input schema (all roles)
- [ ] 8.11 Define list_funds tool (all roles)
- [ ] 8.12 Define get_fund_summary tool with input schema (all roles)
- [ ] 8.13 Add error handling and formatting for all tools
- [ ] 8.14 Implement structured error responses with error codes

### 9. Seed Data and Reset Command

_Requirements: 13.1-13.7_

- [ ] 9.1 Create seed_data.py with reset_database() function
- [ ] 9.2 Implement database clearing and schema recreation
- [ ] 9.3 Create two nonprofit organizations (e.g., "Community Bridge", "Helping Hands")
- [ ] 9.4 Create three staff members per nonprofit with fixture identities (nonprofit1_caseworker, nonprofit1_manager, nonprofit1_finance, nonprofit2_caseworker, etc.)
- [ ] 9.5 Create 5 participants per nonprofit with realistic data
- [ ] 9.6 Create 3-4 funds per nonprofit with varied allocations (some with low balances)
- [ ] 9.7 Create 3-5 existing requests per nonprofit in various states (pending, approved, paid, rejected)
- [ ] 9.8 Add CLI command to run reset independently (python -m emergency_assistance.seed_data)
- [ ] 9.9 Test reset command for idempotency and data consistency

### 10. Error Handling

_Requirements: 15.1-15.6_

- [ ] 10.1 Define error hierarchy (ValidationError, AuthenticationError, AuthorizationError, StateError, InsufficientFundsError, NotFoundError)
- [ ] 10.2 Implement structured error response format with code, message, details
- [ ] 10.3 Add input validation with detailed field-level error messages
- [ ] 10.4 Implement transaction rollback on errors to ensure atomicity
- [ ] 10.5 Add error logging without exposing sensitive details in responses
- [ ] 10.6 Write unit tests for each error type and rollback behavior

### 11. Business Logic Tests

_Requirements: 16.1-16.3_

- [ ] 11.1 Create test_business_logic.py with pytest fixtures
- [ ] 11.2 Test valid state transitions (Pending→Approved, Pending→Rejected, Approved→Paid)
- [ ] 11.3 Test invalid state transitions (Approved→Rejected, Paid→Approved, etc.)
- [ ] 11.4 Test fund balance calculations after approval
- [ ] 11.5 Test fund balance calculations after payment
- [ ] 11.6 Test fund balance invariant (committed + paid + available = allocation)
- [ ] 11.7 Test insufficient funding scenario (approval fails, request stays Pending)
- [ ] 11.8 Test monetary conversion edge cases (cents rounding, decimal precision)
- [ ] 11.9 Test rejection leaves fund balances unchanged

### 12. Authorization Tests

_Requirements: 16.5-16.7_

- [ ] 12.1 Create test_authorization.py with multi-user fixtures
- [ ] 12.2 Test case worker can create requests but not approve/reject/pay
- [ ] 12.3 Test program manager can approve/reject but not create/pay
- [ ] 12.4 Test finance staff can pay but not create/approve/reject
- [ ] 12.5 Test all roles can read requests, participants, funds
- [ ] 12.6 Test cross-nonprofit request access is blocked
- [ ] 12.7 Test cross-nonprofit participant access is blocked
- [ ] 12.8 Test cross-nonprofit fund access is blocked
- [ ] 12.9 Test missing MCP_USER_IDENTITY environment variable fails
- [ ] 12.10 Test unknown identity in environment variable fails

### 13. MCP Integration Tests

_Requirements: 16.4, 16.8, 16.9_

- [ ] 13.1 Create test_mcp_integration.py with MCP client test harness
- [ ] 13.2 Test tool discovery returns all 12 tools with descriptions
- [ ] 13.3 Test end-to-end workflow: create→approve→pay→get_fund_summary
- [ ] 13.4 Test repeated approval attempt on same request (idempotency/state check)
- [ ] 13.5 Test repeated payment attempt on same request (idempotency/state check)
- [ ] 13.6 Test concurrent approval race condition with threading
- [ ] 13.7 Verify exactly one concurrent approval succeeds, others fail with insufficient funds
- [ ] 13.8 Test input validation errors return proper error format
- [ ] 13.9 Test authorization errors include required role in message

### 14. MCP Client Demonstration

_Requirements: Assessment deliverable_

- [ ] 14.1 Create demo_client.py script that connects to MCP server via stdio
- [ ] 14.2 Implement tool discovery and display available tools
- [ ] 14.3 Demonstrate create_request as case worker
- [ ] 14.4 Switch to program manager identity and approve request
- [ ] 14.5 Switch to finance staff identity and record payment
- [ ] 14.6 Retrieve and display final fund summary
- [ ] 14.7 Add clear console output showing each step
- [ ] 14.8 Document how to run demo with different identities

### 15. Documentation and Verification

_Requirements: Assessment deliverables_

- [ ] 15.1 Update README.md with complete setup instructions
- [ ] 15.2 Document all required environment variables
- [ ] 15.3 Add run commands for server, tests, demo, reset
- [ ] 15.4 Create TESTING.md with requirement-to-test traceability matrix
- [ ] 15.5 Document concurrent approval verification approach
- [ ] 15.6 Add AI_WORKFLOW.md with three examples (requirements, implementation, debugging)
- [ ] 15.7 Document known limitations and future work
- [ ] 15.8 Record actual time spent on each phase

## Task Dependency Graph

```json
{
  "waves": [
    {
      "id": 0,
      "tasks": ["1.1", "1.2", "1.3", "1.4"]
    },
    {
      "id": 1,
      "tasks": ["2.1", "2.2", "2.3", "2.4", "2.5", "2.6", "2.7", "2.8", "2.9", "3.1", "3.2", "3.3", "3.4"]
    },
    {
      "id": 2,
      "tasks": ["4.1", "4.2", "4.3", "4.4", "4.5", "4.6", "5.1", "5.2", "5.3", "5.4", "5.5"]
    },
    {
      "id": 3,
      "tasks": ["6.1", "6.2", "6.3", "6.4", "6.5", "6.6", "6.7", "6.8", "6.9", "6.10", "7.1", "7.2", "7.3", "7.4", "7.5", "7.6", "7.7", "7.8"]
    },
    {
      "id": 4,
      "tasks": ["8.1", "8.2", "8.3", "8.4", "8.5", "8.6", "8.7", "8.8", "8.9", "8.10", "8.11", "8.12", "8.13", "8.14"]
    },
    {
      "id": 5,
      "tasks": ["9.1", "9.2", "9.3", "9.4", "9.5", "9.6", "9.7", "9.8", "9.9", "10.1", "10.2", "10.3", "10.4", "10.5", "10.6"]
    },
    {
      "id": 6,
      "tasks": ["11.1", "11.2", "11.3", "11.4", "11.5", "11.6", "11.7", "11.8", "11.9", "12.1", "12.2", "12.3", "12.4", "12.5", "12.6", "12.7", "12.8", "12.9", "12.10", "13.1", "13.2", "13.3", "13.4", "13.5", "13.6", "13.7", "13.8", "13.9"]
    },
    {
      "id": 7,
      "tasks": ["14.1", "14.2", "14.3", "14.4", "14.5", "14.6", "14.7", "14.8"]
    },
    {
      "id": 8,
      "tasks": ["15.1", "15.2", "15.3", "15.4", "15.5", "15.6", "15.7", "15.8"]
    }
  ]
}
```

## Notes

### Checkpoint 1: Foundation Complete
- Project structure initialized
- Database models implemented with constraints
- Monetary utilities working with tests passing
- **Verification**: Can create database, run monetary conversion tests

### Checkpoint 2: Core Services Implemented
- AuthService resolves identities and checks permissions
- RequestService handles state transitions and fund calculations
- Query services return properly filtered data
- **Verification**: Business logic unit tests passing

### Checkpoint 3: MCP Interface Live
- All 12 MCP tools defined and discoverable
- Error handling returns structured responses
- Seed data command creates consistent fixtures
- **Verification**: Can start MCP server, discover tools, call basic operations

### Checkpoint 4: Testing Complete
- All business logic tests passing
- All authorization tests passing
- MCP integration tests passing including concurrent approval test
- **Verification**: pytest shows 100% pass rate, concurrent test consistently passes

### Checkpoint 5: Deliverables Ready
- Demo client script works end-to-end
- Documentation complete with traceability matrix
- AI workflow examples documented
- **Verification**: Can run complete demo, all documentation readable

## Verification Criteria

### Functional Verification
- ✅ All 12 MCP tools discoverable and callable
- ✅ Request state machine enforces allowed transitions
- ✅ Fund balance invariant holds after all operations
- ✅ Cross-nonprofit access consistently blocked
- ✅ Role-based permissions enforced for all tools
- ✅ Concurrent approvals prevent overspending

### Technical Verification
- ✅ Database transactions rollback on errors
- ✅ Monetary amounts exact to the cent
- ✅ MCP protocol compliance (stdio, JSON-RPC)
- ✅ No internal errors leak to MCP responses
- ✅ Seed data creates consistent test environment

### Testing Verification
- ✅ All requirement IDs traced to tests
- ✅ Concurrent approval test passes reliably (10+ runs)
- ✅ End-to-end MCP test completes full workflow
- ✅ Authorization tests cover all permission combinations
- ✅ Error scenarios tested and documented

## Notes for Implementation

### Critical Implementation Details

1. **Database Transactions**: Always wrap state-changing operations in `with db.transaction():`
2. **Row Locking**: Use `.with_for_update()` on fund queries during approval
3. **Monetary Conversion**: Convert at API boundary, never store/calculate with floats
4. **Authorization**: Call `auth.require_role()` and `auth.check_nonprofit_access()` before every operation
5. **Error Handling**: Catch business exceptions and format as MCP error responses

### Time Allocation Recommendation (3-hour constraint)

- **Phase 1 (45 min)**: Tasks 1-3 (setup, models, utils)
- **Phase 2 (60 min)**: Tasks 4-7 (auth, business logic, queries)
- **Phase 3 (45 min)**: Tasks 8-9 (MCP tools, seed data)
- **Phase 4 (30 min)**: Tasks 11-13 (critical tests including concurrent)
- **Buffer**: Tasks 10, 14-15 (error handling, demo, docs) - prioritize if time allows

### AI Agent Delegation Strategy

If delegating to an AI coding agent:

1. **Context Provision**: Share requirements.md, design.md, and specific task section
2. **Incremental Review**: Review and test after each wave of dependency graph
3. **Critical Review Points**:
   - After Wave 1: Verify models match design exactly
   - After Wave 3: Verify state machine logic is correct
   - After Wave 4: Test MCP tools manually
   - After Wave 6: Run full test suite
4. **Verification**: Don't accept "looks good" - run tests and verify behaviors match requirements

### Known Risks

- **Concurrency Test**: May be flaky without proper isolation - verify multiple runs
- **FastMCP Learning Curve**: Limited examples - may need to reference official docs
- **Time Constraint**: 3 hours is tight - prioritize core functionality over polish
- **SQLite Locking**: Ensure WAL mode enabled for better concurrent performance

## Success Criteria

The implementation is complete when:

1. All checkpoints verified
2. All tests in test_business_logic.py, test_authorization.py, test_mcp_integration.py pass
3. Concurrent approval test passes 10 consecutive times
4. Demo script completes end-to-end workflow successfully
5. Documentation traces every requirement to implementation and test
6. README provides clear instructions for setup, test, and demo
