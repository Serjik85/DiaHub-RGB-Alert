# Security and privacy

Use a dedicated read-only Nightscout subject. Enter the access token in the app,
not in files or the server URL. Only HTTPS without embedded credentials, query
parameters or fragments is accepted. Redirects are rejected to avoid forwarding
tokens to another origin. TLS certificate validation remains enabled.

Tokens are stored through the explicit keyring Windows Credential Manager backend.
There is no plaintext fallback. An unsaved token lives only in process memory.
Removing a stored token does not revoke it at Nightscout or remove a copy already
held by an active monitor; stop monitoring and revoke it server-side if necessary.
Tokens in Nightscout query parameters may still appear in the server's own access
logs; protect those logs. Local application logs omit URLs, response bodies,
glucose measurements, tokens and raw network exceptions, even at DEBUG level.

Configuration and RGB snapshots live under `%LOCALAPPDATA%\DiaHub RGB Alert`.
Configuration contains the user-entered server URL. Recovery snapshots contain
device identifiers and colors, not glucose. History is memory-only, bounded to
500 events, can be disabled and cleared, and disappears on exit. Existing log
files rotate at 256 KB with two backups. Do not publish local application data.

Before publishing, inspect `git status`, `git diff --cached`, all tracked files,
screenshots, logs and archives. Ignore patterns are a safeguard, not a secret scan.
Revoke any token exposed accidentally. Do not include real medical readings or
personal server URLs in issues, screenshots or diagnostic bundles.

Report vulnerabilities using
[private vulnerability reporting](https://github.com/Serjik85/DiaHub-RGB-Alert/security/advisories/new)
or contact **Serhii Tkachenko** at **serhii@tkachenko.guru**. Describe the affected
version and reproduction steps using synthetic data. Never include live credentials
or patient readings in a public issue. The current `0.1.x` preview is the supported
development line; security fixes may require updating to its latest release.
