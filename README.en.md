# TutuTour

**Move the whole album over — every photo intact, every frame intact.**

TutuTour is an **AI-Agent-first** pipeline for losslessly migrating an iPhone photo library (including Live Photos — the short videos your iPhone records when you take a photo) to an Android (Xiaomi) gallery as native Motion Photos, plus content-level verification tools and a field-notes library. It does not solve "how to convert a single file" — it solves "**how to move the entire album without anything breaking**".

"The whole album" means copy → convert → import in one pipeline, tens of thousands of photos and videos in one go; "without anything breaking" means not just matching file counts — video stays zero-transcoded, capture time / order / location / orientation are all preserved, and every single item passes content-level verification.

**How to use it:** hand this repo to an AI Agent that reads AGENTS.md (e.g. DeepSeek Harness, WorkBuddy, Doubao Work) — let it read [AGENTS.md](AGENTS.md) and run the pipeline stage by stage; **humans only review**.

This repository is a free, open-source **reference implementation + field-notes library** (MIT licensed), distilled from one real full-scale migration.

> ⚠️ **Disclaimer: always keep a backup of your original masters before migrating (ideally two copies on separate disks). This project is provided under the MIT License without warranty of any kind; use at your own risk.**

---

## Feature Highlights

- ✅ **Time & order stay intact (the point that matters most day-to-day)**: file time = capture time, gallery "added order" = capture order, timeline runs straight from 2010 to 2026. **Chat apps like WeChat list photos in gallery order when you send a picture — with the right order you spot the photo instantly; with a scrambled order you scroll forever.**
- ✅ **Zero video transcoding**: HEVC sources are stream-copied; quality identical to the iPhone
- ✅ **Live Photo → Motion Photo**: the cover and video are merged into one file that Xiaomi Gallery natively recognizes and plays in full
- ✅ **Correct orientation**: orientation is corrected directly in the image — no gallery or chat app shows it sideways again
- ✅ **Location info preserved**: after conversion, the originals' location info is injected back, so photos and videos alike show addresses in the Xiaomi gallery
- ✅ **Nothing lost, nothing broken (content-level verification)**: every photo and every Motion Photo video is checked individually — "file counts match" does not mean "contents match"
- ✅ **It copies everything down (no matter how flaky the connection)**: auto-skips stuck files, restores transfer speed, and resumes where it stopped
- ✅ **Photos from any source land in the right place**: the library mixes iPhone/iPad, multiple Huawei Mate/Pura models, vivo, and old point-and-shoot shots, plus WeChat images / screenshots / downloads — each is handled its own way and everything ends up on one continuous timeline
- ✅ **Interrupt and resume anytime**: copy/build/import are resumable; completed items are skipped
- ✅ **Executable by AI Agents**: [AGENTS.md](AGENTS.md) + [manifest.json](manifest.json) + [skills/](skills/) — an Agent can execute stage by stage and self-check

---

## Quick Start (hand it to an AI Agent)

1. Open your AI assistant and **copy-paste this message**:

   ```
   Please visit https://github.com/qinxi36/tutu-tour, read AGENTS.md and manifest.json in the repository, then migrate my iPhone photo library (including Live Photos) to my Xiaomi phone following the 7 stages. Self-check each stage and only move on once its pass criteria are met; whenever you need me to do or confirm something, stop and give me a checklist first.
   ```

2. The Agent restates the task and gives you a preparation checklist, then stops and waits;
3. Complete the "Before You Start" checklist (next section: iPhone / Xiaomi / PC disk space) and reply "**Ready**" — after its self-check passes (results within minutes) and you tell it where to store the originals, it starts executing;
4. Your only remaining job: confirm during the pilot stage (10 photos for your review first) that Motion Photos play; everything else is the Agent's.

> Time to expect: a 100 GB library takes about 2–4 hours in total (copy ≈1 h 40 m + convert ≈25 m + import ≈1 h).
> Problems? Paste the Agent's error message into [GitHub Issues](https://github.com/qinxi36/tutu-tour/issues).

Have custom requirements (e.g., a specific filename format)? Just tell the Agent — it will adapt.

---

## Before You Start: The Few Things You Do by Hand

The pipeline handles almost everything itself, but these settings can only be changed by you on the devices (except item 1, which may take a while to download — the rest about a minute each; do them before starting — the Agent self-checks them anyway). **Both devices don't need to be plugged in at once**: connect the iPhone first (for the copy stage) and the Xiaomi later (for the import stage).

**iPhone (before copying)**

1. **Download all originals to the phone first**: `Settings → your name → iCloud → Photos`; if "Optimize iPhone Storage" is selected, switch to "**Download and Keep Originals**" and wait for the download progress to finish — otherwise you will copy thumbnails / low-resolution versions;
2. `Settings → Photos → Transfer to Mac or PC` = **Keep Originals** (the default "Automatic" transcodes and truncates Live Photo videos — pitfall #1 in the table below);
3. `Settings → Display & Brightness → Auto-Lock` = **Never** (keeps the MTP connection alive while copying);
4. Connect the iPhone, keep it **unlocked**, and tap **Trust** on the "Trust This Computer" prompt.

**Xiaomi (before importing)**

5. `Settings → About phone`, tap "OS version" **7 times** to unlock Developer options;
6. `Settings → Additional settings → Developer options`, enable **USB debugging** and **USB debugging (Security settings)**; tap "Allow" on the phone prompt.

**Computer (the Agent self-checks and tells you what is missing)**

7. You don't install anything yourself — the Agent self-checks and tells you how to fill any gap (ffmpeg / adb / Python 3.9+, usually minutes); free disk space **≥ 2× your library size** (can span two drives: one masterDir copy + one buildDir copy; the 105 GB migration used ~210 GB).

**Pilot confirmation (after importing just 10 items — a hard gate)**

8. The 10 pilot photos land in a "Pilot" folder in the gallery — confirm the Motion Photos **play fully** and orientation/time are correct; the Agent deletes the pilot folder before the full import.

---

## Verified Results

One real migration (an iPhone 18 Pro (iOS 26) + iPad (iOS 26) → a REDMI Turbo 5 Max (HyperOS), Windows 11 + PowerShell 5.1 + adb):

| Metric | Value |
|---|---|
| Source library | 151 monthly folders, 13,760 source files / 105 GB |
| Migration result | **13,024 gallery items / 104 GB**, 0 missing, 0 zero-byte files |
| Motion Photos (Live Photo → Motion Photo) | 665 items, HEVC video **losslessly remuxed**, zero re-encoding |
| Still photos | 11,776 (HEIC→JPEG + JPG as-is) |
| Standalone videos | 583 (originals) |
| Source compatibility | A mixed library from 10+ device models (iPhone/iPad, multiple Huawei Mate/Pura models, vivo, a 2010 point-and-shoot): photos with capture info are placed by **capture time**; WeChat images / screenshots / downloads that never had capture info fall back to **file time**, preserving their original order |
| Location info | **92%** of photos carry GPS (the rest had none at the source) |
| Time / order | file time = capture time; gallery "added order" = capture order; timeline spans 2010 → 2026 (chat-app photo pickers like WeChat stay in order) |
| Content-level verification | all JPEGs decoded with 0 failures; all 665 Motion Photos individually decoded (incl. 2 inherently short clips) |
| Full import duration | 63.9 minutes (imported one-by-one in capture order, 0 failures) |

> Why 13,760 source files → 13,024 gallery items: each Live Photo's two files (cover + video) become one Motion Photo, and `.AAE` edit records / `IMG_E*` & `IMG_O*` edited and derived versions are not imported. **No original photo is lost.**

---

## The Pitfalls We Hit (16 of them, all from one real migration)

> The countermeasure for every pitfall is already built into the scripts; you only need the checklist above. **What they share: each one can make a migration "look successful but actually fail".** Detailed troubleshooting: [docs/pitfalls.md](docs/pitfalls.md).

**Copy stage**

| Symptom | Root cause | Countermeasure |
|---|---|---|
| Whole copy run freezes midway | `CopyHere` has no timeout on certain files | Small batches (10) + hard subprocess timeouts + auto-skip-and-retry |
| Speed drops from 30 MB/s to 0.5 MB/s | Apple MTP driver degrades over long transfers | Auto-restart `Apple Mobile Device Service` |
| File counts match but contents are empty | Zero-byte placeholder files | Delete zero-byte files + recompute missing by name |
| Whole-folder content mixing (JPEG inside .AAE) | Shell writes scrambled during degradation | Clear the folder, re-copy, content-level verify |
| iPhone photos not visible on the PC | MTP shuts down after the screen locks | Unlock + Auto-Lock = Never |
| Copied photos are blurry / tiny | iCloud "Optimize Storage" only keeps thumbnails | Switch to "Download and Keep Originals" and wait |

**Conversion stage**

| Symptom | Root cause | Countermeasure |
|---|---|---|
| Motion Photo "plays a split second then freezes" | ① video is H.264 ② video truncated ③ moov at the end | Keep/convert to HEVC + "Keep Originals" + faststart |
| Live Photo video only 0.36 s (11-12 frames) | iOS "Transfer = Automatic" transcodes and truncates | Switch to "Keep Originals" and re-copy |
| Gallery shows **no location** | HEIC→JPEG drops EXIF/GPS | Inject from originals with `heic_exif.py` |
| Videos show **no location** (photos do) | Apple writes video GPS in a private tag, and Xiaomi only reads the Huawei-style tag | `video_gps_bridge.py` adds the Huawei-style tag (no pixel change) |
| HEIC converts to a 512×512 thumbnail | `ffmpeg -map 0:v:0` grabs the thumbnail stream | **Don't use `-map`** |
| Photos rotated 90°/180° | EXIF Orientation double-rotation | **Bake orientation into pixels** against the old master, Orientation = 1 |

**Import stage**

| Symptom | Root cause | Countermeasure |
|---|---|---|
| Gallery timeline cut off / counts off | Gallery index cache out of sync with MediaStore | `pm clear com.miui.gallery` to rebuild the index |
| Added order ≠ capture order (chat-app pickers scrambled) | Bulk copy scrambles insertion order | Sort by capture time, then **push one-by-one** + `touch -t` |
| New files don't show in the gallery | MediaStore not scanned | `content call scan_volume` + `MEDIA_MOUNTED` broadcast |
| adb won't start (adb.log permission error) | TEMP directory permissions | Point `$env:TEMP` at a writable directory before starting adb |

---

## How It Works

In one sentence: assemble the iPhone's "two-file Live Photo" into the single-file Motion Photo Xiaomi understands, and push everything into the gallery in capture order — **every step verifies itself and stops on the first problem**.

**The 7-stage pipeline**

```
copy ──▶ check-src ──▶ build ──▶ verify ──▶ pilot ──▶ import ──▶ verify-phone
copy       validate      rebuild    content-    pilot 10     full        phone-side
originals  originals     convert    level check items       import      check
```

| Stage | What it does | What it prevents |
|---|---|---|
| 1 copy | Copies originals off the iPhone by month (batched + timeouts + resumable) | MTP hangs, speed degradation, zero-byte placeholders |
| 2 check-src | Validates every original: zero-byte / frame count / file header | Bad videos truncated by iOS "Automatic" mode |
| 3 build | Live Photo pairs → single-file Motion Photos; HEIC → JPEG; **original filenames kept** + timestamps | Non-compliant HEVC/faststart/XMP, tiny images, lost EXIF |
| 4 verify | Decodes every JPEG, decodes every Motion Photo video, checks XMP offsets | "File counts match but contents are broken" |
| 5 pilot | Pushes just 10 items to the phone and waits for **human confirmation** | Discovering playback failures only after a full import |
| 6 import | Pushes one-by-one in capture order with `touch -t`, resumable | Scrambled order, mid-way failures |
| 7 verify-phone | Phone-side counts / zero-byte check + triggers media scan | Gallery not showing files, index-cache issues |

**Background: why Live Photos need "assembling"**

Live Photos and Motion Photos are two established formats: an iPhone Live Photo consists of **two files** (cover + MOV video), while a Xiaomi Motion Photo is **one file** (JPEG + XMP marker + embedded MP4). The build stage assembles the former into the latter per spec, keeping the video HEVC and zero-transcoded:

```
iPhone Live Photo = two files                  Xiaomi/Android Motion Photo = one file
┌───────────────────────────┐                 ┌─────────────────────────────┐
│ IMG_0001.JPG / .HEIC cover│                 │ IMG_0001.jpg                │
│ IMG_0001.MOV  ~3 s video  │  ── assemble ─▶ │  ├─ [JPEG image data]       │
│   (H.264 or HEVC + PCM)   │                 │  ├─ [XMP MicroVideo marker] │
│ IMG_0001.AAE  edit record │                 │  │   MicroVideoOffset       │
└───────────────────────────┘                 │  └─ [MP4 video bytes, HEVC] │
                                              └─────────────────────────────┘
```

Format details (XMP v1/v2, the four hard requirements, key ffmpeg commands): [docs/architecture.md](docs/architecture.md); machine-readable 7-stage definition: [manifest.json](manifest.json).

---

## Compatibility

| Scenario | Status |
|---|---|
| iPhone 18 Pro (iOS 26) → REDMI Turbo 5 Max (HyperOS) | ✅ Verified end-to-end (13,024 items, all green) |
| iPad (iOS 26) → REDMI Turbo 5 Max (HyperOS) | ✅ Verified |
| iPhone → Samsung / Google / other Android | 🟡 Theoretically supported (based on the XMP v1/v2 spec); awaiting community testing |
| Huawei Gallery tips / Huawei/Xiaomi photos → iPhone sharing | In progress, see [docs/experience/](docs/experience/) |

Full matrix and preconditions: [docs/compatibility.md](docs/compatibility.md).

---

## Verification

**"File counts match" ≠ "contents match".** Real incidents from this migration: whole-folder content mixing (JPEG data inside .AAE files), zero-byte placeholders, corrupted moov indexes (video left with only 11 frames) — none of which a file count can catch.

Layered verification (file counts / zero-byte / JPEG decoding / Motion Photo frame counts & codec / XMP offset / GPS coverage / orientation comparison) with thresholds: [docs/verification.md](docs/verification.md).

---

## Repository Layout

```
tutu-tour/
├─ README.md                  ← this file (Chinese main doc with English summary)
├─ README.en.md               ← full English version (you are here)
├─ AGENTS.md                  ← execution spec for AI Agents (humans read the README)
├─ manifest.json              ← machine-readable pipeline (stages/commands/verify/on_fail)
├─ config.example.json        ← path & parameter configuration template
├─ LICENSE                    ← MIT
├─ CHANGELOG.md
├─ CONTRIBUTING.md
├─ ROADMAP.md
├─ docs/
│  ├─ architecture.md         ← format reference: two files vs one file byte layout, XMP v1/v2
│  ├─ pitfalls.md             ← pitfall timeline + trap table + fault decision tree (core asset)
│  ├─ compatibility.md        ← compatibility matrix
│  ├─ verification.md         ← layered verification & thresholds
│  ├─ faq.md                  ← FAQ + known limitations
│  ├─ reference-format.md     ← Xiaomi Motion Photo format reference (for developers)
│  └─ experience/             ← field-notes section (author's hands-on experience, growing)
├─ skills/
│  ├─ migrate-iphone-to-android/SKILL.md   ← overall pipeline skill
│  ├─ convert-live-photo/SKILL.md          ← conversion skill
│  └─ verify-migration/SKILL.md            ← verification skill
├─ 一键迁移.ps1               ← one-command orchestrator (for Agents or manual runs)
├─ scripts/                   ← PowerShell (MTP copy / adb import)
├─ tools/                     ← Python (assembly / rebuild / verification / EXIF / orientation / video GPS)
├─ examples/                  ← ffmpeg-synthesized samples (no real photos)
├─ tests/
└─ .github/workflows/
```

---

## Field Notes (Experience)

[docs/experience/](docs/experience/) collects the author's real-world hands-on experience (decoupled from the tooling itself):

- **Huawei Gallery tips** (in progress)
- **Sharing Huawei/Xiaomi photos to iPhone** (in progress)

The author updates these gradually; feel free to open an Issue with topics you would like covered.

---

## FAQ (selected)

**Q1: I have lots of Live Photos — will they be heavily re-encoded?**
No. HEVC sources are **stream-copied** (lossless); only H.264 sources (older devices / compatibility mode) need HEVC transcoding.

**Q2: My originals are HEIC — why do they become JPEG after migration?**
Xiaomi's HEIC compatibility is unstable, so photos are uniformly converted to JPEG (visually lossless); location and capture time are restored from the originals.

**Q3: Many photos show no location in the Xiaomi gallery?**
Three cases: ① lost during HEIC→JPEG conversion → restored automatically by the pipeline; ② the source file never had GPS (old cameras / screenshots / downloaded images) → unrecoverable, which is normal; ③ iPhone videos: the GPS sits in an Apple-private tag Android doesn't read → the pipeline adds the standard tag automatically (Huawei videos already have it, nothing to do).

**Q4: The order is wrong after import — what now?**
Delete the target folder on the phone and re-run the import stage (the script pushes one-by-one in capture order, resumable). Never use bulk folder copy.

**Q5: How do I migrate new photos later (incremental)?**
Re-run copy → build → import; existing and already-pushed files are skipped automatically, and new photos slot into the timeline in capture order.

**Q6: Something went wrong — who do I ask?**
Paste the Agent's error message into [GitHub Issues](https://github.com/qinxi36/tutu-tour/issues); the author will follow up.

More: [docs/faq.md](docs/faq.md).

---

> Note: if any command in the docs differs from the code, `manifest.json` and the source docstrings take precedence.

## License & Disclaimer

- Code and documentation are **MIT** licensed; see [LICENSE](LICENSE).
- No third-party binaries are bundled; no GPL code is included.
- **Always keep a backup of your original masters before migrating.** This project is a reference implementation and experience sharing; the author is not liable for any data loss.
