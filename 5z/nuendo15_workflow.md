# Steinberg Nuendo 15 DAW Audio Restoration & Mastering Workflow

## 1. Project Configuration & Session Settings
- **Software:** Steinberg Nuendo 15 (or Nuendo 13 / 14 Pro).
- **Project Frame Rate:** 25.00 fps (PAL broadcast standard for Indian TV 2003).
- **Sample Rate:** 48.000 kHz (Broadcast TV / Streaming delivery standard).
- **Bit Resolution:** 32-bit Float (Internal processing) / 24-bit (Export).
- **Pan Law:** Equal Power (-3.0 dB).
- **Target Loudness Standard:** EBU R128 / ITU-R BS.1770-4 (-23.0 LUFS integrated, -1.0 dBTP max true peak).

---

## 2. Track Architecture & Routing Scheme

```
[AUDIO_SRC_L (Mono)] ──┐
                       ├──> [COMPOSITE_MONO_BUS] ──> [SPECTRALAYERS 11 / RX] ──> [MONO_STEM_DIALOGUE] ──> Center (0 dB)
[AUDIO_SRC_R (Mono)] ──┘                                                      ├──> [MONO_STEM_M&E]      ──> [ANYMIX PRO / STEREO WIDENER] ──> L/R Stage
                                                                                                                                              │
                                                                                                                                              v
                                                                                                                                 [STEREO_MASTER_BUS] (-23 LUFS)
```

### Track Layout Table
| Track Name | Channel Config | Input Routing | Insert Plugins | Output Bus |
| :--- | :--- | :--- | :--- | :--- |
| `01_SRC_LEFT` | Mono | File Ch 1 (Left) | Frequency 2 EQ (Notch 50 Hz, Q=30) | Sub-Master A |
| `02_SRC_RIGHT` | Mono | File Ch 2 (Right) | Nuendo De-Click | Sub-Master B |
| `03_COMPOSITE_MONO` | Mono | Summed Automation | Nuendo Voice De-noise, Dialogue Leveler | Master Mono Bus |
| `04_SPECTRA_DIA` | Mono | SpectraLayers ARA | Dialogue Isolate | Center Bus (Panned C) |
| `05_SPECTRA_ME` | Stereo | SpectraLayers ARA | Nuendo Imager / Anymix Pro | Stereo Bus (Panned L-R) |
| `MASTER_BUS` | Stereo | Stereo Sum | SuperVision, Brickwall Limiter | Audio Output L/R |

---

## 3. Step-by-Step Restoration Procedure

### Step 1: Media Import & Channel Splitting
1. Create a new empty Nuendo 15 project.
2. Go to **File > Import > Audio File** and select `/home/ubuntu/hatim/Hatim EP 01.aac`.
3. In the Import Options dialog:
   - Check **Convert to Project Settings (48 kHz / 32-bit float)**.
   - Select **Split Multi-Channel Files into Mono Tracks**.
4. Nuendo will generate two separate mono audio tracks:
   - `Hatim EP 01 (L)`
   - `Hatim EP 01 (R)`

### Step 2: Segment-Accurate Forensic Crossfading
Using the forensic markers established in `timeline.csv`:
1. **00:00:00 - 00:00:15 (Title Intro):**
   - Retain both channels at 0 dB gain. Both channels are identical dual mono ($\rho = 1.000$).
2. **00:00:15 - 00:06:50 (Act 1 / Prologue):**
   - Unmute `Hatim EP 01 (L)`.
   - Mute or drop gain of `Hatim EP 01 (R)` by -12 dB (or silence it), as Right experiences erratic level drops.
3. **00:06:50 - 00:07:05 (The Dropout Boundary):**
   - Apply a **15-second equal-power crossfade (X-Fade curve type: Cosine/Equal Power)** transitioning from Track `(L)` to Track `(R)`.
4. **00:07:05 - 00:43:16 (Act 2 through Climax):**
   - Mute Track `(L)` completely (eliminates all 50 Hz hum and disconnected cable noise).
   - Route Track `(R)` at 0 dB unity gain. Track `(R)` contains the complete, crisp dialogue, music, and sound effects across this entire 36-minute span.

### Step 3: Spectral Cleaning & De-Humming
1. On the Composite track, insert **Nuendo Frequency 2 EQ**:
   - Band 1: Notch filter at `50.0 Hz`, Q = 35, Gain = -18 dB.
   - Band 2: Notch filter at `100.0 Hz`, Q = 40, Gain = -12 dB.
   - Band 3: High-Pass Filter (18 dB/oct) at `45 Hz` to remove sub-audible analog rumble.
2. Insert **Nuendo Voice De-noise** (or iZotope RX Voice De-noise via ARA2):
   - Threshold: -4.0 dB, Reduction: 5.0 dB (Gentle profile to avoid watery phase artifacts).
3. Insert **Nuendo Dialogue Leveler**:
   - Target Dialogue: Consistent clarity, preserving natural dynamic contour.

### Step 4: AI Stem Separation via SpectraLayers 11 ARA
1. Right-click the Composite Mono event on the timeline and choose **Extensions > SpectraLayers**.
2. Run **Unmix > Unmix Dialogue**:
   - SpectraLayers automatically decomposes the mono composite into:
     - `Stem A: Clean Dialogue` (Mono)
     - `Stem B: Music & Ambience` (Mono)
3. Return to the Nuendo Project window.

### Step 5: High-Fidelity Spatial Upmixing (Mono to Broadcast Stereo)
1. Route `Stem A (Dialogue)` directly to the **Center Channel** (or panned dead-center in stereo with zero stereo spread). This ensures 100% speech intelligibility and mono compatibility on mobile devices and single-speaker TVs.
2. Route `Stem B (Music & Ambience)` to a Stereo Group track:
   - Insert **Nuendo Anymix Pro** or **Nuendo StereoEnhancer**:
     - Mode: Frequency-Dependent Ambient Decorrelation.
     - Center Attenuation: -3.0 dB (keeping phantom center clear for dialogue).
     - Stereo Width: 125%.
     - Low Frequency Cutoff: Mono below 150 Hz (maintains punchy mono bass).
3. Sum Dialogue and Spatialized M&E into the `STEREO_MASTER_BUS`.

---

## 4. Final Mastering & Quality Verification
1. Insert **Steinberg SuperVision** on the Master Bus:
   - **Loudness Meter:** Ensure Integrated Loudness is **-23.0 LUFS ($\pm 0.5$ LU)**, Short-Term max **-18.0 LUFS**.
   - **Correlation Meter:** Verify that stereo correlation stays strictly between **+0.60 and +0.95**. The needle must never dip into negative phase territory.
   - **Phase Scope:** Confirm a clean, oval Lissajous pattern anchored firmly on the vertical axis.
2. Insert **Nuendo Brickwall Limiter**:
   - Ceiling: **-1.0 dBTP** (True Peak).
   - Release: Auto.
3. Export Master:
   - Format: Broadcast WAV (BWF), 48 kHz, 24-bit, Stereo Interleaved.
