# Security policy

## Supported versions

AI-RAD is preparing its first public release. Until 0.1.0 is tagged, only the
current release-candidate commit is considered for security fixes. After release,
the latest 0.1.x version will be supported; older pre-1.0 versions may receive a
fix only when practical.

## Reporting a vulnerability

Do not open a public issue containing exploit details, credentials, private
repository data, or evidence artifacts. Before public hosting, report through the
private channel from which you received this source. Once hosted on GitHub, use
the repository's private vulnerability-reporting or Security Advisory interface.

Include the affected commit or version, platform, minimal reproduction, impact,
and whether the issue can cause a false `ALLOW`, evidence substitution, command
execution beyond the declared argv, or disclosure of target-repository data.

In particular, report any reproducible false `ALLOW`, source/evidence binding
bypass, execution-receipt forgery or bypass, unsafe path traversal,
symlink/submodule bypass, repository-policy bypass, or cross-project evidence
acceptance. A reproducible false `ALLOW` is treated as a high-severity assurance
defect even when the affected example software is not itself security-sensitive.

Maintainers should acknowledge a report within seven days, establish an impact
assessment and remediation plan, and coordinate disclosure after a fix is
available. These are response goals, not a service-level guarantee.

## Security boundary

AI-RAD is an assurance framework, not a sandbox, malware scanner, package-signing
system, or independent certification. Attached-project capture executes the
declared command in an existing conda environment with the invoking user's
permissions. Read [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) before using it on
untrusted code.
