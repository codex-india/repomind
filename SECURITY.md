# Security notes

## Report a vulnerability

For a private repository, use GitHub's private vulnerability reporting if it is enabled. Do not open a public issue containing credentials, private repository content, uploaded data, or exploit details.

## Current protections and limits

- Secrets are read from environment variables; `.env` is ignored by Git. Keep `.env.example` free of real values.
- RepoMind accepts repository URLs only, uses GitHub's read API, caps retrieved files, and never executes repository code. It currently rejects private repositories.
- AgentTrace SDK omits prompt/tool payload fields by default, filters sensitive-looking attribute keys, caps event body size, and can require an API key for ingestion.
- DataSentinel caps file bytes, expanded XLSX size, rows, columns, and cells; it does not retain uploaded row previews or categorical examples in the database. AI explanations require a consent flag and receive aggregate metrics only.
- Provider errors and missing credentials are returned as failures/unavailable states, not mock success.

## Before public deployment

The apps do not include user accounts, session management, tenant isolation, or authorization for stored records. All API read routes are currently accessible to anyone who can reach the service; AgentTrace's optional key protects only event ingestion. Put every app behind an identity-aware gateway, use TLS, apply rate limits, restrict network access to PostgreSQL, set backup/retention policies, and review provider data terms before exposing the service. CORS is not an authentication mechanism.

