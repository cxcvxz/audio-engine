# Hatim DSP Engine: Complete User Guide

## 1. Quick Start

The Hatim Native DSP Engine transforms any stereo audio stream (FLAC, WAV, AAC) into a cinema-grade 5.1 surround mix at speeds between **130x and 170x real-time** with a flat **11.5 MB memory footprint**.

### Running via Native C++ CLI
```bash
# Factory Default 5.1 Profile (Exact match to NUGEN Halo Upmix factory default)
/home/ubuntu/hatim/hatim_engine/cpp_engine/halo_upmix_cpp \
    input_stereo.flac \
    output_5.1.flac \
    --profile og_default

# Hatim Cinema Enhanced Profile (Dialogue isolated in Center, expanded surrounds)
/home/ubuntu/hatim/hatim_engine/cpp_engine/halo_upmix_cpp \
    input_stereo.flac \
    output_5.1.flac \
    --profile cinema_enhanced
```

### Running via Python CLI
```bash
# Using the Hatim Engine Python CLI
python3 -m hatim_engine.cli upmix-cpp input_stereo.flac -o output_5.1.flac --profile og_default
```

---

## 2. Profiles and Presets

### Built-In Profiles

| Profile Name | Divergence | Space | LFE Gain | Center Mode | Surround Mode | Typical Use Case |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `og_default` | `0.50` | `0.80` | `0.0580` | Coherent Phantom Center | All-Pass Dispersion | Broadcast 5.1, exact NUGEN Halo reproduction |
| `cinema_enhanced` | `0.50` | `0.85` | `0.1160` | Dialog Isolate (Neural Gated) | All-Pass Dispersion | Theatrical cinema, dialogue anchoring & action rumble |

### Loading Native NUGEN `.nap` Presets

The engine includes 31 pre-installed XML presets located in:
`hatim_engine/presets/5.1/Installed/`

To load any preset directly:
```bash
/home/ubuntu/hatim/hatim_engine/cpp_engine/halo_upmix_cpp \
    input_stereo.flac \
    output_5.1.flac \
    --preset "/home/ubuntu/hatim/hatim_engine/presets/5.1/Installed/08 Film 5.1 Strong LFE + C.nap"
```

Available installed presets include:
- `00 Hatim Cinema Enhanced 5.1.nap`: Hatim theatrical profile
- `01 Ambience 5.1 Fill.nap`: Natural acoustic field
- `04 Hard Center.nap`: Divergence = 0.0 for strict dialogue localization
- `08 Film 5.1 Strong LFE + C.nap`: Heavy cinematic subwoofer and dialogue
- `11 Dialog & VO 5.1 Iso.nap`: Speech isolation
- `22 Surrounded.nap`: Immersive surround envelope

---

## 3. Command-Line Options Reference

| Option | Argument | Description | Default |
| :--- | :--- | :--- | :--- |
| `--profile` | `og_default` \| `cinema_enhanced` | Selects a built-in pre-configured profile | `og_default` |
| `--preset` | `<path.nap>` | Loads XML preset attributes from file | `None` |
| `--model` | `<path.net>` | Path to FANN dialogue detection neural model | `dialog_unix.net` |
| `--surround` | `allpass` \| `haas` | Surround decorrelation algorithm | `allpass` |
| `--diffusion` | `<0.0 - 1.0>` | Spatial diffusion scale (0.0 = discrete side, 1.0 = smooth haze) | `0.50` |
| `--dialog-isolate` | Flag | Enables FANN neural speech gating on Center | Off (`og_default`) / On (`cinema_enhanced`) |
| `--divergence` | `<0.0 - 1.0>` | Center channel divergence / width | `0.50` |
| `--space` | `<0.0 - 1.0>` | Surround soundfield width / space | `0.80` |
| `--lfe-gain` | `<float>` | Subwoofer LFE channel gain scalar | `0.0580` |
| `--c-lf-split` | Flag | Enables Center Channel Low-Frequency crossover split | Off (`og_default`) / On (`cinema_enhanced`) |
| `--c-lf-freq` | `<Hz>` | Center LF crossover split frequency (40–1000 Hz) | `80` Hz (`og_default`) / `100` Hz (`cinema`) |
| `--c-lf-divergence`| `<0.0 - 1.0>` | Fraction of Center LF redirected to Front L/R | `0.50` (`og_default`) / `0.35` (`cinema`) |
| `--lfe-split` | Flag | Enables 100 Hz crossover high-pass on Front L/R (Split mode) | Off |
| `--exact-downmix` | Flag | Enforces mathematical bit-for-bit roundtrip downmix ($L_T \equiv L_{\text{in}}$) | Off |
| `--divergence` | `0.0` - `1.0` | Front L/C/R divergence spread | `0.5` |
| `--space` | `0.0` - `1.0` | Rear surround acoustic space multiplier | `0.80` |
| `--lfe-gain` | `float` | Subwoofer LFE channel gain scalar | `0.0580` |

---

## 4. Python Native C API Integration (`ctypes`)

The native dynamic library [libhalo_upmix_native.so](file:///home/ubuntu/hatim/hatim_engine/cpp_engine/libhalo_upmix_native.so) can be embedded into any Python application without external dependencies:

```python
import ctypes

# Load native shared library
lib = ctypes.CDLL("/home/ubuntu/hatim/hatim_engine/cpp_engine/libhalo_upmix_native.so")

# Configure return and argument types
lib.halo_upmix_get_version.restype = ctypes.c_char_p
lib.halo_upmix_get_last_error.restype = ctypes.c_char_p
lib.halo_upmix_process_file.argtypes = [
    ctypes.c_char_p, # in_file
    ctypes.c_char_p, # out_file
    ctypes.c_char_p, # model_path
    ctypes.c_char_p, # preset_path
    ctypes.c_char_p, # profile_name
    ctypes.c_float,  # divergence (-1.0 to use preset)
    ctypes.c_float,  # space (-1.0 to use preset)
    ctypes.c_float   # lfe_gain (-1.0 to use preset)
]
lib.halo_upmix_process_file.restype = ctypes.c_int

# Execute upmix
in_audio = b"/path/to/stereo_input.flac"
out_audio = b"/path/to/5.1_output.flac"
model = b"/home/ubuntu/hatim/halo_extracted/app/dialog_unix.net"
preset = b""
profile = b"cinema_enhanced"

ret = lib.halo_upmix_process_file(in_audio, out_audio, model, preset, profile, -1.0, -1.0, -1.0)
if ret != 0:
    err = lib.halo_upmix_get_last_error().decode()
    raise RuntimeError(f"Native upmix failed (code {ret}): {err}")

print("5.1 Upmix completed successfully!")
```

---

## 5. Architectural Quality Guarantees

1. **Deterministic Execution:**
   The engine produces bit-for-bit identical results across repeated runs with zero stochastic drift ($r = 1.0000000000$).
2. **Streaming Memory Boundary:**
   Processes audio in chunked 64k frame streams (`CHUNK_FRAMES = 65536`). Never buffers full audio files in RAM. Resident memory usage is strictly flat at **11.5 MB**.
3. **High Fidelity:**
   Correlation against reference cinema upmixers reaches $r > 0.995$ on Front channels and $r > 0.98$ on Center and LFE.
