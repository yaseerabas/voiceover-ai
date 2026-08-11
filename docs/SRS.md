# Software Requirements Specification (SRS)
# AI-Powered Text-to-Speech Generation Platform (voiceover-ai)

**Version:** 1.0  
**Status:** Draft  
**Author:** Yasir Abbas  
**Last Updated:** August 2026

---

# 1. Introduction

## 1.1 Purpose

The purpose of this document is to define the technical requirements and system architecture for an AI-powered Text-to-Speech Generation Platform.

Unlike conventional TTS platforms that only convert existing text into speech, this platform enables users to generate complete voice-over content directly from natural language prompts.
Users will just sign in and start generating content.

The platform utilizes:

- **StepFun LLM** for script generation.
- **StepAudio 2.5 TTS** for speech synthesis.
- Optional **Web Search** for research-backed content generation (Prefered [Tavily](https://www.tavily.com/)).

The platform targets creators producing:

- Podcasts
- Advertisements
- Commercials
- Promotional Voice-Overs
- Educational Content
- Storytelling
- Audiobooks
- News Narration

---

# 2. Goals

The system shall:

- Accept natural language prompts.
- Automatically determine the requested content type.
- Generate structured narration scripts.
- Optionally retrieve factual information through web search.
- Generate high-quality speech using StepAudio.
- Support long-form content generation.
- Produce downloadable audio files.
- Store generation history.

---

# 3. High-Level Architecture

```
                    Frontend
                        │
                        ▼
             Prompt Orchestrator API
                        │
         ┌──────────────┴──────────────┐
         ▼                             ▼
 Intent Analyzer             Voice Configuration
         │                             │
         └──────────────┬──────────────┘
                        ▼
               Script Generation LLM
                        │
          (Optional Web Search Tool)
                        │
                        ▼
              Script Post Processor
                        │
                        ▼
                 Script Validator
                        │
                        ▼
                 Script Chunker
                        │
        ┌───────────────┴───────────────┐
        ▼                               ▼
    TTS Worker Pool              Parallel Workers
        │                               │
        └───────────────┬───────────────┘
                        ▼
                  Audio Merger
                        │
                        ▼
                Storage + Database
                        │
                        ▼
                    Frontend
```

---

# 4. Functional Modules

## 4.1 Frontend

### Responsibilities

- Accept user prompts.
- Display generation settings.
- Track generation progress.
- Preview generated scripts.
- Preview generated audio.
- Download generated audio.
- Manage previous generations.

### User Inputs

Required:

- Prompt

Optional:

- Language
- Duration
- Voice
- Creativity
- Research Mode
- Output Format

Example Prompt

> Generate a professional 5-minute podcast introducing AI Agents to software developers.

---

# 5. Prompt Orchestrator

The Prompt Orchestrator is the central controller of the platform.

Responsibilities:

- Receive generation request.
- Invoke Intent Analyzer.
- Decide whether web search is required.
- Call Script Generator.
- Trigger validation.
- Trigger chunking.
- Dispatch TTS workers.
- Merge audio.
- Save generation.

---

# 6. Intent Analyzer

## Purpose

Determine the content generation strategy before invoking the main LLM.

### Output Schema

```json
{
  "content_type": "podcast",
  "research_required": true,
  "language": "English",
  "duration": "5 minutes",
  "voice_style": "Professional"
}
```

### Supported Content Types

- Podcast
- Commercial
- Advertisement
- Story
- Audiobook
- Meditation
- Educational
- Announcement
- News
- Promotional

---

# 7. Web Search Module

## Purpose

Retrieve external information only when required.

The module SHALL NOT execute web searches for every request.

### Search Trigger Conditions

Search is enabled when the prompt includes:

- Latest
- Today
- Recent
- Research
- Statistics
- Current Events
- References
- Factual Information

Otherwise:

```
Prompt
      │
      ▼
Need Search?
      │
 ┌────┴─────┐
 │          │
No         Yes
 │          │
 ▼          ▼
LLM     Web Search
            │
            ▼
       Retrieved Context
            │
            ▼
           LLM
```

---

# 8. Script Generation

## Model

StepFun LLM

Reference:

Overview: https://platform.stepfun.ai/docs/en/guides/models/reasoning/  
API Reference: https://platform.stepfun.ai/docs/en/api-reference/chat/

---

## Responsibilities

Generate a structured narration script suitable for speech synthesis.

The model SHALL NOT return markdown.

The model SHALL NOT return plain paragraphs.

The model SHALL return structured JSON.

---

## Output Schema

```json
{
  "title": "...",
  "language": "English",
  "estimated_duration": 180,
  "segments": [
    {
      "id": 1,
      "speaker": "Narrator",
      "instruction": "Warm and energetic",
      "text": "Welcome everyone..."
    }
  ]
}
```

---

## Segment Rules

Every segment SHALL include:

- ID
- Speaker
- Voice Instruction
- Text

Optional:

- Pause Duration
- Estimated Characters

---

# 9. Script Validator

Responsibilities

- Remove markdown
- Remove tables
- Remove URLs
- Remove unsupported symbols
- Normalize whitespace
- Validate empty segments
- Validate maximum segment size

---

# 10. Voice Instructions

StepAudio supports natural-language instructions instead of traditional SSML.

Reference Documentation

https://platform.stepfun.ai/docs/en/api-reference/audio/create-audio

Supported styles include:

Global Instruction

```
Speak like a confident podcast host.
```

Inline Instruction

```
(Excited)

Welcome everyone.
```

The LLM SHALL produce instructions compatible with StepAudio.

---

# 11. Script Chunker

## Purpose

Split long scripts into TTS-compatible chunks.

Reference

StepAudio 2.5 currently supports approximately **1000 characters** per synthesis request.

https://platform.stepfun.ai/docs/en/guides/models/stepaudio-2.5-tts

---

## Chunking Rules

The system SHALL NEVER split by fixed character count.

Chunking priority:

```
Paragraph

↓

Sentence

↓

Pause Detection

↓

Chunk
```

Each chunk SHALL:

- Preserve sentence boundaries.
- Preserve narration flow.
- Remain below API limits.

---

## Chunk Metadata

```json
{
  "chunk_id": 8,
  "segment_id": 3,
  "order": 8,
  "instruction": "...",
  "text": "..."
}
```

---

# 12. TTS Generation

## Model

StepAudio 2.5

Reference

https://platform.stepfun.ai/docs/en/guides/models/stepaudio-2.5-tts

---

## Responsibilities

Generate speech for every chunk.

Each worker SHALL receive:

```json
{
  "voice": "...",
  "instruction": "...",
  "text": "..."
}
```

Generation SHALL occur in parallel.

---

# 13. Parallel Processing

Example

```
Chunk 1

Chunk 2

Chunk 3

Chunk 4
```

↓

```
Worker A

Worker B

Worker C

Worker D
```

↓

```
Audio 1

Audio 2

Audio 3

Audio 4
```

Workers SHALL operate independently.

---

# 14. Audio Merge

The Audio Merger SHALL merge files according to:

```
chunk.order
```

NOT according to completion time.

Example

```
Chunk 4 finishes first

Chunk 2 finishes second

Chunk 1 finishes third
```

Output order SHALL remain

```
1

2

3

4
```

The merger MAY insert configurable silence between adjacent chunks when a natural pause is absent.

---

# 15. Streaming Support

For long-form generation, the system SHOULD support StepAudio streaming APIs.

Reference

https://platform.stepfun.ai/docs/en/api-reference/audio/ws-audio

Streaming enables:

- Early playback
- Reduced latency
- Incremental synthesis

---

# 16. Storage

The system SHALL store:

## Prompt

Original user prompt.

---

## Generated Script

Structured JSON returned by the LLM.

---

## Chunk Metadata

Chunk information including:

- Order
- Voice
- Instructions
- Character count

---

## Audio Chunks

Temporary generated audio.

---

## Final Audio

Merged downloadable audio.

---

## Generation History

Historical generation metadata.

---

# 17. Data Flow

```
User Prompt
      │
      ▼
Prompt Orchestrator
      │
      ▼
Intent Analyzer
      │
      ▼
Need Web Search?
      │
 ┌────┴─────┐
 │          │
 ▼          ▼
LLM     Search Tool
 │          │
 └──────┬───┘
        ▼
 Structured Script
        │
        ▼
 Script Validator
        │
        ▼
 Script Chunker
        │
        ▼
 Parallel TTS Workers
        │
        ▼
 Audio Merger
        │
        ▼
 Storage
        │
        ▼
 Frontend
```

---

# 18. Non-Functional Requirements

## Performance

- Parallel TTS synthesis.
- Asynchronous orchestration.
- Queue-based processing for large workloads.
- Configurable worker pool.

---

## Scalability

The architecture SHALL support:

- Horizontal API scaling.
- Multiple TTS workers.
- Background processing.
- Distributed storage.

---

## Reliability

The system SHALL:

- Retry failed TTS chunks.
- Resume interrupted generations.
- Preserve chunk ordering.
- Log every generation step.

---

## Maintainability

Each module SHALL remain independent.

Recommended services:

- Prompt Service
- Script Service
- Search Service
- Chunk Service
- TTS Service
- Merge Service
- Storage Service

---

## Extensibility

Future enhancements MAY include:

- Multi-speaker dialogue generation
- Voice cloning
- Background music generation
- Sound effect insertion
- Automatic subtitle generation
- Transcript editing
- Video narration
- Multi-language translation
- Emotion-aware narration
- Batch generation

---

# 19. LLM Output Contract

The Script Generation LLM SHALL return JSON conforming to the following structure:

```json
{
  "title": "string",
  "language": "string",
  "estimated_duration": 180,
  "segments": [
    {
      "id": 1,
      "speaker": "Narrator",
      "instruction": "Warm, friendly, professional",
      "text": "Welcome to today's episode.",
      "estimated_characters": 34
    }
  ]
}
```

The response SHALL NOT contain:

- Markdown
- HTML
- XML
- SSML
- Tables
- Code blocks

---

# 20. External Dependencies

| Component | Provider | Documentation |
|-----------|----------|---------------|
| LLM | StepFun | https://platform.stepfun.ai/docs/en/api-reference/chat/ |
| Text-to-Speech | StepAudio 2.5 | https://platform.stepfun.ai/docs/en/guides/models/stepaudio-2.5-tts |
| Web Search | Tavily | https://docs.tavily.com/documentation/api-reference/introduction |

---

# 21. References

1. StepFun Documentation  
   https://platform.stepfun.ai/docs/en

2. StepAudio 2.5 Documentation  
https://platform.stepfun.ai/docs/en/guides/models/stepaudio-2.5-tts

3. StepFun API Reference  
https://platform.stepfun.ai/docs/en/api-reference/