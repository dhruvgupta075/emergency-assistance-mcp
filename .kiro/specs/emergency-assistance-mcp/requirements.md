# Requirements Document

## Introduction

### Purpose
This document specifies the requirements for an Emergency Assistance Funding MCP (Model Context Protocol) Server for nonprofit organizations. The system enables case workers, program managers, and finance staff to manage emergency assistance requests and track fund allocation through MCP-compatible AI assistants and clients.

### Background
Community Bridge, a nonprofit organization, helps participants with essential expenses such as rent, utilities, and transportation. The organization receives grant funding with fixed allocations per fund and needs to track committed, paid, and available amounts. Currently, assistance requests and payments are tracked in spreadsheets. This system will provide a headless MCP server accessible through AI assistants and other MCP clients.

### Scope
This specification covers:
- Multi-tenant emergency assistance request management
- Role-based access control for three staff roles
- Fund allocation tracking with atomic budget reservations
- State-based request workflow (Pending → Approved/Rejected → Paid)
- MCP server interface over stdio transport
- Persistent local storage with SQLite
- Synthetic seed data for testing and demonstration

### Out of Scope
- Frontend/UI development
- Real banking or payment provider integration
- Production OAuth implementation or identity infrastructure
- Remote hosting or cloud deployment
- Custom AI agents or hosted language model integration
- MCP resources and prompts
- Participant intake and grant applications
- Partial payments, cancellations, refunds, or external payment failures

## Glossary

- **Participant**: An individual receiving emergency assistance from a nonprofit organization
- **Fund**: A grant-funded allocation with a fixed budget available to a nonprofit
- **Request**: An assistance request submitted by a case worker for a participant, specifying amount, purpose, and funding source
- **Case Worker**: Staff role authorized to submit assistance requests
- **Program Manager**: Staff role authorized to approve or reject pending requests
- **Finance Staff**: Staff role authorized to record payments against approved requests
- **Nonprofit**: An organization using the system; each nonprofit has isolated data and staff
- **MCP**: Model Context Protocol - a standard for integrating context and tools with AI assistants
- **Committed Amount**: Funds reserved by approved but unpaid requests
- **Paid Amount**: Funds disbursed through completed payments
- **Available Amount**: Funds remaining for new approvals (allocation - committed - paid)

## Requirements

### Requirement 1: Multi-Tenant Data Isolation

**User Story**: As a nonprofit staff member, I need assurance that my organization's data is completely isolated from other nonprofits so that confidential participant and funding information remains private.

#### Acceptance Criteria

1.1 THE system SHALL store data for multiple nonprofit organizations in a shared database

1.2 THE system SHALL associate each participant, fund, request, and staff member with exactly one nonprofit organization

1.3 WHEN a staff member performs any operation, THE system SHALL restrict data access to records belonging to their nonprofit organization only

1.4 IF a staff member attempts to access a record belonging to a different nonprofit, THEN THE system SHALL reject the operation with an authorization error

1.5 THE system SHALL prevent cross-nonprofit data leakage through query results, error messages, or tool responses

### Requirement 2: Identity and Authentication

**User Story**: As a system operator, I need to configure trusted staff identities for testing and demonstration so that the system can simulate authenticated users without implementing full OAuth infrastructure.

#### Acceptance Criteria

2.1 THE system SHALL accept a staff identity through an environment variable at server startup

2.2 THE system SHALL resolve the provided identity to a staff member record containing nonprofit affiliation and role

2.3 IF the environment variable is missing or contains an unknown identity, THEN THE system SHALL reject all operations with an authentication error

2.4 THE system SHALL NOT allow tool arguments or prompts to override or escalate the authenticated identity

2.5 THE system SHALL use the authenticated identity for all authorization decisions

### Requirement 3: Role-Based Authorization

**User Story**: As a nonprofit administrator, I need staff permissions limited by their role so that only authorized personnel can perform sensitive operations like approvals and payments.

#### Acceptance Criteria

3.1 THE system SHALL support three staff roles: Case Worker, Program Manager, and Finance Staff

3.2 THE system SHALL allow all staff roles to read requests, participants, funds, and summaries within their nonprofit

3.3 THE system SHALL allow only Case Workers to create new assistance requests

3.4 THE system SHALL allow only Program Managers to approve or reject pending requests

3.5 THE system SHALL allow only Finance Staff to record payments against approved requests

3.6 IF a staff member attempts an operation outside their role permissions, THEN THE system SHALL reject the operation with an authorization error

### Requirement 4: Request Lifecycle Management

**User Story**: As a case worker, I need to submit assistance requests for participants so that they can receive emergency funding for essential expenses.

#### Acceptance Criteria

4.1 WHEN a case worker creates a request, THE system SHALL record the participant, purpose, amount, and funding source

4.2 WHEN a request is created, THE system SHALL set its initial state to Pending

4.3 THE system SHALL require positive amounts expressed in US dollars with cent-level precision

4.4 THE system SHALL prevent editing requests after submission

4.5 THE system SHALL generate a unique identifier for each request

4.6 THE system SHALL record the timestamp of request creation

### Requirement 5: Request Approval Workflow

**User Story**: As a program manager, I need to approve or reject pending requests so that I can authorize emergency assistance based on participant need and fund availability.

#### Acceptance Criteria

5.1 WHEN a program manager approves a pending request, THE system SHALL transition the request state from Pending to Approved

5.2 WHEN a program manager rejects a pending request, THE system SHALL transition the request state from Pending to Rejected

5.3 IF a request is not in Pending state, THEN THE system SHALL reject approval or rejection attempts with a state validation error

5.4 THE system SHALL record the approving or rejecting staff member and timestamp for audit purposes

5.5 THE system SHALL allow only the state transitions: Pending → Approved, Pending → Rejected, and Approved → Paid

### Requirement 6: Atomic Budget Reservation

**User Story**: As a program manager, I need the system to prevent overspending funds so that approved requests never exceed available budget.

#### Acceptance Criteria

6.1 WHEN a request is approved, THE system SHALL atomically check available funding and reserve the full request amount

6.2 IF available funding is insufficient for the requested amount, THEN THE system SHALL reject the approval and leave the request in Pending state

6.3 WHEN a request is approved, THE system SHALL add the request amount to the fund's committed amount

6.4 WHEN a request is approved, THE system SHALL reduce the fund's available amount by the request amount

6.5 THE system SHALL use database transactions with row-level locking to prevent concurrent approvals from exceeding fund allocation

6.6 IF two approvals compete for the same fund simultaneously, THEN THE system SHALL approve one and reject the other based on available budget after the first approval

### Requirement 7: Payment Recording

**User Story**: As a finance staff member, I need to record payments for approved requests so that disbursed amounts are tracked and fund balances are accurate.

#### Acceptance Criteria

7.1 WHEN finance staff records a payment, THE system SHALL transition the request from Approved to Paid

7.2 IF a request is not in Approved state, THEN THE system SHALL reject payment recording with a state validation error

7.3 WHEN a payment is recorded, THE system SHALL move the request amount from committed to paid

7.4 WHEN a payment is recorded, THE system SHALL reduce the fund's committed amount by the request amount

7.5 WHEN a payment is recorded, THE system SHALL increase the fund's paid amount by the request amount

7.6 THE system SHALL NOT reduce available funding a second time during payment recording

7.7 THE system SHALL allow payment to succeed exactly once per approved request

7.8 THE system SHALL record the paying staff member and payment timestamp

### Requirement 8: Fund Balance Calculations

**User Story**: As a staff member, I need to view accurate fund balances so that I understand how much money is allocated, committed, and available.

#### Acceptance Criteria

8.1 THE system SHALL calculate available amount as: allocation - committed - paid

8.2 THE system SHALL maintain committed amount as the sum of all approved but unpaid request amounts for a fund

8.3 THE system SHALL maintain paid amount as the sum of all paid request amounts for a fund

8.4 THE system SHALL ensure the invariant: committed + paid + available = allocation at all times

8.5 WHEN rejecting a pending request, THE system SHALL NOT modify fund balances

### Requirement 9: Exact Monetary Arithmetic

**User Story**: As a finance staff member, I need monetary calculations to be exact to the cent so that fund balances and request amounts are always accurate.

#### Acceptance Criteria

9.1 THE system SHALL store all monetary amounts as integer cents in the database

9.2 THE system SHALL use Python's `decimal.Decimal` type for all monetary calculations

9.3 THE system SHALL accept monetary input in decimal string format (e.g., "123.45") and convert to cents

9.4 THE system SHALL return monetary output in decimal string format with exactly two decimal places

9.5 THE system SHALL reject negative or zero amounts for requests and fund allocations

### Requirement 10: MCP Tool Interface - Request Management

**User Story**: As an MCP client, I need discoverable tools for managing requests so that AI assistants can help staff create, approve, and track assistance requests.

#### Acceptance Criteria

10.1 THE system SHALL expose an MCP tool named `create_request` that accepts participant_id, fund_id, amount_usd, and purpose

10.2 THE system SHALL expose an MCP tool named `approve_request` that accepts request_id

10.3 THE system SHALL expose an MCP tool named `reject_request` that accepts request_id

10.4 THE system SHALL expose an MCP tool named `record_payment` that accepts request_id

10.5 THE system SHALL expose an MCP tool named `get_request` that accepts request_id and returns full request details

10.6 THE system SHALL expose an MCP tool named `list_requests` that accepts optional filters (state, participant_id, fund_id) and returns matching requests

10.7 THE system SHALL validate all tool inputs against defined schemas before processing

10.8 THE system SHALL return structured JSON responses with consistent error formats

### Requirement 11: MCP Tool Interface - Lookups and Summaries

**User Story**: As an MCP client, I need tools to look up participants and funds so that AI assistants can help staff find information and understand fund availability.

#### Acceptance Criteria

11.1 THE system SHALL expose an MCP tool named `get_participant` that accepts participant_id and returns participant details

11.2 THE system SHALL expose an MCP tool named `list_participants` that returns all participants for the authenticated nonprofit

11.3 THE system SHALL expose an MCP tool named `get_fund` that accepts fund_id and returns fund details including allocation, committed, paid, and available amounts

11.4 THE system SHALL expose an MCP tool named `list_funds` that returns all funds for the authenticated nonprofit

11.5 THE system SHALL expose an MCP tool named `get_fund_summary` that accepts fund_id and returns aggregated statistics including request counts by state

### Requirement 12: Persistent Storage

**User Story**: As a system operator, I need data to persist across server restarts so that requests and fund balances are not lost.

#### Acceptance Criteria

12.1 THE system SHALL use SQLite for persistent local storage

12.2 THE system SHALL use SQLAlchemy ORM for database access and transaction management

12.3 THE system SHALL create the database file in a configurable location

12.4 THE system SHALL initialize database schema automatically on first startup if the database does not exist

12.5 THE system SHALL maintain referential integrity through foreign key constraints

### Requirement 13: Seed Data and Reset

**User Story**: As a system operator, I need reproducible test data so that I can demonstrate the system and run tests in a consistent environment.

#### Acceptance Criteria

13.1 THE system SHALL provide a setup/reset command separate from normal server startup

13.2 WHEN the reset command is executed, THE system SHALL clear all existing data and recreate the database schema

13.3 WHEN the reset command is executed, THE system SHALL create two nonprofit organizations

13.4 WHEN the reset command is executed, THE system SHALL create three staff members per nonprofit (one for each role) with known fixture identities

13.5 WHEN the reset command is executed, THE system SHALL create 5 participants per nonprofit

13.6 WHEN the reset command is executed, THE system SHALL create 3-4 funds per nonprofit with varied allocations and balances

13.7 WHEN the reset command is executed, THE system SHALL create 3-5 existing requests per nonprofit in various states

### Requirement 14: MCP Protocol Compliance

**User Story**: As an MCP client developer, I need the server to comply with MCP protocol standards so that any compliant client can connect and use the tools.

#### Acceptance Criteria

14.1 THE system SHALL communicate using JSON-RPC over stdio transport

14.2 THE system SHALL implement the MCP server protocol using FastMCP or the official Python MCP SDK

14.3 THE system SHALL support tool discovery through the MCP protocol

14.4 THE system SHALL provide tool descriptions and input schemas that enable AI assistants to use tools correctly

14.5 THE system SHALL log application messages separately from MCP protocol output

### Requirement 15: Error Handling and Validation

**User Story**: As a staff member, I need clear error messages when operations fail so that I understand what went wrong and how to fix it.

#### Acceptance Criteria

15.1 IF a tool receives invalid input, THEN THE system SHALL return a validation error with details about the invalid fields

15.2 IF an operation fails due to insufficient permissions, THEN THE system SHALL return an authorization error indicating the required role

15.3 IF an operation fails due to insufficient funding, THEN THE system SHALL return a business logic error with the available amount

15.4 IF an operation fails due to invalid state transition, THEN THE system SHALL return a state error with current and attempted states

15.5 THE system SHALL ensure failed operations leave business state unchanged (atomicity)

15.6 THE system SHALL NOT expose internal implementation details or stack traces in error messages

### Requirement 16: Testing and Verification

**User Story**: As a developer, I need comprehensive automated tests so that I can verify the system behaves correctly and regressions are caught early.

#### Acceptance Criteria

16.1 THE system SHALL include automated tests covering request state transitions

16.2 THE system SHALL include automated tests covering fund balance calculations

16.3 THE system SHALL include automated tests for insufficient funding scenarios

16.4 THE system SHALL include automated tests for repeated approval and payment attempts

16.5 THE system SHALL include automated tests for role-based permission enforcement

16.6 THE system SHALL include automated tests for cross-nonprofit access prevention

16.7 THE system SHALL include automated tests for missing or invalid authentication

16.8 THE system SHALL include at least one end-to-end test that exercises the complete workflow through MCP protocol

16.9 THE system SHALL include a concurrent approval test that verifies atomic budget reservation under race conditions
