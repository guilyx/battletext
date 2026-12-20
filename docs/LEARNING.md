# Learning notes: Fray (ex-battletext)

Started in 2019 as a side quest: a Final-Fantasy-style duel in one Python file, to practise classes, a game loop and randomness. In 2026 it was rebuilt as **Fray**, so this repo now teaches two things: the bugs a first game loop tends to have (with the old code to look at), and how a small game is built properly: a pure engine, seeded dice, status effects, a search-based AI, a Textual TUI, and a balance simulator.

The 2019 code lives in the history at [`3eb2e89`](https://github.com/guilyx/battletext/tree/3eb2e89d35282f7f802b6cebef34d79b79eaee96/battle_game). Links below marked **(2019)** point there.

## Concept map

```mermaid
flowchart LR
  C[content.py<br/>classes, abilities, items<br/>frozen dataclasses] --> B[battle.py<br/>Battle state + rules]
  E[effects.py<br/>stacking rules] --> B
  R[(random.Random<br/>seeded)] --> B
  B --> L[events.py<br/>event log]
  B --> A[ai.py<br/>easy / greedy / expectimax]
  A -- clone + try --> B
  L --> T[tui/<br/>Textual screens]
  L --> P[cli.py<br/>--no-tui]
  B --> S[balance.py<br/>win-rate matrix]
```

- **Data, not code, for content**: every class, ability and item is a frozen dataclass: [`model.py`](../src/fray/engine/model.py#L70), [`content.py`](../src/fray/engine/content.py#L39)
- **One source of truth for state**: [`Combatant`](../src/fray/engine/battle.py#L58) holds HP, MP, effects, cooldowns; nothing else copies them
- **Legal moves as a list**: [`legal_actions()`](../src/fray/engine/battle.py#L186) and [`act()`](../src/fray/engine/battle.py#L228)
- **Status effects and stacking**: [`apply_effect`](../src/fray/engine/effects.py#L39), ticking in [`_start_turn`](../src/fray/engine/battle.py#L446)
- **Turn order by speed**: [`_new_round`](../src/fray/engine/battle.py#L417)
- **Seeded dice**: [`_strike`](../src/fray/engine/battle.py#L338) rolls dodge, crit, spread from `battle.rng`
- **AI as search**: [`greedy`](../src/fray/engine/ai.py#L50), [`lookahead`](../src/fray/engine/ai.py#L202), [`evaluate`](../src/fray/engine/ai.py#L170)
- **UI on top**: [`BattleScreen`](../src/fray/tui/screens.py#L189) reads the event log and renders it
- **Balance by simulation**: [`balance.py`](../src/fray/balance.py#L18)

## Flashcards

### The old bugs (2019)

Each one has a regression test in [`tests/test_regressions.py`](../tests/test_regressions.py).

<details>
<summary><b>Q:</b> The 2019 Elixer said "fully restored your HP and MP", but the MP bar didn't move. Why?</summary>

**A:** It set a loose local, `player_currentmp = player1.maxmp`, and never touched `player1.mp` ([main.py L180-L185 (2019)](https://github.com/guilyx/battletext/blob/3eb2e89d35282f7f802b6cebef34d79b79eaee96/battle_game/main.py#L180-L185)). The bar read `self.mp`, the "enough MP?" check read the local: two copies of one value drifted apart. Fray keeps MP only on the [`Combatant`](../src/fray/engine/battle.py#L58); the Ether writes `unit.mp` and the test reads it back.
</details>

<details>
<summary><b>Q:</b> Typing <code>5</code> at the 2019 action menu crashed with <code>TypeError: cannot unpack non-iterable NoneType</code>. Why, and what's the structural fix?</summary>

**A:** `player_turn` only handled 0, 1, 2, so 5 fell off the end and returned `None`, which the loop unpacked into four variables ([main.py L92-L196, L284 (2019)](https://github.com/guilyx/battletext/blob/3eb2e89d35282f7f802b6cebef34d79b79eaee96/battle_game/main.py#L284)). Fray makes illegal moves unrepresentable at the edges: the UI only offers [`legal_actions()`](../src/fray/engine/battle.py#L186), the CLI re-asks until the number is in range ([`read_choice`](../src/fray/cli.py#L87)), and `act()` raises `IllegalActionError` on anything else.
</details>

<details>
<summary><b>Q:</b> What was the real crit chance of 2019's <code>randomevent(5)</code>?</summary>

**A:** `randint(0, 100) <= 5`: `randint` includes both ends, so 6 outcomes out of 101, about **5.94%** ([main.py L87-L90 (2019)](https://github.com/guilyx/battletext/blob/3eb2e89d35282f7f802b6cebef34d79b79eaee96/battle_game/main.py#L87-L90)). Fray uses `rng.random() < crit`, which is exactly `crit` because `random()` is uniform on [0, 1). See [`_strike`](../src/fray/engine/battle.py#L338).
</details>

<details>
<summary><b>Q:</b> Why could the 2019 game never print "It's a draw"?</summary>

**A:** Two reasons. Only one HP changed per move and the loop broke right after, so both could never hit 0 together. And the draw check was an `elif` after `if enemy_currenthp == 0`, which would have matched first ([main.py L318-L327 (2019)](https://github.com/guilyx/battletext/blob/3eb2e89d35282f7f802b6cebef34d79b79eaee96/battle_game/main.py#L318-L327)). Fray computes the outcome in one place ([`_check_outcome`](../src/fray/engine/battle.py#L477)) and a draw is real: the round cap runs out. `test_draw_is_reachable` forces one.
</details>

<details>
<summary><b>Q:</b> What did the 2019 <code>nomana</code> flag do?</summary>

**A:** Nothing: it was a local set to `0` at the top of every `enemy_turn` call, so setting it to `1` was lost on return ([main.py L202, L252-L260 (2019)](https://github.com/guilyx/battletext/blob/3eb2e89d35282f7f802b6cebef34d79b79eaee96/battle_game/main.py#L252-L260)). State that must outlive a call belongs on an object. In Fray "can I afford it?" isn't remembered at all: `legal_actions()` recomputes it from `unit.mp` every turn, so the AI can't even see an unaffordable move.
</details>

### The new engine

<details>
<summary><b>Q:</b> Why does the engine never <code>print</code>, and what does it do instead?</summary>

**A:** Every outcome is appended to `battle.log` as an [`Event`](../src/fray/engine/events.py#L25) (kind, text, actor, target, amount, crit). The Textual screen colours them, the plain CLI prints them, the summary screen counts them, tests assert on them. One engine, three front ends, and no test needs to capture stdout.
</details>

<details>
<summary><b>Q:</b> Why are <code>Ability</code> and <code>ClassDef</code> frozen dataclasses but <code>Combatant</code> isn't?</summary>

**A:** Content never changes during a fight, so freezing it ([`model.py`](../src/fray/engine/model.py#L70)) makes "the Mage's Fireball" a value you can share between units, hash, and compare. What changes (HP, MP, effects, cooldowns) lives in one mutable place, the [`Combatant`](../src/fray/engine/battle.py#L58). The AI's `clone()` is a plain `deepcopy` because of that split.
</details>

<details>
<summary><b>Q:</b> Poison is applied three times, then burn twice. What does the unit end up with?</summary>

**A:** One poison at 3 stacks with 3x potency, and one burn with the longer duration and the stronger potency. [`apply_effect`](../src/fray/engine/effects.py#L39): poison stacks (cap 3) and refreshes; everything else refreshes (max turns, max potency). A kind never appears twice, which a hypothesis test checks for any sequence of applications.
</details>

<details>
<summary><b>Q:</b> In what order do things happen at the start of a unit's turn?</summary>

**A:** [`_start_turn`](../src/fray/engine/battle.py#L446): fatigue (after round 15), then poison/burn/regen ticks, then mana regen, then every effect loses a turn (expired ones are removed), then cooldowns count down, and finally a stunned unit loses the turn. So a 1-turn stun costs exactly one turn, and Guard (1 turn) lasts until your next turn.
</details>

<details>
<summary><b>Q:</b> Turn order sorts by speed. Why is the tie-break a seeded coin and not list order?</summary>

**A:** With `sorted(..., key=-speed)` alone, Python's stable sort keeps list order on ties, so in a mirror match team 1 would always act first. [`_new_round`](../src/fray/engine/battle.py#L417) adds a `rng.random()` per unit as a second key: fair, and still reproducible per seed.
</details>

<details>
<summary><b>Q:</b> <code>_strike</code> always draws three random numbers, even when the attack misses. Why?</summary>

**A:** So that the number of draws per action never depends on the outcome. Then a seed replays a whole fight, and changing one rule (say, the dodge formula) doesn't shift every later roll. The AI also gets its **own** `random.Random`, so thinking about a move never consumes the battle's dice (`test_ai_does_not_touch_the_battle_dice`).
</details>

<details>
<summary><b>Q:</b> How much does defense reduce damage, and why that formula?</summary>

**A:** `damage × 100 / (100 + defense)` ([`_mitigation`](../src/fray/engine/battle.py#L327)), with spells counting half the defense. Unlike `damage - defense` it never goes to zero or negative, and each point of defense is worth the same amount of effective HP. Mark (×1.25) and Guard (×0.5) multiply on top; shields absorb after that.
</details>

<details>
<summary><b>Q:</b> The greedy AI scores every move. Why are scores divided by the target's max HP?</summary>

**A:** Units. 20 damage on a 100 HP mage matters more than 20 healing on a 140 HP warrior. Before the scores were normalised ([`_score_on`](../src/fray/engine/ai.py#L85)), the Cleric AI spent almost every turn healing, and a small heal nerf moved Mage vs Cleric from 59% to 98%. Score in "percent of a health bar", the same unit the static `evaluate()` uses.
</details>

<details>
<summary><b>Q:</b> What does the Hard AI actually compute?</summary>

**A:** One-ply expectimax ([`lookahead`](../src/fray/engine/ai.py#L202)): for each legal move, `clone()` the battle under 4 dice seeds, play the move, let everyone else answer with the greedy policy until it's this unit's turn again, and average [`evaluate`](../src/fray/engine/ai.py#L170). Every move faces the same 4 seeds (common random numbers), so it compares moves, not luck. Cost: moves × samples × a few greedy replies.
</details>

<details>
<summary><b>Q:</b> How do you know every battle ends?</summary>

**A:** Two guards: fatigue damage grows every round after 15 (healers can't stall), and a hard cap of 40 rounds ends in a draw ([`_advance`](../src/fray/engine/battle.py#L428)). [`test_properties.py`](../tests/test_properties.py) plays random legal moves for random teams and seeds and checks that it terminates, that HP and MP stay in range, and that the dead carry no effects.
</details>

<details>
<summary><b>Q:</b> In the TUI, why does the enemy move from <code>set_timer</code> and not <code>time.sleep</code>?</summary>

**A:** Textual runs one event loop. `sleep` would freeze rendering and input; [`next_turn`](../src/fray/tui/screens.py#L245) schedules `enemy_move` instead, so the screen redraws in between. The menu reacts through messages (`OptionList.OptionSelected`, `OptionHighlighted`) handled with `@on(...)`, and keys through `BINDINGS`. Tests pass `delay=0` and drive it all with `pilot.press`.
</details>

<details>
<summary><b>Q:</b> How was the balance tuned, and what's surprising about it?</summary>

**A:** [`balance.py`](../src/fray/balance.py#L18) plays N normal-vs-normal duels per pairing, half with each side first, and prints the matrix. Numbers were tuned by coordinate descent on HP, main stat and defense, minimising the worst pairing. Surprise: duels are near-deterministic, so one stat point can flip a matchup from 30% to 70% (an extra hit to kill). Spread (±15%) and crits smooth it; structural fixes (healing cut by poison/mark, sure-hit Bash) mattered more than numbers.
</details>

<details>
<summary><b>Q (interview):</b> Design a turn-based battle system. What are the core types?</summary>

**A:** What Fray does: static content (`ClassDef`, `Ability`, `ItemDef`), mutable state (`Combatant`, `Battle`), moves as data (`Action(kind, key, target)`), one function that lists legal moves and one that applies a move and returns events. Human and AI are both "something that picks from `legal_actions()`", which is the Strategy pattern without a class hierarchy. The 2019 code had `player_turn` and `enemy_turn` duplicating the rules instead.
</details>

<details>
<summary><b>Q (interview):</b> How do you test code that is random and interactive?</summary>

**A:** Inject both. The battle takes a seed (or a stub `Random`, see `FixedDice` in [`conftest.py`](../tests/conftest.py)); the CLI takes `ask`/`say` functions; the TUI is driven by Textual's `run_test()` pilot. Then: exact tests with stubbed dice, property tests with hypothesis for invariants, statistical tests for rates, and a full game by keypresses with a fixed seed.
</details>

## Try it yourself

1. **Add a sixth class.** A Paladin (the 2019 README's wishlist) with a heal and a stun.
   <details><summary>Hint</summary>One <code>ClassDef</code> in <code>content.py</code>, then <code>python -m fray.balance --games 400</code> and tune until no cell is under 35%.</details>
2. **Add "confused" (from the 2019 <code>ideas.txt</code>):** 50% chance to hit a random target.
   <details><summary>Hint</summary>New <code>EffectKind</code>, then in <code>act()</code> swap the target before resolving. Keep the number of dice rolls fixed.</details>
3. **Show expected damage in the target picker.**
   <details><summary>Hint</summary><code>battle.expected_hit(actor, target, ability)</code> is already there; add it to the target option text in <code>pick_target</code>.</details>
4. **Make Hard look two plies ahead** and measure it against the one-ply version.
   <details><summary>Hint</summary>Recursion in <code>lookahead</code> with a depth argument; cap the branching (top 4 greedy moves) or it explodes. Compare with <code>win_rate()</code> from <code>tests/test_ai.py</code>.</details>
5. **Network play** (the 2019 "local server" wish).
   <details><summary>Hint</summary>The engine is deterministic per seed: send only the seed and each <code>Action</code>, never the state. Both sides replay the same fight.</details>

## How the demo is made

The README GIF is a real game: [`scripts/record_demo.py`](../scripts/record_demo.py) drives the app with Textual's pilot, picks the player's moves with the greedy AI, types them as keypresses and saves an SVG per step. [`scripts/render_frames.mjs`](../scripts/render_frames.mjs) turns the SVGs into PNGs with Playwright, then ffmpeg joins them (`concat` demuxer for the per-frame durations, `palettegen`/`paletteuse` for the GIF).

## Go deeper

- Robert Nystrom, *Game Programming Patterns*: Game Loop, Command, State, Event Queue
- Russell & Norvig, *Artificial Intelligence: A Modern Approach*: adversarial search, expectiminimax
- Python docs: [`random`](https://docs.python.org/3/library/random.html) (`random()` is [0, 1), `randint` includes both ends) and [`dataclasses`](https://docs.python.org/3/library/dataclasses.html)
- [Textual guide](https://textual.textualize.io/guide/): events and messages, CSS, testing
- [Hypothesis docs](https://hypothesis.readthedocs.io/): property-based testing
