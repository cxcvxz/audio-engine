# Audio Restoration Options & Engineering Feasibility Analysis

## 1. Comparative Restoration Strategies Matrix

| Strategy | Description | Preservation of Dialogue | Phase Integrity | Spatial Enhancement | Overall Risk Level | Recommendation Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Option A: Static Mono Sum (L + R)** | Simple 50/50 linear summing | POOR (Dialogue drops -6 dB during Left dropouts; noise floor doubles) | POOR (Phase combs when correlation is low) | NONE (Pure Mono) | HIGH | **REJECTED** |
| **Option B: Global Right Duplication** | Copy Right channel to Left globally | FAIR (Preserves 96% of audio, but destroys prologue at 01:25) | PERFECT (100% in-phase mono) | NONE (Pure Mono) | MEDIUM-HIGH | **REJECTED AS GLOBAL MASTER** |
| **Option C: Time-Varying Dynamic Selection** | Automated dynamic crossfading based on energy envelope | GOOD (Captures active channel dynamically) | GOOD (No cross-channel summing) | NONE (Mono composite) | MEDIUM (Requires smooth gain crossfades) | **VIABLE MONO BASELINE** |
| **Option D (RECOMMENDED): Segmented Composite Reconstruction + Controlled Stereo Upmixing** | Construct pristine full-bandwidth Mono Master via forensic edit list, then apply professional linear/AI acoustic widening | EXCELLENT (100% dialogue preservation across all scenes) | EXCELLENT (Mathematically coherent stereo) | SUPERIOR (Modern cinematic stereo stage without phase cancellation) | LOW (Engineered & verified) | **RECOMMENDED MASTERING PATH** |

---

## 2. In-Depth Analysis of Candidates

### Option A: Blind Mono Downmixing (`(L + R) * 0.5`)
- **DSP Command:** `ffmpeg -i "Hatim EP 01.aac" -af "pan=mono|c0=0.5*c0+0.5*c1" option_a_mono_sum.wav`
- **Flaws & Hazards:**
  1. **Drop in Dialogue Volume:** In the 1,349 seconds where Left is dead, $(0 + R) \times 0.5 = 0.5 R$ (-6.02 dB level plunge). Dialogue suddenly drops by 6 dB during dramatic scenes.
  2. **Elevated Noise Floor:** Left channel's 50 Hz analog mains hum and preamp hiss are injected directly into clean passages on Right.
  3. **Comb Filtering:** During the 926 seconds of `BOTH_ACTIVE_UNCORRELATED`, the low coherence ($\gamma^2 = 0.027$) causes destructive spectral interference.

---

### Option B: Global Right-Channel Duplication (`c0=c1|c1=c1`)
- **DSP Command:** `ffmpeg -i "Hatim EP 01.aac" -af "pan=stereo|c0=c1|c1=c1" option_b_right_copy.wav`
- **Flaws & Hazards:**
  1. **Destruction of Early Programme Dialogue:** At `01:25 - 01:45`, the Right channel drops to -46.1 dBFS. An automated duplication of Right results in complete loss or extreme muffling of key exposition dialogue.
  2. **Mono Flatness:** Produces an entirely flat dual-mono stream without resolving the archival quality issues.

---

### Option C: Segment-Based Pristine Mono Reconstruction
Constructing a unified Mono Composite Master track $M_{\text{comp}}(t)$ using exact forensic timeline boundaries:
- **Decision Rule:**
  - $00:00 - 00:15$ (Intro Logo): Use Left or Right ($L = R$, $\rho = 1.0$).
  - $00:15 - 06:50$ (Act 1 / Prologue): Use Left channel (Right has recurrent attenuation dips).
  - $06:50 - 07:05$ (Transition): Smooth equal-power crossfade (S-curve, 100 ms) from Left to Right.
  - $07:05 - 43:16$ (Act 2 to End): Use Right channel (Left channel is dead for 52% of this duration).
- **Benefits:**
  - Zero phase distortion.
  - Constant dialogue level across all scene changes.
  - Complete elimination of Left channel 50 Hz hum.

---

### Option D (Recommended): Pristine Mono Composite + Controlled Studio Stereo Mastering
To achieve a broadcast-ready modern stereo release:
1. **Pristine Mono Reconstruction:** Generate $M_{\text{comp}}(t)$ via timeline-governed segment routing.
2. **Dialogue Enhancement & De-noise:**
   - Apply gentle notch filter at 50 Hz and 100 Hz.
   - Spectral speech de-reverberation and dialogue leveling (target -24 LKFS / EBU R128).
3. **Controlled Spatialization (Stereo Stage Generation):**
   - **Center Anchor:** Dialogue band (300 Hz - 4 kHz) remains tightly focused in Mid channel ($M$).
   - **Atmospheric Stereo Field ($S$):** Apply linear phase decorrelation (e.g. Orban Bi-Phasic matrix or high-density early-reflection convolution reverb) strictly to frequencies outside the primary dialogue fundamentals ($f < 150\text{ Hz}$ mono, $200\text{ Hz} < f < 8\text{ kHz}$ widened, diffuse tail).
   - Alternatively, pass the composite mono through an advanced stem separator (e.g., Demucs / MDX-Net) to isolate Music/Effects, upmix only the M&E stems to wide stereo, and keep Dialogue hard-centered.
4. **Mastering Output:** 24-bit 48 kHz stereo PCM with true-peak limiting at -1.0 dBTP.
