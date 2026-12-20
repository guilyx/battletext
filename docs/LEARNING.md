# Learning notes: battletext

A 2019 side quest: a Final-Fantasy-style turn-based duel in the terminal, written to practise Python classes, game loops and randomness. After reading this you'll know how the turn loop works, where its state lives, and the handful of real bugs that make great interview material.

Run it from the repo root: `python3 -m battle_game.main` (the package import in `main.py` fails if you `cd battle_game` first).

## Concept map

```mermaid
flowchart LR
  A[Character class<br/>HP, MP, attack, spells] --> C[Turn loop<br/>who = 1 / 2]
  B[Item class<br/>potion, elixer, offense] --> C
  C --> D[player_turn<br/>menu input]
  C --> E[enemy_turn<br/>random AI]
  D --> F[RNG: damage ranges,<br/>5% crit]
  E --> F
  D --> G[printstats<br/>ANSI health bars]
  E --> G
```

- **Character model** (HP/MP, clamped heal and damage, spell table): [`Classes/CharacterClass.py`](../battle_game/Classes/CharacterClass.py#L29-L49)
- **Items as plain data objects**: [`Classes/Inventory.py`](../battle_game/Classes/Inventory.py)
- **Turn loop** (random first player, alternate, stop at 0 HP): [`main.py`](../battle_game/main.py#L279-L314)
- **Player turn** (Attack / Magic / Items menu): [`main.py`](../battle_game/main.py#L92-L196)
- **Enemy "AI"** (coin flip between attack and a random spell): [`main.py`](../battle_game/main.py#L199-L265)
- **Randomness** (`randrange` damage spread, crit roll): [`CharacterClass.py`](../battle_game/Classes/CharacterClass.py#L54-L60), [`main.py`](../battle_game/main.py#L83-L90)
- **Terminal UI** (ANSI colour codes, text health bars): [`ColorsBook`](../battle_game/Classes/CharacterClass.py#L18-L26), [`printstats`](../battle_game/Classes/CharacterClass.py#L146-L198)

## Flashcards

<details>
<summary><b>Q:</b> How is the first player chosen, and how do turns alternate?</summary>

**A:** `whoplays()` returns `randint(1, 2)` (both ends inclusive). The `while True` loop runs the player block if `who == 1`, sets `who = 2`, then the enemy block runs in the same iteration and sets `who = 1`. The loop `break`s as soon as either HP hits 0. See `main.py` ~L279.
</details>

<details>
<summary><b>Q:</b> What's the real crit chance of <code>randomevent(5)</code>?</summary>

**A:** Not 5%. `randint(0, 100)` has **101** outcomes and `<= 5` accepts 6 of them: 6/101 ≈ **5.94%**. Classic off-by-one from `randint` being inclusive on both ends. `random.random() < 0.05` would be exactly 5%. (`main.py` ~L87)
</details>

<details>
<summary><b>Q:</b> <code>generate_damage()</code> for attack 750: what range can it return?</summary>

**A:** `random.randrange(740, 760)` → 740 to **759**. `randrange` excludes the upper bound, so the spread is not symmetric. Spells do the same with ±10% (`get_spelldamage`, `CharacterClass.py` ~L57).
</details>

<details>
<summary><b>Q:</b> Spot the bug: the Elixer says "fully restored your HP and MP", but the MP bar doesn't move. Why?</summary>

**A:** `main.py` ~L182 sets the local `player_currentmp = player1.maxmp` but never touches `player1.mp`. The bar (`printstats`) and `consumed_mp` read `self.mp`, while the "enough MP?" check reads the local. Two copies of the same state drift apart. Fix: one source of truth, e.g. `player1.mp = player1.maxmp`. You can see it in the screenshot in the PR: HP goes to 4700/4700, MP stays 500/800.
</details>

<details>
<summary><b>Q:</b> Why is passing <code>player_currenthp, enemy_currenthp, …</code> in and out of every turn function a design smell?</summary>

**A:** The `Character` objects already own `hp` and `mp`. Mirroring them in four loose variables doubles the state and creates bugs like the Elixer one. Better: pass the characters, let methods mutate them, and read `player1.hp` directly.
</details>

<details>
<summary><b>Q:</b> What happens if you type <code>5</code> at "Choose your action"?</summary>

**A:** Crash: `TypeError: cannot unpack non-iterable NoneType object`. `player_turn` only handles 0, 1, 2; any other number falls off the end and returns `None`, which the loop tries to unpack into four variables. Typing `abc` raises `ValueError` from `int()`. Input validation is missing everywhere (`choose_action`, `choose_spell`, `choose_item`).
</details>

<details>
<summary><b>Q:</b> Can the game ever end in a draw?</summary>

**A:** No. Only one character's HP changes per move and the loop checks after every move, so both can't reach 0 together. The draw branch is also unreachable for a second reason: it's an `elif` after `if enemy_currenthp == 0`, which would already have matched (`main.py` ~L326). Order your conditions most-specific first.
</details>

<details>
<summary><b>Q:</b> What does the <code>nomana</code> flag in <code>enemy_turn</code> actually do?</summary>

**A:** Nothing. It's a local set to `0` at the top of every call, so `nomana == 0` is always true and setting it to `1` is lost when the function returns. State that must survive between turns has to live outside the function (on the enemy object, for instance).
</details>

<details>
<summary><b>Q:</b> Which spells can the enemy cast?</summary>

**A:** `randint(0, 4)`: Fire, Thunder, Hurricane, Quake, Blizzard. All "Offense", so the enemy's heal branch is dead code. It also prints the name from `player1.get_spellname(...)`; that works only because every `Character` gets the same spell list in `__init__`.
</details>

<details>
<summary><b>Q:</b> How are the health bars drawn?</summary>

**A:** `ticks = hp / maxhp * 25`, then a `while ticks > 0` loop appends `█` and subtracts 1, then pads with spaces to 25. Because it loops while the value is still above 0, a fractional tick rounds **up** (1 HP left still shows one block). Colours are raw ANSI escapes from `ColorsBook` (`\033[92m` green, `\033[0m` reset).
</details>

<details>
<summary><b>Q:</b> Which declared stats are never used?</summary>

**A:** `dfs` (defense) is stored but never read. `player2` (BOB) is created but never fights. `superpotion` and `ether` are built but never put in an inventory, and the enemy's items (including `megapotion`) are never used because `enemy_turn` only attacks or casts. The README's "What's next" lists defense as a todo.
</details>

<details>
<summary><b>Q:</b> Why does <code>python3 main.py</code> inside <code>battle_game/</code> fail?</summary>

**A:** `main.py` does `from battle_game.Classes...`. Python puts the script's own folder on `sys.path`, not its parent, so the package `battle_game` isn't findable. Run `python3 -m battle_game.main` from the repo root. Bonus: all game logic runs at import time (no `if __name__ == "__main__":`), so you can't import `main.py` in a test without starting a game.
</details>

<details>
<summary><b>Q (interview):</b> Design a turn-based battle system. Which classes would you have?</summary>

**A:** A common answer: `Character` (stats, `take_damage`, `heal`), `Action` (strategy pattern: `Attack`, `Cast(spell)`, `Use(item)`, each with `execute(actor, target)`), `Controller` (human menu vs AI, same interface), and a `Battle` loop that asks the current controller for an action. Here, `player_turn` and `enemy_turn` duplicate the action logic; with `Action` objects the enemy and player would share it.
</details>

<details>
<summary><b>Q (interview):</b> How do you unit-test code that uses randomness and <code>input()</code>?</summary>

**A:** Inject the dependencies. Pass an `rng = random.Random(seed)` instead of calling module-level `random`, and pass an input function (or a `Controller`) instead of calling `input()`. In tests, seed the RNG or stub it, and feed scripted moves. That's how the PR's screenshot was made: a seeded run with scripted keypresses.
</details>

<details>
<summary><b>Q:</b> Expected damage of a basic attack with atk = 750 and the crit rule?</summary>

**A:** Base mean ≈ 749.5 (740..759). Crit (p = 6/101) multiplies by `randint(2, 3)`, mean 2.5. E[dmg] ≈ 749.5 × (1 − p + 2.5p) = 749.5 × (1 + 1.5 × 0.0594) ≈ **816**. Expected-value reasoning is how you balance classes.
</details>

## Try it yourself

1. **Fix the Elixer.** Make it restore `player1.mp` so the bar refills.
   <details><summary>Hint</summary>Set the object's field, then return/print from the object, not the local variable.</details>
2. **Validate input.** Re-ask on anything that isn't a valid index.
   <details><summary>Hint</summary>A helper <code>ask_index(prompt, n)</code> with a <code>while True</code> and <code>try/except ValueError</code>.</details>
3. **Use defense.** Make `damage_taken` subtract something based on `dfs`.
   <details><summary>Hint</summary>Keep a floor, e.g. <code>max(1, dmg - dfs)</code> or a percentage reduction <code>dmg * 100 / (100 + dfs)</code>.</details>
4. **Make it testable.** Wrap the top-level code in `main()` and pass a seeded `random.Random`.
   <details><summary>Hint</summary>Add <code>if __name__ == "__main__": main()</code>, then write a pytest that plays three scripted turns.</details>
5. **Smarter enemy.** Heal when below 30% HP, otherwise pick the spell with the best damage per MP it can afford.
   <details><summary>Hint</summary>Filter <code>self.magic</code> by <code>cost &lt;= self.mp</code>, then <code>max(..., key=lambda s: s["damage"] / s["cost"])</code>.</details>

## Go deeper

- Python docs: [`random`](https://docs.python.org/3/library/random.html) (note `randint` vs `randrange` bounds)
- Python docs: [Modules and packages, `-m`](https://docs.python.org/3/tutorial/modules.html)
- Robert Nystrom, *Game Programming Patterns* (Game Loop, State, Command chapters)
- Gamma et al., *Design Patterns* (Strategy and Command)
- [ANSI escape codes](https://en.wikipedia.org/wiki/ANSI_escape_code) (SGR colour parameters)
