# ADR-0002: Voice Assistant Baseline

- **Status:** Accepted
- **Date:** 2026-11-30

## Context
Two local versions of the assistant existed: a Polish one (2026-10-23) and an English one (2026-11-27). Neither was under version control. Comparing their syntax trees shows the same node structure; only identifiers, messages, file names and the `--plik`/`--file` option differ. The recognition patterns and the text sent to Claude are the same. The test sentences and recordings are byte-identical.

## Decision
1. The English version is the baseline: it is newer and adds a setup guide, requirements, a `.gitignore` and a marked language profile.
2. The assistant is kept in the top-level `assistant/` directory with its own requirements, because it depends on Windows-only packages that the Linux CI does not need.
3. Formatting and `noqa` comments were applied so that the unchanged Ruff gate passes. The existing mypy and pytest settings do not cover this directory.
4. The Polish spoken-language data is kept, because translating it would change behavior.

## Consequences
- The blueprint's tooling, code and delivery process are used unchanged.
- The assistant remains untested.
- Run logs, speech models and virtual environments of the original copies are not published. The older copy also held Whisper models and the faster-whisper package, which neither version's code uses.
