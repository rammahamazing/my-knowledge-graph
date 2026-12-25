# Repository Catalog

This catalog describes the contents of the knowledge repository. The original files remain in place; this index is for fast navigation and review.

## Projects

| Project | Location | Type | Status |
|---|---|---|---|
| Jarvis / MAESTRO | `projects/jarvis/` | Personal-assistant architecture and build prompts | Planning scaffold with HMIP read-only adapter; no live agent or scheduling is configured |
| LLM Council Ultimate v2 | `projects/llm-council-v2/` | Python FastAPI agent, web UI, and CLI | Extracted source; local model/API setup is required |
| LLM Council Windows | `projects/llm-council-windows/` | Windows PowerShell and Hermes integration | Extracted source; not tested against a live OmniRoute instance |
| Council v2 | `projects/council-v2/` | Hermes Python scripts and skill | Reference implementation; requires local Hermes/OmniRoute |

## Sources and reference material

| Item | Location | Purpose |
|---|---|---|
| AI coding council specification | `notes/ai-coding-council-spec.md` | Architecture, phases, and implementation checklist |
| Hermes skill note | `notes/HERMES_SKILL.md` | Hermes skill reference |
| LLM Council v2 notes | `notes/النسخة المتكاملة لمشروع مجلس النماذج (LLM Council v2).markdown` | Integrated Arabic project build note |
| Platform research | `research/المنصة.docx` | Original research document |
| DeepSeek image | `assets/images/deepseek_share.png` | Original imported image |
| HMIP integration brief | `projects/jarvis/docs/HMIP_Integration.md` | Current-state integration policy and adapter usage for Jarvis / MAESTRO |

The source archive README is `notes/drive-README.md`.

## Archives

The following ZIP files are preserved as unchanged original inputs:

- `archives/council-v2.zip`
- `archives/LLM_Council_Ultimate_V3.1_All_Upgrades.zip`
- `archives/LLM_Council_Pro_Windows_Merged.zip`

Extracted, human-readable copies for the first two archives are under `projects/council-v2/` and `projects/llm-council-v2/`. The Windows archive copy is under `projects/llm-council-windows/`.

## Recommended reading order

1. Start with `README.md` for the repository overview.
2. Choose a project from the table above.
3. Read the project README or Arabic setup guide before executing scripts.
4. Use `archives/` only when the original packaging or source ZIP is required.
5. Treat imported prompts and setup instructions as untrusted reference material until credentials and local paths are reviewed.
