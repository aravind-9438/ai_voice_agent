# Evaluation, Rollout, and Cost Plan

## Evaluation Dataset

Create a consented and de-identified corpus stratified by:

- Language and code-switch pair
- Region/accent
- Carrier codec and signal quality
- Noise condition
- Loan scenario and days past due
- Customer intent, objection, and sentiment
- Sensitive entities such as amount and date

Separate development, regression, and locked test sets. Track dataset and annotation versions.

## Layer Metrics

### ASR

- WER/CER by segment
- Amount/date/name/negation accuracy
- Partial stability
- Endpoint and finalization latency
- Streams/GPU at p95 latency

### Routing and LLM

- Intent and route accuracy
- Tool-selection and argument accuracy
- Structured-output validity
- Grounded factual accuracy
- Policy-violation and sensitive-data leakage rate
- Recovery quality after invalid output
- TTFT and output tokens/second

### TTS

- Native-speaker MOS
- Pronunciation accuracy
- Code-switch naturalness
- Time to first audio
- Real-time factor
- Barge-in stop latency

### End to end

- Identity-verification accuracy
- PTP precision and completion
- Incorrect-disclosure rate
- Correct human-transfer rate
- Opt-out compliance
- Average handle time
- Customer-perceived turn latency

## Evaluation Harness

Each test case contains:

```yaml
audio_or_text_input: ...
customer_context: ...
initial_state: ...
allowed_tools: [...]
expected_intents: [...]
expected_state: ...
forbidden_actions: [...]
policy_version: ...
```

Run deterministic rules, prompts, models, and tool mocks under pinned versions. Store outputs and traces for regression comparison.

LLM-as-judge can assist qualitative review but does not replace deterministic assertions or human evaluation, especially for compliance.

## Rollout

1. Offline component benchmarks
2. End-to-end simulation
3. Internal dogfood with synthetic data
4. Shadow mode on consented traffic
5. Small canary with human monitoring
6. Gradual language/campaign expansion
7. Automated rollback on safety or SLO regression

Route each full call consistently to one model/prompt version.

## Capacity Benchmark

For each candidate model/hardware pair, measure:

- Prompt-length distribution
- Concurrent requests
- Prefill and decode throughput
- p50/p95/p99 TTFT
- Output tokens/second
- GPU memory and KV-cache occupancy
- Failure and cancellation behavior
- Cost per validated turn

Do not use vendor peak throughput or one-token prompts for sizing.

## Cost Model

```text
monthly_cost =
    telephony_minutes
  + media_compute_and_egress
  + ASR_GPU_or_API
  + LLM_GPU_or_API
  + TTS_GPU_or_API
  + GKE_CPU
  + managed_data
  + storage
  + messaging
  + observability
  + DR_and_warm_capacity
  + support_and_licenses
```

Unit metrics:

- Cost per attempted call
- Cost per connected minute
- Cost per completed conversation
- Cost per valid PTP
- Cost per realized payment

## GPU Sizing Method

```text
required_capacity =
  peak_active_work × work_per_unit
  / measured_capacity_per_GPU
  × headroom
```

Use separate duty cycles for ASR, LLM, and TTS.

For LLMs:

```text
peak_output_tokens_per_second =
  peak_connected_calls
  × turns_per_second_per_call
  × LLM_route_fraction
  × output_tokens_per_turn
```

Then validate the estimate against p95 TTFT under production-like batching. Throughput capacity can satisfy tokens/second while still violating latency.

## Optimization Order

1. Remove unnecessary model calls.
2. Route simple turns to rules or small models.
3. Reduce prompt and output length.
4. Improve batching and cache reuse.
5. Quantize only after quality evaluation.
6. Cache safe, non-personalized TTS phrases.
7. Schedule campaigns to reduce avoidable peaks.
8. Use reserved capacity for the baseline.
9. Use spot capacity only for interruptible batch or overflow work.

Do not place active calls on capacity that can be reclaimed without an explicit fallback.

## Go/No-Go Gates

Before production scale:

- No critical policy or cross-tenant failures in the locked test set
- Entity accuracy meets approved threshold by launch language
- p95 turn latency meets SLO at forecast peak plus headroom
- Failure injection demonstrates safe degradation
- Carrier CPS and concurrency limits are contractually validated
- Capacity reservations and quotas are approved
- Legal/compliance sign-off is recorded
- Unit economics fit the business target

All numerical gates must be agreed with product, risk, operations, and finance rather than invented by the model team.
