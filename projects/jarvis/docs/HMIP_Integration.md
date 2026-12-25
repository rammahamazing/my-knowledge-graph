# HMIP integration for Jarvis / MAESTRO

**Status:** integration adapter added; live services require separate verification.

## Purpose

Jarvis / MAESTRO consumes the existing HMIP services without recreating or replacing them:

- OmniRoute provides the only model gateway.
- The local Knowledge Graph is read-only.
- The dispatcher routes requests to `health`, `mechanics`, `work`, and `learning`.
- `MAESTRO` remains the active coordinator.
- `DEFAULT` remains protected and is never modified by this adapter.

## Paths

- Adapter: `../hmip_adapter.py`
- Tests: `../tests/test_hmip_adapter.py`
- Development plan: `Jarvis_MAESTRO_Development_Plan.md`
- Routing policy: `../routing.md`

## Runtime policy

The adapter:

- accepts only `HMIP-FREE-FAST`, `HMIP-FREE-QUALITY`, and `auto/smart`;
- reads the API key only from `HERMES_PROVIDER_OMNI_CFB12585_API_KEY` or the configured environment variable name;
- never writes API keys or credentials to files;
- checks OmniRoute health before accepting live model use;
- queries the local KG through the existing read-only CLI;
- dispatches only to the four allowed specialist profiles;
- never dispatches to `DEFAULT` or `MAESTRO`;
- has no automatic paid-provider fallback;
- performs no scheduling, voice activation, KG writes, profile changes, or OmniRoute changes.

## Offline tests

```powershell
python -m unittest discover -s projects/jarvis/tests -p "test*.py"
```

The tests cover health shape, allowed-model validation, chat payload construction, missing KG dependencies, and profile restrictions. They use mocks and do not call live services or paid providers.

## Live verification

Before live use, run only the read-only checks documented by the HMIP prompt:

```powershell
Invoke-RestMethod http://127.0.0.1:20128/api/health
C:\Python315\python.exe C:\Users\ramma\hermes-integrations\hmip-kg\kg.py stats
```

Live chat and dispatch are not enabled automatically. They require OmniRoute to be running and the relevant environment variable to exist.
