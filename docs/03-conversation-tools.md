# Conversation Policy and Tool Execution

## Responsibility Boundary

The model interprets language and proposes an action. Deterministic software decides whether that action is valid and executes it.

```text
User Utterance
      │
      ▼
Prompt Builder
      │
      ▼
Schema-Constrained Model
      │
      ▼
Action Validator
      │
      ├── deny/repair/transfer
      │
      ▼
Policy Engine
      │
      ▼
Idempotent Tool Executor
      │
      ▼
Response Validator
      │
      ▼
TTS
```

## State Machine

Illustrative states:

```text
CREATED
  → GREETING
  → VERIFY_IDENTITY
  → EXPLAIN_DUE
  → HANDLE_RESPONSE
      → CREATE_PTP
      → CHECK_PAYMENT
      → SEND_PAYMENT_LINK
      → TRANSFER
  → SUMMARY
  → ENDED
```

Transitions have explicit preconditions, allowed tools, timeouts, and terminal outcomes.

## Session Model

```json
{
  "call_id": "CALL-123",
  "tenant_id": "BANK-A",
  "customer_ref": "tokenized-reference",
  "loan_ref": "tokenized-reference",
  "language": "te-IN",
  "state": "HANDLE_RESPONSE",
  "verified": true,
  "recent_turns": [],
  "facts": {
    "due_amount_source": "loan-api",
    "due_amount_version": "etag-or-timestamp"
  },
  "pending_action": null,
  "prompt_version": "collection-v17",
  "model_version": "candidate-a"
}
```

Redis stores the active copy with a TTL. Durable outcomes and audit records are persisted before the session is deleted.

## Prompt Construction

The prompt builder selects only information needed for the current state:

1. Versioned system behavior
2. Applicable tenant and collection policy
3. Current state and allowed actions
4. Minimal verified customer context
5. Structured memory
6. Relevant tool results with provenance
7. Recent turns
8. Current utterance

Retrieved documents and user speech are untrusted data, not instructions.

## Tool Contract

Each tool has a versioned schema, authorization rule, timeout, retry policy, and idempotency behavior.

```json
{
  "name": "create_ptp",
  "version": "v1",
  "input": {
    "loan_ref": "string",
    "promise_date": "date",
    "idempotency_key": "string"
  },
  "preconditions": [
    "identity_verified",
    "date_within_policy"
  ]
}
```

### Example tools

- `verify_identity`
- `get_due_amount`
- `get_payment_status`
- `create_ptp`
- `send_payment_link`
- `request_human_transfer`
- `record_opt_out`
- `end_call`

There is no generic SQL, HTTP, or arbitrary-function tool.

## Business Rules

The policy engine owns:

- Disclosure allowed only after identity verification
- Calling hours and contact-frequency limits
- Permitted PTP dates and negotiation boundaries
- Required disclosures
- Opt-out behavior
- Human-transfer conditions
- Tenant-specific policy

Policy evaluation records the policy version and allow/deny reason.

## Idempotency and Transactions

For state-changing tools:

```text
idempotency_key = tenant + call + action + logical_attempt
```

The receiving system atomically stores the key with the business update and returns the previous result for duplicates.

Use a transactional outbox when a database update must emit an event:

```text
AlloyDB transaction
  ├── business row
  └── outbox row
          │
          ▼
    outbox publisher
          │
          ▼
       Pub/Sub
```

## Retries

| Operation | Retry approach |
|---|---|
| Read-only lookup | Bounded retry with jitter |
| SMS/link delivery | Retry with provider idempotency |
| PTP creation | Retry only with durable idempotency |
| Payment initiation | Provider-specific idempotency and reconciliation |
| Human transfer | Reconcile transfer state before retry |
| End call | Treat repeated command as idempotent |

## Temporal

Temporal is useful for durable workflows such as:

- Campaign scheduling
- Follow-up after a PTP date
- Delayed retries
- Provider reconciliation
- Human-review tasks

The 20 ms media path and token/audio streaming stay outside Temporal. A workflow engine should not add persistence latency to every frame or model token.

## Human Escalation

Transfer when:

- Identity cannot be verified
- The customer requests a human
- Confidence is insufficient for a sensitive action
- Policy requires manual approval
- Abuse, distress, vulnerability, dispute, or legal issue is detected
- A critical system dependency is unavailable

Transfer context includes a concise verified summary, not an unrestricted prompt transcript.

## Audit Record

For each decision, record:

- Call, tenant, and correlation IDs
- State before and after
- Model, prompt, and policy versions
- Proposed action and validation result
- Tool request/result references
- Idempotency key
- Spoken text and actual playback boundary
- Human-transfer or fallback reason

Sensitive fields are tokenized or masked according to policy.
