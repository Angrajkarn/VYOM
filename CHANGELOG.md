# Changelog

All notable changes to VYOM are documented here.

Format follows [Keep a Changelog](https://keepachangelog.com/), versioning follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Complete VYOM autonomous agent platform implementation
- Phase 1: Core Runtime (Shared Types, Local Compiler, Structured Planner, Model Router, Agent Core)
- Phase 2: Browser Engine (Hybrid strategies), Verification Agent, Recovery Agent, Multi-Layer Memory
- Phase 3: Frontend (Next.js 15, three-pane workspace, React Flow workflow builder), Plugin SDK
- Phase 4: Connectors (Gmail, GitHub, Google Drive, Google Calendar), Scheduler, Security
- Comprehensive documentation (Architecture, Connectors, Examples, Contributing)
- CI/CD pipeline with GitHub Actions
- Docker support with multi-stage builds
- Documentation with MkDocs Material

## [0.1.0] - 2024-12-19

### Added
- Initial release of VYOM Autonomous Agent Platform
- Core runtime with structured planner and model router
- Hybrid browser engine with 4 strategies
- Verification agent with dual-layer verification
- Recovery agent with 6 recovery strategies
- 6-layer memory system with hybrid retrieval
- Scheduler with cron, webhook, and event triggers
- Security guard with prompt injection detection
- Plugin SDK with sandbox execution
- 4 built-in connectors: Gmail, GitHub, Google Drive, Google Calendar
- Next.js 15 frontend with three-pane workspace
- Visual workflow builder with React Flow
- Comprehensive test suite (66 tests passing)
- Docker support with multi-stage builds
- GitHub Actions CI/CD pipeline
- Comprehensive documentation

---

## Release Format

```
## [VERSION] - YYYY-MM-DD

### Added
- New features

### Changed
- Changes to existing functionality

### Deprecated
- Soon-to-be-removed features

### Removed
- Removed features

### Fixed
- Bug fixes

### Security
- Security fixes
```

---

## Versioning

Follows [Semantic Versioning](https://semver.org/):

- **MAJOR** - Breaking changes
- **MINOR** - New features, backward compatible
- **PATCH** - Bug fixes, patches

Example: `1.2.3` = Major 1, Minor 2, Patch 3