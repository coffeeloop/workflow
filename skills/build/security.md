# Security checklist (loaded only when the ticket has `risk:` tags)
Check each item that matches the touched code. A miss is a bug, not a style issue.

- **Queries**: parameterized only. No string-built SQL, shell, LDAP, or NoSQL filters.
- **Output**: escape for its context (HTML, attribute, URL, JS). Use the framework's auto-escaping; no raw-HTML helpers on user data.
- **Input**: validate type, length, range at the boundary; reject, don't sanitize-and-continue. Paths: resolve and confirm they stay inside the allowed root.
- **Auth**: check authorization on every handler, server-side, per object (no IDOR). Fail closed.
- **Secrets**: none in code, logs, errors, or tests. Read from env/secret store.
- **Crypto**: library defaults only (argon2/bcrypt for passwords, AES-GCM/libsodium for data, `secrets`/CSPRNG for tokens). No MD5/SHA1 for security, no homemade crypto.
- **Serialization**: never deserialize untrusted data with pickle, YAML `load`, `eval`, or Java native serialization.
- **Network/files**: timeouts on every outbound call; no SSRF (allowlist hosts for user-supplied URLs); limit upload size and type.
- **Errors**: no stack traces or internal IDs to clients.
- **Migrations**: reversible, no data loss without an explicit ticket assumption.
