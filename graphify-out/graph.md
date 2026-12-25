# Knowledge Graph Overview

## Projects

- **Jarvis / MAESTRO** — documented personal-assistant architecture and phased build plan; no live agent or schedule is active.
- **HMIP integration** — documented adapter for the existing Hermes / OmniRoute / Knowledge Graph / dispatcher stack; no live service or schedule is activated.
- **Council v2** — original Hermes and OmniRoute implementation; extracted as reference material.
- **LLM Council Ultimate v2** — platform implementation with API, web UI, CLI, memory, document search, and council modes.
- **LLM Council Windows** — Windows-oriented Hermes and OmniRoute variant.

## Relationships

- Each preserved ZIP archive extracts to a corresponding project folder.
- `Council v2` informs `LLM Council Ultimate v2`; the Windows edition is a platform variant of the council system.
- The AI coding council specification and Hermes skill configure or define council behavior.
- Platform research informs both Council v2 and the Ultimate implementation.
- Jarvis / MAESTRO is designed to use council and routing capabilities.
- Jarvis / MAESTRO integrates HMIP through a read-only Python adapter and explicit offline tests.
- Source notes and archives remain separate from extracted implementations for traceability.

## Sources

- `notes/ai-coding-council-spec.md`
- `notes/النسخة المتكاملة لمشروع مجلس النماذج (LLM Council v2).markdown`
- `notes/HERMES_SKILL.md`
- `research/المنصة.docx`
- `archives/*.zip`
