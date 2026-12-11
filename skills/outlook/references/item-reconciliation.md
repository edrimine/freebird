# Reconciliation and feedback

Search existing items before creating one. External IDs and a specific recurring occurrence are stronger evidence than a conversation; a conversation can contain several obligations. `identity` is optional and has namespace, key and occurrence. Include issuer/context in namespace and the relevant cycle in occurrence. Do not fabricate authoritative identifiers. Identity collisions reject creation and require explicit reconciliation.

Updates preserve item ID, type and identity, add the current message as a source, and require the item's current revision. An unchanged reminder adds provenance without incrementing the material revision. A changed date/owner/status/scope records before and after JSON and a reason. New recurring periods receive new IDs. Subject matching alone is never sufficient. Uncertain potential matches should be described in a review item rather than merged.

`apply` commits all messages/items/relationships in a batch atomically and records an idempotency key. Retry identical input safely; never reuse a batch ID with changed content. After a stale-version error, fetch current messages/items and generate a fresh batch ID. Updating a processed message requires new synchronized content; corrections use `override`, not fabricated message versions.

Explicit user feedback uses `override`: changes to listed fields are locked against future AI interpretation. Nested fields such as dates are replaced as a complete object, not merged. Conflicting future interpretations preserve overrides and create reviews. Resolve the conflict with the user; do not silently remove the override. To change an override, apply a new explicit correction. Type/identity changes and item merging are not exposed by this release.

General preferences must be explicitly approved and scoped to exact sender plus optional subject substring. Retain rules win over archive candidates. A one-time dismissal does not imply a recurring policy. Review resolution is separate from changing the underlying item; fix the item as needed before resolving the review.
