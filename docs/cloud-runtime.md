# Cloud runtime (Codespaces)
This is a setup recipe, not an always-on deployment. The repository is public: never commit keys, tokens, memory databases, or private configuration. Codespaces may stop on idle and consume included usage; confirm remaining free allowance before creating one. Do not expose the unauthenticated memory worker or switch forwarded ports to public.

1. Create a Codespace on branch skills-cloud-setup. The existing devcontainer installs project skills.
2. Run `bash scripts/setup-cloud-runtime.sh` to install versioned local runtime packages.
3. In a terminal, run `bash scripts/run-cloud-service.sh omniroute`. Use only a private forwarded port 20128. Set dashboard authentication before connecting authorized providers; do not connect paid or unapproved providers.
4. In another terminal, run `bash scripts/run-cloud-service.sh memory`. The worker remains loopback-only; do not forward port 37777. Keep Notion as the canonical shared memory. No automatic capture or cloud sync is enabled by this recipe.
5. Check `curl -fsS http://127.0.0.1:20128/api/health` and `curl -fsS http://127.0.0.1:37777/api/health`. A healthy server does not establish provider routing or authenticated agent integration.

Stop services and Codespace when not in use. This does not register MCP tools with ChatGPT. A separate authenticated MCP integration and explicit user account authorization are needed for remote access. No external provider keys are stored here.

Verification: cloud runtime install is being tested separately in GitHub Actions. These specific setup scripts have not been run in a Codespace yet.
