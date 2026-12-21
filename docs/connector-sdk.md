# Connector boundary

Only the built-in LocalFiles descriptor is dispatched. Its read-only snapshot call returns a content-derived ID, display filename and pairs of logical record numbers and normalized text. Authorization checks precede parsing. Source indexing and audit share a SQLite transaction. Re-importing identical bytes of the same extension reuses the first snapshot and name. A changed file gets a new snapshot. Explicit user selection is required for refresh. There is no automatic discovery or dynamic plugin loading.

| Source | Strict Offline | Other profiles |
|---|---|---|
| Individual TXT, Markdown, CSV, JSON, JSONL | Implemented. UTF-8, line or row search, single JSON value or one per line. | None |
| Purchase-order CSV | Training with part_number and quantity only. Other columns are searchable. | None |
| SaaS exports | Only the generic file formats above. No service-specific mapping. | Live access disabled |
| Folders, Git, SQLite, OpenAPI, MCP exports, EML, MBOX | Planned | None |
| PDF, scanned documents, OCR, Office, iWork, archives, media | Unsupported. Export approved text or CSV first. | None |
| Internal SQL, SMB, SFTP, object stores, REST, A2A, MCP, SaaS APIs | Disabled | Future separate authorized profiles |

Limit each file to 1 MiB and 5,000 records of 4,096 characters. Select 1–16 snapshots per job. Malformed files fail with a reason. Earlier successful imports in the same batch can remain. The file parser cannot inspect hidden content in exported text. Do not include credentials.

Future adapters must be reviewed and packaged explicitly. Declare version, content types, mode, permission scope, authentication, limitations and read-only methods. Validate config and connection, then discover, list by cursor, fetch a version, normalize provenance and ACLs, checkpoint and refresh changes, report health and disconnect. Testing must cover pagination, bounded retries, permissions, redirects and blocked effects. Mediate credentials through Keychain. Keep network brokerage separate from parsing. Never execute schemas or call production tools from examples. External gateway, MCP and A2A require their own versioned SDK tests and scoped authorization before exposure.
