# Aibot operating mode — 2026-12-10

## Active workflow
- Use Notion as canonical private project memory. Store durable decisions, evidence, useful summaries, task status and source links there. Retrieve relevant context before work; do not duplicate entries.
- Keep public-safe code, tests and technical documentation in this repository. Retain Git history and previous test evidence; do not delete working implementations or publish private conversations, secrets, credentials or memory databases.
- Launch external services only for an actual task. Use GitHub Actions for synthetic checks and repository work; use the existing private Codespace for authorized inference when available. No keep-alive, paid upgrades or public service ports.
- For small requests, Groq is a candidate; for Codex, the verified OpenRouter free route takes priority. Gemini is a candidate backup after checking free quota and compatibility. Use only explicitly free models; stop if no verified free route is available. Never use the broad unverified combo or assume a provider test confirms billing.
- Prefer concise, source-grounded task context. Use Headroom for supported external workloads, without claiming automatic compression of native ChatGPT prompts.
- Use existing Notion task records or GitHub Issues for tracking work. Task Observer remains an optional external layer; record failures, fixes and evidence.
- The original skills-only Control Center is separate from the private published Sites MCP. The latter has three verified read-only tools (status, handoff reference, repository status). It does not yet execute external runtimes. Do not claim global activation or account-wide tool access. Use supported connectors in each chat.

## Technical index
- `scripts/setup-cloud-runtime.sh`: dependency installation.
- `scripts/run-cloud-service.sh` and `scripts/resume-local-runtime.sh`: protected local startup and recovery.
- `scripts/connect-local-agents.sh` and `scripts/verify-local-mcp.sh`: local registration and protocol checks.
- `scripts/test-codex-router.py`: live route smoke test, explicit authorization and free quota confirmation.
- `scripts/test-codex-mcp.py`: synthetic agent tool-call test, not yet passed.
- `.github/workflows/aibot-on-demand.yml`: ephemeral synthetic joint MCP and executor tests.
- `scripts/aibot-execute.py`: restricted private one-shot JSON executor (actual Headroom compression, Claude-Mem save/search, explicitly confirmed free OmniRoute route). Requires private runtime and separate authorized Site-to-runtime transport. No HTTP listener, no automatic paid fallback.
- `.github/workflows/omniroute-fallback-check.yml`: upstream fallback tests.

## Evidence and limitations
- OmniRoute 3.8.55 fallback engine: [46/46 upstream tests](https://github.com/DeViLsRa/Aibot/actions/runs/48603641592), synthetic failures only.
- Local Claude-Mem and Headroom: MCP initialize and tool listing passed, 19 and 3 tools respectively. Headroom synthetic offline test 20,031 to 95 tokens; not representative of every request.
- Codex 0.175.0 through OmniRoute OpenRouter free: CONNECTION_OK on 2026-12-10. The test excluded MCP tools. Groq returned HTTP 413 (8,000 TPM, request 8,780 after reduction).
- On-demand joint test [first run](https://github.com/DeViLsRa/Aibot/actions/runs/48623957137) failed in the test adapter because MCP SDK 2.x uses is_error instead of isError. Adapter corrected; [Retest passed](https://github.com/DeViLsRa/Aibot/actions/runs/48626335209): actual MCP compression 20,033 to 94 tokens, fatal marker retained, synthetic memory persisted in SQLite. Deterministic workflow only, not live Codex tool calls.
- One-shot executor [CI verification](https://github.com/DeViLsRa/Aibot/actions/runs/48634887643): actual Headroom compression 20,037 to 100 tokens; Claude-Mem synthetic write persisted in SQLite and scoped search invoked (relevance not asserted). Unauthorized inference and arbitrary operations rejected. No live OmniRoute inference or Site transport in this test.
- Published Sites MCP: all three read-only calls verified in ChatGPT, server 0.1.2 (status and repository read reverified). Cross-chat handoff confirmed in a separate chat. Live execution from the Site, live fallback across user accounts, automatic capture of all chats, native ChatGPT model routing and global tool activation are not verified.
- Keep historical code and diagnostics in Git history; personal conversation archives belong in private storage, not this public repository. No full export has been confirmed available.

## Site execution integration contract (pending deployment)
The existing private Site should remain the single Control Center. Preserve its three read-only tools. Do not execute a local shell inside the Site or assume its runtime can run Python/Bun processes. Connect only to an authenticated private execution service with a supported transport; if it cannot be reached, return unavailable and use existing Notion/GitHub workflow. Do not expose Codespaces ports publicly or store credentials in this public repo. The executor is a one-shot process: use JSON stdin/stdout, bound payloads, timeout, no arbitrary command, no raw private input in CI logs. For real workloads, keep Claude-Mem data on a private persistent volume and Notion as canonical memory. Require explicit authorization for memory writes and verified free-only routing before inference. Private data must not be sent to an external model without authorization. Use synthetic tests first; live inference uses exactly one explicit free route, does not switch providers on its own. The GitHub Actions public workflow is for synthetic verification only, not a production task queue.

## Free-only external fallback — 2026-12-24
See [aibot-free-fallback](../skills/aibot-free-fallback/SKILL.md). Pinned Linux CPU local fallback and bounded external OpenRouter route; installed and real offline inference tested. Native ChatGPT model/provider not changed. No live remote test without credentials. Existing OmniRoute and production routes unchanged.
