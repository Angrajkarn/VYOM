# Security

Run under a dedicated unprivileged account on an isolated loopback interface. By default anyone with local access can read or control tasks. Configure the [operator and viewer roles](docs/configuration.md) to require credentials. Both roles see all stored data. Keep inputs free of credentials. Stored tasks, outputs and backups are plaintext. Use encrypted disks, restrict file permissions, and rotate leaked keys. Deletion is logical, not secure erasure. Trust only reviewed plugins and operator-approved public URLs. Instruction detection is advisory. A separate virtual display does not isolate host permissions. Use an outbound firewall and isolate parsers from sensitive files. Do not disable Chromium sandboxing for application use.

Report security issues privately to the repository owner using GitHub private vulnerability reporting when enabled. Include the affected revision, impact and a minimal sanitized reproducer. Avoid posting sensitive details publicly.

## Native Mac companion

Grant permissions only to a build you trust. The CI artifact is ad hoc signed and lacks notarization. System Accessibility grants real control of your computer. Use Observe only for inspection. A click can cause irreversible effects. Verify the action and destination on every approval. On-device dictation can mishear requests. A one-use spoken scroll permit can trigger on an interim transcript. Use the VYOM menu Stop action if keyboard monitoring is unavailable. The Mac application is independent of the web service and its emergency stop. Stop both separately. Review [Mac controls](apps/mac/README.md) before use.
