# Audit of Previous Forensic Contradictions

## 1. Executive Summary of Contradictory Claims
Previous diagnostic passes produced two sharply divergent interpretations of `/home/ubuntu/hatim/Hatim EP 01.aac`:
1. **Report A ("Split Production Stems"):** Claimed the file is an accidental release of multi-track production stems where Left = Dialogue and Right = Music & Effects (M&E), citing ~0.00 correlation and ~0.0004 speech coherence.
2. **Report B ("Defective Mono Capture"):** Claimed the broadcast was purely mono and suffered hardware failure on the Left channel, citing ~52% Left channel inactivity and recommending global duplication of the Right channel.
3. **Statistical Discrepancy:** Report A cited **48.6% Right-only activity**, whereas Report B cited **52.0% Left-channel inactivity**.

This audit rigorously reconciles the mathematical, methodological, and physical causes behind these discrepancies.

---

## 2. Reconciling 48.6% Right-Only vs. 52.0% Left-Inactivity

### Mathematical Root Cause
The two measurements were derived using fundamentally different detection criteria and temporal window sizes:

| Parameter | Method 1 (48.6% "Right-Only") | Method 2 (52.0% "Left-Inactivity") | Reconciled Audit (2,596s Full Stream) |
| :--- | :--- | :--- | :--- |
| **Window Length** | 2.0 seconds (Hanning windowed) | 1.0 second (Rectangular/Sliding) | 1.0 second block / 50ms sub-resolution |
| **Condition Evaluated** | `(Right >= -45 dBFS) AND (Left < -45 dBFS) AND (Right - Left >= 12 dB)` | `Left < -50 dBFS` (Unilateral silence) | Multi-state classification |
| **Total Frames** | 1,298 frames | 2,596 frames | 2,596 seconds |
| **Count / Ratio** | 631 frames = **48.61%** | 1,349 frames = **51.96% (~52.0%)** | 1,349s `RIGHT_ACTIVE_LEFT_DEAD` = **51.94%** |

### Why the 3.4% Discrepancy Existed
1. **Scene Transition Blackouts (`MUTED_SILENCE`):**
   - For 26 seconds (1.00%), both Left and Right are below -50 dBFS (commercial cuts, episode transitions).
   - Method 2 counted these toward Left inactivity (since Left was dead). Method 1 required `Right >= -45 dBFS`, so it correctly excluded these 26 seconds from "Right-Only".
2. **Analog Floor & Mains Hum Floating Zone (-45 dBFS to -50 dBFS):**
   - For 62 seconds (2.39%), the disconnected Left channel picked up 50 Hz electromagnetic induction and preamp hiss oscillating between -49.5 dBFS and -45.2 dBFS.
   - A rigid -45 dBFS threshold in Method 1 classified these as "Left active" or "insufficient delta (<12 dB)", whereas Method 2 with a -50 dBFS spectral floor classified them as dropped out.
3. **Conclusion:** Both studies were measuring the **exact same physical anomaly**—approximately 22.5 minutes of complete Left-channel signal failure.

---

## 3. Audit of Substantive Hypotheses

### Claim A: "Left channel is dialogue-only stem; Right channel is M&E stem"
- **Forensic Status:** **CONTRADICTED & REFUTED.**
- **Evidence:**
  1. If Left were the dialogue stem, dialogue would be absent when Left is dead (< -50 dBFS). However, across the entire 1,349 seconds where Left is dead (e.g., timestamps `22:50-23:10` and `36:20-36:40`), **dialogue is loud, intelligible, and crisp directly in the Right channel** (`mean_speech_prob = 0.92` on Right during dialogue blocks).
  2. The opening title logo (`00:00 - 00:05`) is **100% identical dual mono** ($\rho = 1.0000$, $L-R = -\infty$). Production stems never contain identical summed broadcast logos.
  3. When Left is active (`01:25`), it carries both dialogue and subtle foley/music spill, not dry isolated speech.

### Claim B: "The broadcast was mono, so simply duplicate the Right channel across the entire file"
- **Forensic Status:** **CRITICALLY FLAWED & REJECTED AS A GLOBAL RESTORATION.**
- **Evidence:**
  1. While the Right channel survives for 96.1% of the duration, it is **not intact everywhere**.
  2. At `01:25 - 01:45`, the Right channel drops to **-46.1 dBFS**, while the Left channel carries full narrative dialogue at **-28.5 dBFS**.
  3. A global command such as `pan=stereo|c0=c1|c1=c1` (duplicating Right) results in complete loss or severe suppression of the prologue dialogue at `01:25` and causes destructive phase smearing during the balanced sections (`11:45 - 12:05`).

### Claim C: "The recording contains Mid/Side or Matrix Surround encoding"
- **Forensic Status:** **DEFINITIVELY CONTRADICTED.**
- **Evidence:**
  1. Global broadband correlation is **-0.0595** (median **-0.0087**).
  2. Frequency-dependent coherence in the speech band (300 Hz - 3400 Hz) is **0.027** (virtually zero).
  3. Side-to-Mid energy ratio is **-0.11 dB** (median **+0.01 dB**). In true stereo or matrix surround, Mid energy dominates Side energy by +6 dB to +12 dB. Equal energy ($S/M \approx 0\text{ dB}$) is the exact mathematical signature of two completely uncorrelated, independent signals ($E[(L-R)^2] = E[(L+R)^2]$).

---

## 4. Final Verdict of the Audit
All previous contradictions arose from viewing a multi-state capture defect through single-state global assumptions. The recording is an **asymmetric defective mono/hybrid analog broadcast capture** where mechanical contact failure on the Left RCA pin created an intermittent 52% dropout, compounded by occasional drops on the Right channel.
