# Audio Engineering Nuances, Exceptions & Filtering Guidelines
**Vintage Television Soundtrack Forensic Restoration (Hatim Series)**  
*A Reference Manual for Forensic Audio Engineers, Re-recording Mixers, and DSP Developers*

---

## 1. Core Philosophy: The Principle of Non-Destructive Restoration

Vintage early-2000s television soundtracks stored in lossy formats (such as 128 kbps AAC-LC) are fragile acoustic ecosystems. When processing compressed broadcast audio:
- **Do not blindly apply global operations:** What fixes scene A can completely destroy scene B.
- **Never mistake lossy codec quantization noise for analog hardware hum:** Over-filtering causes far more audible damage than the noise it attempts to remove.
- **Always preserve dry mono stems for downstream upmixing:** Artificial spatial widening baked into a stem permanently limits what high-end DAW upmixers (Nuendo Anymix Pro, Halo Upmix, Penteo) can achieve.

---

## 2. Channel Architecture Nuances & State Transitions

### A. Dual-Mono Logos vs. Split Programme Stems
- **The Nuance:** The opening 5 to 15 seconds of an episode (e.g. Star Plus logo, Sagar Arts production ident) often exhibit **$100\%$ identical dual-mono correlation ($\rho = 1.0000$)**, while the subsequent programme audio shifts to completely uncorrelated split stems ($\rho \approx 0.00$).
- **The Pitfall:** If your script immediately forces a split-stem separation from sample 0, the opening logo will sound lopsided, muffled, or stripped of audio on one channel.
- **The Rule:** Always pass through the first 5 to 10 seconds untouched as original stereo/dual-mono before engaging the two-stem separation pipeline.

### B. Natural Vocal Pauses vs. Hardware Dropouts (The -56 dBFS Distinction)
- **The Nuance:** Spoken human dialogue contains between $25\%$ and $35\%$ natural pauses (breathing, sentence transitions, dramatic beats). During these pauses, an isolated dialogue channel will drop to between **-50 dBFS and -65 dBFS**.
- **The Pitfall:** Naive energy scanners will falsely classify these natural vocal pauses as "channel dropouts" or "broken cables."
- **How to Distinguish:**
  - **Natural Vocal Pause:** Left channel drops to -56 dBFS for 0.5 to 3.0 seconds, while Right channel continues playing continuous musical score or room tone at -28 dBFS. Left returns naturally when the next word is spoken.
  - **True Channel Dropout:** Left channel collapses below -70 dBFS for dozens of seconds across multiple visual scene cuts, while dialogue is visibly occurring on screen or audibly leaking onto the Right channel.

### C. Asymmetric Channel Migration (The Dialogue Shift)
- **The Nuance:** In Episode 01 between `21:10` and `24:30`, the Left channel is dead (< -65 dBFS), yet dialogue is audible on the Right channel.
- **The Pitfall:** Assuming dialogue is *always* exclusively on the Left channel. If you do not crossfade the dialogue source to Right during this specific window, the actors' voices are silenced in the final mix.
- **The Rule:** In every future episode, run `./hatim-cli analyze` first. Check the timeline for any sustained periods where Left is dead (< -50 dBFS). Audition those segments to verify if dialogue migrated to Right, and configure the dropout patch boundaries accordingly.

---

## 3. Careful Filtering & Frequency Crossover Guidelines

```
FREQUENCY SPECTRUM ALLOCATION:
  0 Hz ─────[ 70 Hz ]───────────────[ 140 Hz ]───────────────────[ 2.5 kHz ]──────────── 20 kHz
        │          │                       │                           │
     RUMBLE     DIALOGUE               BASS ANCHOR                 VOCAL POCKET
    Stripped   High-Pass (HPF)       Kept 100% Mono             -2.0 dB Dip in Mid
    (< 70 Hz)  Fundamental Preserved  Punch & mono-safe          Clarifies Speech
```

### A. Dialogue High-Pass Filter (HPF): The 70 Hz Sweet Spot
- **Recommended Setting:** 2nd-order Butterworth High-Pass at **$70\text{ Hz}$** ($Q = 0.707$).
- **Why NOT $100\text{ Hz} - 120\text{ Hz}$?**  
  Male vocal chest resonances and fundamentals frequently dip down to $85\text{ Hz} - 95\text{ Hz}$ (especially authoritative, baritone character voices in fantasy dramas). Filtering above $80\text{ Hz}$ thins out the dialogue, making voices sound reedy, telephonic, and fatiguing.
- **Why NOT $40\text{ Hz}$?**  
  Analog broadcast master tapes and low-cost capture equipment contain significant sub-audible DC drift, mechanical turntable/tape rumble, and microphone plosive pops ('p', 'b') between $20\text{ Hz}$ and $50\text{ Hz}$. A 70 Hz cutoff cleanly eliminates this mud without touching vocal power.

### B. Sub-Bass Crossover for BGM: Why 140 Hz is Critical
- **Recommended Setting:** 2nd-order Linkwitz-Riley or Butterworth Crossover at **$140\text{ Hz}$**.
- **The Rule:** **Frequencies below $140\text{ Hz}$ must remain $100\%$ Mono.**
- **The Acoustic Reason:**  
  Human hearing cannot localize the direction of low frequencies ($\lambda > 2.5\text{ meters}$). If you apply delay-based stereo widening to bass frequencies, the positive and negative phase delays create destructive acoustic cancellation in the subwoofer or mono center speaker. This results in thin, hollow bass drums and gutless orchestral percussion. Keeping sub-140 Hz mono ensures punchy, authoritative low-end on all sound systems.

### C. The "50 Hz Hum" Myth & Notch Filtering Pitfalls
- **The Trap:** Seeing a slight energy peak around 50 Hz on an FFT display and reflexively slapping a steep notch filter at 50 Hz, 100 Hz, and 150 Hz.
- **The Forensic Truth:**  
  True electrical mains hum exhibits sharp, discrete harmonic spikes ($50.0\text{ Hz}, 100.0\text{ Hz}, 150.0\text{ Hz}, 200.0\text{ Hz}$). In lossy AAC files, low-frequency elevation is usually broad acoustic rumble or low-bitrate psychoacoustic bit allocation noise.
- **The Danger of Notch Filters:**  
  Musical pitch $G_1$ is $49.0\text{ Hz}$, $A_1$ is $55.0\text{ Hz}$, and $G_2$ is $98.0\text{ Hz}$. An aggressive notch filter at 50 Hz and 100 Hz literally carves out the root notes of the orchestral basslines and cello motifs, ruining musical pitch without cleaning up the noise floor!
- **Guideline:** Never insert a notch filter unless you visually verify discrete, sharp line-frequency spikes across both active and quiet passages.

### D. The Vocal Presence Pocket (Mid-Channel Dip)
- **Recommended Setting:** -2.0 dB Bell / Dip at **$2.5\text{ kHz}$** ($Q = 1.2$) applied strictly to the Mid (center) channel of the BGM bed.
- **The Acoustic Reason:**  
  Human speech intelligibility is concentrated in the $1.5\text{ kHz} - 3.5\text{ kHz}$ band. Dipping the background music slightly in this narrow pocket creates an acoustic "cradle" for the dialogue. This makes every word crystal clear without needing to crank up the dialogue volume.

---

## 4. Dynamics Processing & Expander/Gate Nuances

```
ENVELOPE ATTACK & RELEASE BEHAVIOR:
  Speech Burst:   [Fast Attack: 15ms] ──> Full Open (0 dB Gain)
  Spoken Pause:   [Slow Release: 120ms] ──> Smooth Exponential Decay to Silence
```

### A. Why a Downward Expander, NOT a Hard Noise Gate?
- **A Hard Gate:** Mutes audio abruptly when level drops below threshold. This produces jarring "chattering" or "pumping," where the background hiss suddenly turns on and off like a light switch with every syllable.
- **A Smooth Downward Expander:** Attenuates audio exponentially ($Gain = (Level / Thresh)^{1.8}$). When a character speaks, it opens instantly. When they finish a sentence, the room tone decays smoothly into silence over 120 milliseconds.

### B. Time Constants
- **Attack Time ($15\text{ ms}$):** Fast enough to capture the very first consonant plosive of a word (e.g. 'T', 'K', 'P') without clicking.
- **Release Time ($120\text{ ms}$):** Slow enough to preserve the natural trailing decay of a vowel sound and studio reverb tails, but fast enough to silence the noise floor before the next scene cut.
- **Threshold ($-42\text{ dBFS}$):** Calibrated to sit approximately $3\text{ dB}$ above the codec quantization noise floor ($-45\text{ to } -50\text{ dBFS}$) and $15\text{ dB}$ below normal dialogue dialogue peaks ($-20\text{ to } -25\text{ dBFS}$).

---

## 5. Spatial Widening & Mono Compatibility Mathematics

### A. The Flaw of Simple Haas Delay
If you simply take a mono signal $S(t)$ and delay the Right channel by $\tau = 10\text{ ms}$:
$$L(t) = S(t), \quad R(t) = S(t - \tau)$$
When summed to mono ($L + R$):
$$(L + R)(t) = S(t) + S(t - \tau)$$
In the frequency domain, this produces severe **comb filtering** with deep nulls at every odd multiple of $1 / (2\tau)$:
$$f_{\text{null}} = \frac{1}{2 \times 0.010} = 50\text{ Hz}, 150\text{ Hz}, 250\text{ Hz}, 350\text{ Hz} \dots$$
The audio sounds hollow, phasey, and metallic in mono.

### B. Complementary Phase Arithmetic (Our Engine's Solution)
Our spatializer applies opposite-polarity decorrelation to the high band:
$$L_{\text{hi}}(t) = S_{\text{hi}}(t) + k \cdot S_{\text{hi}}(t - \tau_L)$$
$$R_{\text{hi}}(t) = S_{\text{hi}}(t) - k \cdot S_{\text{hi}}(t - \tau_R)$$
where $k = 0.30$, $\tau_L = 8\text{ ms}$, $\tau_R = 13\text{ ms}$.

When summed to mono:
$$\frac{L_{\text{hi}} + R_{\text{hi}}}{2} = S_{\text{hi}}(t) + \frac{k}{2} \left[ S_{\text{hi}}(t - \tau_L) - S_{\text{hi}}(t - \tau_R) \right]$$
Because the delay times $\tau_L$ and $\tau_R$ are staggered and the coefficients carry opposite signs, the delayed energy disperses diffusely without creating deep comb-filtering cancellation notches.

---

## 6. AI & Neural Stem Separation Nuances (Google Colab / Demucs)

When processing vintage television audio with deep-learning models (e.g. Demucs, MDX-Net, Spleeter):
1. **The "Watery Phase" Artifact:**  
   Neural models trained on modern 24-bit studio recordings often struggle with 128 kbps AAC compression artifacts. During complex orchestral passages, the model may misinterpret AAC high-frequency quantization noise as vocal sibilance, resulting in "swishing" or "watery" phase flanging.
   - *Mitigation:* Always use Demucs in `--two-stems vocals` mode rather than 4-stems mode. Two-stem mode preserves the integrity of the combined M&E backing track.
2. **Silero VAD Sensitivity:**  
   Indian television fantasy series feature exaggerated dramatic vocal delivery (whispers, shouts, chanting, reverberant spell incantations). Set the Silero VAD threshold to `0.35 - 0.40` (rather than default `0.50`) to ensure soft whispered lines are not clipped by the speech detector.

---

## 7. Quality Checklist for Future Episodes (EP 02 – EP 47)

Before publishing or mixing any future episode, follow this 5-step Standard Operating Procedure:

| Step | Action | Command / Tool | Verification Criteria |
| :--- | :--- | :--- | :--- |
| **1. Fast Scan** | Run forensic scanner | `./hatim-cli analyze <file.aac>` | Check `_report.json`: Verify Left active time, Right active time, and correlation. |
| **2. Dropout Audit** | Inspect `_timeline.csv` | Python script or Excel | Locate any periods where Left drops below -50 dBFS for $> 15\text{ seconds}$. Check if dialogue is present on Right. |
| **3. Configure Patch** | Set patch boundaries | Edit `RestorationService` args | If dialogue migrated to Right (as in EP01 21:10-24:30), input exact start/end seconds. |
| **4. Master Render** | Execute restoration | `./hatim-cli restore <file.aac>` | Check loudness: Integrated loudness must settle between **-23.5 and -24.5 LUFS**, with true peak below **-1.0 dBFS**. |
| **5. Stem Archive** | Export all 3 stems | `./hatim-cli stems <file.aac>` | Confirm generation of `Stem_Dialogue.flac`, `Stem_BGM_Effects.flac`, and `Stem_BGM_Dry_Mono.flac`. |
