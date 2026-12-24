# Security policy

## Supported versions

The latest 0.1.x version is supported. Older pre-1.0 versions may receive a fix
only when practical.

Versions 0.1.0 and 0.1.1 could wrongly return `ALLOW`. Use 0.1.2 or later; the cases
are listed in the [changelog](CHANGELOG.md).

## Reporting a vulnerability

Do not open a public issue containing exploit details, credentials, private
repository data, or evidence artifacts. If the repository's **Security** tab on GitHub
offers **Report a vulnerability**, use that. If it does not, open an issue that says
only that you have a security report and need a private channel, with no details.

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
