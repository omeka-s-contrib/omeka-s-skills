# Roadmap

Priorities follow real-world feedback. Items here are ideas, not commitments, and nobody is assigned to them.
The original checklist and its discussion are in [issue #2](https://github.com/omeka-s-contrib/omeka-s-skills/issues/2).

## Done for 1.0.0

- **Catalog review.** All 13 skills re-checked against Omeka S 4.3.0 (and 4.2.x where it differs), Omeka-S-Cli 1.0.1 and the other upstream sources by independent reviewers; the corrections are in the changelog.
- **Compatibility testing.** Integration tests against real Omeka S 4.2 and 4.3 containers and Omeka-S-Cli (`make integration`), real Infection and StrykerJS runs (`make integration-mutation`), installation checks with the Skills CLI, and syntax checks of every PHP example.
- **Agent behaviour.** Opt-in real-agent evaluations with two runtimes (Claude Code and Codex), comparing no skills, all skills and the single relevant skill, on fixtures and on two real module repositories ([docs/evaluation.md](evaluation.md)).
- **Upstream synchronisation.** A scheduled workflow compares each tracked source with its reviewed state and keeps one maintenance issue; reviews are recorded with `scripts/upstream_check.py mark-reviewed` ([docs/sources.md](sources.md)).
- **CLI and Blueprint guidance from the CLI's maintainer.** The Omeka-S-Cli 1.0 update of the `omeka-s-cli`, `omeka-s-blueprints`, `omeka-s-docker` and `omeka-s-router` skills was contributed by Omeka-S-Cli's main author (#12).
- **Stability contract.** What versions protect is in the README ("Versioning and stability").

## Waiting for community feedback

- **Naming and scope.** The `omeka-s-*` names and the split into 13 skills have not been discussed with the wider Omeka S community yet.
- **Playground, Docker and Blueprint authoring guidance** reviewed by more people who use them day to day.
- **Use cases.** Which tasks people actually hand to agents, and where an agent followed a skill and still went wrong.
- **More agents.** Evaluations with other runtimes (Gemini CLI, Cursor, Copilot) and other models.
- **Omeka S 3.x** coverage, only if there is demand.

## Candidate skills (not published until verified)

| Skill | What is missing before it can ship |
| --- | --- |
| `omeka-s-i18n` | Verified workflow for gettext extraction (`extract-tagged-strings` usage), `.po/.mo` handling, Transifex conventions used by official modules, and JS translation strings. |
| `omeka-s-module-release` | Agreed packaging conventions across official and community modules (ZIP layout, version bumps, `module.ini` constraints, release automation), reviewed with module maintainers. |
| `omeka-s-performance` | Reliable, measured guidance (indexing, job runners, thumbnails, caching, large imports) verified on disposable instances. |

## Evaluated and deferred

- **GitHub Pages site / discovery index (`/.well-known/agent-skills/index.json`)**: the Skills CLI installs directly from the GitHub repository, so a generated site would duplicate the README without adding capability. Revisit if clients that need the discovery index become common; generation would be deterministic from `SKILL.md` metadata with integrity hashes, validated in CI.
- **npm package / custom installer**: unnecessary; the Skills CLI and GitHub Releases cover installation.
- **Marketplace manifests** for individual agents: add only when a client supports them and there is demand.
- **Real-agent evaluations in CI**: they need paid model access and are not deterministic; they stay opt-in.
- **AI-assisted automatic skill updates**: if added later, they must open a pull request, pass `make check`, and be reviewed by a person.
