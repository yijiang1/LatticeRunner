# Lattice Runner — Game Design Document

**Status:** single-file prototype at [`index.html`](index.html) — open directly in a browser, no build step. Served into the PtychoHub Kids section through a proxy route, the same way [TheBrilliantFacility](https://github.com/yijiang1/TheBrilliantFacility) and [GravityQuest](https://github.com/yijiang1/GravityQuest) are — except this repo is private for now, so that route uses the authenticated GitHub Contents API and is session-gated, and the card is contributor-only. Pushing to `main` updates the game for contributors; making the repo public is what ships it to everyone.

## Concept

A 2D platformer where the player controls a scanning probe moving across an atomic lattice reconstructed via electron ptychography. Atom columns are jump platforms. The signature mechanic: atoms start as faint unresolved ghosts and only become solid once the probe lingers nearby long enough — mirroring how a real ptychography reconstruction is built up scan-position by scan-position, not revealed all at once.

The goal is not a numeric completion percentage. Every sample has a true reconstruction image, and resolving an atom develops its patch of it, so the payoff is literally watching the hidden picture emerge as you play.

The tension comes from the central bargain of electron microscopy: **to see an atom you must hit it with electrons, and the electrons destroy it.** You carry one specimen's worth of dose, and everything that goes wrong — including falling off the lattice — is paid for out of it. Proximity is what resolves an atom and proximity is what knocks it out — the same act, two consequences — so there is no separate "hazard" system bolted on. How much of the picture you get to see before the beam runs out is the score.

Inspired by the research pass on platformer design (Celeste, Super Mario Bros, Spelunky, Hollow Knight, Braid — see conversation history / commit context): movement forgiveness is the invisible foundation, goals should be concrete rather than an abstract meter, and risk/reward needs to be tightly coupled rather than decorative.

---

## Core Mechanics

### The probe (player character)
Drawn as the ray diagram it actually is, with a face. Electrons come down a converging cone and everything they were going to be ends up in one bright drop at the focus; what gets through goes on toward the detector. The drop is the body, and its feet are drawn exactly where the collision box puts them.

Character comes from cheap tricks on top of that. The cone trails behind the drop like hair and bends as it moves, the body rides a spring that jumps and landings kick, a short ribbon shows where it has been, and it blinks and looks where it is going. What the beam is doing is on its face: it sleeps while the beam is blanked, with the cone gone and the light out of the glass; it looks alarmed when the worst column in range is close to going, while the beam runs from ice through white to ember; and it is pleased when it finds something. None of this is visible to the simulation. `paintCone()` and `paintDrop()` take a canvas and a description rather than reading the run, which is how the title, the field guide and the designer draw the same character.

The probe is also the lamp. The pool of light around it is the scan field at its true radius, so the edge of the light is the edge of the instrument: inside it columns converge and take dose, outside it nothing happens. When the beam is on and there is nothing left in range to learn, that edge turns the colour of cost.

### Movement
Standard run/jump with forgiveness layered on top so input feels answered rather than frame-perfect:
- **Coyote time** (0.12s) — jump still fires briefly after walking off a ledge
- **Jump buffering** (0.12s) — a jump press slightly before landing queues up and fires on landing
- **Variable jump height** — releasing jump early clamps upward velocity, giving a short hop instead of the full arc
- **Heavier fall gravity** (1.6×) — snappier descent than the rise

Horizontal motion is acceleration plus damping, and the damping is resolved
per second (`vx *= FRICTION ** (dt·60)`), not per frame. A raw per-frame
`vx *= 0.82` made top speed a function of refresh rate — 237 px/s at 30 Hz,
118 at 60, 49 at 144 — and above about 90 Hz the probe could no longer clear a
lattice gap at all, so the game was quietly unplayable on a 120 Hz display.
Top speed is now ~120 px/s from 30 Hz to 144 Hz — 117 px/s measured. Note that
`MOVE_SPEED` (260) is the *clamp*, not the speed: damping settles the probe at
about half of it, so the clamp and the acceleration have to be scaled together
or an upgrade that raises one is invisible. Both the clamp and the acceleration
also take an airborne multiplier, which is the only lever the beam-shift
deflectors pull — see **The upgrades**.

`JUMP_VELOCITY` is 700, up from 640. The 640 jump was tuned when rows were
90px apart; once they moved to 120px its 114px apex could not reach the row
above at all, so a stock instrument could only ever go down, every vacancy was
a one-way drop, and no bot profile cleared any sample on stock (0 of 240 runs).
700 puts the apex at 136px — one row up with about 16px to spare, two rows only
with PZT 3 (252px) — which is the ladder the upgrade copy always promised.
Climbing is a real move rather than a free one: the column above overhangs the
pad, so the way up is straight through the gap beside it from the middle of the
pad, drifting over at the top of the arc.

Every gap along a row has a column of the row above hanging directly over it
(rows are offset half a pitch), so a full jump between neighbours bonks it. The
short hop the jump cut gives you is the move; the full jump is for climbing.

A run waits for its first key — beam off, clock stopped — and **Esc** or **P**
pauses rather than abandons. Losing window focus also pauses a run that has
started: releasing every key turns the beam back on, so an unattended run used
to sit there cooking the column under the probe.

Coyote time and jump buffering are both in, and measurement says neither one
matters here (sweeping coyote from 0.08s to 0.35s moved unpractised survival by
less than the noise). What decides whether a jump lands is the gap geometry,
not the input window — see **Balance** below.

Landing uses a **swept** test rather than a discrete overlap. A column top is
only ~24px tall and at terminal fall speed a single 33ms frame carries the probe
53px — clean through it, with a box test seeing nothing at either end. If the
probe started the frame above the top and finished below it, it landed,
whatever the boxes say now.

### Resolve-by-proximity
Each unresolved atom has a `resolveProgress` (0–1) that:
- builds while the probe is inside the circular scan field, taking `RESOLVE_TIME` (0.5s) of continuous presence to complete. Its 175px radius is the equal-area replacement for the briefly tested 150×200px ellipse, keeping total coverage nearly constant without making the aperture visually dishonest
- decays at 2.2× the build rate if the probe leaves before finishing (leaving early costs real progress, not just time)
- once complete, permanently resolves the atom into a solid platform; the patch of the reveal image around it develops along with it

This is deliberately not instant — it's the "cost" that turns exploration into a pace-yourself decision rather than a free trigger.

Visually an unresolved site is *the column itself at a worse information limit*: the same bead, defocused, dim and mostly grey, pulling into focus, brightness and colour as `resolveProgress` builds. There is no meter — the image quality **is** the meter, which is how you read a real reconstruction: blurred and faint means not enough data yet, sharp and bright means the column is solved. (The colour comes last on purpose. Which element a column is cannot be read off a blur.) Around it, residual speckle plays the noise floor and thins out as the signal comes up, and the site wanders about its true position with amplitude `(1-p)²` until the phase settles. Completing it snaps the bead in with an overshoot, a spark burst and an expanding ring.

This replaced a circular progress arc, and the arc was the wrong instrument twice over. It read as a cooldown timer rather than as convergence, and it collided with the dose ring — two arcs around the same column, one meaning *dwell longer* and one meaning *get away*. Moving resolve progress into focus and brightness leaves the arc vocabulary to mean exactly one thing: heat. What the player still needs to know while they wait is not how sharp the column is but whether it will hold them yet, so the ledge answers that: it draws itself outward from the middle of the column, and the column takes weight at the moment the ledge is whole. The ledge is the collision box's top edge at its true width, which nothing on screen used to show.

### Dose (self-inflicted risk)
The probe deposits dose into **every** atom within its radius, not just the one it's standing on, at a rate falling off with distance the way a real beam profile does. Inside the field, deposition and annealing both run and what the arc shows is the net; outside it, nothing runs at all:

```
d² = dx² + (dy · DOSE_DEFOCUS)²
in field:      rate = DOSE_PEAK / (1 + d² / DOSE_FALLOFF²) - DOSE_ANNEAL
in field, blanked: rate = -DOSE_ANNEAL
out of field:  rate = 0          (frozen — the reading holds)
```

Standing on an atom is simply the closest you can physically get, so it cooks fastest (1.97s measured for carbon); a neighbour one lattice spacing away still takes dose, at roughly 1/3 the rate.

Two details in that formula are load-bearing, and both were added to fix the same bug.

**Everything happens inside the field, and only inside it.** Annealing used to be unconditional — it ran on every atom in the specimen, everywhere, forever. That fixed the original ratchet (inside 150px the arc could climb but never fall, and it flipped sign at a hard edge: an atom at 149px gained dose, one at 151px lost it), but it introduced a worse problem in the other direction: a column you had cooked to 90% quietly healed itself back to zero while you were three rows away, so the ring was never a record of what you had actually done to the specimen — only of what you were doing to it right now.

Now the field is the switch for both terms. Inside the radius the gauge is live and reads the net, so backing off still registers on the ring immediately and far enough out the arc winds down with the beam on. The moment a column leaves the field its dose **freezes exactly where you left it** — no forward, no backward, however long you are gone — and it is still sitting there when you jump back. This is also what a real accumulated dose does: the specimen does not un-irradiate itself because the scan moved on. The ring becomes a record of damage you can leave behind and come back to read, which is the whole point of it being drawn on columns you are not standing on.

The one consequence to keep in mind while tuning: dose is now genuinely cumulative across a run. There is no global relief valve, so a route that grazes the same column four times pays for all four passes, and BLNK (which buys anneal rate) only helps a column while it is in range — which is where the damage is being done anyway. The warning ring is likewise scoped to in-field columns, or a single frozen 0.9 three rows back would pin it on for the rest of the run.

**Vertical distance counts double.** The probe is focused *in* the specimen plane; leaving that plane defocuses it, and a defocused probe spreads the same current over a much larger disc, so the dose density on any one column collapses. `DOSE_DEFOCUS` (2.0) is the factor vertical offset counts for. Without it the entire 0.62s jump arc stays inside the beam's waist — apex is only 114px up, against a 70px falloff — so the gauge you are jumping to escape keeps filling while you are airborne. Measured on a carbon at the warning threshold, a jump straight up used to add **+0.126** of the limit and could knock the column out from under the probe mid-flight; it now adds **+0.004**, and the arc visibly stalls and dips at the apex.

The asymmetry is deliberate rather than incidental: horizontal collateral is the mechanic the balance rests on (see the sweep-speed table below), so it is left alone, while vertical escape is the one verb the player has besides blanking. `DOSE_PEAK` was raised 1.1 → 1.7 to hold the standing knock-out time at the designed ~2s once the anneal term became unconditional.

Past its tolerance an atom **knocks out**, and knock-out is permanent. The column flickers for `DAMAGE_COLLAPSE / vib` seconds — long enough to feel it go, and to give anyone standing on it a moment to leave — and then it is gone for the rest of the run. A displaced atom does not return to its site, so the lattice you damage stays damaged: the platform is not coming back, and the hole you made is now part of the level.

**Holes grow.** An atom on the rim of a hole has lost neighbours, and an
under-coordinated atom is displaced at a lower threshold than one in the bulk —
in graphene roughly 15 eV at an edge against 21 in the sheet. When a column
leaves, everything within one pitch of it (`EDGE_REACH`) takes `EDGE_WEAKEN`
(0.72) of its tolerance, once, and wears a dotted warm ring. That is why a hole
in a real 2D crystal grows under the beam instead of sitting still, and it is
what makes hBN's holes spread along the boron.

**Columns are stacks.** A site may carry `n` atoms in its projected column. Past
tolerance the beam sputters one: the column thins (`r` ×0.84, intensity ×0.62),
its dose resets — the atom left behind has a threshold of its own — and it stays
standing until the last one goes. MoS₂'s sulfur sites are `n: 2`, so an S₂
column becomes a monovacancy before it becomes a hole; a second, tighter rim
marks a stack. Every shipped sample but MoS₂ is `n: 1`, where this is identity.

This is dynamic, not pre-scripted — any atom can become a hazard, including one the probe is still trying to resolve. Dose renders as an arc winding around the column, a gauge filling toward knock-out, and it renders on unresolved atoms too, so you can watch yourself damaging the thing you're mid-way through revealing. Knock-out cracks the bead, kicks a shockwave and embers out of it, shoves its neighbours and shakes the frame, and the atom leaves the way the beam was going: down, to the detector. Mid-collapse the column reads warm and dashed; once emptied it goes cool and hollow, so "still going" and "gone for good" never look alike.

### The dose budget
A run carries `DOSE_BUDGET` (100) units of dose, before instrument upgrades. A real beam runs at fixed current, so total electrons spent is just beam-on time — the budget is a clock, but one the player controls rather than one that runs regardless. It is also what falling is paid out of, which is what finally made it the binding constraint.

100 is measured, not estimated — see **Balance** below.

A run ends one of three ways, none of which is a failure screen — the report and the upgrade pick are earned by what the scan recovered, however it stopped:
- **Reconstruction solved** — `WIN_FRAC` (85%) of the lattice phased; the report says what it cost.
- **Beam exhausted** — the electrons ran out; the report says how much of the lattice you got, and points at blanking.
- **Probe lost** — the probe struck the detector with too little beam left to recover.

### Losing the probe, and getting it back
The lowest atom row sits ~470px above the detector plane and a full jump clears
~110px, so there is no climbing back out under your own power. Falling used to
end the session outright, and that turned out to be the single worst thing about
the balance: **every** measured run, at every skill level the harness could
model, ended on *Probe lost* with 75+ of its 100 electrons unspent. The resource
the entire game is about was never the thing that ran out.

A real operator who loses the probe does not throw the specimen away. They
retract the stage, re-insert, re-find focus — and that costs beam time. So does
this. Hitting the detector spends `REALIGN_COST` (12) electrons and puts the
probe back over the **nearest column still standing to where it went down**,
not the spawn: falling is meant to cost electrons, not progress, and sending
the player back across specimen they have already paid to scan would charge
them twice for one mistake. The beam stays blanked for `REALIGN_GRACE` (0.7s)
while the stage settles, so you are never billed for frames you did not choose.

Re-finding focus also re-images the footholds either side of the new position
(everything within 1.15 pitches, undosed). Without it the probe was set back
down on the frontier column with the beam forced off, stepped forward into
lattice it had never seen, and fell again: an expert bot was measured paying for
seven re-insertions in a row off the same column, which is the trap a human
holding a direction key walks into too. It is deliberately one pitch wide, not
one field: a full field of free coverage made falling the fastest way to scan in
the 30-second mode, where electrons cost nothing and a fall costs 0.7s — an idle
probe holding one direction phased half the lattice that way.

The session still ends down there in two cases, and the report says which: there
is not enough beam left to pay for the re-align, or there is no resolved,
undamaged column left to come back to. Knocking out the column you are standing
on is a real way to fall, which is what ties the dose model to the platforming —
it is now expensive rather than terminal.

### What counts as solved
A reconstruction is not called solved when every column is perfect; it is called
solved when the structure is unambiguous. Requiring all 152 columns made
"complete" a bar the base instrument could not clear at any skill level, which
turned the win state into decoration. `WIN_FRAC` is 0.85, drawn on the HUD
meter as a tick so the goal is visible from inside the run rather than being a
percentage in a sentence on the results.

### Balance (measured)

Numbers below come from driving the shipped simulation headlessly at a fixed
timestep, not from a feel judgement.

#### At BALANCE_VERSION 7 (current)

Measured with `?balance=1` at 60 Hz, 8 seeded runs per cell. Two instruments do
the measuring, and they answer different questions:

- the **coverage floor** rides chosen rows end to end at 117 px/s with the beam
  on (the probe is carried along the row, so it measures what coverage costs,
  not whether the platforming allows it) and reports the cheapest set of rows
  that solves the sample. It is each sample's `par`, rounded up to five;
- the **planner** profile is a practised player: it walks a route column by
  column, picking each next column for the new lattice it brings into the
  field, waits at the frontier, hops low under a ceiling, climbs straight up
  through the gap, and blanks whenever nothing unconverged is near. The three
  reflex profiles (novice / intermediate / expert) sweep with characteristic
  timing error and fall into unconverged rows often enough that they measure
  clumsiness rather than the budget.

| Sample | Tier | Floor (e⁻) | Rows | Planner, stock | Reflex bots, stock | Reflex bots, max rig |
|---|---|---|---|---|---|---|
| Silicon [110] | Intro | 22.3 | 1, 3 | stalls (bot) | 37–74%, 0–12% solve | 100% solve, 11–16 e⁻ |
| Doped 2D lattice | Intro | 36.8 | 1, 4 | **solves, 51 e⁻, 0 falls** | 31–38% | 100%, 30–45 e⁻ |
| h-BN | Core | 39.0 | 1, 4, 5 | 42% (stalls) | 20–38% | 100%, 40–61 e⁻ |
| MoS₂ | Core | 37.3 | 1, 4 | **solves, 49 e⁻, 0 falls** | 29–40% | 100%, 30–46 e⁻ |
| Au on a-C | Advanced | 35.5 | 1, 4 | 24% | 28–30% | 100%, 45–49 e⁻ |
| Scandate | Advanced | 34.7 | 2.2, 5.2 | 32% | 26–33% | 88–100%, 32–35 e⁻ |
| NaNbO₃/DyScO₃ | Advanced | 32.4 | 1, 4 | 48% | 33–41% | 0–50% |
| LiCoO₂ | Expert | 31.2 | 1, 4 | 73% | 36–41% | 75–100%, 27–43 e⁻ |
| ZSM-5 | Expert | 38.9 | 1.5, 4.9 | stalls (bot) | 24–33% | 25–62% |
| WSe₂ | Expert | 40.7 | 1.9, 4.6 | 15% | 26–33% | 100%, 33–37 e⁻ |

What it says. The economy holds everywhere: every floor sits at 22–41 of the
100 electrons, so a solved run has 60-odd electrons of slack for routing and
falls, and what separates the samples is footing. A practised route solves the
carbon sheet and MoS₂ on a stock instrument with half the budget left and no
falls — the planner's 51 electrons against a 37 floor — which is the claim the
stock board rests on. The reflex bots still fall four to seven times a run on
stock, each fall twelve electrons, which is why they never get there; a full
rig (and AUTO in particular) is what carries a clumsy run through.

The planner stalls on two things it was not built for — the paired columns of
silicon's dumbbells and the rings of the zeolite — so those rows say "stalls
(bot)", not anything about the level. Silicon has the lowest floor, the widest
pads and the smallest gaps of any sample, and the reflex bots reach their
highest coverage there.

**What each upgrade is worth now**, on the carbon sheet, stock otherwise:

| Line at level 3 | Planner e⁻ to solve | Expert: solves / coverage |
|---|---|---|
| stock | 51.0 | 0% / 38% |
| FOV | 28.5 | **100%** / 86% |
| SCAN | 29.7 | 0% / 35% |
| SPRS | 33.7 | 0% / 40% |
| DED | 35.5 | 25% / 82% |
| GPU | 35.9 | 12% / 68% |
| SHFT | 41.5 | 0% / 11% |
| PZT | 56.5 | 0% / 31% |
| 80 kV, CRYO, BLNK, AUTO | 51.0 | 0% / 36–42% |
| all eleven | 10.3 | 100% / 86% |

80 kV, CRYO, BLNK and AUTO do nothing for the planner because it neither
lingers nor falls: they are the lines that forgive mistakes, and their value is
in the runs that make them. FOV is still the line that matters most to a sloppy
player — a wider field converges the frontier before you reach it — and is the
first candidate if playtests say the draft is lopsided. A fully rigged
instrument solves the carbon sheet for ten electrons; that is the endgame the
medals and the shared board's stock column exist to give a finished rig
somewhere to go.

The tables below are from BALANCE_VERSION 6 and earlier, under the 640 jump
and older bots. They are kept because they are what the constants were first
set against; their absolute numbers are no longer current.

#### Earlier measurements (BALANCE_VERSION ≤ 6)

**What coverage costs.** Riding a single row from one end of the specimen to the
other converges about half the lattice, because the scan field reaches one row
up and one row down (formerly a 150px circle, now a 175px circle after the
vertical-spacing change):

| Route | Reconstructed | Electrons |
|---|---|---|
| row 1, end to end | 49% | 21 |
| row 4, end to end | 55% | 20 |
| rows 1 then 4 | **86% — solved** | **33** |
| rows 1, 3, 5 | 86% | 41 |
| rows 0, 2, 4 | 86% | 50 |

So the theoretical floor for a solved reconstruction is 33 electrons: two rows,
ridden end to end, at speed. That is the number `DOSE_BUDGET` of 100 is set
against — it leaves room for about three falls and a lot of imperfect routing,
and no more. At the old 130 even naive play cleared the lattice with headroom,
which made the game's central resource inert.

Speed matters because the budget is a clock: the same two-row sweep costs 55
electrons at 70 px/s and 20 at 200 px/s.

**Knock-out only punishes lingering.** Sweeping a row at top speed (~120 px/s)
destroys nothing. At 90 px/s it costs nothing either; at 70 px/s it costs 36
columns. The dose model therefore reads as "keep scanning, don't hover", which
is the intended lesson — and the net-rate change above deliberately did not
soften it, because the punishment is horizontal and the change is vertical.

**Difficulty is gap geometry, not input forgiveness.** Columns sit on a 90px
pitch. At the original collision width (`r · 2.3` ≈ 40px) the gaps were 50px —
wider than the platforms — while a full jump from a 40px runway reaches only
65–75px, and a missed platform is fatal because unconverged lattice is not
solid and cannot be converged on the way past (0.5s of dwell, under 0.3s in
range at fall speed). Widening the standable top measurably lengthens an
unpractised run:

| Collision width | Platform / gap | Median survival |
|---|---|---|
| `r · 2.3` | 40 / 50px | 3.1s |
| `r · 2.7` (current) | 46 / 44px | 3.9s |
| `r · 3.2` | 55 / 35px | 5.4s |
| `r · 3.6` | 62 / 28px | 6.4s |

2.7 is the current setting: it is still visibly a lattice of separate columns,
and the standable top stays inside the glow already drawn around each sphere.
There is clearly more room to move here if playtesting says the opening is
still too steep.

Rows now use a 120px vertical pitch while retaining the tuned 90px horizontal
pitch. Resolved columns remain solid from every direction; a briefly tested
one-way-platform rule was removed because it made upward jumps visibly pass
through atoms. The wider rows reduce overhead collisions without widening the
gaps the stock jump was measured against.

**Falling is now what the budget is spent on.** With stage re-insertion in, the
same routes play out completely differently. Each row below is the median of 15
page loads (the three drift atoms take a random phase per load, so single runs
are noisy — noisier than the earlier 7-load samples made it look, which is why
this table is quoted with its spread), driven by a route-following bot at a
fixed timestep:

| Bot | Reconstructed | Electrons | Knock-outs | Falls | Endings (of 15) |
|---|---|---|---|---|---|
| routed, blanking | 84% (60–86) | 90 | 0 | 4 | solved 5, route ran out 6, lost 2, exhausted 2 |
| routed, beam always on | 76% (57–80) | 94 | 2 | 3 | lost 12, exhausted 3 |
| loose jump timing, blanking | 86% (77–86) | 78 | 0 | 3 | **solved 13**, exhausted 2 |
| loose timing, beam always on | 57% (51–63) | 96 | 20 | 2 | lost 14, exhausted 1 |
| random inputs (n=200) | 5% | 94 | — | 7 | lost 178, exhausted 22 |

Two things fall out of this. Blanking is worth roughly 30 percentage points and
twenty columns of the specimen, which is the lesson the game exists to teach.
And a bot that falls four times has spent 48 of its 100 electrons on
re-alignment rather than on looking at anything. That is the whole feedback loop,
so it is told twice: *12 electrons to refocus* is written over the probe at the
moment it is charged, and the results count the falls beside the electrons.

The unconditional-anneal change moved these (measured before dose was made cumulative — see the field-gating note above, which has not been re-measured): the routed rows gained 2–4 points
and the routed-with-blanking bot went from solving 2 runs in 7 to solving all 7.
That is the cost of making the gauge honest, and it lands entirely on players
who are already routing well. The unblanked rows barely moved, so the gap the
game is built around survived intact.

Before the change, the same panel was 100% *Probe lost* at 14–53s with 60–80
electrons still in the tank. Now the endings are a real mix and every run uses
most of its budget.

**Frame-rate independence still holds** after the swept-collision change, at a
flat 0.63s of airtime from 30Hz to 144Hz:

| fps | terminal vx | jump reach | rise |
|---|---|---|---|
| 30 | 107 px/s | 68 px | 103 px |
| 60 | 118 px/s | 75 px | 109 px |
| 90 | 123 px/s | 78 px | 110 px |
| 120 | 125 px/s | 79 px | 111 px |
| 144 | 126 px/s | 80 px | 112 px |

### Beam blanking
Holding **SHIFT** blanks the beam: no budget drain, no dose deposited, no resolving, and atoms anneal while it's off. Blanking is a standard technique for beam-sensitive specimens, and it turns the budget from pure pressure into a routing decision — cross ground you've already scanned for free, unblank when you actually want to see something. The lights going out is the whole visual read: the pool of light, the cone and the diffraction pattern in the sky all vanish together, and the probe goes to sleep. No light, no cost.

### Sound
Synthesised at runtime with WebAudio — a single self-contained file has nowhere
to put a sample and no build step to inline one, so everything is an oscillator
or a burst of noise through a filter. That suits the subject.

The only continuous sound is the **beam hum**: three detuned oscillators under a
low-pass, and its cutoff opens with `probeHeat`, so a column starting to cook is
audible before the warning panel ever fires. It stops the instant SHIFT goes
down. That is the blanking lesson delivered by ear, which is closer to
teach-through-geometry than a line of text is.

One-shots cover jump, landing (pitched by impact speed), resolve, knock-out,
stage re-insertion, the low-budget warning and the three endings. Resolve
pitch tracks `vib`, so a heavy column lands lower than a light one — the same
sqrt(mass) that already drives wobble, flicker and dose tolerance.

Nothing is constructed until a real gesture: browsers refuse to start an
AudioContext without one, and one-shots deliberately never call the constructor
themselves. On an untouched page, and in the headless balance harness, every
call is a silent no-op against a null context. **M** mutes, and that persists.

### Wobble hazard (scan-drift)
A subset of atoms drift vertically once resolved. They are telegraphed in motion language rather than by hue: before they are ever solid their unconverged ghost is biased vertically — the settling wander runs at 2.4x on the vertical axis — and once solid they ride a visible rail with a chevron at each end of their travel. Colour stays reserved for element identity, which is what frees violet for the nitrogen dopant. Distinct from overexposure damage — this is environmental, not caused by the player.

### Vacancies (gaps)
Missing lattice sites are simply absent — no platform, so the player must jump the gap. Most are single-width; one location has two adjacent vacancies for a wider chasm, giving jump-distance variety.

### Mass-driven behaviour
One number, `vibrationFactor = √(reference_mass / element_mass)`, drives three separate visible behaviours:

1. **Wobble speed and amplitude** — lighter atoms jiggle faster and wider (a nod to Debye–Waller thermal motion).
2. **How long a knocked-out column survives** — `DAMAGE_COLLAPSE / vib`, so a light carbon is out of its site in half a second and gold hangs on four times as long.
3. **Dose tolerance** — `doseLimit = DOSE_LIMIT / vib`, i.e. proportional to √mass. Knock-on damage displaces a light carbon long before it budges a gold atom.

The third is what makes it matter for play rather than flavour: the gold dopant is a genuinely safe place to stand and think, and carbon is where you cannot dawdle. Real knock-on physics producing real level design for free.

### Curiosity content (dopants)
A few lattice sites are real dopant/defect elements (not the base carbon lattice), each with a distinct colour and size, an electron in orbit around it, and a short real fact. Finding one says so in passing; the fact itself is read on the results, where nothing is burning, and stays on the control page to be re-read. A note is found once its column is in the picture, however it got there: imaged on this run, scanned on an earlier pass, or picked up again under a stage that was just put back. These sit off the critical path so players who beeline the exit don't see them — reward for exploring, not a requirement.

---

## Modes

The specimen decides what you are looking at. The mode decides what you are
short of while you look at it.

All three modes run the same simulation, the same dose model and the same
physics. Knock-out is permanent in every one of them, because that is the
specimen rather than a difficulty setting, and nothing in `update()` branches
on which mode is running except the two lines that decide whether a resource
has run out. What changes is which resource is scarce — and that turns out to
be enough to change what playing well means.

| Mode | `budget` | `seconds` | `winFrac` | `earns` |
|---|---|---|---|---|
| Dose-limited session | true | 0 | 0.85 | yes |
| 30-second acquisition | false | 30 | 0.85 | yes |
| Open survey | false | 0 | 1.0 | no |

**Dose-limited session** is the game everything above is measured against:
100 electrons, no clock, blanking as the lever that makes them stretch.

**The 30-second acquisition inverts the lesson**, which is the reason it
exists rather than being a timer bolted onto the same run. A real stage
drifts, so a frame taken slowly smears — which is precisely why fast
acquisition is a technique at all. So the clock here is wall time, not beam
time: it runs while you are blanked, and it runs through the 0.7s of stage
settling after a fall. Dose is free, so blanking saves nothing and costs
seconds, and the whole skill collapses to coverage per second.

The dose model still bites, though, and that is what keeps the mode honest:
electrons are unrationed, but loitering with the beam on still knocks out the
columns you are about to want to stand on. Two opposite pressures, one
mechanic. In the former sixty-second window, a probe that was never touched on
the carbon sheet destroyed 19 columns, dropped seven times, and still
phased 18% of the lattice — the survey scan and the columns that resolved
around a stationary beam. The floor under the new clock has not been measured.

**Open survey** removes scarcity entirely and moves the bar from 85% to every
column, on the argument that "unambiguous" is a judgement about *where to stop
spending* — with nothing to spend, the reason for the threshold is gone. It is
also the only mode with no natural end, so **Enter** ends it and prints the
report. It exists for learning a specimen and for looking at the picture,
which is what the game is nominally about.

### Sessions and timed acquisitions pay

Picks settle on a completed dose-limited session or 30-second acquisition over
a shipped specimen and nowhere else. Open survey has no natural end, and a
lattice the player laid out to be trivially crossable would be farmable; either
would make the upgrade tree meaningless. This is the same argument that makes
abandoning with **R** earn nothing.

Bests are tracked per mode (`save.bests`), because a sprint percentage and a
session percentage are not the same number and averaging them would be a lie.
Runs on a player's own lattice update neither.

### What it cost

Mode support is one config object per mode, three `let`s (`budgetLimited`,
`timeLimit`, `timeLeft`) and an `applyMode()` that rebuilds the HUD labels,
the win count and the hint strip. Everything else reads those three. The end
report grew two endings — `timeout` and `ended` — and the copy for the existing
three now asks whether the budget was rationed before quoting it.

### The daily field

A synthetic sample is a stretch of a crystal, and no two stretches are alike.
The builders for h-BN, MoS₂, gold on carbon and LiCoO₂ draw their defects —
triangular holes, sulfur monovacancies, the film's jitter and particles, the
missing lithium and oxygen — from `fieldRandom()`, seeded by `fieldSeed`. Seed 0
is the one fixed layout every regular board and medal is posted against. The
**daily field** is that day's seed (UTC `YYYYMMDD`) on one of those four, the
same for everyone who plays it, which is what a shared board needs: everybody
posting against the same experiment. It is looked up the way the sandbox is
(`loadSample("daily")`), keeps the sample id `daily`, and its boards separate by
day because entries are filtered on the lattice's hash. Measured samples ignore
the seed — their defects are the ones the reconstruction actually contains.

### Beamtime requests

Every run is dealt one request from `REQUESTS`, each something a facility
scientist might actually ask of a session: log every field note, solve it with
nothing knocked out, phase 60% without a stage re-insertion, solve it with half
the beam left, phase the lightest (or heaviest) sublattice when it is one, keep
the beam blanked a third of the time, or phase 60% before the clock closes. Each
declares the modes and samples it makes sense on, and is judged at `endRun()`
on the run's own record. Meeting it on a run that pays picks pays one more,
and there the player sees it as a *Bonus*; on any other run it is an *Extra
goal*. One the lattice has already made impossible is never dealt, and one that
becomes impossible mid-run is crossed out there and then. It
is the cheapest answer there is to "the same lattice is the same run": the
physics does not change, the question asked of it does.

---

## The Run Loop

A session is one run; the game is the sequence of them.

### Draft, not a shop
Every eligible completed run ends in a draft: three instruments are offered, the player keeps **one**, and it applies permanently from the next session. No currency, no shop, no inventory to manage — one decision, taken on the results, with the picture it was earned by still on screen beside it.

### Picks are the score
How much of the lattice an eligible run recovered decides how many picks it earns:

| Resolved | Picks |
|----------|-------|
| any      | 1 |
| ≥ 40%    | 2 |
| ≥ 70%    | 3 |

One pick is guaranteed so a bad run still moves you forward, and the thresholds mean the reward for playing well is *more choices*, not a bigger number. Picks bank in the save file, so closing the tab mid-draft doesn't lose them.

Abandoning a run, with **R** or by leaving it for the control page, earns nothing — credits only settle when the beam runs out, the acquisition clock closes, the probe is lost for good, or the lattice is solved. Without that, resolving the ten easy atoms near spawn and restarting would out-earn playing a full run. Dose-limited sessions and 30-second acquisitions over shipped specimens pay; see **Modes**.

### The upgrades
Eleven lines, three levels each — 33 picks to max the instrument. Every one is a real technique, because "how do you get more picture out of fewer electrons" is the actual subject of the game and the draft is where it gets taught, and since BALANCE_VERSION 7 each one scales only the parameter its technique actually moves.

| Code | Instrument | Scales | Why it's real |
|------|-----------|--------|---------------|
| 80 kV | Low-voltage column | tolerance ×(1 + (s−1)·min(1, m_C/m)), s = 1.3 → 2.1 | E_max ∝ E(E+2mc²)/M: lowering the voltage pulls the light atoms under their displacement threshold first; gold gets ~6% of the step |
| GPU | Live GPU reconstruction | `RESOLVE_DECAY_MULT` ×0.6 → ×0.22 | Reconstructing while scanning keeps every pattern already recorded, so a half-converged column holds its phase |
| DED | Direct electron detector | `RESOLVE_TIME` ×0.82 → ×0.55 | A counting detector's higher DQE means more phase information per electron — fewer electrons per converged column |
| BLNK | Fast electrostatic blanker | `DOSE_ANNEAL` ×2 → ×4.2 | Microsecond blanking lets dose-rate effects work for you: the specimen recovers between exposures |
| FOV | Wide-field scan coils | circular radius +26 → +88 | More columns per position — and more of them irradiated |
| CRYO | Cryogenic stage | wobble ×0.7 → ×0.3, tolerance ×1.12 → ×1.28 | Cooling damps thermal vibration and slows radiolysis (cryo-protection) |
| SPRS | Sparse scanning | beam drain and dose rate ×0.84 → ×0.58, `RESOLVE_TIME` ×1/√s | Visiting a fraction of the positions spends that fraction of the electrons; the sparsity prior needs longer to converge — good for a dose budget, bad against a clock |
| AUTO | Automated alignment | `REALIGN_COST` 12 → 8 / 5 / 3 | Ronchigram-based autofocus re-finds the probe in software, burning a fraction of the beam time |
| SCAN | High-speed scan generator | `MOVE_SPEED` ×1.16 → ×1.45 | A higher slew rate moves the probe between positions faster |
| PZT | Piezo focal stage | `JUMP_VELOCITY` ×1.12 → ×1.36 | A piezo objective steps the focal plane out of the specimen in milliseconds |
| SHFT | Beam-shift deflectors | airborne speed ×1.2 → ×1.7 | Shift coils translate the probe laterally without touching focus |

Three lines used to promise more than their physics. The direct electron detector added up to 78 electrons to the budget, which no detector can do — it makes each electron count, it does not make more of them. The GPU shortened the dwell, as if compute could lower the dose a column needs. And 80 kV raised gold's tolerance exactly as much as carbon's, though gold was never near its knock-on threshold. Sparse scanning used to be a decay multiplier with no cost; it is now the trade it is in a lab.

Taking the 78 electrons away exposed something the budget had been hiding: fully rigged reflex bots that fall six times a run, which used to clear the carbon sheet, ran dry on it. AUTO is the honest fix — the one line that makes a mistake cheaper rather than a route cheaper — and with it in the rig every reflex profile clears graphene, h-BN, MoS₂ and the scandate again.

FOV and SPRS are the lines with a genuine downside, and their draft cards say so: a wider field irradiates everything it takes in, and a sparse scan converges slower. Those are the trades a real operator makes.

The section below is the BALANCE_VERSION 6 analysis of BLNK, 80 kV and the handling lines against dose. Its BLNK, FOV, PZT and SHFT arithmetic is unchanged; its 80 kV numbers are carbon's, which still takes the full step; its DED, GPU, SPRS and CRYO paragraphs describe the old lines.

#### What each line is worth against dose
The table above says what each upgrade scales. This says what it buys you
against the thing that ends runs. Numbers are carbon (`doseLimit` 2.0), derived
from the dose formula at the standing geometry — a defocus-weighted 40px, which
reproduces the measured 1.97s standing knock-out as 1.94s.

Freezing dose outside the field re-ranked these. There is now exactly one line
that gives dose *back*, and it only reaches what is in range.

**80 kV raises the ceiling, and the ceiling is now permanent.** Carbon survives
2.6 / 3.3 / 4.2 instead of 2.0, so standing knock-out goes 1.94s → 2.5 / 3.2 /
4.1s. This is the only mitigation banked unconditionally for the whole run.
Under the old unconditional anneal a bigger buffer was partly redundant with a
buffer that drained itself; now that the fill never resets, headroom is
headroom.

**BLNK is the only recovery, and it became positional.** It does two separate
jobs, and the second is the one the freeze changed:

| | anneal | standing net | → knock-out | neighbour at 90px | net-zero radius |
|---|---|---|---|---|---|
| base | 0.25 | +1.03/s | 1.94s | +0.39/s → 5.1s | 169px (84px vertical) |
| BLNK 1 | 0.50 | +0.78/s | 2.56s | +0.14/s → 14.2s | 108px (54px) |
| BLNK 2 | 0.75 | +0.53/s | 3.76s | **−0.11/s → never** | 79px (39px) |
| BLNK 3 | 1.05 | +0.23/s | 8.64s | −0.41/s → never | 55px (28px) |

Beam-on, the anneal term is subtracted whether or not the beam is on, so BLNK
flattens the net fill at every position in the field: by BLNK 2 the nearest
neighbour at one lattice pitch goes net-negative and adjacent columns cool while
you work. That half is unchanged. Beam-off, it used to heal the whole specimen
passively in the background; now it only reaches columns inside the field, so
draining a hot one is a deliberate act — park it in range and hold SHIFT. Full
carbon limit: 8.0s at base, 1.9s at BLNK 3.

The **net-zero radius** is where the beam-on arc flips from filling to draining.
At base it is 169px horizontally — outside the 150px horizontal field — so on a base instrument every
in-field position fills, and the only beam-on relief is vertical (84px, which
the 109px jump apex already clears). BLNK is what opens a horizontal standing
band inside the field.

**FOV buys distance, and distance is the cheapest mitigation there is.** Resolve
rate is distance-independent inside the field, so a wider field lets you
converge a column from where deposition sits below the anneal floor. At the FOV
1 edge the net is −0.018/s; at FOV 3, −0.115/s. Resolve at arm's length and the
column cools while it solves. The listed downside is still real — more columns
are live in the field at once — but the freeze also means the columns you
already passed are no longer quietly healing behind you, which makes reaching
the next one from further away worth more than it was.

**GPU and SCAN cut exposure time.** The game's acquisition is a compute-bound,
closed-loop scan: the GPU upgrade takes the live-reconstruction dwell from 0.5s
to 0.275s, while SCAN moves the probe past everything else 16–45% faster.

**PZT and SHFT are the escape verbs, and they now preserve rather than repair.**
`DOSE_DEFOCUS` (2.0) makes vertical distance count double, so the vertical
net-zero is 84px at base and a 109px apex already stalls the arc; PZT's 203px
apex spends most of the jump well past it. What changed is what clearing the
field means: leaving used to start a decay, and now it *locks the reading in*.

**SPRS is indirect but got better.** It does not touch dose. But re-visits are
cumulative now — a route that grazes the same column four times pays for all
four passes — so holding partial resolve progress rather than paying a second
visit for it is worth more than it was.

**DED and CRYO are not damage mitigation.** DED buys budget only. CRYO scales
`driftScaleEff`, which is positional wobble; it never touches `vib`, and `vib`
is what sets per-element tolerance.

One stacking note. 80 kV 3 + BLNK 3 puts standing knock-out at 18s with every
neighbour net-cooling — damage effectively switched off for the rest of the run.
That combination was reachable before the freeze too, but it used to sit on top
of a model that healed everything anyway; now it is the only thing left holding
back a quantity that otherwise only goes up, so it reads as a much bigger
switch. 30 picks is 12–20 sessions away, so it is a late-instrument state rather
than a live balance problem, but it is the pair to watch first if the endgame
starts feeling weightless.

**The last three buy handling, not picture.** Every other line makes a route
cheaper; these three change which routes exist at all. They also fall straight
out of the fiction rather than being bolted onto it — the jump *is* the probe
leaving the specimen plane, so the thing that makes it go higher is a focal
stage, and the thing that carries it sideways while it is up there is a set of
shift deflectors. Measured on the shipped build, from a standing launch:

| Instrument | Ground speed | Jump apex | Airtime | Horizontal reach |
|---|---|---|---|---|
| base | 117 px/s | 109 px | 0.62 s | 66 px |
| SCAN 3 | 163 px/s | 109 px | 0.62 s | 96 px |
| PZT 3 | 117 px/s | 203 px | 0.85 s | 94 px |
| SHFT 3 | 117 px/s | 109 px | 0.62 s | 111 px |
| all three at 3 | 163 px/s | 203 px | 0.85 s | 229 px |

Against a 90 px lattice pitch that is the difference between clearing one gap
and clearing two and a half, and between reaching one row up and reaching two.
SCAN widens jumps as well as speeding up walking, because the cap it raises
applies in the air too — a faster probe is thrown further, which is the right
answer physically and the one that keeps the three from feeling redundant.
SHFT is the only line that touches nothing on the ground.

Two knock-on effects worth stating. PZT compounds with the net dose model: the
arc is the escape from a column that is cooking, and a 203 px apex spends far
more of it out of the beam's waist than a 109 px one does. And all three are
identity at level 0, so every measured balance number below is unchanged by
their existence — they cost picks that would otherwise have bought DED or BLNK,
which is the only way they can make a base run worse.

### What this fixes
The win state used to be out of reach on a base instrument, and the upgrade path was the intended answer to that. Two of the three fixes since have come from elsewhere — `WIN_FRAC` at 85% and stage re-insertion — so the draft is no longer load-bearing for reachability. It is now what makes a *comfortable* clear, and what a player spends bad runs earning. Whether that is enough for it to do is unmeasured.

### Persistence
`localStorage` under `latticeRunner.v1`, holding session count, banked picks, best percentage, upgrade levels, the dopant facts already logged (`found`), the mute setting, whether the blanking prompt has been shown (`taughtBlank`), the selected mode and per-mode bests, medals, the player's saved specimen designs (`designs`, `designId`), the logbook (`log`), and the best picture recovered of each sample (`pics`: a hash, a percentage and a coverage mask, about sixty bytes each). Reads and writes are wrapped — private mode and sandboxed iframes throw on access, and the game has to run there too, just without carrying progress. Levels are clamped on load, so a corrupted or hand-edited save can't put the instrument out of range; designs go through `sanitiseDesign()` and logbook entries through `sanitiseLog()`, both of which drop anything malformed rather than trust it, because a save that has been hand-edited or written by an older build must not be able to build a lattice the renderer chokes on or a board the ranking can't sort.

One trap worth recording, because it cost a debugging pass: everything `loadSave()` reaches has to be *initialised* by the time it runs, not merely hoisted. `sanitiseLog()` is a function declaration and hoists fine, but two `const` regexes it closes over were originally declared beside it, three hundred lines further down the file — in the temporal dead zone at load. The resulting `ReferenceError` landed in the `try/catch` that exists for private-mode storage, which swallowed it and silently dropped the entire logbook on every single load. The catch is right and should stay; the fix is that the logbook's constants live with `BOARDS`, above `loadSave()`, and the comment there says why.

---

## The Logbook

A record of your own runs, ranked. It is a leaderboard, and the design work is
entirely in deciding what it ranks.

### Percent resolved is the wrong number

The obvious score is the one the README already names — how much of the picture
you got. It is right for a single run's report card and wrong for a board, for
four reasons that were all already written down under **Known Limitations**,
about something else:

- **It saturates.** `WIN_FRAC` is 0.85 and a routed player clears it with budget
  to spare. A board of 85 / 85 / 85 is not a board — the win bar is a ceiling on
  the metric, so the best players are indistinguishable from the adequate ones.
- **It is buyable.** A maxed instrument carries +78 budget, ×2.1 tolerance and
  ×1.45 slew. Ranking a stock player against a rigged one measures sessions
  played, not skill.
- **It is not one quantity.** A sprint percentage and a session percentage are
  different things; `save.bests` already refuses to average them.
- **It is farmable.** A flat gold row under an open survey is a legal thing to
  build and sit in.

### Each board ranks what its mode makes scarce

Principle 10 says a mode changes what is scarce, never what is true. Take it one
step further and the board falls out: rank the rationed resource, and the win bar
stops being the score and becomes the *entry*. Solving the lattice qualifies you;
what it cost is the rank. There is always a cheaper route, so it never tops out —
which also hands the player the limitations section complains about, the one with
"nothing left to spend the budget on", something to do with the surplus.

| Mode | Qualify | Ranked on | Tiebreak |
|---|---|---|---|
| Dose-limited session | solved (≥ 85%) | fewest electrons ↑ | fewest knocked out, then quicker, then earlier |
| 30-second acquisition | ran the full window | most lattice phased ↓ | as above |
| Open survey | every last column | fewest electrons ↑ | as above |

Dose is already accumulated in every mode — `doseSpent += BEAM_DRAIN * dt` runs
unconditionally, and the comment beside it says why: *"electrons are still counted
when they are not rationed — the report is about what the scan cost the specimen
either way."* The survey board needed nothing that was not already there.

**The sprint board is two-tiered**, because a single number would punish the
player who is good enough to finish early: a solved sprint ranks above any
coverage that did not solve, and solved runs separate on the seconds left over
(`rank` returns `1000 + left` for those). Without that tier, finishing early caps
you at the win bar and a slower player who never got there out-ranks you.

**The survey board deliberately does not rank damage**, even though in a survey
damage is the only thing left to be careful about. The balance table
says sweeping at full speed destroys nothing, so a damage board would tie at zero
for everyone competent and rank patience for everyone else. Electrons-to-every-
column is the same figure of merit at a harder bar, and it carries its own brutal
condition: a column knocked out before it is phased can never be phased, so 100%
is gone the moment you overexpose something you had not already resolved.

### Two rulesets, and no handicap

Every board exists twice, split on one boolean: **No upgrades** (every line at
level 0, `stock` in the key) and **With upgrades** (`open`). A bare instrument is
the only setting in which two runs are the same experiment, so it is the board
that means something; the other is where a finished one shows what it can do. It also makes **Reset upgrades** load-bearing
rather than housekeeping — clearing the column is how a fifteen-session player
enters the competition, so the wipe now switches the board view to stock.

The tempting third option is a handicap derived from upgrade levels. It is refused
on purpose: the step sizes, the pick thresholds and the 30-pick length are all
estimates, and a handicap built on untuned constants would be guesswork wearing a
measurement's clothes — the same objection that got the adaptive quality pass
reverted. It can be added later *from measurement*; it cannot be added now from
reasoning.

Ranking on electrons has one pleasant side effect: it neutralises the biggest
upgrade in the game. DED adds up to 78 electrons of budget and buys nothing on the
board, because you cannot post a better number by having more electrons you did
not need. GPU, FOV, SPRS and the three handling lines still cut beam-on time and
still help, which is why the split is not optional.

### A row carries the picture, not a number

Principle 1 says the goal is seeing the image, not filling a meter — and a
leaderboard is a meter with names on it unless every row carries its own
reconstruction. Each entry stores a bitmask over the specimen's atom array, one
bit per phased column: 152 columns is **19 bytes**, 26 in base64. The phase image
is already in memory for whichever lattice the board is scoped to, so the row
redraws its own thumbnail locally rather than storing one. `paintRecovered()` is
that drawing, and the results and the control page use the same one, larger.

The mask pays twice. It makes the board a wall of recovered reconstructions you
can read at a glance — the leader rode two rows, the fourth-place run wandered —
and it is free verification: `popcount(mask) / total` has to equal the submitted
percentage, so an entry that lies about its score has to fabricate a consistent
picture too. That check is what a server-side plausibility gate would lean on
first if the board ever becomes shared.

### Keys, and dying honestly

An entry is keyed `mode|specimen|rig|balanceVersion` and carries `SAMPLE_HASH`,
an FNV-1a over the sites themselves.

`BALANCE_VERSION` is a constant beside the tuning constants, bumped by hand
whenever one of them moves. Three of the constants a score depends on —
`DOSE_BUDGET`, `REALIGN_COST`, `WIN_FRAC` — are named in the roadmap as one-line
changes a single playtest would settle, and the moment any of them lands, every
posted number stops being comparable. Entries under an older version are *kept and
not shown* rather than deleted, because they were true; they just stop being
rankable against what comes after. This is the piece most easily left out and most
expensive to add afterwards, and it costs one integer.

`SAMPLE_HASH` does the same job for the lattice: edit a specimen and its old
entries drop out on the next write instead of drawing the wrong picture from
indices that no longer mean anything.

Specimens the player designed keep no board at all, on exactly the argument that
withholds picks from them.

### Placement, and what it cost

Two surfaces, no new screen. On the results, one line — the only moment the
number is emotionally live — naming the gap rather than just the rank, because
the gap is what sends you back in. On the control page, its own section at the
foot of the shelf, scoped to whichever sample and mode are selected:
the board is keyed by exactly those, so switching either re-ranks it in place and
choosing what to play and seeing what it is worth become one gesture. An empty
board says what would qualify, never "no data".

Cost: one config object per mode, a `runSeconds` accumulator, the mask pack/unpack
pair, `SAMPLE_HASH`, and the render. Nothing in `update()` changed. It is
deliberately built so that a shared board is a layer over this rather than a
rewrite of it — an entry already carries everything a server row would.

### The shared board (built)

Inside PtychoHub the game is served same-origin from `/api/games/lattice-runner`
behind `requireSession`, so the board is one route over:
`/api/games/lattice-runner/scores` (in the PtychoHub repo). `REMOTE` is set only
when the page's path is exactly that, so opened from a file, a static host or a
sandboxed frame every call returns null and the local logbook is all there is.
It is the one request the game makes — data, to the host that served it, never
code or assets — and nothing in a run waits on it.

- **Identity is the session.** `POST` takes the contributor from the session's
  `sub` and never reads a name from the body; the board shows the profile's
  real or display name, else the username. The write echoes the JS-readable
  `csrf_token` cookie as `X-CSRF-Token`, read exactly the way PtychoHub's own
  `CsrfFetchPatch` reads it.
- **One row per contributor per board**, their best: an upsert that replaces
  only a strictly better run, ranked by the same order as the game (`score`,
  then knock-outs, then seconds).
- **A board is the local key plus the lattice's hash**
  (`mode|sample|rig|balanceVersion|hash`), so the daily field's days and any
  retuning never share a ranking.
- **The plausibility gate** (`lib/latticeRunnerScores.js`, with tests): the board
  admits only what the game's `BOARDS.*.qualify` would; the coverage bitmask's
  popcount has to agree with the claimed percentage; a stock solve cannot cost
  under 15 electrons (the cheapest stock floor is 22); a solve cannot take under
  5 seconds; and a sprint's time used plus time left has to equal the 30-second
  window. Entry timestamps are the server's.

What it still is not is proof. The whole game is readable source, and a forged
run that is internally consistent passes. The input trace and deterministic
replay that would close that remain on the roadmap.

### Medals

The logbook ranks you against yourself, which is a board with no top. A medal is
a fixed bar per sample and mode, three pips on the sample card, so there is
always a named next thing to go back in for. A session's are set against the
sample's `par` (its coverage floor, rounded up to five): bronze is solving it,
silver 2.2× par or better, gold 1.5× par with nothing knocked out — close to the
best route there is, not a small number on an easy lattice. A sprint's are half
the lattice, solved, and solved with eight seconds to spare; a survey's are
every column, then three or fewer knocked out, then none. The results screen
always names the next bar. The daily field and player designs keep none.

---

## The Control Page

Everything that is decided between sessions lives on one page. The left side is
the shelf: every sample, then the instrument, then the logbook. The right side is
whatever is chosen: its picture, what it is made of and what each element
survives, the mode, its medals, its field notes, and **Begin**. Choosing is on one
side and what you chose is on the other, so nothing you pick ever moves the thing
you were about to press.

### The pictures are the progress

A sample card is a window onto the middle of its lattice, drawn with the same
beads the run uses. Whatever your best run recovered of it is in focus and
whatever you never reached is still the smudge it was, so the shelf fills up as
you play and says how far you have got without a bar anywhere on it. `save.pics`
holds one coverage mask per sample for exactly this, checked against the lattice's
hash so an edited lattice starts clean.

### What the old cards got wrong

The first version of this was a fixed 780 px card with four sections stacked in a
scroller that did not advertise itself, and players reported not being able to
find the upgrade section while looking straight at the card that contained it,
twice, after a first fix that only gave the draft a label. A section you have to
discover a hidden scroller to reach is not on screen, whatever it says on it.
What came out of that still holds, in a different arrangement:

- **The draft is where the run ends.** It is on the results, above the fold, with
  the first card focused. The control page has it too, for picks banked by
  skipping it, but nobody has to go looking for the thing they just earned.
- **Banked picks are a count, not a mood.** While any are waiting, the bar says
  how many and takes you to them.
- **Scrollers are drawn.** There are two, one per side, both with a visible bar,
  and **Begin** is in neither. In a narrow window the page is one column with one
  scroller and the choice comes first.

### The results

A run ends on a panel beside the picture, not over it: the camera draws back to
frame the whole sample in the space the panel leaves, and the recovered map comes
up to full strength. The panel says how much, what it cost, and then one line
each for the medal, the bonus and the logbook, each of which names the next thing
to go back in for. Under them are the draft and any field notes from the run.

A run usually ends with a hand on the jump key, so for the first 1.2 seconds
nothing that key could press will answer. **R** and **C** do at once, because
nobody is leaning on those and a retry should never wait for the furniture.

### Keyboard, everywhere

The game is played on the keyboard, so its menus are too. One listener owns every
key: with a screen up, arrows move the focus to the nearest control in that
direction (and scroll the panel when there is none), Enter presses it, and a key
printed on a button presses that button. The printed key *is* the binding, so the
two cannot drift apart. Screens that are not on top are `inert`, and each opens
with its main action focused.

Anything that cannot be taken back — resetting upgrades, clearing the designer's
grid, deleting a design — takes two presses (`twice()`).

---

## Visual System

The renderer is deliberately layered so that art direction and game logic stay separable — every pass below is additive polish over the same simulation. The headless balance suite returns from `update()` before any of it runs.

**Palette.** One cool base (deep blue-black vacuum, cyan lattice) with warm accents reserved entirely for damage and dose. Nothing warm appears on screen unless the player is spending or destroying something, so heat is readable at a glance and never decorative. Element colour is identity only: carbon cyan, nitrogen violet, oxygen coral, gold amber. The interface keeps the same rule: what is left to spend is orange, what has been recovered is green.

**The sky.** Behind the lattice is what the detector is recording at this moment: the convergent-beam pattern from wherever the probe is standing. Every column under the probe scatters, |direct beam + Σ f·P(r)·exp(−iq·r)|² is summed over them on a 120×75 grid, and the overlapping discs that make ptychography possible come out of the sum by themselves: hexagons of them over graphene, a square net over the perovskite, a haze over the amorphous film. The fringes in the overlaps slide as you run, which is the actual signal the picture is being solved from. A knocked-out column stops contributing. With the beam blanked there is no pattern, so the sky goes dark, and the one mechanic geometry cannot teach is the biggest thing on the screen.

**The reveal image.** `renderTargetImage()` sums a scalar phase field from a peak and a skirt per column and draws it the way such a thing is read, as a map: tinted by which element scattered there, hot at the columns, with isophase contours running between them. The contours fall out of the field for free. Neighbours close enough to share a skirt share a contour, so a lattice draws its own lattice.

**What has been uncovered.** Only the recovered part of that picture exists on screen; `revealAt()` stamps it in as columns converge. This used to be an opaque sheet of fog with holes punched in it, which meant the unscanned half of the frame could only ever be a flat dark tile. Keeping the uncovered part instead leaves the rest of the frame free to be a place. Where nothing has converged there is still an answer, just not a stable one, so a faint veil of flickering speckle hangs there and stops at the edge of the scan field.

**Atoms.** Each column is a glass bead lit from above by the beam: gloss on the crown, a hot nucleus showing through the middle, and light pooling where it leaves at the bottom. Beads are baked once per `(element, radius)` at the resolution the screen will show them, so 200 atoms cost 200 `drawImage` calls rather than 200 gradient constructions a frame. Halo strength scales with a per-element `z` weight standing in for Rutherford scattering, which is why gold glows hardest: physics, not art direction.

**Convergence sprites.** An unconverged column is not a different object, it is the same bead band-limited. `focusSprite()` bakes 8 levels per `(element, radius)`, each one the sharp bead pushed through a downsample-and-back — real spatial frequency thrown away, not an edge-contrast fake — plus a small gaussian to kill the resampling grid. Drawing crossfades the two nearest levels so sharpening is continuous rather than stepped. The blur cost is paid once per cache key and never per frame; the price is memory, which is why `loadSample()` drops the last lattice's sprites. Kept, ten lattices come to 120 MB on a retina screen; dropped, no sample needs more than about 55.

**The lattice moves.** Columns are tied to their neighbours by `findBonds()` (two are bonded when nothing else sits in the circle between them, so there is no distance to tune per sample), and a landing travels: the one under the probe dips, its bonds pull on the ones beside it, and the dip runs outward as a phonon. Mass decides who answers, as it does everywhere else. Solving the lattice sends the same wave out from the probe through every column. None of it reaches the collision boxes: `ux`/`uy` are a picture of the lattice ringing, and the ground stays exactly where the data put it.

**The detector.** The floor of the world is the camera the picture is made with, so it behaves like one: a row of pixels that count what lands on them and fade as they are read out. The transmitted cone lights a disc of them under the probe, wider the higher it stands, and a displaced atom lands there.

**Camera.** Three framings, one camera. Before the first key and after the last column it stands far enough back to hold the whole sample, the first time so a route can be planned and the second because the picture is what the run was for. In between it follows the probe, leading by velocity. `runZoom` scales the view with the window so the game is the same size on every screen, and the ends of the lattice stop short of the gauges, because every run starts at one of them.

**Words where the thing is.** The alarm for a failing column used to be a line of 9px type in the far corner, which is the last place anyone standing on it is looking. It is written under the column now, and so is the bill for a fall, the first-run hint and the blanking lesson. The ledge heats with the column too, so the warning is underfoot before it is anywhere else.

**HUD.** What is left, top left; what you have, top right, where the gauge is the picture itself in miniature, with the holes you have made in it, a frame around where you are, and a tick at the bar that counts as solved. The frame's edges warm when a column is cooking or the budget runs low, so both alarms live at the edge of vision. System font stack, no network dependency.

**Bloom.** Bright elements are accumulated into a quarter-resolution buffer and composited additively, once at that size and once shrunk further for the wide falloff; the upscale supplies most of the blur for free, with a small `ctx.filter` blur where the browser supports it (feature-detected, and it degrades to a slightly harder bloom rather than breaking).

**The title.** The name is spelled in beads, LATTICE in carbon and RUNNER in gold, with the probe hopping along the top of it, over a tracking shot of the current sample in which whatever the scan line has just crossed is in focus and lets go again behind it.

**Reduced motion.** `prefers-reduced-motion` drops the shake, the shimmer and the camera's sweeps, and shows the field guide's figures as stills.

**Resolution.** The canvas backing store is scaled by `devicePixelRatio` and the whole renderer works in CSS pixels, so nothing is soft on a retina display.

---

## Elements

| Symbol | Role | Mass (amu) | Vibration factor | Dose tolerance | Notes |
|--------|------|-----------|-------------------|----------------|-------|
| C | Base lattice | 12.011 | 1.00 | 2.0 | Everything not a vacancy or dopant. Knocks out in ~2s of standing |
| N | Dopant | 14.007 | 0.93 | 2.2 | "A single substituted nitrogen atom can change how an entire 2D material conducts electricity." |
| O | Dopant | 15.999 | 0.87 | 2.3 | "Oxygen dopants are light and hard to see with X-rays, but electron ptychography can resolve them directly." |
| Au | Dopant | 196.97 | 0.25 | 8.1 | Effectively a rest stop — 4× carbon's tolerance. "Gold sits far heavier than carbon; dense atoms scatter electrons more strongly and glow brighter in a real STEM image." |
| O | Perovskite oxygen | 15.999 | 0.87 | 2.3 | Same element, entirely different job: in the scandate it is structural, not a curiosity. Small platform, drifts 3× the cations, dies first. |
| Sc | B-site cation | 44.956 | 0.52 | 3.9 | The broad lone platform at each cell centre. Sits on an inversion centre and never splits |
| Pr | A-site cation | 140.91 | 0.29 | 6.8 | The safe ground. Two columns 16 px apart fusing into one wide pad — a resolved dumbbell |

`vibrationFactor(element) = √(ATOMIC_MASS.C / ATOMIC_MASS[element])`, defined once and reused for wobble kinematics, flicker rate, and dose tolerance.

---

## Data Contract

Specimens live in the `SAMPLES` array. Each declares an id, display copy, the index of the column the probe spawns onto, and a `build()` that emits the lattice:

```js
{ x, y, element, intensity, r?, wobble?, dopant?, dopantDef? }
```

- `x, y` — lattice-unit coordinates, scaled to world pixels via `WORLD_SCALE_X` (90px) and `WORLD_SCALE_Y` (120px). The extra vertical spacing prevents a full stock jump colliding with the row above without widening horizontal gaps.
- `element` — symbol string, looked up in `ATOMIC_MASS` for vibration behavior (unknown symbols fall back to a neutral factor of 1)
- `intensity` — 0–1 measured column brightness; drives visual weight in the reveal image, and platform size when `r` is absent
- `r` — explicit platform radius, when the site hierarchy is the level design rather than a by-product of brightness
- `wobble` — whether this column drifts once resolved
- `dopantDef` — `{ symbol, r, fact }` for a column worth a field note
- `n` — atoms stacked in the projected column (default 1). The beam sputters them one at a time; see **Columns are stacks**
- `pre` — already phased on an earlier pass: added to the opening survey
- `platformWidth` — a collision width independent of the drawn radius, so a small column can still be a fair foothold
- `splitO` — a split oxygen doublet drawn inside one foothold (the niobate interface)

A sample entry carries `tier` (1–4, its place in the list), `par` (its measured
coverage floor, rounded up to five electrons, which the medals are set against)
and optionally `teach` (the blanking prompt fires within its first seconds). A
builder that wants defects to vary by field of view draws them from
`fieldRandom()`.

`loadSample(id)` rebuilds the lattice, everything derived from it (world geometry, ground plane, scan-field edges, win count, spawn), and the hidden phase image. Nothing in the game holds a reference across that call, so swapping specimens mid-session is safe and is exactly what the control page's shelf does.

The id `"sandbox"` is the one that is not in `SAMPLES`: it resolves through `sandboxSample()`, which wraps the player's active design in the same four fields and hands back the same shape. That is the whole of how a lattice a player drew is loaded — see **The Specimen Designer**. If the save points at a design that has since been deleted, the lookup falls through to `SAMPLES[0]`.

`renderTargetImage()` draws the false-colour reveal from the specimen's own columns, so a specimen brings its hidden picture with it rather than needing a matching bitmap.

Field notes are keyed `"<specimen id>:<symbol>"`, so oxygen found as a dopant in the carbon sheet and oxygen found as structure in the perovskite are two different notes. Every player design shares the id `sandbox`, so they share one notebook — and `notesFound()` therefore counts against the symbols in the lattice currently loaded, not against every key ever written under that id.

---

## Specimens

Chosen from the control page. The instrument carries across all of them, which is the reason to have several: a rig tuned on light carbon meets heavier compounds that punish the same habits differently.

### 1. Doped 2D lattice (synthetic)

Hand-tuned: a 26×6 atom grid with a gentle sine-wave vertical undulation (so it reads as terrain, not a flat strip) rather than a real reconstruction. Contains:
- A seeded survey scan: every column within 1.25× the 175px circular scan field of the spawn starts converged. One pre-resolved column was not enough — the first second of a run used to be unsurvivable in both directions. Step off the single spawn column and the probe fell through six rows of unconverged speckle to the detector; stand on it long enough to converge the row below and the column under you knocked out instead. The survey patch gives the opening both ground to step onto and ground to fall back to.
- Hard scan-field edges at the outermost columns, so the probe cannot run off the end of the specimen into empty frame
- 4 vacancy gaps (one is a 2-wide chasm)
- 3 dopants (Au, N, O) spread early/mid/late across the level
- 3 wobble (drift) hazard atoms

The survey patch is also where a fall usually returns you, since re-insertion
picks the nearest standing column to the impact point and early falls happen
near the spawn.

### 2. Perovskite scandate (measured)

Not designed. Traced off `obj_phase_roi_sum_Niter200.tiff` — a 277×277 px electron ptychography phase reconstruction at 200 iterations.

**What was measured.** 253 column peaks located to sub-pixel precision by 5×5 local-maximum detection with a centroid refinement. Peak brightness falls into three cleanly separated populations (0.94 / 0.93 / 0.32, with a fourth at 0.08 that is the noise floor). The lattice fitted through the bright ones is a near-perfect square cell, **a = 43.20 px, b = 42.98 px, interior angle 91.8°**; every site in it lands with a standard deviation under 0.012 of a cell edge. The 1.8° of shear is scan distortion, not crystallography.

**What the cell contains** — the textbook ABO₃ perovskite projection down a pseudo-cubic ⟨100⟩ axis:

| Site | Fractional | Measured |
|------|-----------|----------|
| A-site cation | (0, 0) | Split into a resolved dumbbell, 5.2 px apart along 127°. A two-Gaussian fit beats a one-Gaussian fit by 13% on residual. This is the antipolar A displacement of an orthorhombic (Pbnm) tilt system |
| B-site cation | (½, ½) | Unsplit, same peak height. It sits on an inversion centre — the one site in the cell that the tilt does not move |
| Oxygen ×2 | (0, ½), (½, 0) | 0.34× the cations' peak height. Neither is on its edge midpoint: each is displaced **4.54 px** off it, and in **100% of the 83 columns measured** the direction is set by the parity of the cell indices. That is an antiphase octahedral tilt, and it is also what puts the half-order reflections in the FFT — a superlattice at 30 px, 45° off the cell axes |

Column σ is 2.0–2.6 px, so the information limit sits well inside a single cell: this reconstruction resolves the splitting, which is the entire reason a phase image is worth retrieving. If the pseudo-cubic edge is ~4.0 Å, the pixel is 0.093 Å, the field of view is 2.6 nm, the A-site dumbbell is 0.48 Å across and the oxygen displacement is 0.42 Å.

**The one assumption.** Calling the site classes Pr / Sc / O is the rare-earth-scandate reading of an A:B integrated-intensity ratio of 2.4. The site *classes* are measured; the symbols are inference. A different perovskite is a three-symbol edit in `SCANDATE_SITES` and nothing else — geometry and physics are unaffected.

**Layout.** The field is 6.1 cells wide and 6.2 tall, the wrong shape for a side-scroller. So it is cut along a lattice plane into two 3-cell bands and the lower band is laid to the right of the upper one, offset by a whole number of cells in both directions. Both halves are the same crystal, so the join is seamless: rows line up, the checkerboard continues, and there is no repeat. All 203 well-defined columns are used exactly once, each carrying its own real deviation from the ideal site. The 44 faintest peaks were dropped — they sit on no consistent sublattice.

Level size 24.2 × 6.4 lattice units (2182 × 768 px), against the carbon sheet's 26 × 6.

**Why the structure is the level design.** Every row is a continuous chain at the same 90 px horizontal pitch the carbon sheet runs at, with rows separated by 120px, but the footholds alternate by species:

| Row type | Sequence | Air gap between platforms |
|----------|----------|--------------------------|
| A-rows | `Pr Pr · O · Pr Pr · O` | 29 px median (the dumbbell's two columns fuse into one 57 px pad) |
| B-rows | `O · Sc · O · Sc` | 49 px median |

Both are inside the 44 px the carbon sheet was tuned around, so the map is crossable — but roughly half of every row's footholds are oxygen, and `vibrationFactor` already makes oxygen survive 2.3 units of dose against the A-site's 6.8 while drifting three times as far. The fast route along a row therefore keeps landing on the fragile thing. **The only way across a perovskite is the oxygen, and the oxygen is what the beam takes first** — which is also what happens in a real microscope.

The difficulty trade is deliberate: 203 columns in the same lattice-unit footprint is 28% denser than the carbon sheet. The 175px circular field keeps nearly the same area as the rejected ellipse, so coverage still comes *faster* per electron on the denser structure. What it costs instead is footing, and footing costs `REALIGN_COST`. The pressure moves from the dose meter to the platforming, on the same budget.

### 3. Twisted bilayer WSe2 (measured)

This sample comes from the 557x557 px, 16-bit extended-depth-of-field
multislice electron ptychography reconstruction published as Fig. 1E in Zhang
et al., *Science* 389, 423-428 (2025). It shows a soliton in a 1.7-degree
twisted WSe2 bilayer. `tools/extract_atomic_columns.py` removes the slow phase
background, detects bright column peaks, and refines every center with a local
two-dimensional quadratic fit. It finds 996 columns in the complete field;
the game carries a contiguous 557x110 px strip of 200 columns across the
soliton to preserve the measured local distortion at a playable aspect ratio.

The exported positions are not fitted or snapped to an ideal lattice. The
median local statistical position uncertainty from the quadratic coefficient
covariance is 0.034 px. This does not include systematic scan distortion or
specimen motion. Per-column phase intensity and elliptical second moments are
also exported, along with an overlay for visual rejection of false or missed
peaks and a statistically matched reconstruction with resampled residual
noise.

The chemical mapping is deliberately labeled as an inference: one-dimensional
clustering separates three measured intensity classes, the brightest is used
as W, and the two lower classes are used as Se. Geometry and intensity remain
measured regardless of that assignment.

The sample description ends with a compact link to Zhang et al., *Science*
(2025), DOI 10.1126/science.adw7751. It stays in the descriptive paragraph
rather than adding a separate citation treatment inside the card.

### 4–8. Five more (BALANCE_VERSION 7)

Each brings one mechanic that falls out of its material; none is a fit of
measured coordinates, and their layouts are illustrative.

- **Silicon [110]** (Intro) — dumbbells 1.36 Å apart turned along the scan so
  each pair fuses into one pad; silicon takes 1.5× carbon's dose. The first ten
  sites of the top two rows are `pre`-phased, so blanking is taught by ground
  that is obviously already scanned. One As dopant.
- **h-BN** (Core) — B/N checkerboard on the carbon sheet's geometry. Boron is
  lighter than carbon, so mass alone makes it go first, and edge weakening grows
  holes from it — real hBN's triangular, nitrogen-edged holes. Four triangles
  from an earlier exposure are seeded per field.
- **MoS₂** (Core) — after Jiang *et al.*, *Nature* 559, 343 (2018). Mo alternates
  with `n: 2` sulfur sites; ~10% start as monovacancies.
- **Gold on amorphous carbon** (Advanced) — a jittered, partly missing, partly
  drifting carbon film (beam-induced motion) with three fused gold benches.
- **LiCoO₂** (Expert) — cobalt-oxide slabs with oxygen vacancies as the only way
  down, and lithium (0.76× carbon's dose, the faintest column) between them,
  a quarter of it missing. The slabs were first built with oxygens 14px off the
  cobalt pads, which made every 45px a wall, and with no vacancies, which made
  the top slab a floor nobody could leave (every bot capped at 33%): both fixed.

---

## The Specimen Designer

The `SAMPLES` seam was built so a measured reconstruction could drop in
without touching game logic. The designer is that seam pointed at the player:
it edits a grid and emits exactly the atom array `scandate()` emits, so the
hidden phase image, the opening survey scan, knock-on tolerance and the field
notes all come along for free. `loadSample("sandbox")` builds
it, and nothing downstream can tell it from a measured lattice.

### The grid is the lattice

One cell is one lattice site at the same 90×120px horizontal/vertical pitch
the shipped specimens run at, 34 x 9 of them. **Alternate rows sit half a cell
over**, exactly the way `graphene()` lays its rows out, and for a mechanical
reason rather than a decorative one: on a rigid grid every column has another
column directly overhead. Rows remain offset by 45px because that geometry is
what every horizontal jump number in **Balance** was measured against — and it
is what a close-packed lattice does anyway. Resolved sites use solid collision
from every direction; only unresolved reconstruction ghosts can be crossed.

### Element choice is the level design

The palette is six elements, each carrying the two numbers that matter, both
of which fall out of atomic mass through `vibrationFactor()`:

| | Pad | Tolerance |
|---|---|---|
| O | 32px | 1.2x carbon |
| C, N | 43px | 1.0-1.1x |
| Sc | 51px | 1.9x |
| Pr | 54px | 3.4x |
| Au | 57px | 4.0x |

So an oxygen row is a tightrope that dies first and a gold row is a bench, and
a player laying them out is doing the same reasoning a microscopist does about
which columns will still be there at the end of a scan. This is the same
mechanism the perovskite's difficulty comes from, handed over.

### Reachability, solved rather than guessed

The editor walks the lattice you have drawn with the probe's real arc — the
same `JUMP_VELOCITY`, `GRAVITY`, `FALL_GRAVITY_MULT` and airborne speed that
`update()` flies on, including the SCAN/PZT/SHFT levels currently on the
instrument — and rings in dashed orange every column that can be neither stood on nor
scanned from the spawn. Two columns are linked if:

```
gap  = |dx| - halfPad(a) - halfPad(b)          # edge to edge
rise = y(a) - y(b)                             # how much higher b sits
rise <= apex - 10                              # can clear its top
gap  <= vAir * (tRise + sqrt(2(apex - rise) / (GRAVITY * FALL_GRAVITY_MULT)))
```

then breadth-first from the spawn column, and a column outside that set is
still fine if it falls inside `resolveRadiusEff` of a column inside it — the
scan field reaches 175px in every direction, so a neighbour of a reachable column still gets
phased from next door. What is lost is a column that is neither.

Two things make this worth having rather than decorative. It is the game's own
physics rather than a heuristic about it, so **the answer changes as the
instrument does**: a layout that strands half its columns on a stock column
opens up once the piezo stage is in, and the footer says what the jump is worth
in the grid's own units, rows up and empty cells across. And it is validated on the original pair: it reports 152/152 and
203/203 columns connected, which is the right answer for two lattices bots are
known to cross. The measured WSe2 strip has not yet been balance-tested.

It also teaches the thing the numbers imply and nobody would guess. A single
vacancy in a flat row leaves 137px edge to edge against a 67px reach, so it is
not crossable head-on at all — the way past it is up into the row above, along
it, and down the far side, which is exactly the route the carbon sheet's four
vacancies are crossed by.

### Storage

Eight designs, in the same `localStorage` blob as the rest of progress, as
`[col, row, elementIndex, drift]` per column. Every design shares the specimen
id `sandbox`, so the field notebook is shared between them — which is why
`notesFound()` counts against the symbols in the current lattice rather than
against everything ever logged under that id.

---

## Controls

| Key | Action |
|-----|--------|
| ← / A | Move left |
| → / D | Move right |
| Space / ↑ / W | Jump (buffered + coyote-time forgiving) |
| Shift (hold) | Blank the beam — no dose spent, no resolving |
| Esc / P | Pause: resume, restart, or open the control page (which abandons the run) |
| C | Control page, from the title, the pause card or the results |
| ? / H | Open the field guide |
| Enter | End an open survey (untimed, unrationed) and see the results |
| 1 / 2 / 3 | Take one of the three upgrades on offer |
| M | Mute / unmute (persists) |
| R | Restart; play again, from the results |

In any menu the arrow keys (or A/D/W/S) move, **Enter** presses, and a key printed
on a button presses that button. See **Keyboard, everywhere**.

In the designer: **1**–**6** pick an element, **E** toggles the eraser, **D**
toggles scan drift on what you paint, **Enter** plays it, **Esc** saves and
closes.

### Field guide

Six pages in `TUT_STEPS`, each `{ title, body, keys, fig }` where `fig(t)` draws one
frame of a looping picture: you are the beam, staying close, breaking what you
see, blanking, falling, solving. The figures are painted with the run's own beads
and the run's own character, so what you see here is what you will see out there,
and a page needs no artwork of its own.

It never opens by itself. It used to, once, on the first-ever load, which put
seven pages of reading between a new player and the first jump. Now the title says
what the game is in one line, **Enter** plays it, the calibration sample teaches
on the ground, and the guide is on **?** / **H** from anywhere. Opened over a run
it pauses the run and closes onto the pause card, not back into a live beam.

---

## Known Limitations

- ~~**Single synthetic level.**~~ Partly addressed: the perovskite scandate specimen is traced off a real 200-iteration reconstruction, and its geometry, site hierarchy and hazard placement are the material's rather than mine. The carbon sheet is still hand-tuned.
- **The perovskite has no human balance test.** The deterministic balance suite now runs it across all three bot profiles, both scarce-resource modes and every upgrade line, but that is a regression baseline rather than evidence that the small oxygen footholds feel fair. `WIN_FRAC` at 0.85 of 203 columns may still be the wrong human bar.
- **The element labels on the perovskite are an inference.** See **Specimens**. The site classes are measured; Pr/Sc/O is the scandate reading of the intensity ratio and wants confirming against whatever the specimen actually was.
- **The W/Se labels in the Fig. 1E sample are intensity-based inferences.** The subpixel geometry and three intensity classes are measured; assigning the brightest class to W and both lower classes to Se should be checked against the authors' atom-registration data before using it as a chemical map.
- ~~**Fixed camera framing.**~~ Fixed: the view scales with the window, stands back to frame any sample whole before and after a run, and has been looked at from 800 px to 2560 px wide. Worlds much larger than the shipped ones are still untried.
- **Renderer cost is still untested on low-end hardware, and cannot be tested here.** What *is* measured: a full `draw()` costs **0.5ms of JavaScript**, and the 152 atoms, their halos, the convergence sprites, the speckle, the probe rig and the bloom composite are all free to the millisecond (the convergence blur is baked into the sprite cache, so it never enters a frame's budget — it costs memory, not time). Everything expensive is a full-screen fill — the sky, the veil of unsolved phase and the recovered picture over it, two bloom composites and the grain. That is fill rate, which a software rasteriser punishes (100ms/frame at 2880x1800 headless) and a real GPU handles without noticing: on the one it has been timed on, every screen holds 60 frames a second at 1440×900 on a retina backing store, and memory stays flat over forty runs in a row. An adaptive quality system that sheds those passes was written and then reverted: on the only instrument available it produced no measurable saving, so shipping it would have been guesswork wearing a measurement's clothes. If a real weak machine ever turns up, the ablation ranking above says exactly what to cut first.
- **No mobile/touch controls.** Keyboard only.
- ~~**Potential tunneling at high fall speed.**~~ Fixed: landing is a swept test now, so a frame that carries the probe clean past a column top still lands it. Two related cases were fixed earlier — a collapsing column ejecting the probe sideways, and frame-rate-dependent damping.
- **Sound is unmixed and unheard.** A full WebAudio pass is in (see **Sound**), but every level, filter cutoff and envelope in it was chosen by reading the code, not by listening — this environment has no audio device. Expect the balance between the hum and the one-shots to need real ears.
- ~~**Field notes are logged but barely surfaced.**~~ Fixed: they are read on the results and kept on the control page. Two bugs went with it. A note on ground that was scanned before the run began could never be found (both of the zeolite's, one of the niobate's), and notes from any sample with a digit in its id (MoS₂, LiCoO₂) were dropped on every load by a pattern that only allowed letters.
- **`DOSE_BUDGET` is measured against a bot, not a player.** 100 comes from headless simulation of routed sweeps and of naive edge-running (see **Balance**). Both are proxies; no human has played against the new number.
- **A bad run still reads as *Probe lost*, because it is.** Stage re-insertion moved the pressure onto the budget — routed play now ends on *solved* or *beam exhausted* — but a random-input run falls seven times, spends 84 of its 94 electrons on re-alignment, and then hits the detector with nothing left to pay with. That ending is accurate and the report explains it, but the underlying precision demand of the platforming is untouched: unconverged lattice is not solid and cannot be converged on the way past (0.5s of dwell needed, under 0.3s in range at fall speed). Widening the columns further is the measured lever if playtesting says it is still too steep.
- **85% is close to too *easy* a win bar for a good player.** The bar was moved down from all 152 columns because nothing could reach it. Over 15 page loads on a base instrument the loose-timing blanking bot now solves **13 of 15**, and the tightly routed one 5 of 15 — a 7-load sample taken right after the dose change read 7 of 7 and overstated it, which is what the wider sample is for. Two rows ridden end to end still cover 86% for 33 of the 100 electrons, so the ceiling is structural: a player who knows the route has nothing left to spend the budget on. Raising `WIN_FRAC` is a one-constant change, but the honest fix is a lattice whose coverage is not saturated by two horizontal sweeps.
- **The two new modes have no human calibration.** The 30-second sprint now runs in the deterministic bot matrix, so changes to it are measurable and reproducible; its current number is still a first guess until player traces agree with the model. The open survey has no failure state at all and may simply be boring; it earns its place as a way to look at a specimen, not as a game.
- **The designer has no way to share a design.** Eight lattices, local to one browser, with no export string and no import. The data is four integers per column and would serialise to a URL fragment in a few lines, which is the obvious next move if anyone builds something worth showing someone.
- **The reachability model is conservative and one-way.** It uses the standing-start horizontal reach, so a run-up crosses more than it promises; it treats a drop as always crossable when the pads overlap, so it will call a region reachable that you cannot climb back out of; and it says nothing about whether a route is *pleasant*. It answers "can the probe get there", which is the question that stops a player building something unplayable, and not the question of whether the layout is any good.
- **A player's lattice can be trivially easy and there is nothing to stop that.** Picks are withheld from sandbox specimens, which removes the incentive to farm, but the mode/specimen matrix means a flat gold row under an open survey is a legal thing to build and sit in. That seems fine — it is a sandbox — but it does mean the game's difficulty claims stop applying the moment you leave the shipped specimens.
- **The logbook is local and unverified.** It is your own record of your own runs; there is no shared board and no server. Nothing stops a player opening the console and writing an entry — the save is a JSON blob and the whole game is readable source. `sanitiseLog()` guards against a *corrupt* save, not a *dishonest* one, and the mask/percentage agreement is a consistency check rather than a proof. The design that would make it shared (a route on PtychoHub, identity from the session cookie, a plausibility gate, and eventually deterministic replay of a recorded input trace) is written up but not built, and the replay tier has a real prerequisite: the loop runs on a variable `dt` clamped at 0.033, so a run is not currently reproducible.
- **"With upgrades" is a bin, not a ranking.** A level-1 instrument and a fully maxed one share a board and the maxed one wins. Two buckets is the cheapest honest split available before the upgrade curve is measured; the label should not be read as a fair fight.
- **The survey board may be unreachable.** It requires 100% of the columns, and nobody has checked that every column in either shipped specimen is reachable — the designer's reachability walker exists and could answer it in an afternoon. If one column is stranded, that board is permanently empty.
- **Nothing has posted a session board in anger.** The session board is exercised by seeded entries and by the ranking tests, not by a human solving the lattice, so what a real distribution of electron counts looks like — and therefore whether the board discriminates at all above the 33-electron floor — is unmeasured, like everything else on this list that says "measured against bots".
- **The upgrade curve is measured but not yet tuned.** `tools/run_balance.py --rigs stock,max,marginal` now measures every level-3 line against paired seeds and flags negligible or dominant coverage changes. The first baseline identifies FOV as dominant for the current bots and the full rig as potentially flattening graphene; those are hypotheses for human validation, not permission to change constants blindly. The 40%/70% pick thresholds and 30-pick campaign length remain estimates.
- **Nothing to spend picks on once maxed.** With every line at level 3 the draft is over and further sessions give no progression. A second specimen helps — a maxed rig has somewhere else to go — but two is not a progression system.
- **Blanking still needs one line of text.** The calibration sample opens on ground that is already scanned, which is the geometry the principle below asks for, and the light, the sky and the hum all go out on SHIFT. But the key itself has to be named, so a line under the probe names it when the beam is first wasted there (or, on any other sample, after three seconds of waste with 15 electrons gone), and never again once it has been used.

---

## Roadmap

### Near-term
- **Put it in front of a human.** Everything below the top of this file is measured against bots. `DOSE_BUDGET`, `REALIGN_COST` and `WIN_FRAC` are the three constants that a single playtest would settle, and all three are one-line changes.
- **Tune the upgrade curve from playtesting** — use the automated marginal-upgrade report to choose candidates, then validate step sizes, pick thresholds, and the 30-pick campaign length against human traces.
- **Mix the audio with real ears.** Levels and cutoffs were chosen by reading, not listening.
- ~~**Teach blanking through geometry**~~ — done: the calibration sample opens on a stretch that is already scanned, where blanking is obviously free.
- ~~Reconsider the win threshold~~ — done, `WIN_FRAC` is 0.85 with a tick on the HUD meter.
- ~~Sound/juice pass~~ — done, see **Sound**.

### Medium-term
- ~~**Swap in a real reconstruction.**~~ Done. The perovskite scandate is traced off `obj_phase_roi_sum_Niter200.tiff` and the `SAMPLES` contract took it without a change to game logic.
- ~~**Multiple levels**, selectable like Explore mode.~~ Done for two; the picker is the control page's shelf.
- **Balance the sprint with humans.** The automated matrix now supplies a seeded regression distribution; record real routes and tune the bot profiles and clock from where competent players land.
- **A shared logbook.** The local board is built as the lower layer of one: an entry already carries everything a server row would (mask, rig, balance version, specimen hash). Inside PtychoHub the game is served same-origin from `/api/games/lattice-runner` behind `requireSession`, so identity is free — `getSessionUser(request).sub`, no name entry and no impersonation — and the write echoes the existing JS-readable `csrf_token` like every other write in the app. What it needs: one table, one GET/POST route, a plausibility gate (mask/percentage agreement, a dose floor set well under the measured 33-electron route, a duration floor, a known specimen hash), and the fetch-or-fall-back in the panel. Record the input trace from the first day even though nothing reads it, because that is what makes verification possible later without throwing the board away.
- **Design sharing.** A design is four small integers per column; a base64 fragment in the URL would make a lattice something you can hand to someone, which is the only thing the designer is currently missing. It pairs with the board: a shared design has a stable hash, and a hash is a board key, which is the one honest way a sandbox lattice could ever earn one.
- **Balance the perovskite with humans.** Its automated baseline is checked in; test whether 85% of 203 columns is the right bar when real players meet its dense coverage and small oxygen footholds.
- **More real specimens**, one per paper/structure. Every reconstruction with a resolvable lattice is a level, and the extraction is now a known pipeline: peak-find, fit the cell, classify sites by peak height, cut the field into bands along a lattice plane, lay them end to end.
- **Probe modes** — a wide/defocused probe resolves safely but coarsely; a tight coherent probe is riskier but reveals rare defects. Unlocking modes recontextualizes earlier levels on replay (Metroidvania-style backtrack incentive) instead of a flat difficulty curve.

### Long-term
- ~~**Richer scan report**~~ — done: the medals are the dose-efficiency grade, and the field notes a run found are read there.
- **Mobile touch controls** if the Kids section audience needs them.

---

## Design Principles

1. **The goal is seeing the image, not filling a meter.** Numeric completion percentages are a means of tracking progress, never the reward itself — the reward is watching the true structure emerge from the noise.
2. **Resolving must cost something.** Free, instant reveals remove any tension from the signature mechanic. Dwell time, decay-on-leaving, local dose, and a global budget all price the same act.
3. **Seeing and destroying should be one action, not two.** Proximity resolves an atom and proximity knocks it out. A hazard system layered on top of the reveal mechanic would be arbitrary; a hazard that *is* the reveal mechanic is the subject matter.
4. **A budget needs counterplay.** A global dose limit on its own is a countdown the player can only lose to. Beam blanking turns it into a routing decision, which is where the skill lives.
5. **Hazards should be physically motivated where possible.** Wobble, flicker, and dose tolerance all come from atomic mass, not arbitrary tuning — more defensible and more teachable than a random difficulty knob.
6. **Movement forgiveness is invisible but load-bearing.** Coyote time, jump buffering, variable height, and fall-gravity punch should be protected, not regressed, by any future feature work.
7. **Curiosity content should never punish the direct path.** Off-path dopants reward exploration with real facts; players who beeline the exit lose nothing structurally.
8. **Teach through geometry, not text.** The first encounter with any new mechanic (resolve dwell, blanking, wobble, dose) should be introduced by safe level layout before it's ever combined with real stakes.
9. **Every visual effect should be the physics, drawn.** Converging electron streaks, Airy rings, the raster sweep, a column resolving by gaining spatial frequency rather than by filling a bar, brightness scaling with atomic number — each is something the instrument actually does. Effects that would only be "sci-fi polish" don't earn their frame time, and effects that are the subject matter teach it for free.
10. **A mode changes what is scarce, never what is true.** Knock-out is permanent in every mode because that is the specimen, not a difficulty setting. Modes are allowed to move the constraint — electrons, seconds, nothing — and to move the bar that counts as finished; they are not allowed to make the physics lie, and no future one should.
11. **Anything the player can build, the engine should not be able to tell from the real thing.** A designed lattice goes through the same `build()` contract as a measured reconstruction and gets the same phase image, survey scan and dose physics. The moment a sandbox specimen needs a special case in `update()`, the seam has been broken.
12. **Colour is identity; warmth is cost.** Element hue means element. Anything warm on screen means the player is spending dose or destroying something. Hazards that aren't dose-driven (scan drift) are telegraphed with motion, never by borrowing a hue that already means something else.
