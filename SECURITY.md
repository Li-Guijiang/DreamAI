# Security Policy

## Supported versions

Security fixes are applied to the latest released version. Older versions are
not maintained; upgrade before reporting a problem in one of them.

| Version | Supported |
|---|---|
| 0.4.x | Yes |
| < 0.4 | No |

## Reporting a vulnerability

Please do not open a public issue for a security problem. Use GitHub's private
vulnerability reporting on the repository's Security tab, or contact the
maintainer through the address listed in the project metadata.

A useful report contains:

1. The affected version and component (CLI, web service, desktop shell or
   deployment configuration).
2. The conditions required to reproduce the problem.
3. The observed effect and the expected boundary.
4. A proof of concept, if one can be shared without exposing live credentials.

Do not include real API keys, session tokens or personal data in a report.
Remove them from logs and screenshots before sending.

## Response expectations

1. Receipt is acknowledged within seven days.
2. The problem is reproduced and classified within fourteen days.
3. A fix is released before public disclosure, unless the reporter asks for a
   coordinated disclosure window.
4. The reporter is credited in the changelog unless they prefer anonymity.

## Scope

The following are in scope:

1. Authentication and owner-token handling.
2. Path traversal in the sandboxed file tools.
3. Server-side request forgery through provider URL configuration.
4. Injection into the streaming response or the static site.
5. Unsafe IPC channels in the desktop shell.
6. Secrets committed to the repository or written to logs.

The following are not vulnerabilities:

1. A missing feature or a design disagreement.
2. A problem that requires the operator to disable the documented guards.
3. Behaviour in an unsupported version.
4. Reports generated solely by automated scanners without a reproduction.

## Hardening already in place

1. The nginx configuration sends six security headers and a CSP without
   `unsafe-inline`; `check_deploy.py` verifies them.
2. Owner cookies are `HttpOnly` and `SameSite=Lax`, and gain `Secure` only
   through a trusted proxy; `test_cookie_hardening.py` pins this.
3. File tools refuse absolute paths, traversal, control characters, reserved
   device names and overlong segments; the sandbox has its own test module.
4. Proxy-supplied addresses and schemes are honoured only from configured
   proxies, and forwarded values must be literal IP addresses.
5. Every provider response is parsed defensively; malformed chunks produce no
   exception and no partial state.
6. Every delivery guard is invoked exactly once by CI, enforced by
   `check_docs_index.py`.
