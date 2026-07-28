# Requirements and Capacity Model

## Scope

The platform schedules outbound loan-collection calls, conducts a policy-constrained multilingual conversation, records outcomes, and transfers calls to a human when needed.

This design distinguishes:

- **Attempted call:** a dial request sent to a carrier
- **Connected call:** a customer answers and media is established
- **Completed call:** the platform records a terminal outcome
- **Successful collection outcome:** a verified payment, PTP, or other business-defined result

These are different denominators. Reporting a single “call success rate” hides carrier, customer, AI, and business failure modes.

## Required Inputs

The following values must be supplied before final capacity or cost sizing:

| Variable | Meaning |
|---|---|
| `A` | Monthly call attempts |
| `r_answer` | Answer/connect rate |
| `d_p50`, `d_p95` | Connected call duration |
| `W` | Calling-window seconds per month |
| `P` | Peak-to-average start-rate multiplier |
| `t_turns` | Average customer turns per connected call |
| `r_llm` | Fraction of turns routed to the primary LLM |
| `tok_in`, `tok_out` | Input/output tokens per LLM turn |

## Basic Calculations

```text
connected_calls = A × r_answer
average_start_rate = connected_calls / W
connected_concurrency ≈ start_rate × average_duration_seconds
peak_concurrency ≈ average_start_rate × P × peak_duration_factor
```

For a queueing model, use the full arrival and duration distributions rather than only averages.

### Illustrative scenario

Assumptions—not facts:

| Input | Example |
|---|---:|
| Attempts | 100M/month |
| Answer rate | 35% |
| Calling window | 10 hours/day × 30 days |
| Average connected duration | 180 seconds |

```text
connected calls/month = 35M
average connected starts during window ≈ 32.4/second
average connected concurrency during window ≈ 5,833
```

At the same three-minute duration, 150,000 connected calls imply about 833 connected starts/second. At a 35% answer rate, this requires approximately 2,381 dial attempts/second. This can be a valid peak envelope, but it is about 25.7× the illustrative calling-window average and requires many paced carrier trunks.

## Capacity Domains

Do not size every component from total call concurrency.

| Component | Relevant demand |
|---|---|
| SIP/media | All connected calls |
| ASR | Calls currently receiving speech |
| LLM | Turns currently reasoning/generating |
| TTS | Calls currently synthesizing speech |
| Redis | All active sessions plus cached data |
| Business APIs | Tool calls per second |
| Pub/Sub | Durable events per second and bytes per second |

Speech duty cycle, silence, tool-only turns, and small-model routing substantially reduce GPU-active concurrency, but the reduction must be measured.

## Illustrative LLM Sizing

The following example demonstrates the method; it is not a production commitment.

Assume at the 150,000-call stress envelope:

| Input | Hypothesis |
|---|---:|
| Average AI turns per active call | 1 every 15 seconds |
| Turns routed to primary LLM | 20% |
| Mean generated tokens | 35 |
| Measured deployment throughput | 1,500 output tokens/second |
| Capacity headroom | 30% |

```text
all AI turns/second = 150,000 / 15 = 10,000
primary-model requests/second = 10,000 × 0.20 = 2,000
required output throughput = 2,000 × 35 = 70,000 tokens/second
inference deployments = 70,000 / 1,500 × 1.30 ≈ 61
```

This result is valid only if the measured deployment also meets the TTFT SLO at that batching level. Input-token prefill, context length, cancellation, quantization, tensor-parallel configuration, and GPU type can change the result substantially.

Apply the same method to ASR and TTS:

```text
ASR GPUs = peak simultaneous speech streams / measured streams per GPU × headroom
TTS GPUs = peak simultaneous synthesis streams / measured streams per GPU × headroom
```

Do not size ASR from all connected calls unless every caller is speaking simultaneously.

## Service-Level Indicators

### Telephony

- Dial requests/second
- Carrier acceptance rate
- Answer rate
- Post-answer media establishment rate
- RTP packet loss and jitter
- Transfer success rate

### AI

- Endpoint delay
- ASR partial/final latency
- LLM time to first valid action/token
- TTS time to first audio
- Barge-in stop latency
- End-of-turn to first-audio p50/p95/p99

### Business

- Identity-verification completion
- PTP precision and completion
- Payment-link delivery
- Human-transfer accuracy
- Opt-out compliance

## Availability

`99.99%` allows roughly 52.6 minutes of downtime per year, but the end-to-end call path crosses carriers, media, AI, and business systems. Define availability separately:

- Platform can accept a new call
- Connected media remains usable
- AI turn completes within SLO
- Business outcome is durably recorded

Carrier reachability and customer answer rate are not platform availability.

## Load-Test Plan

1. Test SIP call setup and media independently from AI.
2. Replay representative audio into ASR with realistic silence and packet impairment.
3. Benchmark LLM prefill and decode with actual prompt-length distributions.
4. Benchmark TTS by language, voice, and phrase length.
5. Run an end-to-end soak test with failures and dependency latency injection.
6. Verify autoscaling from custom metrics and warm-capacity behavior.
7. Validate multi-zone loss and regional new-call failover.

Report p50, p95, and p99; averages alone are insufficient.
