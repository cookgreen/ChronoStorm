# Stage 11.1 — Original-resource skirmish lifecycle

First implementation pass, not full retail parity.

- Escape or P pauses an active original-art skirmish; simulation, AI, production, repair and game clock stop. The pause overlay offers resume, surrender, map lobby and quit.
- Surrender records a defeat without deleting surviving units.
- Elimination is checked before another AI turn and eliminated AI houses are skipped.
- Victory, defeat and draw display a debrief with simulated elapsed time, surviving units/buildings and remaining credits for each participant. This is a snapshot, not a kills or production history.
- R rematches the same map/settings; L returns to the original map lobby; Q quits. Both mouse buttons and keyboard shortcuts are supported through the overlay.
- Each battle closes its MIX resources and Pygame before another engine starts. Non-skirmish original map mode retains Escape to exit.
- Modal overlays consume input before sidebar/world commands, preventing production or movement after the result.

Automated tests cover pause, elimination, surrender, debrief counts, rematch/lobby routing and cleanup. Real RA2/YR installation acceptance is still required.

Remaining Stage 11: original-resource save/load (separate from synthetic checkpoints), expanded AI/economy, full faction and mode coverage, original match balance and Windows acceptance.
