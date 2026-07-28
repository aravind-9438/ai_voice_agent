# Real-Time AI Pipeline

## End-to-End Flow

```text
SIP/RTP
  │
  ▼
Media Gateway ──► audio normalization ──► VAD/endpointing
                                              │
                                              ▼
                                      Streaming ASR
                                              │
                                      committed utterance
                                              ▼
                                  Conversation Orchestrator
                                      │               │
                                      ▼               ▼
                                  Model Router    Policy/Tools
                                      │               │
                                      └───────┬───────┘
                                              ▼
                                      Validated Response
                                              │
                                              ▼
                                       Streaming TTS
                                              │
                                              ▼
                                         RTP Playback
```

## Telephony and Media

LiveKit is a candidate media plane, not an ordinary stateless HTTP gateway. A self-hosted deployment requires separate LiveKit server and SIP components, Redis-backed coordination, public SIP reachability, and a broad RTP port strategy. Host networking or equivalent direct media networking may be required and must be load-tested on GKE.

Key design points:

- Preconfigure outbound trunks instead of creating carrier configuration per call.
- Route across multiple providers using health, cost, language, and compliance policy.
- Scale on active calls and media quality, not CPU alone.
- Drain pods so active calls finish where possible.
- Do not assume an established RTP session can migrate to another pod after failure.

## ASR

### Candidate evaluation

Evaluate managed and self-hosted streaming systems. Candidate families may include NVIDIA NeMo/Parakeet, Whisper-derived streaming implementations, and commercial APIs.

Do not select a model from public English benchmarks alone. Build an in-domain test set containing:

- Required Indian languages and code-switch pairs
- Mobile codecs and packet loss
- Regional accents
- Background TV, traffic, fans, and cross-talk
- Amounts, dates, loan terminology, names, and negation

### Metrics

- WER/CER by language and acoustic condition
- Amount/date/name entity accuracy
- First stable partial latency
- Finalization latency after end of speech
- Real-time factor and streams/GPU
- Partial-revision rate

Confidence scores are signals, not calibrated probabilities by default. Calibrate them against in-domain errors before using thresholds for financial actions.

## Endpointing and Barge-In

VAD detects speech activity; endpointing estimates whether the user has finished a turn. They are related but not interchangeable.

When the customer interrupts:

1. Detect speech while playback is active.
2. Cancel the TTS request.
3. Flush unsent and queued audio.
4. Cancel or ignore the remaining LLM generation.
5. Continue ASR without losing the new utterance.
6. Record what audio was actually played before updating conversation memory.

Track false barge-ins, missed interruptions, stop latency, and speech-clipping rate.

## LLM Serving

The gateway provides:

- Model and version routing
- Admission control
- Schema-constrained decoding
- Streaming cancellation
- Token and latency accounting
- Safety fallback

vLLM is a strong candidate for autoregressive models because of continuous batching and paged KV-cache management. TensorRT-LLM or managed inference may win for a specific model/hardware combination; benchmark instead of assuming.

### Model routing

Use the lowest-cost component that meets quality:

| Task | Candidate |
|---|---|
| State transition validation | Rules |
| Language/intent/abuse routing | Small classifier or small LLM |
| FAQ with grounded answer | Retrieval + small/medium model |
| Negotiation and objection handling | Primary conversational model |
| Compliance checks | Rules plus classifier |
| Call summary | Asynchronous small/medium model |

A 70B model is an option, not a requirement. Quantized 8B–32B models may provide better latency and cost if they pass the evaluation suite.

## TTS

The TTS service receives validated text and metadata such as language, configured voice, pronunciation hints, and speaking style.

Do not synthesize one token at a time; insufficient context harms prosody. Use punctuation-aware or semantic chunks that are large enough for natural speech but small enough for low first-audio latency.

Evaluate:

- Mean Opinion Score with native listeners
- Financial-term and proper-name pronunciation
- Code-switch quality
- Time to first audio
- Real-time factor
- Audio underruns
- Barge-in cancellation latency

Cache only versioned phrases whose text, voice, language, codec, sample rate, and policy version are part of the cache key. Do not cache personalized financial speech without a clear privacy design.

## Latency Measurement

Use timestamps propagated across the complete turn:

```text
speech_start
speech_end_detected
asr_finalized
prompt_ready
llm_first_valid_output
tts_first_chunk
first_chunk_sent
first_chunk_played
```

Report endpointing separately and publish end-to-end p95/p99. Component dashboards must not replace a customer-perceived latency metric.

## Failure Modes

| Failure | Safe response |
|---|---|
| ASR low confidence on amount/date | Ask a targeted clarification |
| ASR unavailable | Retry another healthy endpoint, then transfer |
| LLM timeout or invalid schema | One bounded retry, deterministic fallback, or transfer |
| Tool timeout | Do not invent data; apologize and retry only if safe |
| TTS unavailable | Alternate voice/provider or controlled transfer |
| GPU saturation | Admission control, smaller model, or campaign throttling |
