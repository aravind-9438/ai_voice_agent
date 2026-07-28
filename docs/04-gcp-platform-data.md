# GCP Platform and Data Architecture

## Regional Strategy

- Primary: `asia-south1` (Mumbai)
- Preferred DR: `asia-south2` (Delhi), after service-by-service validation
- Alternative DR: `asia-southeast1` (Singapore), only if legal and data-residency policy permit it

GPU availability and quota are zone-specific. Reservations and an account-level capacity plan are prerequisites for the target scale.

## Deployment Boundaries

```text
Global Edge
  └── Cloud Load Balancing + Cloud Armor

Voice GKE Cluster
  ├── LiveKit server/SIP
  ├── Dialer and carrier routing
  └── Media workers

AI GKE Cluster
  ├── ASR pools
  ├── LLM pools
  └── TTS pools

Application GKE Cluster
  ├── Conversation orchestrator
  ├── Policy and tool services
  └── Workflow/event workers

Managed Services
  ├── Memorystore
  ├── AlloyDB
  ├── Bigtable
  ├── Pub/Sub
  ├── Cloud Storage
  └── BigQuery
```

Start with the fewest clusters that provide a real failure or resource boundary. More clusters increase cross-cluster latency, networking, deployment, and observability complexity.

## Networking

- Shared VPC with environment and service-project boundaries
- Private GKE nodes where compatible with media requirements
- Private connectivity to managed data services
- Explicit SIP signaling and RTP ingress/egress design
- Cloud NAT or controlled egress proxy for approved external APIs
- Default-deny Kubernetes network policy
- Workload-to-workload authorization in addition to mTLS

Istio is suitable for application RPC traffic after latency testing. Do not automatically proxy high-volume RTP through a service-mesh sidecar.

## Node Pools

| Pool | Workload | Scaling signal |
|---|---|---|
| System | DNS, ingress/gateway, telemetry | CPU/memory |
| Media | SIP and RTP workers | Active calls, packet processing |
| Orchestrator | Call state and streaming coordination | Active sessions, queue latency |
| Business | CRM/loan/PTP adapters | RPS, latency |
| ASR GPU | Streaming decoder | Active speech streams, decoder lag |
| LLM GPU | Inference engine | Queued tokens, TTFT, KV-cache pressure |
| TTS GPU | Synthesis | Active synthesis, first-audio latency |

Use taints, tolerations, topology spread, PriorityClasses, PodDisruptionBudgets, and warm capacity. Reactive autoscaling cannot hide multi-minute GPU provisioning and model load times.

## Messaging Decision

Use Pub/Sub initially for domain events:

- Fully managed GCP operations
- Independent subscriptions
- Dead-letter topics
- Ordering keys where required
- Dataflow and BigQuery integration

Use direct streaming for the audio/AI critical path.

Adopt Managed Service for Apache Kafka only if requirements demonstrate a need for Kafka client compatibility, offset semantics, long broker retention, or Kafka-native stream processing. Running Kafka on GKE is not the default.

## Data Stores

### Memorystore/Redis

- Active session state
- Recent turns and structured memory
- Rate limits and presence
- Short-lived read caches

Separate no-eviction session capacity from evictable caches. Redis is not the durable source of truth.

### AlloyDB

- Customer and loan references
- PTP and payment metadata
- Campaign definitions
- Idempotency and outbox records

Use constraints and transactions for business correctness.

### Bigtable

Candidate for high-volume, call-keyed utterance timelines when load tests justify it. Row keys use a hash/salt prefix to avoid hotspots.

Bigtable is not mandatory merely because the monthly call target is large. Validate read patterns, row size, write throughput, retention, and cost against Cloud Storage plus BigQuery alternatives.

### Cloud Storage

- Audio recordings
- Transcript artifacts
- Model and prompt artifacts
- Evaluation datasets
- Immutable audit exports

Use lifecycle rules, retention locks where required, and object metadata that avoids raw PII.

### BigQuery

- Aggregated call outcomes
- Model and prompt evaluation
- Cost and latency analysis
- Offline feature generation

BigQuery is never on the conversational critical path.

## Event Envelope

```json
{
  "event_id": "uuid",
  "event_type": "ptp.created",
  "schema_version": 1,
  "occurred_at": "timestamp",
  "correlation_id": "call-id",
  "causation_id": "event-id",
  "tenant_id": "tenant-id",
  "producer": "ptp-service",
  "payload": {}
}
```

Use Protobuf or Avro schemas with compatibility checks. Avoid emitting every ASR partial as a durable event.

## Multi-Region Behavior

- Campaign creation and new-call routing can fail over.
- Session and business state replicate according to RPO.
- In-flight media sessions are allowed to fail; transparent migration is not assumed.
- Event consumers are idempotent across replay/failover.
- Failover is regularly exercised, not only documented.

Every service is assessed for regional availability, data replication, RTO/RPO, and legal constraints.
