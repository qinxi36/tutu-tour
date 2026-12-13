# TutuTour

**Mi Mover moves the album. TutuTour adds the last missing piece.**

[简体中文](README.md) | English

[![CI](https://github.com/qinxi36/tutu-tour/actions/workflows/ci.yml/badge.svg)](https://github.com/qinxi36/tutu-tour/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB.svg)

TutuTour is an **AI-Agent-first** toolkit: for an iPhone → Xiaomi photo migration, the built-in "**Mi Mover**" is the convenient default — tested: it moves the vast majority of the library with timeline and order intact, but it is **not 100% lossless**: in our run it dropped the capture locations of iPhone videos (128 of them) **and corrupted 19 Motion Photos**. TutuTour's unique value is restoring the video locations losslessly (zero pixel change), while the 7-stage pipeline in this repo — **fully validated end-to-end on a real 105 GB / 13,024-item library** — is the safety net: **those 19 damaged Motion Photos were restored with it**.

**Fallback case**: if Mi Mover mangles some media (a photo/video arrives corrupted or won't play), you can re-do just those files with the 7-stage pipeline below — it then acts as a **stand-in for Mi Mover** (you need the originals or a master backup). In our run 19 Motion Photos were damaged and restored this way.

The repository also keeps the self-built 7-stage full-migration pipeline as a **reference implementation + field-notes library** (MIT licensed), for those who prefer not to use Mi Mover or want to study how it works.

**How to use it:** hand this repo to an AI Agent that reads AGENTS.md (e.g. DeepSeek Harness, WorkBuddy, Doubao Work) — **humans only review**.

> ⚠️ **Disclaimer: always keep a backup of your original masters before migrating (ideally two copies on separate disks). This project is provided under the MIT License without warranty of any kind; use at your own risk.**

---

## Do You Need TutuTour?

| What you want | How | Need TutuTour? |
|---|---|---|
| Move the whole iPhone library to Xiaomi (incl. Live Photos, order intact) | Built-in "**Mi Mover**" (setup wizard on a new phone; `Settings → Additional settings → Mi Mover` on an existing one) | **No** — tested: the vast majority moved with timeline/order intact; but not 100% lossless (128 videos without location, 19 Motion Photos corrupted) |
| **Fix iPhone videos' location info** (videos show no address after moving) | `video_gps_bridge.py` in this repo | **Yes — the one thing Mi Mover can't do, and this repo's unique value** |
| Some media **arrive corrupted / won't play** after Mi Mover | Rebuild just those files (or the whole library) with the 7-stage pipeline; originals/master backup required | Optional — a **stand-in for Mi Mover** when it misbehaves; in our run 19 Motion Photos were rebuilt this way |
| Build / study the full pipeline yourself | The 7-stage pipeline here (reference implementation) | Optional |

---

## Feature Highlights

**The unique one (Mi Mover doesn't have it)**

- ✅ **iPhone video location repair**: after a Mi Mover transfer, iPhone videos show no address in the gallery — because iPhone writes the GPS in its own private tag, while the Xiaomi gallery only reads the Android-common legacy `udta ©xyz` short atom. `video_gps_bridge.py` reads the original location and rewrites the tag byte-by-byte into the form Xiaomi reads: **zero pixel change, timestamps untouched, filenames and extensions unchanged** (128 real videos repaired on-device, each **video-stream MD5** verified).

**Reference-pipeline features (Mi Mover covers these too)**

- ✅ **Time & order stay intact (the point that matters most day-to-day)**: file time = capture time, gallery "added order" = capture order, timeline runs straight from 2010 to 2026. **Chat apps like WeChat list photos in gallery order when you send a picture — with the right order you spot the photo instantly; with a scrambled order you scroll forever.**
- ✅ **Zero video transcoding**: HEVC sources are stream-copied; quality identical to the iPhone
- ✅ **Live Photo → Motion Photo**: the cover and video are merged into one file that Xiaomi Gallery natively recognizes and plays in full
- ✅ **Correct orientation**: orientation is corrected directly in the image — no gallery or chat app shows it sideways again
- ✅ **Photo location info preserved**: still HEIC photos are copied as-is (their location info never leaves the file); Motion Photo covers are converted to JPEG and the originals' location info is injected back
- ✅ **Nothing lost, nothing broken (content-level verification)**: every photo and every Motion Photo video is checked individually — "file counts match" does not mean "contents match"
- ✅ **It copies everything down (no matter how flaky the connection)**: auto-skips stuck files, restores transfer speed, and resumes where it stopped
- ✅ **Photos from any source land in the right place**: the library mixes iPhone/iPad, multiple Huawei Mate/Pura models, vivo, and old point-and-shoot shots, plus WeChat images / screenshots / downloads — each is handled its own way and everything ends up on one continuous timeline
- ✅ **Interrupt and resume anytime**: copy/build/import are resumable; completed items are skipped
- ✅ **Executable by AI Agents**: [AGENTS.md](AGENTS.md) + [manifest.json](manifest.json) + [skills/](skills/) — an Agent can execute stage by stage and self-check

---

## Quick Start

**Path A (recommended): Mi Mover + fix video locations**

> **No coding needed, and no Git install**: the AI assistant downloads the repo as a ZIP archive (or tells you to click `Code → Download ZIP` if GitHub is unreachable). Fixing video locations works on **both Windows and macOS** and needs only three tools (Python, ffmpeg, adb — the assistant lists what's missing and installs after your approval).

1. Move the iPhone library over with the built-in "**Mi Mover**" (tested: 13,024 items, order intact; in our run 19 Motion Photos were corrupted and can be rebuilt via Path B);
2. Send this to your AI assistant (it confirms the situation, lists missing tools for your approval, then **walks you through connecting the phone step by step**):

   ```
   Please first visit https://github.com/qinxi36/tutu-tour and read AGENTS.md. In the first round, do not download any software and do not change any file (get the code as a ZIP archive — do not make me install Git; if GitHub is unreachable, tell me how to download the ZIP manually and hand it over): first confirm the situation with me in plain language (just topping up iPhone video locations after Mi Mover, or did Mi Mover damage some photos/videos that need rebuilding), then check which tools my computer is missing and give me the list; wait for my approval before downloading and installing. Once installed, walk me through the phone switches and connecting the phone (Xiaomi or iPhone), or tell me where the photos/videos are; then run a read-only inventory, pilot-fix 3 videos with backups, and only fix all after I confirm in the gallery. Talk to me in plain language and stop for my input whenever something needs me to act.
   ```

3. **Follow the Agent's guidance to connect the phone**: Settings → Additional settings → Developer options → enable **USB debugging**, and tap "Allow" on the phone prompt — it gives you one step at a time;
4. The Agent inventories first and **stops for your confirmation** before touching anything; you only follow the guidance.

> Prefer doing it yourself (developers)? A wrapper script walks the "inventory → pilot → full" steps without hand-built adb commands:
>
> ```bash
> python tools/fix_phone_video_gps.py --adb <adb> --phone-dir <phone_video_dir> --scan            # 1. read-only inventory
> python tools/fix_phone_video_gps.py --adb <adb> --phone-dir <dir> --limit 3 --backup-dir <backup>   # 2. pilot 3 videos (backup required)
> python tools/fix_phone_video_gps.py --adb <adb> --phone-dir <dir> --apply --backup-dir <backup> # 3. full run (backup recommended)
> ```
>
> The script only moves bytes around (pull / push / `touch -t` / media scan) and compares video-stream md5 before/after; all format surgery lives in `tools/video_gps_bridge.py`. Details: [skills/fix-video-gps/SKILL.md](skills/fix-video-gps/SKILL.md).

**Path B: skip Mi Mover, let an Agent run the full pipeline (reference implementation)**

> **Platform note**: Path B's "copy originals straight from the iPhone" step is **Windows-only** (it relies on system MTP). On macOS, first export the originals with the Photos app (File → Export → Export Unmodified Original), hand the folder to the Agent, and start from the "check-src" stage.

1. Open your AI assistant and **copy-paste this message**:

   ```
   Please visit https://github.com/qinxi36/tutu-tour, read AGENTS.md and manifest.json. In the first round, do not download any software or change any file (get the code as a ZIP archive — do not make me install Git; if GitHub is unreachable, tell me how to download the ZIP manually and hand it over). Then migrate my iPhone photo library (including Live Photos) to my Xiaomi phone following the 7 stages: self-check each stage and only move on once its pass criteria are met; whenever you need me to do or confirm something, stop and give me a checklist first.
   ```

2. The Agent restates the task and gives you a preparation checklist, then stops and waits;
3. Complete the "Before You Start" checklist (next section: iPhone / Xiaomi / PC disk space) and reply "**Ready**" — after its self-check passes (results within minutes) and you tell it where to store the originals, it starts executing;
4. Your only remaining job: confirm during the pilot stage (10 photos for your review first) that Motion Photos play; everything else is the Agent's.

> **Video locations (separate 8th step)**: the 7 stages above do **not** include fixing video locations. That is a separate `fix-video` step — `一键迁移.ps1 -Phase all` runs it automatically after build (skipped for photo-only libraries); if you run the stages by hand, run it yourself: `python tools/video_gps_bridge.py --root <buildDir> --ffmpeg <ffmpeg>`.

> Time to expect (Path B): a 100 GB library takes about 2–4 hours in total (copy ≈1 h 40 m + convert ≈25 m + import ≈1 h).
> Problems? Paste the Agent's error message into [GitHub Issues](https://github.com/qinxi36/tutu-tour/issues).

Have custom requirements (e.g., a specific filename format)? Just tell the Agent — it will adapt.

---

## Before You Start: The Few Things You Do by Hand (Path B only)

The pipeline handles almost everything itself, but these settings can only be changed by you on the devices (except item 1, which may take a while to download — the rest about a minute each; do them before starting — the Agent self-checks them anyway). **Both devices don't need to be plugged in at once**: connect the iPhone first (for the copy stage) and the Xiaomi later (for the import stage).

**iPhone (before copying)**

1. **Download all originals to the phone first**: `Settings → your name → iCloud → Photos`; if "Optimize iPhone Storage" is selected, switch to "**Download and Keep Originals**" and wait for the download progress to finish — otherwise you will copy thumbnails / low-resolution versions;
2. `Settings → Photos → Transfer to Mac or PC` = **Keep Originals** (the default "Automatic" transcodes and truncates Live Photo videos — see the "Live Photo video only 0.36 s" row in the conversion-stage table below);
3. `Settings → Display & Brightness → Auto-Lock` = **Never** (keeps the MTP connection alive while copying);
4. Connect the iPhone, keep it **unlocked**, and tap **Trust** on the "Trust This Computer" prompt.

**Xiaomi (before importing)**

5. `Settings → About phone`, tap "OS version" **7 times** to unlock Developer options;
6. `Settings → Additional settings → Developer options`, enable **USB debugging** and **USB debugging (Security settings)**; tap "Allow" on the phone prompt.

**Computer (the Agent self-checks and tells you what is missing)**

7. You don't install anything yourself — the Agent runs a **read-only check**, lists what's missing, and installs **only after your approval** (ffmpeg / adb / Python 3.9+, usually minutes); free disk space **≥ 2× your library size** (can span two drives: one masterDir copy + one buildDir copy; the 105 GB migration used ~210 GB).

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
| Still photos | 11,776 (HEIC→JPEG + JPG as-is; **the v1.0 run converted to JPEG — since v1.2 still HEIC is kept as-is**) |
| Standalone videos | 583 (originals) |
| Source compatibility | A mixed library from 10+ device models (iPhone/iPad, multiple Huawei Mate/Pura models, vivo, a 2010 point-and-shoot): photos with capture info are placed by **capture time**; WeChat images / screenshots / downloads that never had capture info fall back to **file time**, preserving their original order |
| Location info | **92%** of photos carry GPS (the rest had none at the source) |
| Time / order | file time = capture time; gallery "added order" = capture order; timeline spans 2010 → 2026 (chat-app photo pickers like WeChat stay in order) |
| Content-level verification | all JPEGs decoded with 0 failures; all 665 Motion Photos individually decoded (incl. 2 inherently short clips) |
| Full import duration | 63.9 minutes (imported one-by-one in capture order, 0 failures) |

> Why 13,760 source files → 13,024 gallery items: each Live Photo's two files (cover + video) become one Motion Photo, and `.AAE` edit records / `IMG_E*` & `IMG_O*` edited and derived versions are not imported. **No original photo is lost.**

> Added 2026-12-13 (Mi Mover path, tested on-device): the same library moved with "**Mi Mover**" arrived with **13,024 items, timeline and order intact**, but it is **not 100% lossless** — two gaps were observed: ① iPhone video capture locations were lost (of the 583 videos, **128 lacked the Android-style tag and were all repaired** with `video_gps_bridge.py`, confirmed showing addresses on-device; 290 already carried the tag, 162 never had location, 3 were historical false positives); ② **19 Motion Photos were corrupted during the transfer** and were rebuilt losslessly with the 7-stage pipeline. Conclusion: Mi Mover remains the recommended default; this repo fixes the missing video locations and acts as the safety net when Mi Mover misbehaves.

---

## The Pitfalls We Hit (16 of them, all from the reference pipeline)

> These pitfalls come from **Path B (the self-built pipeline)**. If you move the library with Mi Mover, almost none of them apply — **only pitfall 16 ("videos show no location") remains**, which Path A fixes. Most countermeasures are built into the scripts (a few need a manual/admin step, e.g. restarting the service). **What they share: each one can make a migration "look successful but actually fail".** Detailed troubleshooting: [docs/pitfalls.md](docs/pitfalls.md).

**Copy stage**

| Symptom | Root cause | Countermeasure |
|---|---|---|
| Whole copy run freezes midway | `CopyHere` has no timeout on certain files | Small batches (10) + hard subprocess timeouts + auto-skip-and-retry |
| Speed drops from 30 MB/s to 0.5 MB/s | Apple MTP driver degrades over long transfers | After 3 timeout batches it **exits (code 3) and writes the skip list**; restart `Apple Mobile Device Service` and resume (restart is a manual/Agent step) |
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
| Videos show **no location** (photos do) | Apple writes video GPS in a private tag, and Xiaomi only reads the Android-common legacy `udta ©xyz` tag | `video_gps_bridge.py` adds that tag (no pixel change) |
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

**The core mechanism (this repo's unique value), in one paragraph**: video location info exists in three forms — iPhone writes an "Apple-private tag", PC tools write the "standard keyed" form, but the Xiaomi gallery **only reads the Android-common legacy `udta ©xyz` short atom**. `video_gps_bridge.py` reads either of the first two and rewrites it byte-by-byte into the third: the video data stream is untouched, only one tag changes, and the gallery immediately shows the address (verified: extension-independent). Byte-level detail: [docs/reference-format.md](docs/reference-format.md) section 8.

**The following is the Path B (self-built pipeline) mechanism** — assemble the iPhone's "two-file Live Photo" into the single-file Motion Photo Xiaomi understands, and push everything into the gallery in capture order — **every step verifies itself and stops on the first problem**.

**The 7-stage pipeline**

```
copy ──▶ check-src ──▶ build ──▶ verify ──▶ pilot ──▶ import ──▶ verify-phone
copy       validate      rebuild    content-    pilot 10     full        phone-side
originals  originals     convert    level check items       import      check
```

> **These 7 stages do NOT include fixing video locations**: that is a separate 8th step `fix-video` (`video_gps_bridge.py`, see [AGENTS.md](AGENTS.md) §2.1). `一键迁移.ps1 -Phase all` runs it automatically after build; when running the stages manually, don't skip it.

| Stage | What it does | What it prevents |
|---|---|---|
| 1 copy | Copies originals off the iPhone by month (batched + timeouts + resumable) | MTP hangs, speed degradation, zero-byte placeholders |
| 2 check-src | Validates every original: zero-byte / frame count / file header | Bad videos truncated by iOS "Automatic" mode |
| 3 build | Live Photo pairs → single-file Motion Photos (HEIC covers converted to JPEG); still photos including HEIC copied as-is; **original filenames kept** + timestamps | Non-compliant HEVC/faststart/XMP, tiny images, lost EXIF |
| 4 verify | Zero-byte check, decodes every Motion Photo video, checks XMP offsets (full JPEG decoding: optional `audit_all.py`) | "File counts match but contents are broken" |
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
| iPhone → Samsung / Google / other Android | 🟡 Theoretically supported (based on QuickTime ISO 6709 & the XMP v1/v2 spec); awaiting community testing |

Full matrix and preconditions: [docs/compatibility.md](docs/compatibility.md).

---

## Verification

**"File counts match" ≠ "contents match".** Real incidents from this migration: whole-folder content mixing (JPEG data inside .AAE files), zero-byte placeholders, corrupted moov indexes (video left with only 11 frames) — none of which a file count can catch.

Layered verification (file counts / zero-byte / JPEG decoding / Motion Photo frame counts & codec / XMP offset / GPS coverage / video location tags / orientation comparison) with thresholds: [docs/verification.md](docs/verification.md).

---

## Repository Layout

```
tutu-tour/
├─ README.md                  ← Chinese main doc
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
│  ├─ verify-migration/SKILL.md            ← verification skill
│  └─ fix-video-gps/SKILL.md               ← video-location repair skill (Path A)
├─ 一键迁移.ps1               ← one-command orchestrator (for Agents or manual runs)
├─ scripts/                   ← PowerShell (MTP copy / adb import)
├─ tools/                     ← Python (assembly / rebuild / verification / EXIF / orientation / video GPS; fix_phone_video_gps.py = one-command phone-side repair)
├─ examples/                  ← ffmpeg-synthesized samples (no real photos)
├─ tests/
└─ .github/workflows/
```

---

## FAQ (selected)

**Q0: I already moved everything with Mi Mover. Do I still need this repo?**
Mostly for the video locations: Mi Mover moves the library with order intact (tested), but iPhone videos lose their location info — follow Path A to fix that; the video pixels are untouched. Everything else Mi Mover already covers.

**One more case**: if Mi Mover damaged some media (a file arrives corrupted or won't play), you can rebuild just those files with Path B's 7-stage pipeline — it then acts as a stand-in for Mi Mover (originals/master backup required). **In our run the 19 Motion Photos damaged by Mi Mover were restored exactly this way.**

**Q0.5: Why not use the Xiaomi Interconnectivity / Mi Share app to move the album?**
Tested — it is not suitable for moving a whole legacy album library, for three reasons: ① **no reliable bulk transfer**: tens of thousands of photos and thousands of videos are prone to interruptions and failures, which is not what the app is designed for; ② **every photo's and video's "date added" becomes the current day** — the gallery's "recently added" order is lost, so pickers in apps like WeChat also show a scrambled order (the capture timeline itself survives; what is lost is the added-order); ③ **it does not fix iPhone videos showing no location** in the Xiaomi gallery either (same as Mi Mover: the location tag must be rewritten inside the file).
> Bottom line: Mi Mover remains the recommended way to move the whole library; Mi Share is fine for small, ad-hoc transfers.

**Q1: I have lots of Live Photos — will they be heavily re-encoded?**
No. HEVC sources are **stream-copied** (lossless); only H.264 sources (older devices / compatibility mode) need HEVC transcoding.

**Q2: My originals are HEIC — will they be converted to JPEG?**
**Still photos are not converted**: HEIC files are copied as-is (same filename and extension); the Xiaomi gallery displays them directly and their location/capture time stay in the file.

**Only Motion Photo covers are converted to JPEG**: Xiaomi's Motion Photo format is JPEG + XMP + embedded MP4, so the cover must be JPEG. That conversion drops EXIF, so the build stage of `一键迁移.ps1` runs `heic_exif.py batch` automatically to restore location/capture time from the originals.

> Want still photos converted to JPEG too? `rebuild_all.py` copies them as-is; you'd add a conversion step yourself. The default keeps HEIC (one less re-encode, 30–50% smaller) — the trade-off is that HEIC needs extra support in some older apps and on Windows.

**Q3: Many photos show no location in the Xiaomi gallery?**
Three cases: ① lost when a Motion Photo cover was converted HEIC→JPEG → inject from the originals with `heic_exif.py batch` (already automatic in `一键迁移.ps1`; still HEIC photos are not converted, so nothing is lost); ② the source file never had GPS (old cameras / screenshots / downloaded images) → unrecoverable, which is normal; ③ iPhone videos: the GPS sits in an Apple-private tag, and the Xiaomi gallery only reads the Android-common legacy `udta ©xyz` tag → `video_gps_bridge.py` adds it automatically (also works for videos moved over by Mi Mover).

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
