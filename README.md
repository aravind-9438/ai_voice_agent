# AI Voice Agent for Loan Collections

Architecture proposal for a multilingual outbound voice agent on Google Cloud, designed for a stated upper bound of **100 million call attempts per month** and **150,000 concurrent calls**.

> This repository is an engineering design submission, not a production implementation. Capacity, latency, model quality, regulatory requirements, and provider limits are hypotheses to validate through benchmarking, load tests, and legal review.

## Executive Summary

This proposal designs a safe, multilingual outbound loan-collections voice platform for India on Google Cloud. It supports a planning envelope of 100 million monthly dial attempts and a 150,000 connected-call stress ceiling, while keeping the real-time audio path separate from durable asynchronous processing. A deterministic conversation orchestrator—not the LLM—controls customer verification, policy enforcement, financial-data access, and every side effect. Model, carrier, capacity, and regulatory assumptions are explicitly treated as items to validate before production.

## Requirement Traceability

| Requirement | Design response | Evidence |
|---|---|---|
| 100M outbound attempts/month | Campaign pacing, carrier routing, and separate attempt/connected-call metrics | [Requirements and capacity model](docs/01-requirements-capacity.md) |
| 150,000 connected-call stress ceiling | Multi-zone media plane, admission control, warm capacity, and carrier CPS validation | [GCP platform and data architecture](docs/04-gcp-platform-data.md) |
| <800 ms p95 first-audio response | Direct ASR/LLM/TTS streaming; endpointing measured separately | [Real-time AI pipeline](docs/02-realtime-ai-pipeline.md) |
| Multilingual, code-switched conversations | Language-balanced evaluation set and benchmark-driven ASR/LLM/TTS selection | [Evaluation, rollout, and cost plan](docs/06-evaluation-cost.md) |
| Safe financial conversations | Identity gate, allowlisted tools, schema validation, idempotency, and human escalation | [Conversation policy and tool execution](docs/03-conversation-tools.md) |
| Privacy, security, and compliance | PII minimization, least privilege, audit trails, payment isolation, and legal review | [Reliability, security, and compliance](docs/05-reliability-security.md) |

## Problem

The platform calls customers about EMI reminders and overdue loans, verifies identity, explains dues, handles objections, records Promise-to-Pay (PTP) commitments, sends payment links, and transfers calls to human agents when policy or confidence requires it.

The hard parts are not just speech generation:

- Indian-language and code-switched speech in noisy mobile calls
- Natural turn-taking, endpoint detection, and barge-in
- Deterministic handling of balances, payments, and collection policy
- Low-latency inference under bursty load
- Auditability, privacy, and safe human escalation
- Separating carrier failures from platform reliability

## Requirements and Assumptions

| Area | Design target | Interpretation |
|---|---:|---|
| Call attempts | 100M/month | Includes answered and unanswered attempts |
| Peak concurrency | 150,000 | Stress-test ceiling; expected operating concurrency is lower |
| Response latency | <800 ms p95 | Detected end-of-turn to first audio; endpointing is measured separately |
| Availability | 99.99% control plane; 99.9% initial media/AI target | Excludes carrier/customer reachability |
| Languages | Indian multilingual | Hindi, Telugu, Tamil, Kannada, Marathi, Bengali, English; code-switching expected |
| Delivery model | Outbound SIP | Multiple carriers with health- and policy-aware routing |

Planning assumes a **35% answer rate**, **three-minute average connected duration**, and a **10-hour daily calling window**. This produces approximately 5,833 average connected calls during the window. The 150,000-call requirement is therefore treated as a stress-test ceiling, about 25.7× the expected average.

At the stress ceiling, three-minute calls require roughly 833 new connected calls/second. At a 35% answer rate, that means about 2,381 dial attempts/second distributed across many carrier trunks with explicit pacing.

### Capacity validation required before production

The 150,000-call figure is a design envelope, not a declared deployment capacity. The production plan must benchmark and record the following values before approving scale:

| Item to measure | Used to determine |
|---|---|
| Stable connected calls per media pod/node | Media-pod count, zone distribution, and network capacity |
| Contracted carrier CPS and concurrent-call limits | Campaign pacing and required trunk/provider count |
| ASR and TTS streams per GPU at p95 latency | Speech GPU pool size and warm reserve |
| LLM requests/tokens per GPU at p95 TTFT | LLM pool size, model-routing policy, and headroom |
| Redis memory/session and operations limits | Session shard count and failover capacity |

The calculation method and all editable planning inputs are centralized in [Baseline assumptions](docs/08-baseline-assumptions.md).

## Proposed Architecture

```text
Campaign/CRM
    │
    ▼
Dialer ──► SIP Providers ──► PSTN/Customer
                               │
                               ▼
                    LiveKit SIP + Media Plane
                               │ bidirectional audio
                               ▼
                    Conversation Orchestrator
                 ┌─────────────┼─────────────┐
                 ▼             ▼             ▼
            Streaming ASR   Model Router   Streaming TTS
                               │
                               ▼
                         LLM Gateway
                               │
                    Policy + Tool Execution
                 ┌─────────────┼─────────────┐
                 ▼             ▼             ▼
               CRM/Loan     PTP/Payment    SMS/Transfer

Hot session state: Redis
Transactional data: AlloyDB
Conversation/event data: Bigtable/Cloud Storage
Analytics: BigQuery
Asynchronous events: Pub/Sub
```

### Critical-path rule

Audio frames, ASR partials, LLM tokens, and TTS chunks use direct streaming connections. Pub/Sub is used for durable lifecycle events, analytics, audit, and asynchronous integrations; it is not inserted into the real-time audio loop.

## AI Engineering Design

### 1. Turn-taking and speech recognition

The media layer normalizes carrier audio, applies jitter handling and optional noise suppression, and streams audio to ASR. Voice Activity Detection (VAD) and endpointing decide when an utterance is stable enough to act on.

The ASR choice is benchmark-driven rather than fixed in advance. Candidate self-hosted and managed models are evaluated on:

- Word/character error rate by language
- Code-switched and accented speech
- Financial entity accuracy: amounts, dates, names, and negation
- First-partial and finalization latency
- Robustness to packet loss, background noise, and barge-in
- Streams per GPU at the required latency percentile

### 2. Conversation orchestrator

The orchestrator—not the LLM—owns the call:

- Session lifecycle and conversation state
- Barge-in cancellation across ASR, LLM, and TTS
- Prompt assembly and structured memory
- Tool authorization and execution
- Timeouts, retries, idempotency, and fallbacks
- Policy enforcement and human transfer

Redis holds short-lived session state; durable outcomes are written to systems of record. A deterministic state machine constrains allowed transitions such as:

```text
GREETING → VERIFY_IDENTITY → EXPLAIN_DUE → HANDLE_RESPONSE
         → CREATE_PTP | SEND_LINK | TRANSFER | END
```

### 3. LLM and decision layer

The LLM is stateless and returns a schema-constrained action:

```json
{
  "intent": "PROMISE_TO_PAY",
  "action": "create_ptp",
  "arguments": {
    "date": "2026-07-28"
  },
  "spoken_response": "Thank you. I will confirm that payment date."
}
```

The platform validates this output before any side effect or speech:

- Is the action allowed in the current state?
- Has the customer been verified?
- Are arguments valid and grounded in tool results?
- Does the request comply with tenant and collection policy?
- Is an idempotency key present for state-changing operations?
- Does the response contain unsupported financial claims or sensitive data?

Small classifiers or rules handle routing, language, simple confirmations, abuse, and mandatory transfers. A larger conversational model is invoked only when reasoning is needed. Indic-language and code-switch quality are first-class selection gates; many otherwise capable open models do not officially support every required language. Model names and GPU counts remain benchmark results, not architecture constants.

### Example: policy-constrained call flow

```text
1. GREETING: State the approved introduction and recording notice.
2. VERIFY_IDENTITY: Confirm the required identity attributes.
   └─ Verification fails or is uncertain → END or TRANSFER; disclose no loan details.
3. EXPLAIN_DUE: Call get_due_amount() and speak only validated returned values.
4. HANDLE_RESPONSE: Classify the customer response and apply policy.
   ├─ Customer gives a valid payment date → create_ptp() with an idempotency key.
   ├─ Customer asks for a payment option → send_payment_link().
   └─ Dispute, distress, vulnerability, legal issue, or explicit request → transfer_to_agent().
5. CONFIRM_AND_END: Read back the validated outcome, persist the audit event, and end the call.
```

### 4. Grounded tools

The model never reads databases or invents financial values. It can request allowlisted tools such as:

```text
verify_identity()
get_due_amount()
get_payment_status()
create_ptp()
send_payment_link()
transfer_to_agent()
end_call()
```

Balances and payment status come from authoritative APIs. Payment, PTP, SMS, and transfer operations use idempotency and auditable business rules.

### 5. Streaming TTS

Validated text is segmented at safe phrase boundaries and synthesized incrementally. The TTS layer supports:

- Indian-language and code-mixed pronunciation
- Configured brand voices rather than employee impersonation
- Pronunciation dictionaries for financial terms and names
- Barge-in cancellation and audio-buffer flushing
- Caching only for versioned, non-personalized phrases

## Latency Budget

The `<800 ms p95` target is measured from detected end-of-turn to first audible response. Endpointing delay is reported separately because it directly affects perceived latency; an initial honest target including endpointing is approximately **1.0–1.3 seconds p95**. Tool-dependent turns have a separate SLO because CRM or payment lookups can take longer.

| Stage | Initial p95 budget |
|---|---:|
| Endpointing after speech | 200–500 ms, measured separately |
| Final/committed ASR update | 80–180 ms |
| Orchestrator + prompt assembly | 10–20 ms |
| LLM time to first usable tokens | 120–250 ms |
| TTS time to first audio | 80–150 ms |
| Network + playback buffer | 40–80 ms |

These values are design budgets, not measured results. Meeting them depends on warm model capacity, bounded queues, prefix/KV-cache reuse where applicable, and admission control. The pipeline must be profiled end to end; adding individual best-case component percentiles is not a valid end-to-end p95 estimate.

## GCP Deployment

- **Primary region:** `asia-south1` (Mumbai)
- **DR region:** `asia-south2` (Delhi), with service-by-service availability validation
- **Data residency:** regulated customer data remains in India
- **Voice plane:** dedicated multi-zone GKE cluster and node pools
- **AI plane:** separate GKE GPU cluster with workload-specific pools
- **Application plane:** orchestrator and business services on CPU pools
- **Managed data:** Memorystore, AlloyDB, Bigtable, Cloud Storage, BigQuery
- **Messaging:** Pub/Sub by default; Managed Kafka only if Kafka-specific retention or processing requirements are demonstrated

GPU types are selected by measured price/performance and regional capacity. As of this design review, accelerator availability is zone-specific in Mumbai; reservations, quotas, and a fallback region are required. The architecture does not assume A100 availability in `asia-south1`.

## Data Ownership

| Workload | Proposed store | Reason |
|---|---|---|
| Active session and recent turns | Memorystore/Redis | Low-latency, TTL-bound state |
| Customer, loan, PTP metadata | AlloyDB | Transactions and constraints |
| High-volume utterance timeline | Bigtable, if access tests justify it | Keyed sequential history |
| Recordings and transcript artifacts | Cloud Storage | Object storage and lifecycle rules |
| Analytics and evaluation | BigQuery | OLAP and offline analysis |
| Policies and model artifacts | Versioned Cloud Storage/registry | Reproducibility and controlled promotion |

Redis is not the system of record. State-changing consumers use transactional outbox/inbox patterns or equivalent idempotent integration.

## Reliability and Degradation

- Multi-zone replicas and topology spread for critical services
- Carrier routing across at least two validated SIP providers
- Admission control before overload reaches GPU queues
- Warm capacity because GPU scale-up and model loading are slow
- Graceful degradation: cached safe phrase, smaller model, human transfer, or controlled call termination
- No blind retries for payments, PTP creation, transfer, or call termination
- Existing media sessions are not assumed to migrate transparently after a pod or region failure
- Regional failover accepts that in-flight calls may drop; new calls are routed to the healthy region

## Safety, Privacy, and Compliance

- Identity verification before disclosing loan details
- Deterministic calling-hour, frequency, opt-out, and escalation policies
- PII minimization and masking in prompts, logs, traces, and analytics
- No card number, CVV, PIN, or OTP exposure to the model or recordings
- Workload Identity, least-privilege IAM, private networking, and service-to-service authentication
- Versioned prompts, models, policies, tools, and audit records per call
- Human review and legal validation of current RBI, privacy, recording-consent, and collection requirements

The design does not claim compliance by architecture alone.

## Evaluation Plan

An AI voice system is accepted on task outcomes, not model benchmarks alone.

| Layer | Metrics |
|---|---|
| ASR | WER/CER by language, entity accuracy, finalization latency |
| Turn taking | False interruption rate, endpoint delay, barge-in stop latency |
| LLM | Intent accuracy, tool accuracy, schema validity, hallucination and policy-violation rate |
| TTS | MOS, pronunciation accuracy, first-audio latency, underrun rate |
| End to end | Verification success, PTP precision, transfer accuracy, containment, AHT |
| Platform | p50/p95/p99 latency, queue depth, availability, error budget, cost per connected minute |

Validation sequence:

1. Build a consented, de-identified, language-balanced evaluation set.
2. Establish a deterministic scripted baseline.
3. Benchmark ASR, LLM, and TTS candidates independently.
4. Run end-to-end conversation simulations and adversarial safety tests.
5. Load-test direct streaming and asynchronous paths separately.
6. Pilot with human review before increasing traffic.
7. Promote model or prompt versions only after offline gates and a canary.

## Key Decisions and Trade-offs

| Decision | Choice | Reason |
|---|---|---|
| Control vs. generation | Deterministic orchestrator + bounded LLM | Auditability and safe side effects |
| Real-time transport | Direct gRPC/WebRTC streams | Kafka/Pub/Sub would add latency |
| Event backbone | Pub/Sub initially | GCP-native operations; revisit if Kafka semantics are required |
| Workflow engine | Temporal for durable business workflows, not audio frames | Timers and recovery without placing media in a workflow engine |
| Model strategy | Benchmark-driven routing | Avoid paying 70B-model cost for every turn |
| Data strategy | Polyglot persistence | Match storage to access pattern |
| DR | India-first, service-by-service validation | Data residency and lower operational risk |

## Baseline Planning Assumptions

These assumptions make the proposal internally consistent and provide a baseline for interviews and benchmarking:

| Area | Assumption |
|---|---|
| Monthly volume | 100M outbound dial attempts, not 100M answered calls |
| Answer rate | 35% planning average |
| Call duration | 3-minute average; 5-minute p95 |
| Calling window | 10 hours/day, 30 days/month, restricted further by policy |
| Peak load | 150k connected calls is a stress ceiling; campaigns are paced under normal operation |
| Retry policy | Maximum 3 attempts per account per campaign, subject to consent, opt-out, and collection policy |
| Launch languages | Hindi, English, and Telugu; Tamil, Kannada, Marathi, and Bengali follow after quality gates |
| Code switching | Hindi-English and Telugu-English required at launch |
| Data residency | Regulated customer data, recordings, and primary backups remain in India |
| Payments | Provider-hosted payment links; the voice platform does not capture card data, PINs, CVV, or OTPs |
| Recovery | New-call control plane RTO 5 minutes; business-data RPO near zero; in-flight regional calls may be lost |
| Telephony | Airtel IQ primary, Exotel secondary, Gupshup overflow; final CPS limits require provider validation |
| Human approval | Required for failed verification, disputes, vulnerability/distress, policy exceptions, explicit requests, and low-confidence sensitive actions |

## Detailed Design

- [Requirements and capacity model](docs/01-requirements-capacity.md)
- [Real-time AI pipeline](docs/02-realtime-ai-pipeline.md)
- [Conversation policy and tool execution](docs/03-conversation-tools.md)
- [GCP platform and data architecture](docs/04-gcp-platform-data.md)
- [Reliability, security, and compliance](docs/05-reliability-security.md)
- [Evaluation, rollout, and cost plan](docs/06-evaluation-cost.md)
- [Latency analysis (HTML)](docs/latency-analysis.html)
- [Cost analysis (HTML)](docs/cost-analysis.html)
- [Baseline assumptions](docs/08-baseline-assumptions.md)
- [References](docs/07-references.md)

