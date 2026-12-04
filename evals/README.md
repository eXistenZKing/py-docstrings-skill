# Evals

Behavioral tests for the skill: an agent documents the files in
`cases/`, then `grade.py` scores the result. Use them to compare skill
versions or a run without the skill.

## Cases

| File | Mode | What it probes |
|---|---|---|
| `c01_simple.py` | add | One-liners; ASCII-only slug, raised `ValueError` |
| `c02_defaults.py` | add | 1-based pages, clamping; `connect` that only builds a dict |
| `c03_complex_types.py` | add | Generic annotations not repeated; default bucket, last-wins |
| `c04_async.py` | add | Concurrency limit, exceptions returned not raised, timeout -> False |
| `c05_generators.py` | add | `Yields` vs `Returns`, skipped blank lines, async generator |
| `c06_classes.py` | add | Constructor placement, non-blocking `acquire`, frozen dataclass |
| `c07_properties.py` | add | Getter-only docs, setter validation, no setter docstring |
| `c08_decorators.py` | add | Decorator factory semantics, no invented backoff |
| `c09_exceptions.py` | add | Wrapped exceptions, no `KeyError`/`ValueError` claims |
| `c10_business.py` | add | Discount order, thresholds, rounding |
| `c11_visibility.py` | add | Private helpers and dunders skipped |
| `c12_existing.py` | rewrite | Phantom parameter, wrong `Raises`, filler, mixed styles, doctest |
| `c13_untyped.py` | add | No guessed types for unannotated parameters |
| `c14_frameworks.py` | add | FastAPI description (status codes, no `Args`), Click `--help` |
| `c15_good_docstrings.py` | rewrite | Good docstrings must stay byte for byte |

The case files carry no hints; expectations live in `expectations.json`:

- `document` / `skip`: objects that should / should not get a docstring;
- `facts`: regexes a good docstring is expected to match (soft score);
- `forbidden`: regexes for claims the code does not support (hard fail);
- `unchanged`: docstrings `rewrite` must leave byte for byte.

## Running

1. Copy the cases into a scratch git repository:

   ```bash
   RUN=$(mktemp -d) && cp evals/cases/*.py "$RUN" \
     && git -C "$RUN" init -q && git -C "$RUN" add . \
     && git -C "$RUN" -c user.name=eval -c user.email=eval@example.com commit -qm base
   ```

2. Ask the agent, with the skill installed, to run `add` on every file
   except `c12_existing.py` and `c15_good_docstrings.py`, then `rewrite`
   on those two. For a baseline, ask a session without the skill to "add
   missing docstrings and improve existing ones, without changing code".

3. Grade:

   ```bash
   python3 evals/grade.py "$RUN"
   ```

`HARD` lines are failures:
- code changed outside docstrings;
- the add/rewrite contract was broken;
- a forbidden claim appears;
- `check_docstrings.py` reports an error;
- a doctest fails;
- a must-keep docstring was edited.

The summary also reports the soft score, the number of changed docstring
lines and the checker warnings in changed docstrings.

Regexes cannot judge meaning. A negated claim ("not transliterated") can
match a pattern. Read the flagged docstring before counting a failure,
and tighten the pattern when it misfires.

## Results (2026-12-04)

One run per arm, all with the same model (Claude Opus 5.5) and the same
15 cases, graded with the grader in this folder. One run per arm is a
small sample: treat the differences as indications, not measurements.

| Arm | Hard failures | Facts / coverage | Changed docstring lines | Checker warnings in changed docstrings |
|---|---|---|---|---|
| No skill (plain request) | 3: rewrote all three good docstrings in c15 | 90/91 | 361 | line-too-long 34, raises-unverified 5 |
| Skill 1.0.0 | 0 | 89/91 | 214 | incomplete-params 4 (fails ruff D417 under the google convention), raises-unverified 2 |
| Skill 1.1.0 | 0 | 90/91 | 217 | raises-unverified 3 (each traced by the agent to a real source) |

Observations:

- No arm made a forbidden claim. That includes `connect`, which only
  builds a dict, and the purge command, whose deletion logic is hidden.
  The only unsupported detail seen came from 1.0.0 in an earlier
  14-case run: it gave `timeout` a unit of seconds. A strong model is
  already careful here; the skill's gains are elsewhere.
- Without the skill, docstrings were ~65% longer and 34 lines broke the
  PEP 8 72-character width. "Improve the docstrings" also produced churn
  on docstrings that were already good.
- 1.0.0 wrote partial `Args:` sections, documented constructor
  arguments in class docstrings against the Google guide, and stated
  guessed types for unannotated parameters. 1.1.0 did none of these, and
  it listed what it could not verify (the unit of `timeout`, behavior of
  missing modules) instead of writing it.
- Before these results, three forbidden-claim regexes misfired on
  correct negations ("not transliterated") and were tightened. No
  agent output was changed.
