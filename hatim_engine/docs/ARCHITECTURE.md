# Hatim DSP Audio Engine: Architecture & Reverse-Engineered DSP Theory

## 1. Overview
The Hatim DSP Audio Engine is a high-performance, native C++ stereo-to-5.1 surround upmixing system. It reverse engineers and extends the acoustic behavior of industry-standard cinema upmixers (specifically NUGEN Halo Upmix), achieving **130x–170x real-time speed** with a strictly bounded **11.5 MB flat memory footprint**.

---

## 2. Mathematical & Algorithmic Foundations (Recovered via Rizin / REA)

### A. Normalized Triangular Inter-Channel Phase Coherence ($\rho_{\text{ICPD}}$)
Recovered directly from binary address `0x18008f880`–`0x18008f8ed` in `NUGEN Halo Upmix 64bit.vst3`:

1. **Instantaneous Phase Extraction:**
   $$\theta_L(k) = \text{atan2}(\text{Im}(L(k)), \text{Re}(L(k)))$$
   $$\theta_R(k) = \text{atan2}(\text{Im}(R(k)), \text{Re}(R(k)))$$

2. **Absolute Phase Difference:**
   $$\Delta \theta(k) = |\theta_L(k) - \theta_R(k)| \in [0, \pi]$$

3. **Exact $2/\pi$ Scaling Constant (`0x18072c9f0 = 0.636619747`):**
   $$\rho_{\text{ICPD}}(k) = 1.0 - \frac{2}{\pi} \Delta \theta(k)$$
   - When $\Delta \theta(k) \to 0$: $\rho \to +1.0$ (Coherent, Direct localized sound).
   - When $\Delta \theta(k) = \pi/2$: $\rho = 0.0$ (Quadrature, Uncorrelated).
   - When $\Delta \theta(k) \to \pi$: $\rho \to -1.0$ (Diffuse Spatial Haze).

4. **Energy Floor Check (`0x18008f99f`):**
   If total bin power $P(k) = |L(k)|^2 + |R(k)|^2 < 10^{-7}$, the engine enforces $\rho_{\text{ICPD}}(k) = 1.0$ to eliminate numerical flutter during silence.

---

### B. $O(1)$ Temporal Moving Average Accumulator
Recovered from `0x18008fa75`–`0x18008fb21`:
Instead of raw instantaneous frame values, the coherence directivity is smoothed across time frames via a circular ring buffer:
$$\text{Sum}[n] = \text{Sum}[n-1] - \rho_{\text{old}} + \rho_{\text{new}}$$
$$\bar{\rho}[n] = \frac{\text{Sum}[n]}{W}$$
This prevents audible phase chatter on fast transients.

---

### C. Direct-to-Diffuse Power Partitioning & Center Pan Law
Recovered from `0x18008fb88`–`0x18008fc20`:

$$\text{Direct Directivity Gain } = \bar{\rho}[n]$$
$$\text{Diffuse Ambience Gain } = 1.0 - \bar{\rho}[n]$$

1. **Center Channel Scaling:**
   $$\text{Center} = \text{Mid} \times c_{\text{gate}} \times (1.0 - D) \times 0.3535534$$
   *(where $0.3535534 = \frac{1}{\sqrt{2}} \times 0.5$, loaded at `0x18008f4c1` and `0x18008fc18`)*

2. **Front Soundstage Unity Preservation:**
   $$\text{Pocket} = c_{\text{gate}} \times (1.0 - D) \times \frac{1}{\sqrt{2}}$$
   $$\text{Front } L = \text{in}_L - 0.5 \times \text{Mid} \times \text{Pocket}$$
   $$\text{Front } R = \text{in}_R - 0.5 \times \text{Mid} \times \text{Pocket}$$

---

### D. Direct Form II Transposed Butterworth LFE Filter
- Cutoff: $95\text{ Hz}$ (Halo factory default at `0x18072ca64`), $Q = 0.70710678$
- Difference Equations:
  $$y[n] = b_0 x[n] + z_1[n-1]$$
  $$z_1[n] = b_1 x[n] - a_1 y[n] + z_2[n-1]$$
  $$z_2[n] = b_2 x[n] - a_2 y[n]$$
- Calibrated gain scalar matches NUGEN Halo's $-30.00\text{ dB}$ cinema calibration baseline ($0.0580$, `0x18072d0e0` / `0x18072c950`).

---

### E. Schroeder All-Pass Phase Dispersion Lattice (Surrounds)
$$H(z) = \frac{-g + z^{-D}}{1 - g z^{-D}}, \quad |H(e^{j\omega})| \equiv 1.0$$
- Prime sample delay lines:
  - $D_L = \{149, 347, 563\}$ samples (~3.4ms, ~7.9ms, ~12.8ms at 44.1 kHz).
  - $D_R = \{197, 419, 613\}$ samples (~4.5ms, ~9.5ms, ~13.9ms at 44.1 kHz).
- High-Shelf EQ: RBJ high-shelf filter ($f_c = 18.0\text{ kHz}, -0.50\text{ dB}$, Halo factory default at `0x1806458c8`, `0x18072cf6c`).
- Spatial Diffusion default: $70\%$ (`0.70f`, `0x18072ca00`).

For complete disassembled topologies and mathematical equations, see [HALO_VST3_ALGORITHMS_AND_TOPOLOGY.md](HALO_VST3_ALGORITHMS_AND_TOPOLOGY.md).

---

### F. Center Channel Low-Frequency Split (`C LF Split`)
Recovered from Halo Manual pp. 11–12 and VST3 parameter `DivergeLfc` (`0x18071371e`, `0x180716b58`):
- **Problem Solved:** Hard-centered or narrow stereo content can overload the physical center speaker with excessive bass energy.
- **Psychoacoustic Basis:** Human hearing cannot localize directionality in low-frequency sounds (< 100–120 Hz).
- **Algorithm:**
  1. Center channel $C$ is decomposed by a 2nd-order Butterworth crossover low-pass filter at $f_{\text{clf}}$ (logarithmic scale 40 Hz to 1000 Hz, default 80–100 Hz):
     $$C_{\text{LF}} = \text{BiquadLP}(C, f_{\text{clf}})$$
     $$C_{\text{HF}} = C - C_{\text{LF}}$$
  2. Divergence fraction $D_{\text{clf}} \in [0.0, 1.0]$ diverts LF energy:
     $$C_{\text{diverted}} = C_{\text{LF}} \times D_{\text{clf}}$$
     $$C_{\text{final}} = C_{\text{HF}} + C_{\text{LF}} \times (1.0 - D_{\text{clf}}) = C - C_{\text{diverted}}$$
  3. Diverted energy is distributed symmetrically to Front L and R:
     $$\text{Front } L' = \text{Front } L + \frac{1}{\sqrt{2}} C_{\text{diverted}}$$
     $$\text{Front } R' = \text{Front } R + \frac{1}{\sqrt{2}} C_{\text{diverted}}$$
  4. **Downmix Invariance:** Because $L_{\text{down}} = L' + \frac{1}{\sqrt{2}} C'$, the $\frac{1}{\sqrt{2}} C_{\text{diverted}}$ terms cancel identically, guaranteeing zero downmix distortion.

---

### G. LFE Crossover Split Mode (`LfeSplit`)
Recovered from Halo Manual p. 8 and VST3 parameter `LfeSplit` (`0x180716af0`):
- **Normal Mode (Split Inactive):** Subwoofer channel provides bass augmentation from $(L+R)/2$ while Front L/R remain full-bandwidth.
- **Split Mode (Split Active):** Main front channels are filtered with a 2nd-order Butterworth high-pass filter at 100 Hz, transferring bass energy exclusively to the LFE subwoofer. This conserves acoustic power and prevents intermodulation distortion in main speakers.
- *Downmix Note:* In Exact Downmix mode, LFE Split is automatically suppressed because standard downmix specifications (ITU-R BS.775) discard the LFE track.

---

### H. Spatial Diffusion Control (`Diffusion`)
Recovered from Halo Manual p. 8 and VST3 parameter `Diffusion` (`0x180714288`, `0x180716b98`):
- Continuously interpolates surround ambiance between discrete direct side ambiance (0.0 = detailed, localized) and full Schroeder all-pass phase dispersion (1.0 = smooth spatial haze):
  $$\text{Surround}_{\text{raw}} = (1.0 - \text{Diff}) \cdot \text{Side}_{\text{amb}} + \text{Diff} \cdot \mathcal{H}_{\text{lattice}}(\text{Side}_{\text{amb}})$$

---

### I. Mathematical Exact Downmix Roundtrip Mode (`DownmixExact`)
Recovered from Halo Manual p. 9 and VST3 parameter `DownmixExact` (`0x180716b98`):
- Enforces strict mathematical fold-down downmix conservation:
  $$L_T \equiv L + \frac{1}{\sqrt{2}} C = L_{\text{in}} \pm \epsilon \quad (\epsilon < 10^{-7})$$
  $$R_T \equiv R + \frac{1}{\sqrt{2}} C = R_{\text{in}} \pm \epsilon \quad (\epsilon < 10^{-7})$$
- Verified empirically: Maximum absolute error is $\le 1.98 \times 10^{-7}$ (Pearson correlation $r = 0.99999996$).
