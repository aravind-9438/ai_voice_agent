# Baseline Assumptions and Validation Register

This register collects the provisional inputs used throughout the design. None of these values should be treated as a production commitment until the named validation is completed and approved.

| Area | Baseline assumption | Validation required | Owner/approval |
|---|---|---|---|
| Monthly demand | 100M outbound dial attempts/month | Confirm campaign forecast and retry policy | Product and operations |
| Answer rate | 35% | Analyse historical campaign data by segment and time | Operations |
| Connected duration | 3-minute average; 5-minute p95 | Analyse historical or pilot call durations | Operations |
| Calling window | 10 hours/day, 30 days/month | Validate against lender, consent, and local policy | Risk and legal |
| Stress envelope | 150,000 connected calls | Load-test all critical paths and obtain capacity reservations | Engineering and finance |
| Dial rate at stress envelope | ~2,381 attempts/second at a 35% answer rate | Contractually validate carrier CPS and trunk limits | Telephony operations |
| Response latency | <800 ms p95 from detected end-of-turn to first audio | End-to-end measurement under production-like load | Engineering |
| Endpointing | 200–500 ms p95, reported separately | Benchmark by language, codec, noise, and interruption rate | ML engineering |
| Launch languages | Hindi, English, Telugu | Approve quality gates using consented evaluation data | Product and risk |
| Later languages | Tamil, Kannada, Marathi, Bengali | Pass the same language-specific quality gates | Product and risk |
| DR recovery | New-call RTO 5 min; in-flight calls may drop | Run failover exercise and validate regional service availability | SRE and legal |
| Data residency | Regulated data remains in India | Confirm per-data-class policy and provider configuration | Legal and security |

## Benchmark outputs to record

Record each result with test date, software/model version, hardware, workload shape, and p50/p95/p99 values.

- Connected calls per media pod and media node
- SIP signaling and RTP packet loss/jitter under load
- Carrier attempts/second, connected-call ceiling, and failure codes
- ASR active streams per GPU and recognition/entity accuracy by language
- LLM TTFT, tokens/second, queue delay, and cancellation behaviour
- TTS streams per GPU, first-audio latency, and pronunciation quality
- Redis sessions/operations per shard and recovery behaviour
- Cost per attempted call, connected minute, valid PTP, and realized payment

## Approval rule

Update the related README and design documents only after results have been reviewed by product, engineering, operations, security, risk/legal, and finance as appropriate. Keep the previous assumption and the measured replacement in the architecture decision record.
