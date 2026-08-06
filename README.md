TamperGuard — The Complete Technical Bible
Written so someone with zero prior context can read this end to end and understand exactly what the system does, why every design decision was made, the exact math behind every module, worked numerical examples, every edge case and how it's handled, and how to independently test each piece.
---
Part 0 — What Problem Is This Solving, In Plain English
A security camera watches a room. Two very different things can make the picture "go wrong":
Someone tampers with it on purpose — covers the lens with a hand or tape, smears something on it, sprays it, or twists the focus ring.
The picture legitimately changes — someone turns up the brightness in the camera's settings app, the room's lighting shifts, dust builds up on the lens over weeks, or a truck drives past.
A naive system that just says "the pixels changed → sound the alarm" cannot tell these apart. It will miss real tampering that happens slowly, and it will spam security guards every time a cloud passes overhead.
TamperGuard's entire design is built around answering four questions, in order, before it ever sends an alert:
Did something actually change? (raw signal)
Did it change in a way that looks like a physical object covering the lens, versus a global settings change, versus the lens going soft/blurry? (classification)
Did the change last long enough to be real, not a flicker? (temporal confirmation)
Is this the kind of change a security guard needs to see right now, or is it just gradual wear-and-tear for a maintenance ticket? (routing)
Everything below is organized as a stack of layers, each one answering a narrower slice of those four questions, feeding its output to the next layer up.
---
Part 1 — The Full Pipeline, At a Glance
```
Camera frame arrives (few times per second)
        │
        ▼
LAYER 0 — Calibration: "what does normal look like?"
        │
        ▼
LAYER 1 — Background modeling: "what's moving, and what should I ignore?"
        │
        ├──────────────┬──────────────────┬───────────────────┐
        ▼              ▼                  ▼                   ▼
   LAYER 2         LAYER 2b            LAYER 2c            LAYER 3
   Occlusion &     FSSM (settings      FOV / zoom          Imminent-tamper
   Defocus         classifier)         proxy               pre-warning
        │              │                  │              (independent,
        └──────────────┴──────────────────┘               doesn't feed
                        │                                  the alert path)
              PRECEDENCE RULE — "who's right when two
              signals disagree about the same event?"
                        │
                        ▼
              LAYER 4 — Temporal confirmation: "did this
              actually last, or was it a flicker?"
                        │
                        ▼
              LAYER 5 — Drift routing: "is this a sudden
              attack, or slow natural drift?"
                        │
                        ▼
              LAYER 6 — Multi-node correlation (optional,
              only relevant with more than one camera)
                        │
                        ▼
              LAYER 7 — Explainability & alerting: evidence
              capture, hashing, Grad-CAM, SMS/Telegram
                        │
                        ▼
              React dashboard: live feed, alert log, zone
              editor, sensitivity sliders, tamper timeline
```
Every layer is a separate, independently testable Python module. None of them share hidden state — they pass explicit result objects (dataclasses) to each other. That matters for the next section, because it means every single layer below can be explained, tested, and reasoned about completely on its own.
---
Part 2 — Layer 0: Calibration (the baseline everything else compares against)
File: `detection/calibration.py`
One-line goal: take one clean frame and record a complete mathematical fingerprint of "normal," so every later layer has something concrete to compare against.
Why this needs to exist at all
Every layer above asks some version of "has this changed compared to before?" That question is meaningless without a stored "before." Layer 0 is that stored "before" — computed once at startup, and again any time the operator presses the Recalibrate button.
The math
Calibration converts the frame to grayscale, then computes a bundle of statistics twice: once for the whole frame, and once for each quadrant of a 2×2 grid (or a 2×4 grid if a wider spatial split is ever needed). Both passes reuse the exact same statistics function, so there's no risk of the whole-frame numbers and the quadrant numbers being computed two subtly different ways.
For each region (whole frame, or one quadrant), it computes:
Brightness mean: $\mu = \text{mean of all pixel values}$
Contrast (standard deviation): $\sigma = \text{std of all pixel values}$
Histogram: a 256-bin count of how many pixels have each intensity value, then L1-normalized so all 256 bins sum to exactly 1.0 (this makes histograms from different-sized regions directly comparable).
Edge Density Ratio (EDR): the fraction of pixels whose Sobel gradient magnitude exceeds a threshold — i.e., what percentage of this region is "sharp/textured" versus "flat."
ORB keypoints: up to 500 geometric anchor points (corners, sharp textured spots) found by OpenCV's ORB detector, along with their descriptors (a numeric fingerprint of what the area around each point looks like, used later for matching).
Quadrant boundary math: the frame is split into a grid using integer division, and the last row/column absorbs any pixel remainder — so quadrant boxes always tile the whole frame exactly with no gaps or overlaps, regardless of the camera's resolution.
Keypoint coordinate translation: ORB is run separately on each quadrant crop, so the keypoints it finds come back in that crop's local coordinates (e.g., "pixel 10,10 of the crop"). Before storing them, calibration adds the quadrant's pixel offset in the full frame, so every keypoint — whether found in the whole-frame pass or inside a quadrant — lives in one shared, full-frame coordinate system:
$$x_{\text{full}} = x_{\text{crop}} + \text{offset}x \qquad y{\text{full}} = y_{\text{crop}} + \text{offset}_y$$
This matters later: Layer 2c (FOV proxy) matches keypoints between calibration time and live frames, and that only works if both sets of coordinates mean the same thing.
The keypoint floor — an edge case handled right here
A blank wall or a plain ceiling has almost no ORB keypoints — sometimes zero. If a downstream layer tried to compute a ratio like "live keypoints / calibration keypoints" on a region with 2 calibration keypoints, a single noise keypoint appearing or disappearing would swing that ratio wildly. So calibration stores an explicit `keypoint_count_usable` flag: true only if the region has at least `KEYPOINT_FLOOR = 15` keypoints. Every downstream consumer of keypoints (Layer 2c) is required to check this flag and refuse to compute a keypoint-based ratio when it's false — falling back to an `UNKNOWN_DEVIATION` label instead of a fabricated number.
Worked example
Camera watches an office. Calibration runs once at startup:
Region	Brightness mean	EDR	Keypoints
Top-left quadrant (blank ceiling)	200	0.01	3 (below floor → unusable)
Bottom-right quadrant (desk, keyboard, plants)	120	0.45	300 (usable)
From this point on, Layer 2 knows the ceiling quadrant simply cannot contribute a meaningful occlusion signal, and Layer 2c knows it cannot check FOV/zoom in that quadrant either — both facts come directly from these calibration numbers, not from a separate rule written elsewhere.
Edge cases and how they're fixed
Edge case	What would go wrong without the fix	The fix
Camera still auto-exposing when calibration runs	Every downstream layer inherits a wrong "normal"	Not a code fix — this is a demo-runbook item: press Recalibrate, wait ~2 seconds, visually check the displayed stats look sane before testing
Blank/low-texture quadrant	A tiny absolute change on a near-zero baseline looks like a 1000% relative change	`MIN_CALIBRATED_EDR_WEIGHT` floor in Layer 2 (below) gives such quadrants zero weight
Near-zero keypoint region	Ratio math on 1–2 keypoints is noise, not signal	`KEYPOINT_FLOOR = 15` — regions below this are marked unusable, and callers must fall through to `UNKNOWN_DEVIATION`
8-quadrant grid requested	8 isn't a perfect square — a naive splitter could do something wrong silently	`_quadrant_boxes()` explicitly handles `n_quadrants == 8` as a 2×4 grid, and raises a clear error for any other value instead of guessing
How to test this module
Run `pytest tests/test_calibration.py`-style coverage is folded into the modules that consume calibration; the direct behavioral checks live wherever `compute_calibration()` is exercised. If you want to sanity-check it by hand: point the camera at a mixed scene (some blank wall, some textured object), call `compute_calibration(frame)`, and print `snapshot.whole_frame.brightness_mean/contrast_std/edge_density` plus `[q.edge_density for q in snapshot.quadrants]` — the textured quadrant's EDR should be visibly higher than the blank quadrant's.
---
Part 3 — Layer 1: Background Modeling + Zone Masking
Files: `detection/background_model.py`, `detection/zone_mask.py`, `detection/zoned_background_model.py`
One-line goal: figure out which pixels are "moving/different" right now, while completely ignoring regions the operator has explicitly said not to care about (a spinning fan, a busy street in the background, etc.).
The math
MOG2 (Mixture of Gaussians background subtraction): OpenCV's `createBackgroundSubtractorMOG2` watches the video over time and statistically learns what "empty background" looks like per pixel. Each frame, it outputs a binary mask: white (255) = "this pixel doesn't match the learned background" (foreground/motion), black (0) = "matches the background."
Zone masking: the operator draws polygons on the dashboard marking areas to ignore. These polygons are rasterized into a same-size boolean mask (`ZoneSet.to_mask()`), where 255 means "ignore this pixel."
Pixel exclusion: a single vectorized NumPy operation forces any motion inside an ignore-zone to zero:
$$\text{masked}[p] = \begin{cases} 0 & \text{if ignore_mask}[p] = 255 \ \text{raw_mog2_mask}[p] & \text{otherwise} \end{cases}$$
implemented literally as `np.where(ignore_mask == 255, 0, raw_mask)`.
The denominator fix (the important part): the simplest way to measure "how much of the frame is currently in motion" is:
$$\text{foreground_ratio} = \frac{\text{motion pixels}}{\text{total pixels}}$$
But if 40% of the frame is a permanently-ignored zone, dividing by the total pixel count makes real motion in the remaining 60% look artificially small and under-sensitive. So the denominator itself excludes ignored pixels:
$$\text{foreground_ratio} = \frac{\text{motion pixels (already zeroed inside ignore zones)}}{\text{total pixels} - \text{ignored pixel count}}$$
This is implemented so precisely that `MaskedForegroundResult` explicitly carries `ignored_pixel_count` alongside the ratio, so the dashboard can show both numbers.
Worked example
A camera watches a parking lot; a busy street occupies 40% of the frame and is marked as an ignore-zone.
A car drives on the street: MOG2's raw mask lights up in that region, but the `np.where` step forces those pixels back to 0 before the ratio is computed.
A person walks into the remaining 60% of the frame: their motion pixels count fully, and the ratio is computed purely against the 60%-of-frame denominator — so the sensitivity to the person is exactly what it would be if the camera had never seen the street at all.
Edge cases and how they're fixed
Edge case	What would go wrong	The fix
Ignore-zone dilutes the denominator	Motion in the unmasked area looks weaker than it is, silently lowering sensitivity	Ignored pixels are subtracted from both numerator and denominator, not just zeroed in the numerator
Ignore-zone mask recomputed every frame	Wasted CPU — polygons don't change frame to frame	The rasterized ignore mask is cached and only rebuilt if the frame's shape changes
Frame resolution changes mid-run	Cached mask would silently apply the wrong shape	Cache key includes frame shape; a mismatch triggers a rebuild
Naive frame differencing instead of MOG2	A person walking normally, or lighting flicker, constantly false-fires	MOG2 is used specifically because it statistically learns the background over time rather than comparing only to the previous frame
How to test this module
`pytest tests/test_background_model.py tests/test_zone_mask.py tests/test_zoned_background_model.py`. A good manual check: define a zone over half the frame, wave a hand only inside that zone, and confirm `foreground_ratio` stays near zero; then wave the same hand outside the zone and confirm the ratio rises.
---
Part 4 — Layer 2: Tamper Signal Core (Occlusion + Defocus)
This layer answers: "Is something physically covering or blurring the lens right now?" It has three sub-signals: quadrant-resolved edge density (the primary occlusion detector), Laplacian variance (the defocus detector), and histogram comparison (a confirming signal only, never a standalone trigger).
4.1 Quadrant-Resolved Edge Density Ratio (EDR) — occlusion detection
File: `detection/quadrant_edr.py`
Why quadrant-level, not whole-frame: a hand covering one corner of the lens barely moves the whole-frame edge count (three-quarters of the frame is unaffected), so a whole-frame-only check badly under-reacts to partial occlusion. Splitting into quadrants means a hand over one corner collapses that corner's EDR sharply, which whole-frame math would smooth away.
The math, step by step:
Edge detection per quadrant: run a Sobel filter in both the x and y direction, then compute the gradient magnitude at every pixel:
$$M = \sqrt{G_x^2 + G_y^2}$$
EDR for that quadrant: the fraction of pixels whose magnitude exceeds a threshold:
$$\text{EDR} = \frac{#{\text{pixels where } M > \text{threshold}}}{\text{total pixels in quadrant}}$$
Relative drop versus the calibrated baseline for that quadrant:
$$\text{Drop} = \frac{\text{Baseline} - \text{Live}}{\max(\text{Baseline},\ 0.01)}$$
(The `0.01` floor — `MIN_CALIBRATED_EDR_WEIGHT` — prevents near-blank quadrants from producing an exploding/undefined ratio.)
Per-quadrant weighting, computed once from the calibration baseline (not recomputed every frame):
$$w_i = \frac{\max(\text{baseline}_i,\ 0)}{\sum_j \max(\text{baseline}_j,\ 0)} \quad \text{(quadrants below the 0.01 floor get } w_i = 0\text{)}$$
Weighted aggregate drop — the primary Layer 2 trigger value:
$$\text{Weighted_Drop} = \sum_i w_i \times \text{Drop}_i$$
The result object also carries `max_drop` and `min_drop` — the single largest and smallest per-quadrant drop — which the precedence rule (Part 6) uses to tell "one corner collapsed" apart from "the whole frame dimmed uniformly."
Worked example: A camera watches a room; the bottom-right quadrant is a textured desk (calibrated EDR 0.45), the top-left is a blank ceiling (calibrated EDR 0.01, weight ≈ 0 by the floor rule). A vandal tapes over the bottom-right corner.
Bottom-right live EDR collapses toward 0 → its drop ≈ 1.0 (nearly 100%).
The other three quadrants stay near their baselines → their drops ≈ 0.
Because the ceiling quadrant already had ~zero weight, and the bottom-right quadrant's large weight carries a drop of ~1.0, the weighted aggregate rises sharply — and `max_drop` (bottom-right) versus `min_drop` (an untouched quadrant) shows a large spread, which is exactly the signature the precedence rule uses to call this "localized," i.e., a physical object, not a settings change.
Edge cases:
Edge case	What would go wrong	The fix
Blank quadrant (near-zero baseline EDR)	Any tiny noise change looks like a huge relative drop, and would dominate a naive average	Weight floor (`MIN_CALIBRATED_EDR_WEIGHT = 0.01`) — such quadrants get weight 0, contributing nothing to the aggregate
Fully flat scene (every quadrant below the floor)	Weighted average would divide by zero	Falls back to equal weights across all quadrants, and `has_usable_quadrants=False` explicitly tells the caller to fall back to whole-frame comparison
EDR rises instead of falling	A negative "drop" value is unusual but not itself an alarm	Negative drops are valid output (documented as "possible noise"); it's the caller's job to only treat positive drops as an occlusion signal
How to test: `pytest tests/test_quadrant_edr.py tests/test_edr.py`. Manual check: cover one physical corner of the camera with a hand and print `result.quadrant_drops` — the covered quadrant's value should jump toward 1.0 while the others stay near 0.
4.2 Laplacian Variance — defocus detection
File: `detection/laplacian.py`
The intuition: a Laplacian filter computes the second derivative of pixel brightness — in plain terms, it looks for places where brightness is changing rapidly (sharp edges have big second-derivative swings; smooth blur has almost none).
The math:
$$\text{variance} = \text{Var}\big(\text{Laplacian}(\text{grayscale image})\big)$$
A sharp image has crisp edges, so the Laplacian output has wild swings (very positive on one side of an edge, very negative on the other) — statistically, a large variance. A blurred image has smoothed-out transitions, so the Laplacian output clusters near zero everywhere — a collapsed variance.
Worked example: camera focused on a brick wall; Laplacian variance normally sits around 800–850. A vandal sprays the lens with something clear — the image is still bright, contrast barely changes, and no dark object blocks the view (so neither EDR nor FSSM reacts strongly). But the crisp brick edges melt into a mushy blur, and Laplacian variance instantly plummets from ~800 to ~45 — this is the one signal built specifically to catch that failure mode.
Edge cases:
Edge case	What would go wrong	The fix
Used as a standalone trigger on noisy footage	Noise itself has high-frequency content that can spike variance unpredictably	Laplacian is treated as a Layer 2 confirming signal alongside EDR/histogram, combined via the temporal-confirmation and tier-assignment logic in Layer 4, never fired alone
Camera briefly loses focus (auto-focus hunting)	A single-frame dip would false-fire	Layer 4's dwell timer requires the drop to sustain, not just spike for one frame
How to test: `pytest tests/test_laplacian.py`. Manual check: physically defocus the camera (twist the lens or hold something translucent in front of it) and watch `laplacian.var()` collapse from its normal range toward near-zero.
4.3 Histogram Comparison — confirming signal only
File: `detection/histogram.py`
Compares the current frame's brightness histogram against the calibrated baseline histogram using `cv2.compareHist(..., cv2.HISTCMP_CORREL)`, which returns a similarity score from -1 (opposite distributions) to 1 (identical). This is deliberately never used standalone — a histogram shift can be caused by perfectly normal lighting changes, so it only ever confirms or adds context to a decision another signal has already made.
How to test: `pytest tests/test_histogram.py`.
---
Part 5 — Layer 2b: FSSM (Functional Settings Signature Matcher)
File: `detection/fssm.py`
One-line goal: figure out which specific camera setting someone changed — brightness, contrast, or the more complex "exposure/gamma" tone curve — using pure statistics, no machine learning.
The core mathematical trick: Coefficient of Variation (CV)
$$CV = \frac{\sigma}{\mu} \quad \text{(standard deviation ÷ mean)}$$
This ratio is the whole reason FSSM can tell brightness changes apart from contrast changes. If you multiply every pixel's brightness by a constant factor $k$ (a pure brightness/gain increase), both $\mu$ and $\sigma$ scale by exactly $k$:
$$CV_{\text{new}} = \frac{k\sigma}{k\mu} = \frac{\sigma}{\mu} = CV_{\text{old}}$$
The CV stays constant under a pure brightness change. But a contrast adjustment stretches or squeezes pixel values around the mean (leaving the mean roughly fixed while $\sigma$ changes) — which necessarily moves the CV. This one algebraic fact is what lets FSSM tell the two apart without any learned model.
The four output labels and exactly how each is decided
Every live frame, FSSM computes, relative to the calibrated baseline:
`brightness_delta = (live_mean - base_mean) / base_mean`
`contrast_delta = (live_std - base_std) / base_std`
`cv_delta = (live_cv - base_cv) / base_cv`
`hist_shape_score` = `cv2.compareHist` correlation between live and baseline histograms
Then classification runs through this exact decision order (from `_classify()` in the code):
No deviation: if both `|brightness_delta|` and `|contrast_delta|` are below `DEFAULT_DEV_THRESHOLD` (20%), nothing fires this frame.
`BRIGHTNESS_CHANGE`: brightness deviates significantly and contrast does not — or both deviate but the CV barely moved (`|cv_delta| ≤ 15%`), meaning the two scaled together proportionally, which is the signature of a pure gain/offset change.
`CONTRAST_CHANGE`: contrast deviates significantly and brightness does not — the spread of intensities changed while the average level held steady.
`EXPOSURE_GAMMA_CHANGE`: both deviate significantly and the CV shifted by more than 15% — a nonlinear tone curve compresses or expands midtones differently than shadows/highlights, which breaks the CV-preserving property that a purely linear (brightness/contrast) transform has. There's also a tiebreaker: if both signals are significant and the histogram correlation drops below `0.70` (genuinely distorted shape) even when the CV delta is borderline, it still classifies as `EXPOSURE_GAMMA_CHANGE`.
`UNKNOWN_DEVIATION`: something crossed the threshold but doesn't cleanly match any of the three patterns above. This is treated as a legitimate output, not a failure — an honest "something changed, we're not sure exactly what" beats staying silent.
Important implementation detail on histogram correlation: it is deliberately not used as the primary discriminator. Empirically, a large pure-brightness shift moves histogram bins so far that the correlation score can go negative — which would make a simple brightness change look like a "distorted" gamma curve if correlation were checked first. So it's only consulted as a tiebreaker, after the CV/mean/std checks have already run.
The independent sustain/debounce timer
FSSM keeps its own timer, completely separate from Layer 2's timer. Each frame:
If the label is `None` (nothing deviant) → timer resets to zero.
If the label just changed (e.g., `BRIGHTNESS_CHANGE` this frame after `CONTRAST_CHANGE` last frame) → timer restarts at 1, using the new label. A stale classification is never inherited from a different kind of event.
If the label is the same as last frame → the sustained-frame count increments, and once the elapsed wall-clock time since the label first appeared reaches `DEFAULT_CONFIRM_SECONDS = 5.0`, `triggered` becomes `True`.
This means FSSM can fire an alert entirely on its own, even if Layer 2's EDR/Laplacian never move at all — which matters, because a pure brightness/contrast change produces zero occlusion signal, and without FSSM's independent path, that kind of tamper could slip through unalerted.
Worked numerical example
Calibrated baseline: mean brightness 100, std 20 → baseline CV = 0.20.
Scenario A — someone turns the camera's gain up 20%: live mean ≈ 120, live std ≈ 24.
`brightness_delta` = (120−100)/100 = +20%
`contrast_delta` = (24−20)/20 = +20%
live CV = 24/120 = 0.20 → `cv_delta` = 0% (CV preserved)
Both deviate, but CV is stable → classified `BRIGHTNESS_CHANGE`, exactly matching the physical reality (a flat gain increase).
Scenario B — someone maxes out contrast: live mean stays ≈ 100, live std jumps to 40.
`brightness_delta` ≈ 0%, `contrast_delta` = (40−20)/20 = +100%
Contrast dominates, brightness insignificant → classified `CONTRAST_CHANGE`.
Scenario C — nonlinear gamma curve applied: live mean ≈ 115, live std ≈ 35.
Both deviate significantly, and the CV moves from 0.20 to 35/115 ≈ 0.30 — a 50% relative CV shift, well past the 15% stability threshold → classified `EXPOSURE_GAMMA_CHANGE`.
Edge cases and how they're fixed
Edge case	What would go wrong	The fix
Real camera auto-gain doesn't match the synthetic-transform math this was designed against	FSSM could misclassify or fail to classify real hardware behavior	`UNKNOWN_DEVIATION` exists precisely as the honest fallback — stated openly rather than overclaiming precision
Label flickers between two classifications on borderline frames	A stale sustain count could wrongly confirm the wrong label	Sustain timer fully resets on any label change, never partially carries over
Baseline drifts slowly over hours without recalibration	Ambient drift eventually looks like a deviation	Acceptable tradeoff, documented explicitly — FSSM compares against a fixed calibration snapshot (not a slow-adapting average) by design, because the operating pattern is "recalibrate before each test," not "run for days unattended"
Large brightness shift makes histogram correlation go negative	If used as a primary signal, this would misclassify brightness shifts as gamma changes	Histogram correlation is explicitly demoted to a tiebreaker only, never a first check
How to test this module
`pytest tests/test_fssm.py`. To test by hand: physically raise the camera's brightness setting and watch `deviation_label` become `BRIGHTNESS_CHANGE` after ~5 seconds sustained; then raise contrast instead and confirm it switches to `CONTRAST_CHANGE`.
---
Part 6 — Layer 2c: FOV / Zoom Proxy
File: `detection/fov_proxy.py`
One-line goal: cheaply detect "the camera's field of view probably changed" (zoomed, panned, or was physically repositioned) without the cost of a full geometric (homography) computation.
The math
At calibration time, the whole-frame ORB keypoints and descriptors are already stored (from Layer 0). Each live frame:
Re-detect ORB keypoints on the live frame.
Match live descriptors against calibration descriptors using a brute-force matcher with Lowe's ratio test: a match is accepted only if the best match's distance is less than `0.75 ×` the second-best match's distance — a standard technique for filtering out ambiguous matches.
Match ratio:
$$\text{match_ratio} = \frac{\text{match_count}}{\max(\text{calibration keypoint count},\ 1)}$$
Median inter-keypoint distance ratio — compute the median pairwise distance between all surviving keypoints, both at calibration time and now, then take the ratio:
$$\text{dist_ratio} = \frac{\text{median inter-keypoint distance (live)}}{\text{median inter-keypoint distance (calibration)}}$$
A ratio > 1 means keypoints are now spread further apart (zoomed out / view widened); < 1 means they're packed tighter (zoomed in / cropped closer).
`FOV_ZOOM_CHANGE` is flagged when either:
`match_ratio` falls below `0.40` (fewer than 4 in 10 original keypoints still match — the scene geometry substantially changed), or
`dist_ratio` falls outside `[0.70, 1.40]` (keypoint spacing shrank more than 30% or grew more than 40% — an intentionally asymmetric window, because a given zoom-out produces a larger ratio swing than the equivalent zoom-in).
Same independent sustain-timer pattern as FSSM applies here (`DEFAULT_CONFIRM_SECONDS = 4.0`).
The keypoint-floor guard (reused directly from Layer 0)
If either the calibration snapshot or the live frame has fewer than `KEYPOINT_FLOOR = 15` usable keypoints, the module returns `skipped=True` immediately and computes nothing — a ratio built from a near-empty keypoint set is noise, not signal, and the caller is expected to fall through to `UNKNOWN_DEVIATION` rather than trust a fabricated number.
What happens on confirmation
FOV proxy only detects and reports — it does not act. When `FOV_ZOOM_CHANGE` is confirmed, the pipeline (not this module) is responsible for three things:
Reset the background model (`BackgroundModel.reset()`) — the old MOG2 background no longer matches the new view.
Recalibrate — take a fresh `CalibrationSnapshot` from the new field of view and hand it to every other layer.
Surface a dashboard notice that the operator's drawn ignore-zones may now be stale and need redrawing.
Worked example
Calibration recorded 300 usable keypoints. A judge zooms the camera in.
Many keypoints that used to sit near the frame edges now fall outside the cropped view entirely → matched keypoints drop to, say, 90 → `match_ratio` = 90/300 = 0.30, below the 0.40 threshold.
The keypoints that do survive are now spaced further apart in the frame (because the same physical area now fills more pixels) → `dist_ratio` rises above 1.40.
Both conditions independently flag `deviation_detected = True`; after 4 seconds sustained, `triggered = True`, and the pipeline resets the background model and recalibrates.
Edge cases
Edge case	What would go wrong	The fix
Flat/low-texture scene	Near-zero keypoints make match_ratio/dist_ratio meaningless	Keypoint floor guard returns `skipped=True`, caller uses `UNKNOWN_DEVIATION`
Only 1 live descriptor exists	`knnMatch(k=2)` requires at least 2 candidates per query	Explicit fallback to plain `match()` (k=1) when only one descriptor is available on either side
Stale zones after a confirmed FOV reset	Operator doesn't realize their drawn ignore-zones no longer line up	Dashboard notice is fired specifically on `FOV_ZOOM_CHANGE` confirmation
This proxy can only say "something changed," not by how much	Could tempt someone to report an exact zoom percentage that isn't actually measured	Explicitly out of scope — a full homography-based estimate would be needed for that, and is deliberately not built (cheap proxy was the design choice)
How to test
`pytest tests/test_fov_proxy.py`. Manual check: zoom the camera in physically and confirm `match_ratio` drops and `median_dist_ratio` rises above 1.40 within a few frames, then confirm `triggered` flips to `True` after ~4 seconds.
---
Part 7 — The Precedence Rule: Who Wins When Two Signals Disagree
File: `detection/precedence.py`
The problem it solves: a hand partially covering the lens does two things at once — it darkens that area of the frame (which can trigger FSSM's `BRIGHTNESS_CHANGE`) and it collapses the edge density there (which triggers Layer 2's occlusion signal). Without a rule, these two labels would compete for the same alert with no defined winner.
The rule, using the per-quadrant drop data Layer 2 already computed
`LOCALIZED` (Layer 2's occlusion label wins): at least one quadrant's EDR drop exceeds `30%` and at least one other quadrant's drop is under `10%`. Logic: a concentrated, spatially uneven signal is much more consistent with a physical object covering part of the lens than with a settings change, which affects the whole sensor equally.
`UNIFORM` (FSSM's settings label wins): every quadrant's drop is within `15%` of every other quadrant's drop (computed as `max_drop − min_drop ≤ 0.15`). Logic: a real settings change hits the entire sensor at once, so all four quadrants should move together.
`AMBIGUOUS` (both labels shown): neither pattern is cleanly met. The alert body surfaces both: "occlusion detected; BRIGHTNESS_CHANGE also present." This is a deliberate design choice — silently picking one label when the evidence doesn't clearly support it would hide real ambiguity from the operator.
Worked example
A hand covers the bottom-right quadrant. Quadrant drops: `[0.02, 0.03, 0.05, 0.85]` (bottom-right collapsed).
`max_drop = 0.85 > 0.30` ✓ and `min_drop = 0.02 < 0.10` ✓ → LOCALIZED, Layer 2's occlusion label leads the alert.
Now compare to someone turning the brightness setting up globally. Quadrant drops: `[0.22, 0.25, 0.20, 0.24]`.
`max_drop − min_drop = 0.25 − 0.20 = 0.05 ≤ 0.15` → UNIFORM, FSSM's `BRIGHTNESS_CHANGE` label leads.
Edge cases
Edge case	What would go wrong	The fix
No quadrant data available (degenerate case)	Spatial rule can't run at all	Falls back to `AMBIGUOUS`, surfacing both labels rather than guessing
Floating-point noise makes an exact-uniform case look non-uniform	e.g. `0.40 − 0.25` evaluates to `0.15000000000000002` in IEEE 754, just barely missing the `≤ 0.15` cutoff	The spread is rounded to 10 decimal places before comparison
Thresholds (30%/10%/15%) are reasoned, not measured	Could be wrong for a specific real camera	Explicitly flagged as starting points to re-tune against real recorded footage before locking them in
How to test
`pytest tests/test_precedence.py`. This module is a pure function (`apply_precedence_rule`) with no internal state, so it's trivial to unit test directly: hand-construct a `QuadrantEDRResult` with chosen drop values and check which decision comes out.
---
Part 8 — Layer 3: Imminent-Tamper Pre-Warning (Experimental)
File: `detection/proximity_heuristic.py`
One-line goal: flag a hand reaching toward the camera before it actually covers the lens — a soft, early warning, not a confirmed alert.
The math
Uses MediaPipe hand landmarks. Each frame:
Centroid: average the (x, y) position of all detected hand landmark points.
Distance to lens center: the lens center is assumed to be the frame's exact center, `(0.5, 0.5)` in normalized coordinates.
$$D = \sqrt{(x_{\text{hand}} - 0.5)^2 + (y_{\text{hand}} - 0.5)^2}$$
Velocity (approach speed):
$$V = D_{\text{previous frame}} - D_{\text{current frame}}$$
Positive means the hand got closer since the last frame; negative means it's moving away.
Combined heuristic score:
$$\text{Score} = \big(\max(0,\ 1 - D)\big) \times 0.4 ;+; \big(\max(0,\ V)\big) \times 0.6$$
Both terms are clamped at zero via `max(0, ...)` — a hand that's far away contributes nothing from the proximity term, and a hand that's moving away contributes nothing from the velocity term. Approach speed is weighted more heavily (0.6) than raw proximity (0.4), because a hand that's close but stationary (someone resting near the camera) is a weaker signal than a hand rapidly closing the distance.
Worked example
A person reaches quickly toward the lens. Over three frames the hand's distance to center goes 0.60 → 0.35 → 0.10.
Frame 2: $D = 0.35$, $V = 0.60 - 0.35 = 0.25$ → Score $= \max(0, 0.65) \times 0.4 + \max(0, 0.25) \times 0.6 = 0.26 + 0.15 = 0.41$
Frame 3: $D = 0.10$, $V = 0.35 - 0.10 = 0.25$ → Score $= \max(0, 0.90) \times 0.4 + 0.25 \times 0.6 = 0.36 + 0.15 = 0.51$
The score climbs as the hand both gets closer and keeps approaching quickly — crossing a chosen threshold (not baked into this module — it's a separate, tunable decision) fires a `PreWarningFlag`, ideally milliseconds before the hand actually touches and blinds the lens.
Why this is explicitly labeled "experimental" and kept out of the main alert path
This heuristic cannot tell the difference between someone reaching to tamper, someone reaching to clean the lens, someone waving at the camera, or someone scratching their nose nearby. It's deliberately scored as a continuous number, not a hard yes/no — the actual pre-warning threshold and what to do with it is left as a separate, honestly-labeled decision, and its false-positive rate is measured and reported on its own (never blended into the main detection recall numbers).
Edge cases
Edge case	What would go wrong	The fix
Crowded scene, multiple hands	Heuristic could get confused about which hand matters	Explicitly listed as an open limitation, not silently claimed to be solved
Waving, scratching, lens-cleaning	All produce a high score just like an actual tamper approach	Accepted tradeoff — this layer is a soft pre-warning, and its output never gates or blocks anything; it only ever adds an early, separately-tracked signal
How to test
`pytest tests/test_proximity_heuristic.py tests/test_prewarning.py tests/test_landmarks.py`. Manual check: move a hand toward the camera at varying speeds and print `score` each frame — it should rise faster for a fast approach than a slow one at the same final distance.
---
Part 9 — Layer 4: Temporal Confirmation (the state machine, dwell timer, adaptive reference, and severity tiers)
This is the layer that turns "something looked wrong this frame" into "this is a confirmed event, here's how severe it is, and here's when it ends." It's built from four small pieces that are wired together into one state machine.
9.1 The Dwell Timer — telling a flicker apart from a real event
File: `state/dwell_timer.py`
The rule is simple but strict: a raw trigger signal must stay continuously true for `confirm_seconds` (a value the codebase constrains to between 3 and 10 seconds by construction — the constructor raises an error outside that range) before it counts as confirmed. Any gap, even a single frame, resets the count to zero — a flicker never banks partial progress toward the next time it recurs.
Worked example: a truck drives past the camera, briefly blocking the view for 3 seconds. The dwell timer starts counting (1s, 2s, 3s...), the truck clears, the signal goes false, the timer resets to zero. Because 3s never reached the 5s confirm window, nothing is ever confirmed — no false alarm.
9.2 The Adaptive Reference — telling gradual legitimate drift apart from a real abrupt tamper
File: `state/reference_tracker.py`
Layer 2's EDR/Laplacian thresholds are fixed numbers. That's correct for catching a sudden, large collapse (lens fully covered in one motion) but wrong for telling "the room gradually got dimmer over the evening" (legitimate) apart from "the signal has genuinely crossed into tamper territory," if both eventually cross the same fixed number.
The fix is an exponential moving average (EMA) reference that slowly tracks "what has this signal normally looked like recently":
$$\text{Reference}{\text{new}} = (1-\alpha) \times \text{Reference}{\text{old}} + \alpha \times \text{Live value}, \qquad \alpha = 0.01$$
With $\alpha = 0.01$, the reference moves slowly — it takes many frames (minutes, at typical sampling rates) to meaningfully shift. That's the whole point: gradual, legitimate drift moves the reference right along with it (so the gap between reference and live value never grows, and nothing looks deviant), while a genuine abrupt tamper creates a large gap the slow-moving reference hasn't had time to close.
Relative deviation (how far the live value has moved from the reference, direction-aware):
$$\text{relative_deviation} = \frac{\text{Reference} - \text{Live}}{\text{Reference}} \quad \text{(for "lower is worse" signals like EDR/Laplacian)}$$
A value is "deviant" once this crosses `0.4` (40%) — a deliberately generous margin, since this check exists to catch gradual real tampering the fixed threshold might be slow to reach, not to fire on ordinary frame-to-frame noise.
The critical "hold" mechanism — why this doesn't erase its own evidence: if the reference kept updating during an active tamper (candidate or confirmed state), it would gradually absorb the tampered signal as "the new normal," and the very deviation being measured would shrink back toward zero — silently erasing the alert it's supposed to be tracking. So the reference update takes an explicit `hold` flag:
`hold=False` (state is `NORMAL`): the reference absorbs the current value via the EMA formula above.
`hold=True` (state is anything else — `CANDIDATE`, `WARNING`, `CRITICAL`, `COOLDOWN`): the reference is completely frozen; nothing is absorbed.
This is implemented as two separate counters (`updates_applied`, `updates_held`) rather than a blended weight, so it's structurally impossible for an active event to partially leak into the "normal" baseline.
Worked example: over three days, dust slowly builds on the lens; EDR reference tracks the dust down along with it — reference and live value stay close together the whole time, so `relative_deviation` never crosses 40%, and nothing confirms as an event (this scenario is exactly what feeds Layer 5's maintenance-ticket routing, once something else — like the fixed threshold — eventually does confirm it). Contrast that with someone spraying the lens instantly: the reference is still sitting at its recent (clean) value when the live EDR collapses, so `relative_deviation` spikes past 40% within the same frame.
9.3 Confidence Tiers — WARNING vs. CRITICAL
File: `state/confidence_tiers.py`
Once an event is confirmed, its severity is assigned every frame from two independent factors:
How far the deviation has gone: `max(edr_relative_deviation, laplacian_relative_deviation) ≥ 0.75` (75%) counts as severe on its own — this is what lets a fully-covered lens (EDR collapses to near 0, relative deviation near 100%) read `CRITICAL` immediately.
How many independent signals agree: count how many of `{edr_triggered, laplacian_triggered, histogram_confirmed}` are true. `≥ 2` agreeing signals also reads `CRITICAL`, even if neither individual deviation alone is severe — multiple independent signals agreeing is itself strong evidence.
$$\text{Tier} = \begin{cases}\text{CRITICAL} & \text{if } \max(\text{dev}) \ge 0.75 \text{ OR agreement_count} \ge 2\ \text{WARNING} & \text{otherwise}\end{cases}$$
This means a borderline partial occlusion (one signal, modest deviation) reads `WARNING`, while a full lens-cover (large deviation, multiple signals agreeing) reads `CRITICAL` — severity that visibly reflects reality, instead of a flat yes/no tamper flag.
9.4 The State Machine — wiring it all together
File: `state/tamper_state_machine.py`
$$\text{NORMAL} \rightarrow \text{CANDIDATE} \rightarrow {\text{WARNING} \mid \text{CRITICAL}} \rightarrow \text{COOLDOWN} \rightarrow \text{RESOLVED} \rightarrow \text{NORMAL}$$
How each state behaves:
NORMAL: nothing deviant. The adaptive reference updates freely (not held).
CANDIDATE: a deviant frame just started; the dwell timer is counting. If deviance clears before the dwell window elapses, this reverts straight back to `NORMAL` — a pure flicker, nothing ever confirmed. The reference is held the entire time it's a candidate — even an unconfirmed candidate shouldn't get folded into "normal," since it might still confirm.
WARNING / CRITICAL: the dwell window elapsed while still deviant → confirmed. The tier is re-assessed every frame while confirmed, so a partial occlusion that worsens into a full cover can escalate `WARNING → CRITICAL` mid-event without waiting for a brand new event to start.
COOLDOWN: the view has returned to normal, but the state doesn't jump straight back to `NORMAL` — it waits in `COOLDOWN` for `cooldown_seconds` (default 4.0s) first. If deviance recurs during cooldown (a quick re-cover), that's treated as a continuation of the same event — it snaps straight back to the appropriate tier without re-running the dwell timer from scratch.
RESOLVED: cooldown elapsed with no recurrence. This state is a one-frame marker, not a resting state — the very next `update()` call automatically advances it to `NORMAL`, with no external reset call required (an explicit design requirement: there is no dead end). If that same frame is also immediately deviant again, it's allowed to move straight into a new `CANDIDATE` in the same call — a resolve-and-immediately-retrigger frame is never silently dropped.
What "deviant" means for the state machine, precisely: a frame counts as deviant if either Layer 2's fixed threshold fired (`evaluation.triggered`) or the adaptive reference says the value has drifted ≥40% from its recent normal. Combining a fixed threshold (catches abrupt, large collapses immediately) with an adaptive one (catches a gradual real tamper the fixed number might be slow to reach) is deliberate — neither alone covers both failure modes.
Worked example — the full lifecycle
A hand covers the lens for 8 seconds, then is removed.
`t=0s`: EDR collapses. State machine is `NORMAL`, `deviant=True` → transitions to `CANDIDATE`, dwell timer starts.
`t=0s → 5s`: still deviant every frame. At `t=5s`, dwell timer confirms → tier assigned (likely `CRITICAL`, since a full cover produces both a severe deviation and multi-signal agreement) → state becomes `CRITICAL`.
`t=5s → 8s`: still deviant, tier re-checked each frame, stays `CRITICAL`.
`t=8s`: hand removed, EDR recovers, `deviant=False` → state becomes `COOLDOWN`, cooldown clock starts.
`t=8s → 12s`: no recurrence. At `t=12s` (4s cooldown elapsed), state becomes `RESOLVED`.
Next frame: automatically advances to `NORMAL`, ready for the next event.
Edge cases and how they're fixed
Edge case	What would go wrong	The fix
A brief flicker (truck passing)	Would false-fire a full security alert	Dwell timer requires continuous deviance for the full confirm window; any gap resets to zero
Reference absorbing an active tamper as "the new normal"	The deviation being measured would shrink to zero mid-event, silently un-confirming a real tamper	`hold=True` freezes the reference completely during any non-NORMAL state
Partial occlusion worsening into a full cover	A rigid one-shot severity assignment would miss the escalation	Tier is reassessed every frame while confirmed, allowing `WARNING → CRITICAL` mid-event
Attacker re-covers the lens quickly after removing their hand	Waiting through a full fresh dwell window would delay re-alerting	`COOLDOWN` recurrence snaps straight back to a confirmed tier, no dwell re-run
State machine getting permanently "stuck" in `RESOLVED`	Would require an external reset call every single time, easy to forget	`RESOLVED` is explicitly a one-frame marker; the machine self-advances on the very next update
CNN (Layer 7) disagrees with a classical trigger	The classical layer would keep re-firing every dwell cycle on the same still-unresolved condition	`reset_reference_to_current()` — a special path that snaps (not slowly EMAs) the reference straight to the current frame's values, used specifically when the CNN vetoes a classical trigger as a likely environmental anomaly
How to test
`pytest tests/test_dwell_timer.py tests/test_reference_tracker.py tests/test_confidence_tiers.py tests/test_tamper_state_machine.py`. The dwell timer and reference tracker both take an explicit `now` timestamp rather than reading a real clock — this means tests simulate minutes of elapsed time in milliseconds of real test time by advancing a synthetic clock, without ever needing `time.sleep()`.
---
Part 10 — Layer 5: Maintenance vs. Security Routing
Files: `state/drift_router.py`, `state/signal_buffer.py`
One-line goal: once an event is confirmed, decide whether it's a sudden attack (wake up security) or gradual natural degradation — dust, spider webs, slow condensation (queue a maintenance ticket instead).
The math — rolling buffers and rate comparison
`RollingSignalBuffer` (one class, used twice per signal): a deque of `(timestamp, value)` pairs that automatically evicts anything older than `window_seconds`. Two instances are used side by side:
Short-term buffer: `window_seconds = 3.0` — long enough to smooth single-frame noise, short enough that an abrupt lens-cover still dominates it.
Long-term buffer: `window_seconds = 180.0` (3 minutes) — long enough that gradual drift shows up clearly as a trend.
For each buffer:
$$\text{net_change} = \text{value}{\text{newest}} - \text{value}{\text{oldest}} \quad \text{(within the current window)}$$
$$\text{rate_of_change} = \frac{\text{net_change}}{\text{duration covered by the window}}$$
Why rate, not raw net-change: a short 3-second window will almost always show a smaller absolute net-change than a 180-second window, purely because it covers less time — comparing raw net-change values would be comparing apples to oranges. Dividing by duration normalizes that away and isolates the real question: is the recent pace unusual relative to the long-run pace?
The routing decision:
$$\text{ratio} = \frac{|\text{short_term_rate}|}{|\text{long_term_rate}|}$$
$$\text{Route} = \begin{cases}\text{SECURITY_ALERT} & \text{if ratio} \ge 5.0\ \text{MAINTENANCE_TICKET} & \text{otherwise}\end{cases}$$
(If the long-term rate is exactly zero but the short-term rate isn't, the ratio is treated as infinite — by definition, 100% of the change is recent.)
`5.0` is a deliberately generous margin: a genuinely steady, linear trend produces a ratio near `1.0` (the recent pace matches the long-run pace almost exactly), so 5× headroom means ordinary noise won't accidentally tip a gradual trend into `SECURITY_ALERT`.
Worked examples
Scenario A — spray paint (sudden): EDR sits flat for hours (long-term rate ≈ 0). Someone sprays the lens; EDR drops 80% in one second. Short-term rate is huge relative to the near-zero long-term rate → ratio is enormous (effectively infinite) → `SECURITY_ALERT`.
Scenario B — dust accumulation (gradual): over 3 days, EDR drifts down by roughly 0.001% per second, consistently. By the time Layer 4 finally confirms an event (the slow drift eventually crosses the fixed/adaptive thresholds), Layer 5 checks its buffers: the short-term rate over the last 3 seconds is essentially the same pace as the long-term rate over the last 3 minutes → ratio ≈ 1.0, nowhere near 5.0 → `MAINTENANCE_TICKET`, silently queued for the cleaning crew, no security alert fired.
An important scoping rule
FSSM (settings changes) bypasses Layer 5 entirely — a settings change is, by definition, always instantaneous and intentional (someone pressed a button), never a gradual buildup like dust. Routing it through the sudden-vs-gradual rate comparison would be answering a question that doesn't apply.
Edge cases
Edge case	What would go wrong	The fix
Comparing net-change directly instead of rate	Long windows always show bigger net-change regardless of actual pace, making the comparison meaningless	Compare rates (change ÷ duration), which normalizes out window-length differences
Long-term rate is exactly zero	Division by zero	Ratio explicitly set to infinity (if short-term rate is nonzero) or zero (if both are zero)
Steady linear drift accidentally tipping into SECURITY_ALERT	Ordinary noise could occasionally nudge the ratio above 1.0	5.0× threshold gives generous headroom above the ~1.0 ratio a truly even trend produces
How to test
`pytest tests/test_signal_buffer_short.py tests/test_signal_buffer_long.py tests/test_drift_router.py`. Manual check: feed the buffers a slowly, evenly declining sequence of values over a simulated 3 minutes and confirm the router chooses `MAINTENANCE_TICKET`; then feed a flat sequence with one sharp final drop and confirm it chooses `SECURITY_ALERT`.
---
Part 11 — Layer 6: Multi-Node Correlation (multiple cameras)
File: `detection/node_correlation.py` (plus `detection/adjacency.py`, `detection/shared_infra_check.py`)
One-line goal: with more than one camera deployed, decide whether two separate confirmed alerts on two different cameras represent one coordinated event (e.g., a power/network outage hitting adjacent cameras) rather than two unrelated coincidences — without over-escalating every coincidence into a false "coordinated sabotage" claim.
The rule
A pair of confirmed `SecurityAlert` events is matched only if all three conditions hold:
Adjacency: the two nodes are configured as physically/logically adjacent (`AdjacencyConfig.is_adjacent`).
Compatible tamper type: the two events' `tamper_type` values fall in the same compatibility group. The groups are deliberately conservative — `{occlusion}`, `{defocus}`, `{reposition}` — so, for example, one camera reporting occlusion and another reporting defocus are treated as unrelated, not lumped together just because they both happened near each other.
Tight time window: `|timestamp_a − timestamp_b| ≤ time_window_s` (default 15 seconds).
```python
if a.node_id == b.node_id: continue          # same node, not a cross-node event
if not adjacency.is_adjacent(a.node_id, b.node_id): continue
if not _compatible(a.tamper_type, b.tamper_type): continue
if abs(a.timestamp - b.timestamp) > time_window_s: continue
matches.append(MatchedPair(alert_a=a, alert_b=b))
```
Worked example
Camera A (entrance) and Camera B (adjacent hallway) both report `occlusion` within 6 seconds of each other, and they're configured as adjacent. All three conditions hold → matched as a likely coordinated event. If instead Camera B had reported `defocus`, or the two timestamps were 40 seconds apart, or the cameras weren't configured as adjacent, the pair would not match — each stays a separate, independent alert.
Edge cases
Edge case	What would go wrong	The fix
Two unrelated cameras happen to both report tamper events around the same time, purely by coincidence	Over-eager correlation would falsely claim "coordinated sabotage"	All three conditions (adjacency + type compatibility + tight time window) must hold simultaneously — any one missing means no match
Same tamper-type label used loosely	A `reposition`-type event on one camera getting matched against an unrelated `occlusion` event on another	Explicit compatibility groups — types must belong to the same group, not just both be "something bad"
How to test
`pytest tests/test_node_correlation.py tests/test_shared_infra_check.py`.
---
Part 12 — Layer 7: Explainability & Alerting
This is the layer that turns a confirmed, routed event into something a human actually sees and can trust.
12.1 Evidence Hashing — proving the evidence wasn't tampered with after the fact
File: `detection/evidence_hash.py`
Every captured evidence frame is hashed immediately at capture time with SHA-256:
```python
hashlib.sha256(frame_bytes).hexdigest()
```
The hash is stored alongside the frame in an append-only audit log (`state/audit_log.py`). The idea: a system that watches for tampering should be able to prove that its own stored evidence hasn't itself been silently swapped or edited after capture. If anyone tries to modify a saved evidence file later, re-hashing it will no longer match the originally recorded hash, immediately revealing the change.
How to test: `pytest tests/test_evidence_hash.py tests/test_evidence_capture.py tests/test_audit_log.py tests/test_audit_log_integrity.py`.
12.2 Grad-CAM — showing where in the frame the model is reacting
File: `detection/gradcam.py`
For the optional CNN secondary classifier (a MobileNetV3-Small fine-tuned model), Grad-CAM attaches forward/backward hooks to the model's final convolutional layer and produces a heatmap of which pixels most influenced the model's decision:
Run the frame through the model, get the predicted class's raw score.
Backpropagate that score to get gradients at the final conv layer.
Global-average-pool the gradients per channel → a per-channel "importance weight."
Weight the layer's activations by those importance weights, sum across channels, and apply ReLU (keep only positive contributions):
$$\text{heatmap} = \text{ReLU}\Big(\sum_c w_c \cdot A_c\Big), \qquad w_c = \text{global average pool of } \frac{\partial \text{score}}{\partial A_c}$$
Normalize to `[0, 1]` and resize to overlay on the original frame with `cv2.applyColorMap`.
Critically, this only ever runs on already-confirmed events — never per-frame, and never as an independent trigger. This keeps it from being a pipeline bottleneck, and structurally makes it impossible for the CNN/Grad-CAM step to hallucinate an alarm the classical layers never raised in the first place.
If no trained checkpoint exists (no labeled training data to fine-tune on yet), the system deliberately runs in a classical-only mode rather than shipping an undertrained model that would confidently point at the wrong region of the frame — an undertrained explainer is worse than no explainer.
How to test: `pytest tests/test_gradcam.py tests/test_cnn_finetune.py tests/test_cnn_inference_hook.py tests/test_cnn_fusion.py tests/test_cnn_augmentations.py tests/test_cnn_data_prep.py`.
12.3 CNN Fusion — combining the classical trigger with the CNN's opinion
File: `state/cnn_fusion.py`
Once a classical layer confirms an event, the fusion logic decides what to actually do with the CNN's opinion of the same frame:
Classical triggers, CNN agrees (predicts an actual tamper class) → `ALARM`. The normal, expected path.
Classical triggers, CNN disagrees (predicts "none") → `CNN_VETOED`. Read as a probable environmental anomaly (day/night transition, weather, a lighting shift the classical layer's thresholds haven't caught up to yet) rather than the CNN simply overruling a real detection. The alarm is suppressed for this instance, and the classical layer's adaptive reference is snapped directly to the current values (via `reset_reference_to_current()` from Part 9) so it stops repeatedly re-firing on the same still-unresolved condition every dwell cycle.
Classical clean, CNN says tampered → structurally impossible by design. The CNN is only ever invoked on an already-confirmed classical event — there's no code path where it runs against a classical-clean frame, so this failure mode can't occur, not just "is discouraged."
No CNN checkpoint loaded → `CLASSICAL_ONLY`. Falls back to exactly the pre-fusion behavior: every classical-confirmed event becomes an alarm outright. This keeps the whole pipeline fully functional even before any trained model exists.
12.4 Alerting — SMS and Telegram
Files: `alerting/sms_alerts.py`, `alerting/telegram_alerts.py`
Wired into the backend pipeline, firing on every confirmed event. The send path is fail-safe: if the SMS provider fails or is unreachable, the failure is logged and the detection loop keeps running uninterrupted — a flaky third-party API can never crash or stall tamper detection itself. If no API credentials are configured, sending is silently skipped and everything else continues normally.
How to test: `pytest tests/test_sms_alerts.py tests/test_telegram_alerts.py tests/test_security_alert.py tests/test_escalation.py`.
---
Part 13 — The Dashboard (what the operator actually sees)
Stack: React + Vite frontend, FastAPI backend (`backend/main.py`), a WebSocket/polling data flow (`backend/stores.py`, `usePolling.js`).
Pages include a live feed, a zone editor (for drawing ignore-zones), sensitivity sliders (live-tunable thresholds for every layer above — every threshold in this document is designed to be overridden per-call, specifically so the dashboard can adjust it without a restart), a tamper timeline, an alert log, a node map (for multi-camera deployments), and a suppression-stats panel (showing how much would-be noise the ignore-zones and debounce logic are quietly filtering out).
---
Part 14 — Full Edge-Case Reference Table
Failure condition	Why it's hard	How TamperGuard handles it
Naive frame-differencing false-fires on any moving foreground object	A person walking normally would constantly trigger a dumb pixel-diff	MOG2 statistical background modeling (Part 3), not raw differencing
Partial occlusion barely moves whole-frame statistics	A hand over one corner is diluted by the other three-quarters of the frame	Quadrant-resolved EDR (Part 4.1)
Blank/low-texture regions produce noisy ratios	Any tiny absolute change looks like a huge relative change against a near-zero baseline	Weight floors and keypoint floors throughout Layers 0, 2, and 2c
Settings change vs. occlusion, both plausible for the same event	No natural single winner	The precedence rule (Part 7), using spatial drop pattern
Pure settings change produces zero occlusion signal	Could go completely unalerted	FSSM's own fully independent debounce/confirm path (Part 5)
Single-frame spikes/flickers (a truck, a light flicker)	Would cause constant false alarms	Dwell timer requiring sustained deviance (Part 9.1)
Gradual legitimate drift (dust, evening light) eventually crossing a fixed threshold	Should route to maintenance, not wake up security	Adaptive EMA reference (Part 9.2) plus the short/long rate-ratio router (Part 10)
System never recovering after a tamper clears	Would get "stuck" showing an active alarm forever	Cooldown + self-advancing RESOLVED state (Part 9.4)
Attacker quickly re-covering the lens right after uncovering it	Waiting through a fresh full dwell window would be slow	Cooldown recurrence snaps straight back to confirmed, no dwell re-run
Camera zoom/pan/reposition leaves the background model stale	Old MOG2 background no longer matches the new view	FOV proxy confirmation triggers an automatic MOG2 reset + recalibration (Part 6)
Operator's drawn ignore-zones silently wrong after a FOV change	Zones drawn for the old view no longer line up	Dashboard notice fired specifically on confirmed FOV change
Flat/featureless scenes collapse keypoint-based math	A ratio computed from 1–2 keypoints is noise	Explicit `KEYPOINT_FLOOR = 15`, falls through to `UNKNOWN_DEVIATION`
Two cameras coincidentally alerting near the same time	Risk of falsely claiming coordinated sabotage	Correlation requires adjacency and compatible type and a tight time window, all three at once (Part 11)
CNN disagreeing with a classical trigger	Classical layer would keep re-firing on the same unresolved environmental condition every cycle	`CNN_VETOED` outcome suppresses the alarm and snaps the reference forward (Part 12.3)
Evidence being altered after it's captured	No way to detect it after the fact	SHA-256 hash at capture time, stored in an append-only audit log (Part 12.1)
Third-party SMS/Telegram API failing or being slow	Could crash or stall the detection loop	Fail-safe send path — failures are logged, detection keeps running (Part 12.4)
An undertrained CNN pointing at the wrong region of the frame	Worse than having no explainability at all	System ships in classical-only mode until a properly trained checkpoint exists
Auto-exposure still converging when calibration runs	Every downstream layer inherits a wrong baseline	Demo-runbook discipline: hit Recalibrate, wait a couple seconds, visually sanity-check before testing
Imminent-tamper heuristic can't distinguish tampering from waving/cleaning	It's a fundamentally loose signal	Never gates or blocks anything on its own — soft pre-warning only, false-positive rate reported separately, never blended into core detection numbers
---
Part 15 — How to Test the Whole System, Module by Module
Every module above has a matching test file in `tests/`. The general pattern used throughout the codebase: any function that depends on elapsed time (the dwell timer, the adaptive reference, the drift router's buffers, FSSM's and the FOV proxy's own sustain timers) takes an explicit timestamp argument rather than reading a real clock internally. That single design choice is what makes it possible to test "does this correctly wait 3 minutes" in milliseconds of real test execution — tests advance a synthetic clock instead of calling `time.sleep()`.
Full test list, grouped by the layer they cover:
Layer 0 (calibration): exercised indirectly through every module that consumes a `CalibrationSnapshot`.
Layer 1 (background/zones): `test_background_model.py`, `test_zone_mask.py`, `test_zoned_background_model.py`, `test_zone_editor.py`.
Layer 2 (occlusion/defocus/histogram): `test_quadrant_edr.py`, `test_edr.py`, `test_laplacian.py`, `test_histogram.py`.
Layer 2b (FSSM): `test_fssm.py`, `test_image_settings_signal.py`.
Layer 2c (FOV proxy): `test_fov_proxy.py`.
Precedence rule: `test_precedence.py`.
Layer 3 (pre-warning): `test_proximity_heuristic.py`, `test_prewarning.py`, `test_landmarks.py`.
Layer 4 (temporal confirmation): `test_dwell_timer.py`, `test_reference_tracker.py`, `test_confidence_tiers.py`, `test_tamper_state_machine.py`.
Layer 5 (drift routing): `test_signal_buffer_short.py`, `test_signal_buffer_long.py`, `test_drift_router.py`.
Layer 6 (multi-node correlation): `test_node_correlation.py`, `test_shared_infra_check.py`.
Layer 7 (explainability/alerting): `test_evidence_hash.py`, `test_evidence_capture.py`, `test_audit_log.py`, `test_audit_log_integrity.py`, `test_gradcam.py`, `test_cnn_finetune.py`, `test_cnn_inference_hook.py`, `test_cnn_fusion.py`, `test_cnn_augmentations.py`, `test_cnn_data_prep.py`, `test_sms_alerts.py`, `test_telegram_alerts.py`, `test_security_alert.py`, `test_escalation.py`.
Feature/threshold tuning and infrastructure: `test_feature_vector.py`, `test_threshold_tuning.py`, `test_tuning_scripts.py`, `test_sensitivity_config.py`, `test_low_light_enhancer.py`, `test_metrics_store.py`, `test_node_capture.py`, `test_orchestrator.py`, `test_node_map_data.py`, `test_backend_pipeline.py`, `test_prepare_cnn_manifest.py`.
To run everything at once from the project root:
```bash
pytest tamperguard/tests/ -v
```
To test a single layer while iterating on it, run just that file, e.g.:
```bash
pytest tamperguard/tests/test_fssm.py -v
pytest tamperguard/tests/test_tamper_state_machine.py -v
```
For real-camera validation (as opposed to unit tests against synthetic fixtures), the recommended manual test pass is:
Physically raise/lower brightness via the camera's own settings panel → confirm FSSM reports `BRIGHTNESS_CHANGE` after ~5 seconds sustained.
Physically raise/lower contrast → confirm `CONTRAST_CHANGE`.
Cover one quadrant of the lens with a hand → confirm quadrant EDR shows a large, localized drop and the precedence rule reports `LOCALIZED`.
Cover the full lens → confirm the state machine reaches `CRITICAL` (large deviation and multi-signal agreement).
Zoom the camera in or out → confirm the FOV proxy triggers and the background model + calibration reset automatically.
Defocus the lens (twist the ring, or hold something translucent in front of it) → confirm Laplacian variance collapses.
Try a combined case — occlusion and a brightness change at the same time — and confirm the precedence rule correctly reports `LOCALIZED` (since a physical object still produces the spatially uneven signature) rather than getting confused.
Cover, then uncover, then quickly re-cover the lens within a few seconds → confirm the system goes through `COOLDOWN` and snaps back to a confirmed tier on recurrence, rather than waiting through a fresh dwell window.
---
Part 16 — Glossary (plain-English definitions of every term used above)
EDR (Edge Density Ratio): what fraction of a region's pixels are "sharp/textured" versus flat.
Sobel filter: a way of measuring how quickly brightness changes at each pixel, in the x and y directions separately — the building block of edge detection.
Laplacian variance: a measure of overall image sharpness; collapses when an image goes blurry.
Coefficient of Variation (CV): standard deviation divided by mean; stays constant under a pure brightness scaling, which is what lets FSSM tell brightness changes apart from contrast changes.
ORB keypoints: distinctive, easily re-recognizable spots in an image (corners, sharp texture), used to match the same physical points between two different frames.
MOG2: a statistical background-subtraction algorithm that learns what "empty background" looks like over time, rather than comparing only to the previous frame.
Debounce / dwell: requiring a signal to stay true continuously for some minimum duration before trusting it, so brief flickers don't cause false alarms.
EMA (Exponential Moving Average): a running average that gives more weight to recent values, updated a little bit at a time each frame rather than being recomputed from scratch.
Grad-CAM: a technique for visualizing which pixels of an image most influenced a neural network's decision, producing a heatmap overlay.
SHA-256 hash: a one-way mathematical fingerprint of a file's exact bytes; if even one byte changes, the hash changes completely, which is what makes it useful for proving evidence wasn't altered.