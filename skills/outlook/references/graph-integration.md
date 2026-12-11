# Graph integration contract

Reviewed against official documentation on 2026-12-11. Live tenant behavior remains untested here.

## Reuse existing work code

Configure exactly one of:

1. `http_adapter: "your_package.outlook_adapter:get"`: callable `(url, headers)` returns `{"status": 200, "headers": {...}, "body": {...}}`. Reuse the existing authenticated Graph client. It must perform only GET, pass headers, return parsed JSON, preserve HTTP status, avoid leaking tokens/errors and reject cross-origin redirects. Internal refresh behavior belongs to that existing client. Do not internally double-retry beyond its documented policy.
2. `token_provider: "your_package.auth:get_graph_access_token"`: no-argument callable returns a bearer token string. It wraps the existing token cache/acquisition and refresh, with delegated Mail.Read and User.Read. The bundled HTTP transport handles GET, timeout, no redirects, immutable IDs and bounded retry.

Modules must be importable in the work Python environment. Do not store access tokens in config, CLI arguments, fixtures or logs. No new device-code or client-secret flow is provided. Cloud-specific token audiences must match graph_base.

The CLI verifies `/me` against expected_account before sync and binds the database to the returned account ID. The profile lookup requires delegated User.Read. Mail.ReadBasic is insufficient for this application's body interpretation; use Mail.Read. App-only permissions are not supported by `/me`.

## Implemented operations

- GET `/me?$select=id,mail,userPrincipalName` for identity.
- GET `/me/mailFolders/{id}/messages/delta` for each configured folder, Inbox by default.
- GET `/me/messages/{id}` to hydrate message bodies and metadata for in-scope records.
- Immutable-ID preference on every request. IDs remain case-sensitive. They can change across archive mailboxes or export/reimport.

Delta URLs are opaque and replayed verbatim after validating origin and v1.0 path. Pages and checkpoints commit together. 429/502/503/504 use bounded retries and Retry-After (numeric seconds or HTTP date). Waits above 60 seconds stop with retry_later; restart later. 401/403 stop for authentication/permission remediation. 410 and known invalid-sync-state errors restart enumeration once; persistent failure stops without destroying tracked items. Network errors stop cleanly rather than guessing that data committed.

Initial delta enumeration requests minimal metadata without a received-date filter. Graph's filtered message delta has a 5,000-message limit; enumerating metadata avoids that limit, at the cost of scanning the folder. The lookback is applied locally before body retrieval, then kept fixed per folder. Existing tracked messages are hydrated even if older. `sync --reset` starts a new enumeration and configured lookback. Increasing lookback without reset does not retroactively fetch old history. Delta removals affect folder membership only; they never complete work. After a token reset, previously stored memberships can be stale for items no longer enumerated; cleanup is only advisory and must not be used as an executable plan.

## Deferred operations

Server search/conversation retrieval, attachment metadata/detail retrieval, folder discovery/creation, message moves, flags/categories and calendar integration are not implemented. Adding Sent Items or a known folder ID works via configuration. No POST/PATCH/DELETE endpoints exist in the transport. Future move support needs delegated Mail.ReadWrite plus the protections in inbox-policy.md.

## Official sources

- [GitHub Copilot Agent Skills](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills): skill folder and SKILL.md discovery.
- [Message delta](https://learn.microsoft.com/en-us/graph/api/message-delta?view=graph-rest-1.0): folder-scoped changes, query support and delegated permissions.
- [Incremental message changes](https://learn.microsoft.com/en-us/graph/delta-query-messages): delta pagination and filtered-query limits.
- [Immutable IDs](https://learn.microsoft.com/en-us/graph/outlook-immutable-id): preference header and ID lifetime.
- [List messages](https://learn.microsoft.com/en-us/graph/api/user-list-messages?view=graph-rest-1.0): pagination, body format and permissions.
- [Get user](https://learn.microsoft.com/en-us/graph/api/user-get?view=graph-rest-1.0): /me identity and User.Read.
- [Delta overview](https://learn.microsoft.com/en-us/graph/delta-query-overview): token expiry and synchronization reset.
- [Throttling](https://learn.microsoft.com/en-us/graph/throttling): Retry-After handling.
