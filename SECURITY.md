# Security

Run under a dedicated unprivileged account on an isolated loopback interface. Anyone with local access can read or control tasks. Keep inputs free of credentials. Stored tasks, outputs and backups are plaintext. Use encrypted disks, restrict file permissions, and rotate leaked keys. Deletion is logical, not secure erasure. Trust only reviewed plugins and operator-approved public URLs. Use an outbound firewall and isolate parsers from sensitive files. Do not disable Chromium sandboxing for application use.

Report security issues privately to the repository owner using GitHub private vulnerability reporting when enabled. Include the affected revision, impact and a minimal sanitized reproducer. Avoid posting sensitive details publicly.
