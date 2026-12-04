# Hill-climbing skill descriptions

`<evals>` is this skill's directory (parent of `references/`). Run from the plugin root (`--plugin` defaults to `.`).

The description is the only text Claude sees when choosing a skill, so tune all skills in a plugin together: widening one skill steals prompts from neighbours, which only a confusion matrix catches.

```bash
python3 <evals>/scripts/climb.py run --cap 60 [--iters 5] [--plugin DIR] [--model M]
```

Each iteration scores `smoke` cases (2 runs each) on train and hold separately, asks Claude to rewrite only the descriptions that failed on train, and keeps them only if hold improves without dropping clean rate or any skill's hold trigger rate by more than one run (otherwise reverts and stops). Stops after `--iters`, on first rejection, or before a pass would exceed `--cap`. Results write to `evals/results/climb-*.json`.

Then run the full suite once and check the bar:

```bash
claude plugin eval . --ablation none --trust-plugin --no-publish --model claude-opus-5-5 \
  --threshold 0 --max-cost-usd 45 -j 4 --json evals/results/final.json
python3 <evals>/scripts/climb.py report evals/results/final.json
# VERDICT PASS: hold trigger >= 90%, hold clean >= 95%, zero depth failures, non-empty hold, not partial
```

For a single standalone skill, use `run_loop.py` from `claude-plugins-official`'s `skill-creator` plugin.
