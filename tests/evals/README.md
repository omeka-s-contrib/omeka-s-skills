# Deterministic activation proxies (not agent evaluations)

These scenarios run offline in `make test` with no model and no network. They are **proxies**: cheap regression guards for
the *text* of the skills. They do **not** measure whether any agent activates a skill, follows it, or produces better
work. For that, use the optional real-agent harness in [`../agent_evals/`](../agent_evals/README.md).

Each `scenarios/*.json` has:

| Field | Meaning |
| --- | --- |
| `id`, `category` | Unique id; one of `activation`, `non-activation`, `module-development`, `blueprints-validation`, `cli-usage`, `security-review`, `testing`, `missing-information` |
| `prompt` | A realistic user request that names Omeka explicitly |
| `expect_skill` | The skill whose `name` + `description` should score highest, or `null` when no Omeka S skill should score |
| `must_mention` | `{skill, text}` pairs: guidance that must stay present in that skill's files |

`tests/test_evals.py` runs two checks:

1. **Description proxy.** An IDF-weighted keyword overlap between the prompt and each skill's `name` and `description`.
   The expected skill must rank first with a margin and a minimum score. Prompts that never say "Omeka" score zero for
   every skill by design: a keyword proxy cannot tell project context from a near miss, so those cases (tasks without
   Omeka keywords, near-misses such as Omeka Classic or generic RDF, multilingual prompts) live in the agent harness.
2. **Guidance presence.** The required instruction text must exist in the skill, so safety and "what to do when
   information is missing" behaviour is not silently edited away.

Passing here means "the descriptions still contain their trigger words and the key rules are still written down", nothing more.
