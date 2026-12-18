# Pull Request Guide

Guidelines for contributing to VYOM via pull requests.

## Before You Start

1. **Check existing issues** - Search for existing issues/PRs
2. **Create an issue** - For significant changes, discuss first
3. **Fork the repository** - Work from your fork
4. **Create a feature branch** - `git checkout -b feat/your-feature`

## Branch Naming

```
feat/description      # New feature
fix/description       # Bug fix
docs/description      # Documentation
refactor/description  # Refactoring
test/description      # Tests
chore/description     # Maintenance
```

Examples:
- `feat/planner/add-parallel-groups`
- `fix/browser/fix-selector-healing`
- `docs/api/add-connector-docs`

## Commit Messages

Follow conventional commits:

```
type(scope): description

[optional body]

[optional footer]
```

### Types
| Type | Description |
|------|-------------|
| `feat` | New feature |
| `fix` | Bug fix |
| `docs` | Documentation |
| `style` | Formatting, whitespace |
| `refactor` | Code restructuring |
| `test` | Tests |
| `chore` | Maintenance |
| `perf` | Performance |
| `security` | Security fixes |

### Examples
```
feat(planner): add parallel execution groups
fix(browser): fix selector healing on dynamic content
docs(api): add connector documentation
refactor(security): improve sandbox isolation
test(model-router): add provider factory tests
```

## Pull Request Template

```markdown
## Description
Brief description of changes.

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update
- [ ] Performance improvement
- [ ] Refactoring

## Testing
- [ ] Unit tests pass
- [ ] Integration tests pass
- [ ] E2E tests pass (if applicable)
- [ ] Manual testing completed

## Checklist
- [ ] Code follows style guide
- [ ] Type hints added
- [ ] Docstrings updated
- [ ] Tests added/updated
- [ ] Documentation updated
- [ ] No breaking changes (or documented)
- [ ] CHANGELOG.md updated

## Screenshots (if UI changes)
<!-- Add screenshots here -->

## Related Issues
Closes #123
```

## Review Process

### Reviewer Checklist
- [ ] Code compiles and tests pass
- [ ] Follows style guide
- [ ] Type hints on public APIs
- [ ] Docstrings for public APIs
- [ ] Error handling appropriate
- [ ] No security vulnerabilities
- [ ] Performance acceptable
- [ ] Tests cover new functionality
- [ ] Documentation updated
- [ ] No breaking changes without migration path

### Reviewer Guidelines
- Be constructive and specific
- Ask questions instead of demanding changes
- Approve when ready, request changes when needed
- Focus on correctness, not style preferences

## Reviewer Assignment

- **Core team** - Architecture changes, security
- **Module owners** - Module-specific changes
- **Anyone** - Documentation, tests, minor fixes

## Merge Requirements

### Required
- [ ] All CI checks pass
- [ ] At least 1 approval from core team
- [ ] No merge conflicts
- [ ] Branch up to date with main

### Optional
- [ ] Documentation preview deployed
- [ ] Performance benchmarks run
- [ ] Security scan passed

## Merge Strategies

### Squash and Merge (Default)
- Combines all commits into one
- Clean history
- Use for feature branches

### Rebase and Merge
- Linear history
- Use for small, clean PRs

### Merge Commit
- Preserves history
- Use for large features with multiple contributors

## Breaking Changes

### When to Mark as Breaking
- API signature changes
- Configuration format changes
- Removed public APIs
- Behavior changes
- Database schema changes

### Process
1. Mark PR as breaking change
2. Update CHANGELOG.md with migration guide
3. Bump major version
4. Update documentation
5. Communicate in release notes

### Migration Guide Template
```markdown
## Breaking Changes in v2.0

### Changed
- `AgentCore.create_plan()` now returns `ExecutionPlan` instead of `Graph`
- `ModelRouter.route()` now requires `ExecutionMode` parameter

### Migration
```python
# Before
plan = await agent.create_plan(objective="test")

# After
plan = await agent.create_plan(
    objective="test",
    mode=ExecutionMode.BALANCED
)
```

## Release Process

### Versioning
Semantic versioning: `MAJOR.MINOR.PATCH`

| Version | When |
|---------|------|
| MAJOR | Breaking changes |
| MINOR | New features, backward compatible |
| PATCH | Bug fixes, patches |

### Release Checklist
- [ ] All CI passes
- [ ] Version bumped in `pyproject.toml` and `package.json`
- [ ] CHANGELOG.md updated
- [ ] Git tag created: `git tag v1.2.3`
- [ ] Release created on GitHub
- [ ] Docker images built and pushed
- [ ] Documentation deployed
- [ ] Announcement sent

## Code Ownership

### Module Owners
| Module | Owner |
|--------|-------|
| `planner` | @owner1 |
| `model-router` | @owner2 |
| `browser-engine` | @owner3 |
| `computer-engine` | @owner4 |
| `security` | @security-team |
| `frontend` | @frontend-team |

### Reviewer Rotation
- Rotate reviewers monthly
- Maximum 3 reviews per person per week
- Senior members review architectural changes

## Community Guidelines

### Be Respectful
- Be welcoming and inclusive
- Assume good intent
- Focus on code, not person
- Provide constructive feedback

### Communication
- Use GitHub for all discussions
- Link related issues/PRs
- Respond within 2 business days
- Tag relevant reviewers

### Recognition
Contributors recognized in:
- Release notes
- CONTRIBUTORS.md
- Monthly community highlights