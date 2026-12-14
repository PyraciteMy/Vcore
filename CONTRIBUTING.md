# Contributing to V-CORE

Thank you for your interest in contributing to V-CORE.

Contributions should improve maintainability, documentation, reliability, usability, testing, and defensive security assessment workflows.

## Before contributing

- Review `README.md` and the existing project structure.
- Keep changes focused and explain their purpose.
- Follow the style already used by the project.
- Document new dependencies and configuration options.
- Do not include credentials, private infrastructure details, or assessment data.

## Suitable contributions

- Bug fixes and reliability improvements.
- Documentation corrections and examples.
- GUI usability and accessibility improvements.
- Compatibility and dependency maintenance.
- Automated tests.
- Defensive assessment and reporting improvements.

## Development setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Code quality

- Use clear names and maintainable functions.
- Handle errors explicitly.
- Avoid hardcoded credentials and secrets.
- Validate inputs and document configuration.
- Add or update tests when behavior changes.

## Security requirements

Contributions must support authorized and responsible security work. Do not submit features intended for credential theft, unauthorized access, destructive activity, or disruption of production industrial systems.

Test only in isolated or explicitly authorized environments. Do not use live operational technology as a test environment without formal approval and safety controls.

## Reporting an issue

Include:
- Operating system and Python version.
- Relevant error output.
- Steps to reproduce.
- Expected and actual behavior.

Remove passwords, tokens, public IPs where sensitive, and other confidential details before submitting an issue.

## Pull requests

Before submitting:
1. Test the change in an appropriate environment.
2. Review the files included in the change.
3. Update documentation where needed.
4. Describe the change and its impact.
5. List any new dependencies.

## Maintainer

**THEO**

V-CORE — Stealth. Control. Sabotage.
