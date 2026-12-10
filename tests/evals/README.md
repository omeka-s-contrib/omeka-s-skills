# Skill evaluation scenarios

Deterministic, offline checks (no model calls, no paid APIs). Each `scenarios/*.json` has:

| Field | Meaning |
| --- | --- |
| `id`, `category` | Unique id; one of `activation`, `non-activation`, `module-development`, `blueprints-validation`, `cli-usage`, `security-review`, `testing`, `missing-information` |
| `prompt` | A realistic user request |
| `expect_skill` | The skill that should be the best activation match, or `null` when no Omeka S skill should activate |
| `must_mention` | `{skill, text}` pairs: the behaviour the skill must tell an agent to follow (the text must appear in the skill's files) |

`tests/test_evals.py` runs two kinds of checks:

1. **Activation proxy.** A keyword-overlap ranking of the prompt against each skill's `name` and `description` (IDF-weighted). The expected skill must rank first with a margin, and `null` scenarios must score below a threshold for every skill. This is a *proxy* for how a real agent routes requests; it guards against descriptions losing their trigger words. It does not measure real agent behaviour.
2. **Guidance presence.** The required instruction text must exist in the skill, so safety and "what to do when information is missing" behaviour is not silently edited out.

For real agent evaluation, run these prompts in your agent with and without the skills installed and compare the results manually.
