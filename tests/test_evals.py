"""Deterministic keyword PROXIES for skill descriptions. They are not agent evaluations; see tests/evals/README.md."""

import json
import math
import re
import unittest

import helpers

import skills_lib as lib

CATEGORIES = {
    "activation",
    "non-activation",
    "module-development",
    "blueprints-validation",
    "cli-usage",
    "security-review",
    "testing",
    "mutation-testing",
    "missing-information",
}
STOP = set(
    """a an and are as at be by can do for from has have how i if in into is it its me my of on or our so that the their then there these this to up use used using we what when which who will with you your
about also any all each more most not only other out over such than too very via should must may might could would""".split()
)
MIN_SCORE = 3.0  # an expected skill must reach this score
MARGIN = 1.15  # ... and beat the runner-up by this factor
NEGATIVE_MAX = 3.0  # unrelated prompts must stay below this for every skill


def stem(word):
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def tokens(text):
    return {stem(t) for t in re.findall(r"[a-z0-9][a-z0-9:_.-]*[a-z0-9]|[a-z0-9]", text.lower()) if t not in STOP}


def keyword_sets():
    sets = {}
    for skill_dir in lib.discover_skill_dirs():
        front = lib.load_skill(skill_dir)["frontmatter"]
        words = tokens(front["name"].replace("-", " ") + " " + front["description"])
        words |= {stem(w) for w in re.findall(r"[a-z0-9]+", front["name"])}
        sets[front["name"]] = words
    return sets


def scores(prompt):
    sets = keyword_sets()
    df = {}
    for words in sets.values():
        for w in words:
            df[w] = df.get(w, 0) + 1
    count = len(sets)
    prompt_tokens = tokens(prompt) | {stem(p) for p in re.findall(r"[a-z0-9]+", prompt.lower()) if p not in STOP}
    # Domain gate: this proxy only scores prompts that name Omeka explicitly. Whether an agent also activates
    # a skill from project context alone (no keyword) or declines a near miss cannot be judged by keyword
    # overlap; that is covered by the optional real-agent evaluations in tests/agent_evals/.
    if not any(token.startswith("omeka") for token in re.findall(r"[a-z0-9]+", prompt.lower())):
        return {name: 0.0 for name in sets}
    result = {}
    for name, words in sets.items():
        result[name] = sum(math.log(1 + count / df[w]) for w in prompt_tokens & words)
    return result


def load_scenarios():
    directory = helpers.ROOT / "tests" / "evals" / "scenarios"
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(directory.glob("*.json"))]


def skill_text(name):
    base = lib.SKILLS_DIR / name
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(base.rglob("*.md")))


class ScenarioTests(unittest.TestCase):
    def test_scenarios_are_well_formed(self):
        scenarios = load_scenarios()
        self.assertGreaterEqual(len(scenarios), 15)
        ids = [s["id"] for s in scenarios]
        self.assertEqual(len(ids), len(set(ids)))
        known = {d.name for d in lib.discover_skill_dirs()}
        seen = set()
        for s in scenarios:
            self.assertIn(s["category"], CATEGORIES, s["id"])
            self.assertTrue(s["prompt"].strip())
            self.assertTrue(s["expect_skill"] is None or s["expect_skill"] in known, s["id"])
            for item in s["must_mention"]:
                self.assertIn(item["skill"], known, s["id"])
            seen.add(s["category"])
        self.assertEqual(seen, CATEGORIES, "every required category needs at least one scenario")

    def test_activation_proxy(self):
        for s in load_scenarios():
            with self.subTest(s["id"]):
                result = scores(s["prompt"])
                ranked = sorted(result.items(), key=lambda kv: -kv[1])
                best, best_score = ranked[0]
                second_score = ranked[1][1]
                if s["expect_skill"] is None:
                    self.assertLess(best_score, NEGATIVE_MAX, "unrelated prompt matched %s: %r" % (best, ranked[:3]))
                else:
                    self.assertEqual(best, s["expect_skill"], ranked[:3])
                    self.assertGreaterEqual(best_score, MIN_SCORE, ranked[:3])
                    self.assertGreaterEqual(best_score, second_score * MARGIN, ranked[:3])

    def test_required_guidance_present(self):
        for s in load_scenarios():
            for item in s["must_mention"]:
                with self.subTest("%s / %s" % (s["id"], item["text"])):
                    self.assertIn(item["text"], skill_text(item["skill"]))


if __name__ == "__main__":
    unittest.main()
