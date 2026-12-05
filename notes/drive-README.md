# LLM Council Ultimate — V3.1 Agent + Platform

A local AI command center built around an OpenAI-compatible OmniRoute gateway. It combines an autonomous but bounded agent, multi-model council workflows, a web UI and terminal CLI, project memory, document indexing/search, optional web research, benchmark scoring, feedback, and token/cost tracking.

## Features

- **Interfaces:** local Web Dashboard and CLI.
- **Routing:** Auto, Agent, Single, Chain, Parallel, Research.
- **Agent tools:** live web search (Tavily), safe calculator, project memory search/save, project document search.
- **Guardrails:** tool allowlist only; no automatic shell, purchases, messaging, or irreversible actions; capped planning/tool rounds; uploaded content treated as untrusted.
- **Council:** GPT/Claude/Gemini independent answers; Chain draft/refinement; final synthesis and separate judge for council/agent runs.
- **Project memory:** local SQLite, project-scoped notes with search.
- **Documents:** upload and extract PDF, TXT/MD, CSV, JSON, XML, LOG, YAML, DOCX (paragraphs and tables), XLSX, PPTX; image OCR is not included; project-scoped text index/search. File limit 15 MB and extracted text limit 50k chars.
- **Benchmarks:** saved prompts, parallel model answers, judge scores (0–100 JSON requested), historical results.
- **Telemetry:** per-model tokens, estimated USD costs (configured rates), latency, run history, user feedback.

## Windows quick start

1. Start OmniRoute and confirm it is reachable at `http://127.0.0.1:20128/v1`.
2. Confirm the configured Combo aliases exist in OmniRoute. Defaults are `combo-gpt-fast`, `combo-gpt`, `combo-claude`, and `combo-gemini`.
3. Extract the ZIP and open the `llm_council_v2` folder.
4. Run `start_windows.bat`. The script creates `.venv`, installs requirements, copies `.env.example` to `.env` on first run, and starts the local API/UI.
5. Open `http://127.0.0.1:8765`.

## Configuration

Edit `.env`:


- `OMNIROUTE_BASE_URL`, `OMNIROUTE_API_KEY`
- `MODEL_FAST`, `MODEL_GPT`, `MODEL_CLAUDE`, `MODEL_GEMINI`
- `TAVILY_API_KEY` (optional; required for web research)
- `PRICE_INPUT_*` / `PRICE_OUTPUT_*` rates in USD per million tokens (optional; leave zero to display zero estimates)

If no Tavily key is configured, live research is reported as unavailable; the agent must not claim that web search was performed.


## Modes

- `auto`: ask a light router to classify, then apply deterministic safeguards.
- `agent`: plan up to five steps; execute up to four tool-call rounds per plan step; tools are allowlisted.
- `single`: quick GPT answer.
- `chain`: Gemini draft → Claude refinement → final synthesis → separate quality evaluation.
- `parallel`: GPT, Claude and Gemini answer independently → Claude synthesis → separate quality evaluation.
- `research`: live web search when configured + council synthesis.

## CLI

```powershell
python cli.py --mode auto --project default "Summarize the options"
python cli.py --mode agent --project hvac --research "Compare current freeze-protection products"
python cli.py --mode parallel "Compare two design approaches"
python cli.py --mode chain --file "C:\\docs\\manual.pdf" "Review this manual"
```

Supported CLI file types: PDF, TXT, MD, CSV, JSON, XML, LOG, YAML, DOCX, XLSX, PPTX.

## Agent tools

| Tool | Behavior |
|---|---|
| `web_search` | Uses Tavily search if configured; returns status/results |
| `calculator` | AST-validated arithmetic; no `eval` or `exec` |
| `project_memory_search` | Search current project's notes |
| `project_memory_save` | Save a durable note in the selected project |
| `project_file_search` | Search uploaded document text in current project |

The agent does not have shell access or direct file-write capabilities. Memory writes are limited to project notes and are recorded locally.


## Security and privacy

- Bind only to `127.0.0.1` by default. Do not expose the server to a LAN/Internet without adding authentication and access controls.
- Do not put credentials or secrets into project memory, prompts, or uploaded files.
- Treat tool outputs, web results and uploaded documents as untrusted data.
- Avoid enabling unrestricted command execution. If shell tools are added in the future, require approval and isolate them (sandbox/container, allowlisted commands, restricted filesystem, time/resource limits).

## Data location

Application data is stored in the local `data/` folder: SQLite database and uploaded document files. Keep backups if the data matters. The database and `.env` are not included in the source ZIP.

## Validation status

Python syntax and front-end JavaScript syntax are checked during packaging. Full end-to-end model tests require a local OmniRoute instance, model aliases and any optional Tavily key. This build environment did not have the OpenAI Python SDK installed and network access prevented installing it, so real model/API tests were not executed here.
