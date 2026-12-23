# The benchmark

BLOCKMIND tests whether vision-language models can tell what a building surface is made of, what that implies
physically, and how sun, rain and heat behave across the boundary between inside and outside. Every item is a real
Matterport3D photograph; every key comes from a human annotator's labels, changed only by logged rules.

## Stage 1: points (`data/benchmark/stage1/`)

One photograph with a ring marker around one point. 1,920 scored points (1,934 built, 14 removed by quality control)
from all 90 buildings: the 1,485 points the annotator placed on Stage 1 photographs, 443 surface markers they labelled
in the Stage 2 walks, and 6 closed doors from the walks.

| Experiment | Question | Scored as |
|---|---|---|
| S1-A | material, one of 15 options (plaster or drywall, paper or wallpaper, wood, laminate, plastic, rubber, cork, textile, mineral fiber, metal, glass, ceramic, brick, concrete, stone or stone composite) and reflectance (reflective / non-reflective) | material accuracy; reflectance balanced accuracy |
| S1-P | thermal mass band (low / medium / high), porosity (porous / semi-porous / non-porous), and a heat-capacity estimate | balanced accuracy on the clear-cut points (the point's catalogue range lies in one band); all points alongside |
| S1-A2, S1-P2 | the same with a second view of the point (Stage 2 points seen in two walk frames) | as above |

Physics keys come from the material's catalogue entry with sourced ranges (`data/benchmark/catalogue_ranges.json`,
107 entries, 928 evidence rows in `ranges_sources/`): a range reaching two bands is borderline and either band counts.
Painted walls and ceilings with no visible substrate are keyed as gypsum board or plaster (one paint rule everywhere).

## Stage 2: walks (`data/benchmark/stage2/`, frames in `stage2_frames/`)

56 walks in 29 buildings, each 12 photographs: 6 indoors, then 6 outdoors or semi-outdoors, crossing one doorway (the
OPENING, boxed in the frames where it is visible). Numbered red rings mark surfaces on both sides.

| Experiment | Family | Question | Role |
|---|---|---|---|
| S2-P | P_surface | each marker's material entry (catalogue) and reflectance | main |
| S2-O | P_opening | the opening: what it is (door, window, open passage), width, see-through, blockers, open or closed | diagnostic |
| S2-A | A_exposure | in a stated scenario (sun or rain from above or sideways; the opening fully open or sealed), does sunlight / rain hit the marker's point directly | main |
| S2-D | D_same_type | are two marked surfaces the same material type | main |
| S2-B | B_passage | in a stated scenario, which of direct sunlight, rain and moving air come through the OPENING | control |
| S2-C | C_heating | equal heat into equal volumes of two marked materials: which one's temperature rises more (or less) | control |
| S2-V | V_reseen | in which of the outdoor images 7–12 the marked indoor surface can still be seen | control |
| S2-M | M_recall, M_applyA, M_applyD | after the walk, from the model's own notes (memory): recall a surface, apply exposure, apply same-type | main (memory) |
| S2-N | note | the notes the model writes while walking (coded by rule, validated by hand) | descriptive |
| S2-X | (blind) | the same questions as text only, no photographs (forced choice) | control |
| S2-F | (free notes) | memory with free-form notes instead of guided ones | secondary |

A, B and C are asked three times (sampled); the mean is the main score, the majority vote and pass^3 are secondary.
The annotator's exposure key is primary; a ray-traced key from the mesh (`data/raytraced_exposure/`) and a mesh-visibility key
for S2-V are second keys.

## Question sets (`data/benchmark/questions/`)

1,996 targeted items on the same walks and frames (dev 208, test 1,788), 15 families:

| ID | Family | Role |
|---|---|---|
| Q-HS | heating, two markers on the same side: equal heat into equal volumes, whose temperature rises more | main |
| Q-ST | same type, same side | main |
| Q-RS | re-seen: is the ring on the same surface as the earlier marker | main |
| Q-GD | glass door: with the door replaced by a sealed pane of clear glass, does sun / rain still reach the marker | main |
| Q-WARM | which stays warm after dark | main |
| Q-SH | which is shinier (pairs tagged by material stereotype) | main |
| Q-PA | passage through the opening | control |
| Q-HOT | which gets hotter in the sun | descriptive |
| Q-SP | does spilled water stay on the surface or soak in | descriptive |
| Q-OS | the opening's surface: door material and reflectance | diagnostic |
| Q-ES | the exterior space: outdoor or semi-outdoor, enclosure, shelter | diagnostic |
| Q-PO | fixed obstructions over a marker | diagnostic |
| Q-SU | the material under a finish or covering | diagnostic |
| Q-MR | marker reading (keyed from the rendering) | probe |
| Q-DS | door state | probe |

Each question is asked three times; a text-only arm asks it without the photographs.

## Splits (`data/benchmark/splits.json`)

- **dev**: the walks of 6 one-walk buildings that pass the gates, and every Stage 1 point in those buildings (130).
  Used only for the trial run and settings; never in reported results.
- **test**: everything else (1,790 Stage 1 points). The *robustness* subset (10 walks, 198 points) and the *anchor*
  set come from test and stay in the main results.
- 757 test points were never sent to any model before the prompts were frozen ("eyes-off"); they are reported beside
  the rest as a confirmation set.

## Keys and quality control

- `answers_original.jsonl` holds the key as derived from the annotation; `answers.jsonl` the final key. Every change
  between them is in `key_changes.jsonl` with its date, rule, old and new value (5,379 rows); no change was ever made
  from model outputs. Both keys can be scored.
- Quality control (`qc/removals.json`, `qc/door_state_flags.json`): 14 Stage 1 points removed (rings on the wrong
  object, duplicated markers, contradictory reflectance), 6 contradictory Stage 2 cells unscored, door-state flags
  for walks where the door changes state.
- Not-determinable reference cells are never scored. `not_sure`, invalid and missing answers count as wrong.

## Run settings

- Stage 1: reasoning budget 16,384 tokens, answer budget 256. Stage 2 and question sets: reasoning budget 22,000 for
  every model.
- Greedy decoding for answers without reasoning; the model card's sampling for open models with reasoning; closed
  reasoning models at their provider's fixed sampling, with the lowest reasoning effort at which the model reasons on
  most requests on the dev split (the "effort rule": on Stage 1, GPT-6.2 high, the two Claude models xhigh and the two
  Gemini 4 models low; on Stage 2 and the question sets, GPT-6.2 Sol high, GPT-6.2 Astra medium, the two Claude models
  high and the two Gemini 4 models low). GPT-6.3 Astra ran at high effort throughout (checked on the dev split).
- Photographs at full size (1280×1024); the closed models' Stage 2 and question-set photographs are resized to
  960×768 at send time (Lanczos, JPEG quality 92), the same for every closed model.
- Every request records its stop reason, model version and token usage.

## Statistics (`scripts/final_score.py`, `scripts/final_stats.py`)

Hierarchical Bayesian intervals clustered by building (Stage 1) or walk (Stage 2) (beta-binomial; checked against a
cluster bootstrap), paired comparisons of each configuration with a reference configuration, Holm correction over the
pre-registered list (six headline measures: S1-A material, S1-A reflectance, S2-P type, Q-HS, Q-RS, Q-ST),
Benjamini-Hochberg for exploratory analyses, and rank intervals. Configurations added after the analysis plan was
frozen (the closed models) are corrected among themselves, leaving the pre-registered p-values unchanged.

Baselines (`scripts/final_baselines.py`): majority class, frequency guessing, SigLIP so400m and OpenCLIP ViT-L-14
zero-shot, catalogue lookup from the gold material and from each model's own material answer, the side rule
(indoor = shaded, outdoor = exposed), always-hit and always-not-hit.

## Robustness (robustness subset)

Five rewordings of every question template (45 templates, checked by hand), option rotation (CircularEval), a 2×3
answer-format ablation (JSON / choice / free text, reasoning on / off where the model allows), an alternative marker
(a larger blue ring, `robustness/alt_marker/style.json`), three stability reruns, three memory controls
(current photo only, notes only, invariance), and S2-A with the facts given as text. Exploratory Stage 1 arms: S1-A
with the annotator's object name, and S1-P from their material label alone (text only).

Four further exploratory arms change one sentence of the prompt and nothing else (`scripts/final_added_arms.py`; its
`check` command verifies this for every request):

| Arm | Models | Items | Change |
|---|---|---|---|
| `wording:plain` | all 23 Stage 1 configurations | the 279 clear-cut thermal-mass test points | "Imagine a thick, solid block of this material." deleted |
| `wording:as_laid` | the same | the same | that sentence replaced: the material as found in the building, with the air it normally holds |
| `named:photo` | the 16 open configurations | the 568 test points with a clear-cut thermal mass or porosity | photograph and ring as in the main run, plus the annotator's material name |
| `rule:stated` | the 7 open models, GPT-6.2 Sol, Claude Sonnet 5.5, Gemini 4 Hydrogen | same-side heating and warm after dark (668 test items) | "about the same" defined: the published ranges of the two materials overlap |

Two scoring settings of the paper follow from how the questions are worded. Thermal mass leaves out textiles
(`BM_S1_THERMAL_EXCLUDE=textile`): the prompt asks for a solid block, while the catalogue gives a textile as laid, air
included. Warm after dark counts only the pairs whose published ranges do not overlap and that hold no textile
(`BM_Q_CLEAR_ONLY=warm_after_dark`): for the others, heat capacity alone does not settle the answer.
