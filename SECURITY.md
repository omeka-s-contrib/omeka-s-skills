# Security policy

## Scope

This repository contains documentation, small helper scripts, and CI workflows. Relevant security issues include:

- a script that could damage a system, leak credentials, or execute untrusted input;
- guidance that would lead an agent to make an Omeka S installation insecure (for example disabling authorisation, exposing credentials, or recommending destructive commands without safeguards);
- a workflow that exposes secrets or runs untrusted code with elevated permissions;
- accidentally committed secrets.

Vulnerabilities in **Omeka S itself**, its modules, themes, Omeka-S-Cli, the Playground, or the Skills CLI belong to those projects: report them to their maintainers following their policies, not here.

## Reporting

Please use GitHub's private vulnerability reporting: **Security > Report a vulnerability** on <https://github.com/omeka-s-contrib/omeka-s-skills>. If that option is unavailable, open a public issue that says only that you want to report a security problem privately (no details) and a maintainer will arrange a channel.

Include what you found, where (file and line), how to reproduce, and the impact. There is no bounty. This is a volunteer project: we aim to acknowledge reports within a few days and fix confirmed problems promptly, but cannot promise timelines.

## Supported versions

Only the latest release receives fixes.

## For users of the skills

- Review what an agent plans to run, especially commands that deploy, delete, update core, or touch production data.
- Keep API keys, database credentials, and `config/database.ini` out of prompts, logs and repositories.
- Prefer disposable environments (containers, the Playground) for experiments.
