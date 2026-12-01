# episode.js API

`episode.js` is an ES module loaded by `scene.html`. It exports a default function that receives a context
object and returns the shots. Optionally it exports `character` to restyle the outfit.

```js
export const character = { hoodie: '#3b78db', hoodieDark: '#2d5fb3', beanie: '#f4c430', beanieBand: '#e0a91c',
                           skin: '#f6f4ef', legs: '#1b1a20', shoe: '#ffffff', sole: '#e2493b' };   // all optional

export default function episode({ TL, S, E, CUT, D, at, wt, dolly, POSE, fx, smooth, lerp, clamp }) {
  return {
    shots: [ /* exactly one per script line */ ],
    blinks: [0.9, 3.4],   // optional absolute times; default = automatic blinks every ~2–5 s
    punch: true           // optional; false disables the zoom-punch + flash at cuts
  };
}
```

## Contents
1. Context object
2. Shot fields
3. Poses
4. Face parameters, 4b. Cast (more people)
5. Environments (lighting), 5a. Sets (locations), 5c. The cosmos set, 5b. Outfits
6. Effects (`fx`), props and infographics (facts, labels, measure lines, pulses)
7. Cameras and the set layout
8. Extending the engine

## 1. Context object

| name | meaning |
|---|---|
| `S[i]`, `E[i]` | absolute start / end time (s) of narrated line *i* |
| `CUT[i]` | absolute start of shot *i* (= `S[i] - 0.3`, shot 0 starts at 0) |
| `D[i]` | duration of shot *i* (last shot runs to the end of the video, including the tail) |
| `at(line, word, nth=0)` | time a word starts, **relative to that line's shot** — use for keyframes |
| `wt(line, word, nth=0)` | same, absolute time |
| `TL` | the full `timeline.json` (`words`, `lines`, `labels`, `duration`, ...) |
| `dolly(u, dur, p0, p1, look, extra)` | linear camera move from `p0` to `p1` over `dur`, looking at `look` |
| `POSE(name, overrides)` | a pose from the library, with any parameters overridden |
| `fx` | procedural motion helpers (section 6) |
| `smooth(a,b,x)`, `lerp`, `clamp`, `easeOutBack` | math helpers |
| `COSMOS` | centres of the `cosmos` set's regions, plus `sunEarth`, `youAreHere`, `andromeda` (section 5c) |
| `FORMAT`, `W`, `H` | `'short'` (1080×1920) or `'video'` (1920×1080) and the frame size |

All shot times (`u`) are seconds since the shot started.

## 2. Shot fields

```js
{
  set: 'kitchen',                                  // location (section 5a); default 'field'
  env: 'golden',                                   // time of day / lighting look (section 5)
  pose: [[0, POSE('tired')], [at(2,'switching') + 0.7, POSE('nod')], ...],   // [time u, pose] keyframes
  face: [[0, { eyeOpen: 0.4, bags: 0.8 }], ...],   // [time u, face params] keyframes
  cam: (u) => ({ p: [x,y,z], l: [x,y,z], roll: 0, fov: 38 }),   // camera position, look-at, optional roll/fov
  update: ({ u, t, pose, face, props }) => { ... } // optional per-frame hook: mutate pose/face, set props
}
```
Keyframes blend with smoothstep; parameters not given fall back to the neutral defaults, so each keyframe only
needs what differs from neutral. Hold a pose by repeating it at a later time. A quick snap = two keys ~0.15 s apart.

## 3. Poses

Library (`POSE(name)`). **Look at `references/poses.jpg`** to see every pose rendered, which is quicker than
reading this table when you're picking the action for a beat:

| name | reads as |
|---|---|
| `idle` | neutral standing |
| `think` | hand on chin, other arm across belly, head tilted |
| `stretch` | both arms straight up, leaning back (yawn/stretch, triumph) |
| `hips` | hands on hips, chin up (smug, confident) |
| `cheer` | arms up in a V (celebration) |
| `point` | screen-right arm pointing out to the side, head turned that way |
| `shrug` | forearms out, palms up, head tilted ("no idea") |
| `facepalm` | hand up to face/chin, head down (disappointed) |
| `wave` | screen-right arm raised; add `fx.wave` in `update` to wave |
| `tired` | slumped shoulders, soft knees |
| `nod` | head dropped forward, knees buckling (falling asleep) |
| `jolt` | startled snap upright, arms flung out |
| `scared` | arms up defensively, recoiling, head turned (pair with `fx.tremble`) |
| `sway` | woozy lean |
| `sit` | sitting on the ground, leaning back on arms (use a lower camera) |
| `holdMug` | screen-right hand holding something at chest height (pair with `props.mug`) |
| `sip` | screen-right hand at the mouth: drinking (pair with `props.mug` + `props.mugTilt ≈ -0.9`) |
| `fallen` | lying on its back (drive `pose.fall` with `fx.fall` for a gravity fall) |

Raw parameters (radians) for custom poses or overrides — "A" limbs are on screen-left, "B" on screen-right when facing camera:

| param | effect |
|---|---|
| `x`, `z` | position on the ground (default -0.1, 0.9). Animate between keys to move the character |
| `ry` | facing; 0 = toward camera, ±1.2 = three-quarter turn (use while walking) |
| `hipY` | raise/lower whole body (negative = crouch) |
| `lean`, `side`, `twist` | torso pitch (+ forward) / roll / yaw |
| `hx`, `hy`, `hz` | head pitch (+ looks down) / yaw / roll |
| `aSx`/`bSx` | arm swing (negative = forward/up in front) |
| `aSz`/`bSz` | arm raise to the side (positive = outward; ~2.7 = straight up) |
| `aEx`/`bEx` | elbow bend (negative bends forearm forward/up) |
| `aEz`/`bEz` | forearm bend toward the body (positive) |
| `lHx`/`rHx`, `lK`/`rK` | hip swing (negative = leg forward), knee bend (positive) |
| `fall` | 0 standing → 1 lying on back (pivots at the feet) |

## 4. Face parameters, 4b. Cast (more people)

`references/faces.jpg` shows 12 ready-made expressions with their parameters.

| param | range | effect |
|---|---|---|
| `eyeOpen` | 0–1 | <0.12 draws closed "sleep" arcs; 0.4–0.6 = heavy-lidded (tired, smug) |
| `wide` | 0 / 1 | shocked eyes: white circles with tiny pupils (overrides eyeOpen) |
| `brow` | -1…1 | + = angry/smug (inner ends down), − = worried/sad |
| `browY` | px | move both brows (negative = raised) |
| `browA` | px | raise only the screen-left brow (negative = up) → skeptical/curious |
| `lookX`, `lookY` | -1…1 | pupil direction |
| `smile` | -1…1 | mouth curve (negative = frown) |
| `open` | 0–1 | open mouth (gasp, yawn, yell) |
| `mouthW` | ~0.5–1.2 | mouth width (small "o" = 0.5 with open 0.3) |
| `bags` | 0–1 | purple eye bags |
| `sweat`, `sweatY` | 0–1, px | sweat drop and how far it has slid down |
| `blush` | 0–1 | cheek blush |

Useful combos: smug `{eyeOpen:.55, brow:.45, smile:1, blush:.6}` · shocked `{wide:1, brow:-.6, open:.9, mouthW:.6, sweat:1}` ·
curious `{browA:-24, brow:.1, smile:.1, mouthW:.7}` · asleep `{eyeOpen:0, smile:.5, mouthW:.6, blush:.8}` · annoyed `{eyeOpen:.5, brow:.5, smile:-.5}`.

## 5. Environments

`references/environments.jpg` shows all six.

`env` per shot: `day`, `morning` (warm, bright), `golden` (late afternoon), `dusk` (purple/pink, a few stars),
`night` (dark blue, stars, moon), `storm` (grey, flat). Changing env between shots is the cheapest way to show time passing.

## 4b. Cast (more people)

```js
export const cast = {
  doctor: { coat: '#ffffff', hoodie: '#4a7fc1', hat: 'hair', hair: '#2b1d14', glasses: true },
  nurse:  { coat: '#7fc8c0', hoodie: '#5aa9a0', hat: 'bun', hair: '#5a3a22', lashes: true },
  boss:   { top: 'shirt', hoodie: '#f4f1ea', hoodieDark: '#d9d4c8', tie: '#e2493b', hat: 'none', mustache: true, hair: '#4a4a52', height: 1.06 },
  kid:    { hat: 'cap', beanie: '#e2493b', beanieBand: '#ffffff', hoodie: '#f4c430', hoodieDark: '#e0a91c', height: 0.72 },
  ...Object.fromEntries([...Array(8)].map((_, i) => ['p' + i, { random: i + 3 }]))   // a crowd of 8 varied people
};
```
Look fields (anything left out falls back to Bobble's): `hoodie`/`hoodieDark` (top colours), `top: 'hoodie' | 'shirt'`,
`coat` (colour of a long lab coat or scrubs worn over the top), `tie` (colour), `hat: 'beanie' | 'cap' | 'hair' | 'longHair' | 'bun' | 'none'`
(`beanie`/`beanieBand` colour hats and caps; `hair` colours hair styles and moustaches), `glasses`, `mustache`, `lashes`,
`skin`, `legs`, `shoe`, `sole`, `height` (1 = Bobble, 0.7 = a kid). `{ random: seed, ...overrides }` makes a varied
person for crowds. `references/cast.jpg` shows examples. The name `hero` is reserved for the main character.

Per shot, add people with `cast`. Anyone not listed is off-screen for that shot:
```js
{ set: 'hospital', env: 'day',
  pose: [[0, POSE('scared', { x: MARK.left[0], z: MARK.left[1], ry: facing(MARK.left, MARK.right) })]],   // the hero
  face: [[0, { wide: 1 }]],
  cast: { doctor: { pose: [[0, POSE('shrug', { x: MARK.right[0], z: MARK.right[1], ry: facing(MARK.right, MARK.left) })]],
                    face: [[0, { brow: -0.3 }]], update: ({ u, t, pose, face, props }) => {} } },
  cam: (u) => dolly(u, D[1], [0, 2.6, 11.2], [0, 2.6, 10.6], [-0.05, 2.2, 1.2]) }
```
Leave out the shot's own `pose`/`face` to cut away from the hero (e.g. a close-up of the doctor alone).

- `MARK`: stage spots clear of every set's furniture: `center`, `left`, `right` (two-shot, camera z≈11), `farLeft`,
  `farRight` (groups, camera z≈14), `backLeft`, `backRight` (behind, for depth), `front`.
- `facing(from, to, cheat = 0.5)`: the `ry` that turns someone toward another person. It half-turns by default so
  faces stay readable on a phone; `cheat = 1` gives a true profile.
- **Lip sync:** in `script.json`, a line with `"speaker": "doctor"` makes the doctor's mouth follow the voice
  automatically (on top of their face keyframes). A name tag from `script.json` `cast.doctor.name` shows under the captions.
  Frame the speaker's face during their line.

## 5a. Sets (locations)

`set` per shot picks the location; `env` still picks the time of day, so `set: 'bedroom', env: 'night'` is a dark
room with the bedside lamp on and the moon in the window. `references/sets.jpg` shows all of them.

| set | what's in frame behind the character | notes |
|---|---|---|
| `field` | big tree (left), wheat field, fence, hills | outdoor sky + clouds; only set with `props.treeEyes` |
| `bedroom` | window with sky/moon (left), curtains, bed (right), nightstand lamp, poster, rug | lamp turns on at dusk/night |
| `kitchen` | mint counters, sink under the window, coffee machine, fridge (right), fruit bowl, checker floor | pendant lamp |
| `office` | window with city skyline (left), desk + monitor with code (right), bookshelf, plant, clock | screen glows; clock ticks |
| `hospital` | heart monitor with scrolling ECG (left), IV stand, hospital bed (right), privacy curtain | cool light |
| `street` | sidewalk, curb, road, row of city buildings, street lamp, bench, bin, hydrant | windows and lamp light up at night |
| `space` | grey moon surface with craters, rocket (right), flag, Earth in a black starry sky | overrides sky and lighting, whatever `env` says |
| `beach` | sand, sea with moving foam line, palm tree (right), umbrella + towel (left), beach ball | outdoor sky + clouds |
| `gym` | mirror (left), dumbbell rack and treadmill with a glowing screen (right), kettlebells, purple yoga mat | ceiling light |
| `bathroom` | vanity with sink, mirror and toothbrush cup (left), bathtub with a striped shower curtain (right), towel, bath scale | mint tiles |
| `supermarket` | three shelf units of colourful products, "FRESH DEALS" sign, a loaded shopping cart (right, in front) | bright, even light |
| `classroom` | blackboard with chalk drawings (left), teacher's desk with books, apple and globe (right), student desk, ticking clock | |
| `park` | grass, sandy path, trees and hills, bench (left), lamp post, playground slide (right), flowers | outdoor sky; lamp lights at night |
| `diner` | red-and-white floor, counter with stools and a menu board (left), flickering "OPEN" neon, booth with burger, fries and soda (right) | |
| `bank` | marble floor, columns, "BANK" sign, teller counter with a piggy bank and coin stacks (left), round vault door (right) | vault wheel sways |
| `cosmos` | deep space at true relative scale, laid out along -z (see 5c) | overrides sky and lighting; camera far plane 250,000 |
| `studio` | nothing: a plain backdrop of `shot.backdrop` (default `#ffd93b`) with even, shadow-free front lighting | for thumbnails, logos and cut-outs; render with `STILLS_PNG=1` for lossless stills |

All sets share one layout: the character stands at x≈-0.1, z≈0.9; the back wall of rooms is at z≈-3; the
interesting props sit in x∈[-3, 3.6]. So the camera framings in section 7 work in every set. Props like the mug and the cup
pyramid work everywhere. Each set is built in `engine/sets.js`; see section 8 to add your own.

## 5c. The cosmos set (space explainers)

`set: 'cosmos'` is one long scene. Each region only draws when the camera is near it, so a cut from one region to
the next is a jump through space. `COSMOS` in the context holds the centres. Units are free per region: each one is
to scale *inside itself*.

| region | `COSMOS.` | what's there | known-good camera `p` → `l` |
|---|---|---|---|
| Earth and Moon | `earthMoon` `[0,0,0]` | Earth r 3.2; Moon r 0.87 at x 203.7 (to scale); `props.lineup` 0..7 grows the planets into the gap | wide: `[98,16,222]` → `[102,0,0]`; Bobble by Earth: `[-1.2,2.4,16]` → `[-2.5,1.6,2]` |
| Sun | `sun` `[0,0,-5000]` | Sun r 55 with glow; Earth r 0.5 at `COSMOS.sunEarth` (to scale against the Sun) | tiny Earth before the Sun: `[-104,4,-4920]` → `[-30,0,-5000]`; side: `[-60,70,-4820]` → `[-38,0,-4985]` |
| solar system | `solar` `[0,0,-10000]` | Sun and 8 orbiting planets (orbit radii 9–60); `props.orbitSpeed` | `[0,62,-9925]` → `[0,-6,-10000]` |
| Voyager 1 | `voyager` `[0,0,-15000]` | the probe | `[7,2,-14987]` → `COSMOS.voyager` |
| nearest star | `star` `[0,0,-20000]` | a red dwarf, r 6 | `[0,4,-19966]` → `COSMOS.star` |
| Milky Way | `galaxy` `[0,0,-40000]` | 60k-star spiral, radius 600; `COSMOS.youAreHere` marks the Sun; `props.galaxySpin` | `[0,760,-39100]` → `COSMOS.galaxy` |
| Andromeda | `andromeda` | a tilted spiral beside the Milky Way | side-on to the line between them, about 6,500 out (see `examples/universe`) |
| cosmic web | `web` `[0,0,-80000]` | filaments of galaxies, region radius 16,000 | `[0,1800,-71000]` → `COSMOS.web` |

To put Bobble in space, give the pose world coordinates (`x`, `y`, `z` all work in the cosmos), turn it to the camera
with `ry: Math.atan2(cam.x - x, cam.z - z)`, and in `update` set `props.helmet = 1` and call `fx.float(pose, t)`.
Keep `galaxySpin` constant within a shot: rotation is `t × speed`, so changing the speed mid-shot jumps the galaxy.

## 5b. Outfits

`references/outfits.jpg` shows these presets; paste one as `export const character = {...}`:

```js
Classic   {}                                                                                   // blue hoodie, yellow beanie
Ember     { hoodie: '#d9412b', hoodieDark: '#a92f1f', beanie: '#2f2f36', beanieBand: '#1f1f25', sole: '#2f2f36' }
Midnight  { hoodie: '#26252e', hoodieDark: '#18171e', beanie: '#e2493b', beanieBand: '#b8352a' }
Bubblegum { hoodie: '#f28cb8', hoodieDark: '#d66a99', beanie: '#ffffff', beanieBand: '#e9e9ef', sole: '#f28cb8' }
Forest    { hoodie: '#3f8f4f', hoodieDark: '#2f6f3c', beanie: '#8a5a34', beanieBand: '#6d4426' }
Royal     { hoodie: '#6b45c6', hoodieDark: '#5233a0', beanie: '#33c4b0', beanieBand: '#26a090', sole: '#33c4b0' }
Sunset    { hoodie: '#f08a24', hoodieDark: '#c96c12', beanie: '#3b78db', beanieBand: '#2d5fb3' }
Frost     { hoodie: '#e9eef5', hoodieDark: '#c9d3e0', beanie: '#4fb6e8', beanieBand: '#3594c2', sole: '#4fb6e8' }
```
Keep one outfit per series so viewers recognise the character from episode to episode.

## 6. Effects and props

`fx` helpers mutate the pose inside `update` (they add on top of the keyframed pose):

| helper | use |
|---|---|
| `fx.fall(u, start, dur=.55)` | returns a value for `pose.fall`: gravity fall starting at `start` with a little bounce |
| `fx.tremble(pose, t, k)` | fear shaking |
| `fx.bounce(pose, u, k)` | happy/smug bouncing |
| `fx.walk(pose, t, k, speed)` | walk cycle (move `x` between keyframes at the same time; set `ry`) |
| `fx.wave(pose, t, k)` | waving forearm (with the `wave` pose) |
| `fx.shake(pose, t, k)` / `fx.nodYes(pose, t, k)` | head "no" / "yes" |

Props (set in `update`, reset every frame):
- `props.treeEyes = 0..1` — glowing eyes open in the tree trunk (hallucination/creepy beat). `props.treeLook` = pupil drift.
- `props.zzz = u0` — floating "Z" sprites start rising from the head at shot time `u0` (sleep payoff).
- `props.mug = 1` — a mug follows the screen-right hand. `props.mugTilt` tilts it (≈ -0.9 to drink, small positive
  jerks for a spill). Colour via `character.mug`. To keep the hand on the mug in any pose, override the B arm:
  `POSE('tired', { bSx: -0.6, bSz: 0.15, bEx: -1.15, bEz: 0.35 })`.
- `props.cups = 0..24` — a pyramid of takeaway cups beside the character (screen-left, x≈-1.45) builds bottom-up, one
  cup per unit, popping in as the value passes each integer; the last 3 lie knocked over in front. Animate it with
  `lerp(a, b, smooth(...))` and add `pop` SFX cues for the fast part. Frame it with a look-at around x≈-0.8.

Infographics (set in `update`, reset every frame; they work in every set):
- `props.fact = { text, sub, since }` — a big number card at the top of the frame ("384,400 km" / "from Earth to the
  Moon"). `since` is seconds since it appeared and drives the pop-in, so pass `u - t0` from a word anchor.
- `props.labels = [{ pos: [x,y,z], text, sub }]` — tags pinned to 3D points, with a ▼ pointer.
- `props.measure = { from, to, k, text, sub }` — a dashed line drawn from `from` toward `to` as `k` goes 0→1, with
  its label at the midpoint once `k > 0.6`.
- `props.pulse = { from, to, k, size, color }` — a glowing dot travelling from `from` to `to` (light crossing a gap,
  a signal, a planet's orbit). With `from == to` it is a glowing marker.
- `props.helmet = 1` — a space helmet on Bobble. `fx.float(pose, t)` drifts the pose in zero-g, and `pose.y` lifts
  the character off the ground in any set.

## 7. Cameras and the set layout

World units are about a metre. The character stands at x≈-0.1, z≈0.9 (feet at y=0, head centre y≈2.55, top of
beanie ≈3.3). The big tree trunk is at x=-2.9, z=-1.4 (its eyes prop sits on the trunk at y≈3.3), a fence and wheat
field run behind at z≈-14, the camera looks from +z. Frame is portrait (38° vertical FOV).

Known-good framings (from the example):

| shot | `p` (camera) | `l` (look at) |
|---|---|---|
| wide with tree | `[2.2, 2.5, 9.6]` → `[1.4, 2.35, 7.4]` | `[-0.7, 2.45, 0]` |
| medium full body | `[1.1, 2.45, 7.0]` → `[0.7, 2.45, 6.2]` | `[-0.1, 2.15, 0.9]` |
| close-up head+torso | `[1.0, 2.95, 5.8]` → `[0.7, 2.95, 5.2]` | `[-0.15, 2.4, 0.9]` |
| character + tree trunk eyes | `[1.6, 2.8, 10.4]` → `[1.9, 2.8, 9.2]` | `[-0.85, 2.7, 0.2]` (+ `roll` wobble) |
| overhead on the fallen character | `[0.1, 6.6, 3.2]` | `[-0.1, 0.35, -0.4]` |
| sitting | lower the camera to y≈1.4 and look at y≈1.0 | |

Slow push-ins (`dolly` over the whole shot) keep every shot alive; add small `Math.sin(u)` drift for handheld
nervousness, or `roll` for a disoriented dutch angle.

## 8. Extending the engine

New **sets** go in `engine/sets.js`: copy an existing block, build into a `THREE.Group`, follow the layout rules at
the top of that file, and register it as `sets.<name> = { group, outdoor, update(t, env, night) }`. Then add it to the
sets sheet in `docs/gallery/build_gallery.py`. `engine/scene.html` is plain Three.js; new props go there:
- build meshes with `mesh(geometry, toon(color), { outline: 0.02 })` to match the outlined cel-shaded look;
- expose the prop through the `props` object in `setTime` (add a default, then apply it after `shot.update`), so
  episodes can drive it per frame;
- keep everything a pure function of time `t` — frames are rendered out of order by parallel workers, so no state may
  carry over from one frame to the next.
