# Lattice Runner

A 2D platformer about electron ptychography, where the thing you use to see is the thing that does the damage.

You play a scanning probe crossing an atomic lattice. Atom columns are your platforms — but they start as dim, out-of-focus ghosts and only sharpen into solid ground once you linger nearby long enough, the way a real reconstruction is built up scan position by scan position. Every atom you resolve develops its own patch of the true reconstruction image, and the patches run together into one map as you go. The reward is watching the picture emerge.

The catch is the central bargain of electron microscopy: **to see an atom you have to hit it with electrons, and the electrons knock it out.** Proximity is what resolves an atom and proximity is what destroys it — the same act, two consequences. You carry one specimen's worth of dose, and how much of the picture you get to see before the beam runs out is the score.

The orange arc around a column is a net gauge while the column is under the probe: dose going in, minus the damage annealing back out. Getting away winds it down, and getting away vertically works best, because the probe is focused in the specimen plane and jumping defocuses it. So the arc filling under your feet is something you can actually outrun — jump, and it stalls. Get clear of the scan field entirely and the arc freezes where it stands: the specimen does not un-irradiate itself because you walked away, and that reading is still waiting for you when you come back.

Knock-out is permanent. A column you overexpose collapses out of its site and does not come back, so the platform you were standing on can become the hole you fall through — and below the lattice there is only the detector.

Falling isn't the end of the session, though. A real operator who loses the probe retracts the stage, re-inserts, and re-finds focus, and that costs beam time; so does this. You get put back on the nearest column still standing, twelve electrons lighter, with the footholds either side of it re-imaged so the first step back is solid. The run only ends down there when there is nothing left to pay with.

A run waits for your first key before the beam or the clock start, and **Esc** (or **P**) pauses rather than abandons. Losing window focus pauses it too, because a beam left on while you are away still cooks the column under the probe.

## Play

Open [`index.html`](index.html) in a browser. No build step, no dependencies, no server — it's one self-contained file.

## Atom Studio

The local Atom Studio GUI turns a reconstruction into a reviewed game level:

```sh
python3 tools/atom_studio.py
```

Then open `http://127.0.0.1:8765/`. It accepts TIFF stacks and common image
formats, offers manual placement, local peak fitting, and two-pass
bright/residual fitting, and exposes Atomap Gaussian refinement when Atomap is
installed in the same Python environment. Every fitted point remains a
candidate until it is accepted or rejected and assigned an element. Publishing
writes reviewed coordinates to `data/imported_levels.json` and the matching
browser data file; reload the game to see the new specimen.

See [`docs/ptycho-to-game-workflow.md`](docs/ptycho-to-game-workflow.md) for the
scientific review and provenance requirements. A projected column is not
automatically a chemically identified atom, and no threshold establishes that
every weak or overlapping column was extracted.

## Automated balance simulation

The game includes a deterministic headless entry point that runs the real
`update()` loop at 60 Hz. The command-line harness launches it in Chrome,
drives novice, intermediate, and expert bot profiles, and writes both the raw
per-run data and an aggregated Markdown report:

```sh
python3 tools/run_balance.py --runs 20
```

By default this compares stock and fully upgraded instruments across all
shipped specimens, the dose-limited session, and the 30-second acquisition.
Use a smaller matrix while iterating:

```sh
python3 tools/run_balance.py \
  --runs 10 \
  --samples graphene,scandate \
  --modes session \
  --profiles intermediate,expert \
  --rigs stock,max,marginal
```

`marginal` expands to ten rigs with one upgrade line at level 3. The report
then flags upgrades whose average coverage contribution appears negligible or
dominant, along with stock configurations that miss broad difficulty targets.
Results land in `output/balance/balance-results.json` and
`output/balance/balance-report.md`. Every run records its seed, so a regression
can be reproduced exactly. Pass `--browser /path/to/chrome` if Chrome or
Chromium is not in a standard location.

The bots are regression instruments, not claims about human skill. Tune
candidate numbers against their distributions, then validate movement feel,
comprehension, and enjoyment with human playtests.

The game opens on a title screen and **Enter** plays it; there is nothing to read first. The opening level teaches on the ground, with a few words written beside the thing they are about. A six-page **field guide** (you are the beam, staying close, breaking what you see, blanking, falling, solving) is one key away from anywhere with **?**, each page a moving picture of the mechanic made from the game's own pieces.

It also runs inside the [PtychoHub](https://ptychohub.com) Kids section, which fetches this repo's `index.html` through an authenticated proxy route. While this repo is private that card is contributor-only and the route is session-gated, so the game isn't reachable by the public. Making the repo public is the switch that ships it.

## The control page

Between runs you are on the **control page**. The left side is the shelf: every
sample as a card carrying the best picture you have recovered of it, today's
field first and a slot for drawing your own last, with your **instrument** and
the **logbook** underneath. The right side is whatever you have chosen: what it
is made of and how much dose each element takes, the **mode**, its medals, the
field notes you have found there, and **Begin**. When upgrades are waiting to be
chosen, the bar across the top counts them and takes you there.

A run ends on the **results**, set beside the picture you recovered: how much of
it, what it cost, the medal, the bonus, where it lands in the logbook, any field
notes, and the upgrade to choose. **R** plays again and **C** opens the control
page. From inside a run **Esc** pauses, and **C** from there leaves it.

Every menu works without a mouse. The arrow keys move, **Enter** presses, and a
key printed on a button presses that button.

## Modes

Three of them, picked on the control page. All three run the same simulation and the same physics; knock-out is permanent in every one of them, because that is the specimen rather than a difficulty setting. What changes is which resource is scarce, and that turns out to be enough to change what playing well means.

| Mode | Scarce | What it asks of you |
|------|--------|---------------------|
| **Dose-limited session** | 100 electrons, no clock | Route, blank, and spend the budget on picture instead of on re-alignment. Completed runs earn upgrades. |
| **30-second acquisition** | 30 seconds, dose free | Stage drift limits the acquisition window. Blanking now costs you seconds and saves you nothing, so the whole skill is coverage per second — the exact inverse of a session. Completed runs also earn upgrades. |
| **Open survey** | nothing | No clock, no budget, and the bar moves from 85% to every last column. Knock-out still bites, so the lattice can still be ruined; it just can't be hurried. **Enter** ends the run and shows the results. |

Every run is also dealt a **bonus** — find every field note, solve it with nothing knocked out, phase the whole lithium sublattice, phase 60% without a single re-insertion — so the same lattice is not the same run twice. Meeting it on a run that pays picks pays one more; on any other run it is just an extra goal. The moment it can no longer be met, it is crossed out.

**Today's field** is a fresh field of view every day (UTC), the same for everyone who plays it: one of the seeded samples, laid out from that day's seed, with its own board.

The sprint is the interesting one, because it inverts the lesson. In a session the beam is the resource and standing still is what costs you; in a sprint the clock is the resource and blanking is what costs you — but leaving the beam on while you loiter still destroys the columns you are about to want to stand on. Two opposite pressures, one dose model.

Dose-limited sessions and 30-second acquisitions feed the draft when played on a specimen that shipped with the game. Open surveys and lattices you drew yourself pay no picks; without a natural end or with a deliberately easy layout, they would make the upgrade economy meaningless. All three keep a **logbook**, though, because a board that ranks the scarce resource can't be farmed the way picks can.

## Runs and upgrades

A session ends when the electrons run out or the reconstruction is solved — 85% of the lattice, which is where a real reconstruction stops being ambiguous — and then you draft. Three instruments are offered, you keep one, and it carries into every session after. How much of the picture you recovered decides how many picks you get: one always, two at 40%, three at 70%. Abandoning a run with **R** earns nothing.

Picks settle on a completed dose-limited session or 30-second acquisition over a specimen that shipped with the game — see **Modes**. Every upgrade is a real technique, and each one moves only the parameter its physics actually moves:

| Code | Technique | What it does in the game |
|------|-----------|--------------------------|
| 80 kV | Low-voltage column | Knock-on tolerance up — fully for carbon and anything lighter, barely for gold, which was never near its threshold |
| GPU | Live GPU reconstruction | A half-converged column you leave keeps most of its phase |
| DED | Direct electron detector | Higher DQE: each electron carries more information, so columns converge on fewer of them |
| BLNK | Fast electrostatic blanker | Damage anneals faster inside the field |
| FOV | Wide-field scan coils | A bigger scan field — which irradiates more columns at once |
| CRYO | Cryogenic stage | Damps thermal drift, and slows radiolysis a little |
| SPRS | Sparse scanning | Fewer electrons per second and less dose rate, but slower convergence — good for a dose budget, bad against a clock |
| AUTO | Automated alignment | Ronchigram-based autofocus: a stage re-insertion costs 8 / 5 / 3 electrons instead of 12 |
| SCAN | High-speed scan generator | The probe moves faster |
| PZT | Piezo focal stage | Higher jumps (a jump is the probe leaving the specimen plane) |
| SHFT | Beam-shift deflectors | More reach while airborne |

Eleven lines, three levels each. Progress is kept in `localStorage`; if that's unavailable the game still runs, it just won't remember.

A stock jump reaches 136px — one row up, rows being 120px apart, with about 16px to spare — and the piezo stage at level 3 takes it to 252px, two rows. The scan field is a 175px-radius circle, so riding one row phases the rows above and below it. SCAN, PZT and SHFT are the only upgrades that change which routes exist rather than what a route costs.

On a stock instrument a solved reconstruction is reachable but tight: a route-following bot solves the carbon sheet for about 51 electrons with no falls, and every fall is twelve more. The rig is what makes it comfortable.

## The logbook

At the foot of the control page, a board of your best runs on the sample and mode you have chosen — and what it ranks is the point of it.

Percent resolved is the wrong number to rank on. The win bar is 85%, a routed player clears it with budget to spare, and a board of 85 / 85 / 85 is not a board. So the bar stops being the score and becomes the entry: solving the lattice qualifies you, and **what it cost is the rank.** Each mode ranks the one thing it makes scarce, which is the same rule that makes the modes different from each other in the first place.

| Mode | Qualifies | Ranked on |
|------|-----------|-----------|
| **Dose-limited session** | solved — 85% phased | fewest electrons |
| **30-second acquisition** | ran the full drift window | most lattice phased |
| **Open survey** | every last column | fewest electrons |

There is always a cheaper route, so the board never tops out — which finally gives a player who knows the route something to do with the budget they had nothing left to spend on. The survey board is the hard one: every column has to be phased, and a column knocked out before you resolve it can never be resolved, so one careless dwell puts 100% out of reach for the rest of the run.

Two rulesets, split on one boolean: **No upgrades** — every upgrade line at zero — and **With upgrades**. A bare instrument is the only setting where two runs are the same experiment, so it is the board that means something; the other is where a finished one gets to show what it can do. That makes **Reset upgrades** the door into the competition rather than housekeeping. There is deliberately no handicap: the upgrade steps are estimates, and a handicap built on untuned constants would be guesswork wearing a measurement's clothes.

Each entry carries the picture that run recovered rather than a number standing in for it — 152 bits of coverage, 19 bytes, redrawn against the specimen's own phase image. So the board is a wall of recovered reconstructions ranked by what they cost, which is the only shape a leaderboard can take in a game whose stated goal is seeing the image rather than filling a meter. It doubles as a consistency check: the bit count has to agree with the percentage the entry claims.

Boards are keyed by a balance version. Three of the constants a score depends on are one-line changes a single playtest would settle, and when one moves every posted number stops being comparable — so entries under an older tuning are kept and stop being shown, rather than quietly ranked against runs they can't be compared to. Specimens you designed keep no board, on the same argument that keeps them from earning upgrades.

Your own runs are local, in `localStorage` with the rest of your progress. Played inside **PtychoHub**, the logbook gets a **PtychoHub** tab: a **shared board**, everyone's best run per board, identified by their PtychoHub session — no name to type. A run that qualifies locally is posted there when it ends and the results screen says where it landed and who is just ahead. The server checks each run for internal consistency (the picture it claims has to match the percentage, the clock has to add up, the cost has to be physically reachable), which is a plausibility gate, not proof — see [`DESIGN.md`](DESIGN.md). Opened anywhere else, the shared board simply isn't there.

**Medals** are fixed bars per sample and mode, shown as three pips on each sample card and named on the results. A session's are set against that sample's measured *par* — the cheapest set of rows that solves it, ridden end to end at full speed: bronze for solving it, silver for 2.2× par or better, gold for 1.5× par with nothing knocked out.

## Controls

| Key | Action |
|-----|--------|
| ← → / A D | Move |
| Space / ↑ / W | Jump — coyote time and jump buffering are on, so it forgives near-misses |
| Shift (hold) | Blank the beam: no dose spent, no resolving, atoms cool off |
| Esc / P | Pause — resume, restart, or go to the control page (which abandons the run) |
| C | Control page, from the title, the pause card or the results |
| ? / H | Open the field guide |
| Enter | End an open survey and see the results |
| 1 / 2 / 3 | Take one of the three upgrades on offer |
| M | Mute / unmute |
| R | Abandon the run and restart (earns no upgrade); play again, from the results |

Blanking is the whole skill. Crossing ground you've already scanned costs nothing if the beam is off, so a good run is mostly about routing — not about moving fast.

## The physics is doing real work

Atomic mass isn't flavour text here. A single `vibrationFactor = √(m_C / m)` drives three separate behaviours:

- **how much dose an atom survives** — knock-on damage displaces a light carbon long before it budges a gold atom, so gold dopants are genuinely safe places to stand and think
- **how long a knocked-out atom survives** before it leaves its site for good — carbon is out in half a second, gold hangs on four times as long
- **how far drifting atoms wobble** — a nod to Debye–Waller thermal motion

Which means the level design falls out of the material rather than out of a difficulty knob. Two more pieces of real damage physics ride on top of it:

- **Holes grow.** An atom on the rim of a hole has lost neighbours, and an under-coordinated atom is displaced at a lower threshold (in graphene roughly 15 eV at an edge against 21 eV in the sheet). When a column leaves, the ones beside it take on that lower threshold — the dotted warm ring — which is why a hole in a real 2D crystal grows under the beam instead of sitting still.
- **Columns are stacks.** A projected column can be more than one atom deep; MoS₂'s sulfur sites are two. The beam sputters them one at a time, so an S₂ column first thins to a monovacancy — smaller, dimmer, still standing — and only then goes.

## Specimens

Ten lattices ship with the game, ordered on the control page from first contact to hardest (Intro · Core · Advanced · Expert), plus the daily field, and you can draw your own alongside them — see **Design your own specimen** below. The instrument you build carries across all of them; that's the point of having more than one, since a rig tuned on light carbon meets a heavy compound that punishes the same habits differently.

**Silicon [110]** — the textbook resolution test, and the first level: every site is a dumbbell, two columns 1.36 Å apart, turned to run along the scan so each pair fuses into one wide pad. Silicon takes half again carbon's dose, and the first stretch was scanned on an earlier pass — crossing it with the beam on buys nothing, which is blanking taught by the ground itself. One arsenic dopant hides a row down.

**Hexagonal boron nitride** — boron and nitrogen alternating. Boron is lighter than carbon, so the beam takes it first, and holes grow; in real hBN they grow as triangles with nitrogen edges, and a few left by an earlier exposure are already there. A carbon substitution — a candidate single-photon emitter — is the field note.

**MoS₂ monolayer** — after Jiang *et al.*, *Nature* 559, 343–349 (2018), DOI `10.1038/s41586-018-0298-5`, the electron ptychography that reached 0.39 Å on this lattice at 80 kV. Heavy molybdenum alternates with sulfur sites that are two atoms stacked in projection; about one in ten is already a monovacancy, and the beam makes more. The layout is illustrative, not a fit of that data.

**Gold on amorphous carbon** — the specimen microscopes are calibrated on. The carbon film has no lattice: its sites are jittered, some are missing, and a few move, because a thin film under the beam really does drift. Three gold nanoparticles sit on it as fused benches of the heaviest atom in the game. Nothing about it is measured, and the daily field draws a new one.

**LiCoO₂ cathode** — the layered battery cathode as the textbook R-3m projection: sturdy cobalt-oxide slabs, broken where an oxygen is missing, and between them the lithium — three electrons, almost no scattering, the faintest column in a phase image and the most fragile in the game (three quarters of carbon's dose). About a quarter of the lithium sites are empty, as in a charged cathode. Layout illustrative.

**Doped 2D lattice** — synthetic. A carbon sheet with three substitutions hidden in it and four vacancies to jump. Even ground, even columns; what it costs you is dose, not footing.

**Perovskite scandate** — measured, not invented. Traced off `obj_phase_roi_sum_Niter200.tiff`, a 277×277 px electron ptychography phase reconstruction at 200 iterations. 253 column peaks were located to sub-pixel precision and a lattice fitted through them, and what came back was a near-perfect square cell — a = 43.20 px, b = 42.98 px, interior angle 91.8° — with every site landing inside 0.012 of a cell edge. The 1.8° of shear is scan distortion, not crystallography.

Its description links to Zhen Chen *et al.*, “Electron ptychography achieves atomic-resolution limits set by lattice vibrations,” *Science* 372, 826–831 (2021), DOI `10.1126/science.abg2533`.

The cell contents are the textbook ABO₃ perovskite projection down a pseudo-cubic ⟨100⟩ axis:

| Site | Position | What it does |
|------|----------|--------------|
| A-site cation | corner | Split into a resolved dumbbell, 5.2 px apart along 127° — the antipolar A displacement of an orthorhombic (Pbnm) tilt system |
| B-site cation | body centre | Unsplit. It sits on an inversion centre, so it's the one site in the cell that doesn't move |
| Oxygen ×2 | cell edges | 0.34× the cations' peak height, and *not* on the edge midpoints: each is displaced 4.54 px off it, and in 100% of the 83 columns measured the direction is set by the parity of the cell indices. That's an antiphase octahedral tilt — and it's what puts the half-order reflections in the FFT, a superlattice at 30 px, 45° off the cell axes |

Column σ came out at 2.0–2.6 px, so the information limit sits well inside a single cell: this reconstruction resolves the splitting, which is the entire reason a phase image is worth retrieving. If the pseudo-cubic edge is ~4.0 Å, the pixel is 0.093 Å, the field of view is 2.6 nm, the A-site dumbbell is 0.48 Å across and the oxygen displacement is 0.42 Å.

Calling the three site classes Pr / Sc / O is the one assumption in there — it's the rare-earth-scandate reading of an A:B integrated-intensity ratio of 2.4. The site classes themselves are measured. A different perovskite is a three-symbol edit in `SCANDATE_SITES` and nothing else.

**The layout is the reconstruction.** The field is 6.1 cells wide and 6.2 tall, which is the wrong shape for a side-scroller, so it's cut along a lattice plane into two 3-cell bands and the lower band is laid to the right of the upper one, offset by a whole number of cells in both directions. Both halves are the same crystal, so the join is seamless — rows line up, the checkerboard continues. Every measured column is used exactly once and carries its own real deviation from the ideal site. The 44 faintest peaks were dropped: they sit on no consistent sublattice, so they're the noise floor, not oxygen.

**And the structure is the level design.** Every row is a continuous chain at the same 90 px horizontal pitch the carbon sheet runs at, with 120px of vertical row spacing, but the footholds alternate: heavy cation, oxygen, heavy cation. The A-site dumbbell's two columns are 16 px apart and fuse into one wide safe pad; the B-site is a single broad column; oxygen is a small one. Then `vibrationFactor` does the rest — oxygen survives 2.3 units of dose against the A-site's 6.8, and drifts three times as far. So the fast route along a row keeps landing on the fragile thing, and the only way across a perovskite is the oxygen. Which is also true in a real microscope, where oxygen is the first thing you lose.

**Twisted bilayer WSe₂** — measured from the 557×557 px, 16-bit MEP-with-EDF reconstruction published as Fig. 1E in Zhang *et al.*, *Science* 389, 423–428 (2025). The source shows a soliton in a 1.7° twisted bilayer. The offline extractor found 996 atomic-column peaks in the complete field and refined their centers with local two-dimensional quadratic fits; the game uses a contiguous 557×110 px band of 200 columns so the soliton remains real while the field has a playable side-scrolling aspect ratio. The median local statistical position uncertainty is 0.034 px. Coordinates remain measured and unsnapped. The W/Se assignment is the stated inference: the brightest unsupervised intensity class is treated as W and the other classes as Se.

The description ends with a compact link to Zhang *et al.*, *Science* (2025), DOI `10.1126/science.adw7751`; there is no separate citation panel inside the card.

The extraction is reproducible with:

```sh
python3 tools/extract_atomic_columns.py \
  "/path/to/MEP EDF.tif" \
  --output-dir output/mep-edf \
  --game-crop 0,220,557,330
```

That writes the full subpixel coordinate table, fit and shape measurements, a QA overlay, a packed game-data crop, and a new acquisition-like reconstruction that keeps the measured geometry while resampling the residual noise phase.

**ZSM-5 zeolite** — a playable interpretation of the [010] MFI reconstruction in Hui Zhang *et al.*, *Science* 380, 633–638 (2023), DOI `10.1126/science.adg3183`. The layout takes its cue from Fig. 2G: widely spaced straight 10-ring channels, small oxygen columns between brighter framework T columns (predominantly Si), and rod- or dot-like p-xylene contrast inside selected pores. The p-xylene appears only in the hidden phase image, not as a platform. The sparse game projection keeps 230 visible columns and omits alternate oxygen bridges for legibility; this is not a claim that those O sites are absent in the material. The drawn columns remain small, while their collision footholds are wider so the gaps can still be jumped. The geometry is illustrative, not a digitized extraction or an exact MFI structural model.

**NaNbO₃ / DyScO₃ interface** — based on Fig. 5b and the supplied 22-slice phase stack from Harikrishnan KP *et al.*, *Nature Materials* 24, 1433–1440 (2025), DOI `10.1038/s41563-025-02205-x`. The reconstruction shows a NaNbO₃ film above a DyScO₃ substrate. Along the substrate [1̄10]O projection, oxygen contrast changes from split columns associated with anti-phase octahedral rotations in the substrate to single columns associated with in-phase rotations in the film. The transition approaches the film pattern over roughly ten pseudo-cubic cells (~4 nm). To make that boundary a traversable route, the map rotates it ninety degrees, expands the transition along the run, and samples alternate oxygen links. It is an illustrative layout guided by the reconstruction, **not** a fit of atomic coordinates or intensities from the TIFF.

## Design your own specimen

The last card on the shelf is **Design your own**. It opens a grid editor at the same 90×120 px horizontal/vertical pitch the real specimens run at: drag to paint columns, right-drag or **E** to erase, **1**–**6** to pick an element, **D** to make a column drift. Play it straight from the editor, and it plays under whichever mode is selected, on your current instrument. Clearing the grid or deleting a design takes two presses, because neither can be undone.

Nothing about a lattice you drew is a special case in the engine. The designer emits exactly the atom array `scandate()` emits, so the hidden phase image, the opening survey scan, knock-on tolerance and the field notes all come along for free — that is what the `SAMPLES` seam was for.

Element choice is the level design, the same way it is in the perovskite. Each palette entry carries the two numbers that matter: how wide a platform it makes, and how much dose it survives, both of which fall out of atomic mass. Oxygen is a 32 px pad at 1.2× carbon's tolerance — a tightrope that dies first. Gold is a 57 px pad at 4×, a bench you can stand on and think.

**The editor knows your jump arc.** It walks the lattice you have drawn using the real constants the run flies on — `JUMP_VELOCITY`, gravity, the airborne speed your SCAN/PZT/SHFT levels actually give you — and rings in dashed orange every column the probe could neither reach nor scan from the spawn. Which means the advice is not a guess about the game, it is the game solved for reachability, and it changes as your instrument does: a layout that is unplayable on a stock column opens up once the piezo stage is in. The footer says what your jump is worth in the grid's own units: how many rows up, and how many empty cells across.

Alternate rows sit half a cell over, exactly the way the carbon sheet lays its rows out. Rows are now 120px apart, while resolved columns remain solid from every direction. Unresolved columns are still deliberately non-solid until the reconstruction converges—the central scan-before-you-can-stand mechanic.

Eight designs are kept, in `localStorage` alongside the rest of your progress.

## Swapping in more real data

Specimens live in the `SAMPLES` array behind a deliberate seam. Each one's `build()` emits an array of:

```js
{ x, y, element, intensity, r?, wobble?, note? }
```

Match that shape with any reconstruction export and it drops in without touching game logic. `renderTargetImage()` draws the false-colour reveal image from those columns, so a specimen brings its own hidden picture along with it.

## Look

Everything on screen is meant to be the instrument, drawn. The probe is a ray diagram with a face: electrons come down a converging cone and end up in one bright drop at the focus, which stretches when it jumps, squashes when it lands, sleeps while the beam is blanked, and looks alarmed when it is about to break something. It is also the lamp. The pool of light around it is the scan field at its true radius, so its edge is a readable instrument.

Behind the lattice, the sky is what the detector would be recording at that moment: the convergent-beam diffraction pattern of the columns under the probe, computed from where they actually are, with the overlapping discs ptychography works from sliding as you run. Blank the beam and the sky goes dark.

Unresolved sites are the same columns at a worse information limit — blurred, grey and not quite in place, pulling into focus and colour as they converge, because that is what a reconstruction gaining data actually looks like. No progress bar: the image quality is the progress bar, and the ledge on top of a column draws itself outward until the moment it can hold you. What you have recovered is drawn as a map, tinted by the elements in it, with contours of equal phase running between the columns. Dose is an arc winding around a column toward knock-out, and a column that goes is thrown down onto the detector, the way the beam was travelling. Columns are tied to their neighbours, so a landing dips the one you hit and ripples outward, and heavy atoms hardly answer.

Colour carries one meaning each: hue is element identity, and anything warm means you are spending dose or destroying something. The scan-drift hazard is telegraphed in motion — the ghost wanders vertically, and the column rides a rail with a chevron at each end of its travel — rather than by borrowing a colour that already means nitrogen.

The camera stands back to show the whole sample before your first key and after your last column, and follows the probe in between, at the same scale on every screen. If your system asks for reduced motion, the shake, the shimmer and the camera's sweeps are dropped.

Under it: sprites baked once at the screen's own resolution, a quarter-res additive bloom pass, and a DPR-aware canvas so none of it is soft on a retina display. Still one file, still no dependencies.

## Sound

Synthesised at runtime — no samples, still one file. The only continuous sound is the beam hum, and its filter opens as the probe heats up, so a column starting to cook is audible before the warning appears. It stops the instant you blank. That's the whole lesson of blanking, delivered by ear.

## Balance

The tuning is measured rather than guessed, by driving the shipped game headlessly at a fixed timestep. Riding one row end to end converges half the lattice for 20 electrons; rows 1 and 4 together solve it for 33. That's the floor. A bot that actually has to jump spends about 90 and falls four times on the way, which is 48 electrons gone on re-alignment rather than on looking at anything, which is why the results count your falls.

Leaving the beam on costs roughly 30 percentage points and twenty destroyed columns against the same route played with blanking. That gap is the game.

Sweeping at full speed destroys nothing, and neither does 90 px/s. Slow to 70 and it costs thirty-six columns. Hovering is the only thing the dose model punishes, which is the point.

The two new modes are not tuned to that standard yet, and the doc says so. The only unattended-probe sprint measurement predates the current clock: over the old sixty-second window it phased 18% of the carbon sheet, destroyed 19 columns, and fell seven times. The new thirty-second window still needs measuring with both unattended and routed runs.

One fix worth calling out: horizontal damping used to be applied per frame rather than per second, so the probe's top speed depended on your refresh rate — 237 px/s at 30 Hz, 118 at 60, 49 at 144. Above about 90 Hz it could no longer clear a gap in the lattice, which made the game close to unplayable on a 120 Hz display. Top speed is now ~120 px/s on any monitor.

## More

[`DESIGN.md`](DESIGN.md) has the full design document: mechanics, tuning constants, the measured balance tables, known limitations, and roadmap.
