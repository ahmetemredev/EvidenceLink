# Security

Send vulnerability reports privately to [ahmet@evidencelink.dev](mailto:ahmet@evidencelink.dev). Ahmet Emre maintains the public clients and operates the API.

Name the affected client or page, version or commit, expected behavior, and observed impact. Use a small synthetic example. Omit API keys, authentication headers, private source code, account identifiers, and personal records. Keep security issues out of public threads.

A one-time sign-in code belongs only on [pilot.evidencelink.dev/account](https://pilot.evidencelink.dev/account). It is different from a backend API key. Nobody needs your mailbox password, provider key or passkey PIN. Never forward a sign-in code. Report an unexpected sign-in message privately, without including the code.

If you think an API key was disclosed, revoke it in [the developer console](https://pilot.evidencelink.dev/account). Create a fresh key if you still need access. Deleting a local copy does not revoke it.

## Scope

The [MIT license](sdk/LICENSE) applies to the Python and Node.js client distributions in `sdk/`. The hosted API and its processing engine are separate. This policy grants no authorization to probe other accounts or live infrastructure.

Review [the security page](https://evidencelink.dev/security/), [the privacy notice](https://pilot.evidencelink.dev/privacy) and [terms](https://pilot.evidencelink.dev/terms). Use authorized synthetic or redacted, non-sensitive inputs. Treat returned excerpts as untrusted content and keep the original available.
