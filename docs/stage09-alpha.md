# Stage 09 — Alpha integration

## Launch and checkpoints

```sh
python -m pip install pygame
python main.py --skirmish --credits 4000 --difficulty hard --ore 500
```

Easy/normal/hard set the AI raid threshold to 8/5/3 infantry respectively.
Both sides use the same starting credits (500–20000). Ore per deposit
is 0–2000. This is a CLI configuration, not a graphical setup menu.

F5 saves a versioned JSON checkpoint, F9 loads it, R restarts after
a result. The default file is saves/skirmish.json; override with
--save-path. The save is replaced atomically; loading constructs a
fresh match before replacing the active one. Only synthetic skirmish
is supported, not arbitrary imported maps. Transient sprite animation,
shot effects, UI state and fractional frame accumulator are not saved.

## Optional strategy adviser

After saving a game, run:

```sh
python -m game.world.advisor saves/skirmish.json
```

This is offline by default. To explicitly request online advice, configure
CHRONOSTORM_LLM_URL (a full HTTPS chat-completions endpoint),
CHRONOSTORM_LLM_MODEL and CHRONOSTORM_LLM_API_KEY in your own environment,
then add --online. Only aggregate synthetic match statistics are sent.
The API response is displayed as advice, never executed. No automatic
requests, no credentials stored in saves, no effect on the opponent AI.
Provider compatibility (including DeepSeek) requires a real API test
with your own account; no live request was made during development.

## Validation

18 local tests passed: 8 existing Stage 08 regression tests, 7 checkpoint
tests and 3 adviser tests. These exercise actual pure-Python logic with
a lightweight world fixture; the provider is mocked. Eleven local source
and test files matched the remote Git blob hashes.

Five additional Pygame/World integration tests and a Python 3.11/3.12
GitHub Actions workflow are included. Pygame could not be installed
locally (no available package/network); the integration tests were not
executed locally. Check the Actions run for their actual status.
Do not consider this a validated playable release until these pass
and a full interactive match is manually verified.

## Remaining Alpha work

The VXL/HVA rendering and vehicle system, real harvester transport,
fog of war, full radar, graphical setup menu, original RA2/YR compatibility,
performance and release packaging remain open. Stage 09 deliberately
prioritizes reproducibility and saves rather than claiming these large
subsystems are complete.
