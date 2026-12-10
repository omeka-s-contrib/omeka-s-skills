# Roadmap

Early community project: priorities will follow real-world feedback. Items here are ideas, not commitments, and nobody is assigned to them.

## Candidate skills (not published until verified)

| Skill | What is missing before it can ship |
| --- | --- |
| `omeka-s-i18n` | Verified workflow for gettext extraction (`extract-tagged-strings` usage), `.po/.mo` handling, Transifex conventions used by official modules, and JS translation strings. |
| `omeka-s-module-release` | Agreed packaging conventions across official and community modules (ZIP layout, version bumps, `module.ini` constraints, release automation), reviewed with module maintainers. |
| `omeka-s-performance` | Reliable, measured guidance (indexing, job runners, thumbnails, caching, large imports) verified on disposable instances. |

## Improvements

- Review and agree naming and scope with the Omeka S community.
- Review the CLI and Blueprints guidance with their maintainers.
- Compatibility testing against disposable Omeka S environments (container or Playground) with real modules, and Omeka S 3.x coverage if there is demand.
- Executable verification of code examples (PHP syntax and runtime checks in a container).
- More eval scenarios, including recorded real-agent runs.
- Upstream synchronisation practices: tune which files are tracked, reduce noise.

## Evaluated and deferred

- **GitHub Pages site / discovery index (`/.well-known/agent-skills/index.json`)**: the Skills CLI installs directly from the GitHub repository, so a generated site would duplicate the README without adding capability. Revisit if clients that need the discovery index become common; generation would be deterministic from `SKILL.md` metadata with integrity hashes, validated in CI.
- **npm package / custom installer**: unnecessary; the Skills CLI and GitHub Releases cover installation.
- **Marketplace manifests** for individual agents: add only when a client supports them and there is demand.
- **AI-assisted automatic skill updates**: if added later, they must open a pull request, pass `make check`, and be reviewed by a person.
