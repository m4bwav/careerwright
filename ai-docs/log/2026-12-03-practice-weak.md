---
date: 2026-12-03
op: feature
title: Practice log and weak-spot ranking (0.2.0)
summary: score --log writes practice.jsonl; weak ranks STAR parts and question types; interview --focus-weak leads with the weakest type.
---
- Added `cr.py score --log`, `cr.py weak`, `cr.py interview --focus-weak`; 14 tests pass.
- Source: technique-harvest note on the awesome-llm-apps ADK career coach memory split (Apache-2.0), written fresh.
- `--focus-weak` pulls a behavioural question into the set when the weakest type is not among the first `--count`.
