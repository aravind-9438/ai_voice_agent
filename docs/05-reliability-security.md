# Reliability, Security, and Compliance

## Reliability Model

### Failure containment

- Separate voice, AI, and application resource pools
- Multiple carrier routes
- Multi-zone critical services
- Bulkheads for tenants and campaigns
- Admission control before queues exceed latency SLOs
- Circuit breakers with deterministic fallbacks

### Degradation order

1. Route to another healthy replica.
2. Use a smaller validated model where appropriate.
3. Use a deterministic safe response.
4. Transfer to a human.
5. End the call safely and schedule follow-up.

The system never fabricates a balance, payment state, or policy decision to preserve availability.

### Retry rules

- Retry read-only and idempotent operations with bounded exponential backoff and jitter.
- Do not configure unconditional service-mesh retries for state-changing calls.
- Use idempotency keys and reconciliation for PTP, payment, SMS, and transfer.
- Move asynchronous poison messages to a governed dead-letter path.

### Provisional recovery objectives

These objectives require business approval and failure testing:

| Capability | RTO | RPO | Expected behavior |
|---|---:|---:|---|
| New-call control plane | 5 minutes | <1 minute | Route new campaigns/calls to healthy region |
| Active media session | No transparent regional recovery | Current call may be lost | Record failure and schedule policy-safe retry |
| Session cache | <1 minute in-zone | Seconds | Rebuild from durable checkpoint where possible |
| PTP/payment metadata | 15 minutes | Near zero | Promote transactional replica and reconcile outbox |
| Conversation artifacts | 1 hour | <15 minutes | Restore/replay from replicated object/event data |
| Analytics | 24 hours | 24 hours | Recompute from durable source events |

Regional capacity must be pre-provisioned or reserved; an empty DR region cannot meet these RTOs during a widespread capacity event.

## Security Architecture

```text
Public endpoint
  │
  ▼
Cloud Armor + Load Balancer/Gateway
  │
  ▼
Authenticated application service
  │
  ▼
Authorized workload identity + policy enforcement
  │
  ▼
Private managed service or allowlisted external provider
```

Controls:

- Workload Identity Federation for GKE
- Dedicated service accounts and least-privilege IAM
- TLS 1.3 where available; TLS 1.2 minimum for approved integrations
- Istio mTLS for compatible in-mesh application traffic
- Secret Manager and Cloud KMS
- Private networking and controlled egress
- Signed images, provenance, vulnerability scanning, and Binary Authorization
- Default-deny network policy and service authorization

Managed databases and Redis may use TLS plus provider-specific IAM/authentication rather than client-certificate mTLS.

## Kubernetes Baseline

```yaml
securityContext:
  runAsNonRoot: true
  seccompProfile:
    type: RuntimeDefault
containers:
  - name: app
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop: ["ALL"]
```

Exceptions for media or GPU workloads are narrowly scoped, documented, and monitored.

## AI Security

- Treat user speech and retrieved documents as untrusted data.
- Keep system instructions separate from data.
- Allowlist tools and validate every argument.
- Recheck identity, tenant, and purpose inside each tool.
- Prevent model egress except through approved gateways.
- Scan and sign model artifacts.
- Log prompt/model/policy versions without leaking sensitive prompt content.
- Test prompt injection, cross-tenant extraction, tool abuse, and data exfiltration.

The LLM is not an authorization or compliance boundary.

## Data Protection

- Minimize fields sent to models.
- Tokenize customer and loan identifiers.
- Mask PII before logs, traces, and analytics.
- Never use PII as a metric label.
- Encrypt at rest and in transit.
- Apply retention by data class.
- Support legal holds and deletion workflows.
- Keep production recordings out of general development access.

### Payment scope

Prefer provider-hosted payment links and tokenized flows. Do not expose card numbers, CVV, PINs, or OTPs to the AI pipeline.

If payment DTMF is required, use a PCI-scoped provider with DTMF suppression so digits and tones are excluded from recordings and AI services.

## Collection and Recording Policy

Deterministic services enforce:

- Permitted calling hours
- Contact-frequency caps
- Do-not-call and opt-out requests
- Recording notice and consent
- Identity verification before disclosure
- Mandatory language-specific disclosures
- Human escalation for disputes, distress, vulnerability, or legal issues

Current RBI directions, Indian privacy law, telecom rules, lender policy, and customer contracts require legal review. The architecture does not itself establish compliance.

## Data Residency

Primary regulated data remains in approved Indian regions by default.

The proposed Singapore DR option is conditional. For each data class, decide:

- Whether cross-border replication is permitted
- Whether fields must be excluded or tokenized
- Which keys and audit data can replicate
- Required RTO/RPO

An India-only DR strategy is preferred when service availability permits.

## Audit

Immutable audit records include:

- Authenticated actor/workload
- Tenant and purpose
- State transition
- Policy decision and version
- Model and prompt version
- Tool request and outcome
- Idempotency key
- Human override or transfer reason

Export records to append-only storage with retention controls and separation of duties.

## Incident Response

Prepare playbooks for:

- Carrier abuse or traffic spike
- Cross-tenant access attempt
- Prompt/tool injection
- Secret or key compromise
- Model artifact compromise
- Recording exposure
- Kafka/Pub/Sub replay error
- Regional outage

Each playbook defines detection, containment, evidence preservation, customer/regulatory notification, recovery, and post-incident validation.
