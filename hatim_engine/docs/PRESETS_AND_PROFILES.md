# Preset & Profile Specification

## 1. Overview
The Hatim DSP Engine supports NUGEN Audio's native `.nap` XML preset format. Any factory or user-defined preset file can be passed directly to the engine without pre-conversion.

Preset location:
`hatim_engine/presets/5.1/Installed/`

---

## 2. Key Built-in Profiles

### A. `og_default` (NUGEN Halo Factory Default)
Matches the out-of-the-box startup state of NUGEN Halo Upmix:
* **Divergence:** `0.50` (50% Center, 50% Front L/R phantom)
* **Dialog Isolate:** `0` (Off: coherent phantom center routed to C)
* **Surround Mode:** `allpass` (All-Pass Phase Dispersion Lattice)
* **Surround Width:** `0.80`
* **LFE Subwoofer:** `100 Hz DF2T Butterworth`, Gain scalar = `0.058` (-24.7 dB standard calibration)
* **Rear Shelf EQ:** Enabled (`7500 Hz`, `-6.0 dB`)

### B. `cinema_enhanced` (Hatim Theatrical Master Profile)
Optimized for high-dynamic-range cinema audio, punchy combat, and isolated dialogue:
* **Divergence:** `0.50`
* **Dialog Isolate:** `1` (Active neural speech isolation on Center)
* **Surround Mode:** `allpass`
* **Surround Width:** `0.85`
* **LFE Subwoofer:** `100 Hz DF2T Butterworth`, Gain scalar = `0.116` (+6 dB theatrical bass punch)
* **Rear Shelf EQ:** Enabled (`7500 Hz`, `-6.0 dB`)

---

## 3. Notable Factory `.nap` Presets

| File Name | Purpose | Divergence | LFE Gain | Dialog Isolate | Surround Width |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `01 Ambience 5.1 Fill.nap` | General purpose natural wrap | `0.635` | `0.2727` | `0` | `0.80` |
| `08 Film 5.1 Strong LFE + C.nap` | Theatrical film mix (hard Center & boosted sub) | `0.000` | `0.5455` | `0` | `0.80` |
| `11 Dialog &2F VO 5.1 Iso.nap` | Strict speech extraction to Center | `0.500` | `0.2727` | `1` | `0.80` |
| `04 Hard Center.nap` | Complete dialogue anchoring | `0.000` | `0.2727` | `0` | `0.80` |
| `25 Film Score1 5.1.nap` | Orchestral score expansion | `0.400` | `0.2727` | `0` | `0.90` |

---

## 4. XML Structure & Attribute Mapping

Sample XML preset (`08 Film 5.1 Strong LFE + C.nap`):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<NUGENAudioPreset RegistryPath="HaloUpmix_1" Version="1.0.0.0">
  <Parameters Routing="1" AudioThru="1" DialogIsolate="0" 
              Divergence="0" UpmixPsdWidth="0.80"
              Lfe="1" LfeFreq="0.75" LfeGain="0.545454562"
              ShelfEnable="0" ShelfFreq="0.8155" ShelfGain="0.475"/>
</NUGENAudioPreset>
```

### Parser Mapping Rules:
1. `Divergence`: Read as float $[0.0, 1.0]$.
2. `UpmixPsdWidth` or `Diffusion`: Mapped to `space` scalar $[0.0, 1.0]$.
3. `LfeGain`: Scaled by internal calibration factor $0.2127$ (maps $0.2727 \to 0.0580$, $0.5455 \to 0.1160$).
4. `DialogIsolate`: Boolean flag ($>0.5 \to \text{true}$).
5. `ShelfEnable`: Boolean flag ($>0.5 \to \text{true}$).
6. `ShelfFreq`: Mapped via $1000 + f_{\text{raw}} \times 8000\text{ Hz}$.
7. `ShelfGain`: Mapped via $(g_{\text{raw}} - 0.5) \times 24.0\text{ dB}$.
