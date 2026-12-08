# Hatim DSP Engine: Modern MVVM Architecture Guide

## 1. Architectural Philosophy

The Hatim DSP Audio Engine has been refactored from a monolithic signal processor into a decoupled, modular **Model-View-ViewModel (MVVM)** architecture. 

In traditional digital signal processing (DSP) toolchains, algorithmic code, file I/O, parameter handling, and command-line presentation are frequently coupled together in large monolithic procedures. By contrast, the MVVM design pattern enforces a strict separation of concerns:
- **Models:** Own pure algorithmic computations, state-free filter math, and audio stream I/O.
- **ViewModels:** Maintain processing state, orchestrate multi-pass signal pipelines, enforce bounds, manage parameters, and expose observation streams (progress, metrics, errors).
- **Views:** Render presentation, handle CLI arguments, paint terminal progress bars, or expose clean C ABI dynamic library entry points.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                                 VIEW LAYER                                  │
│  ┌─────────────────────────────────────┐  ┌──────────────────────────────┐  │
│  │ CliView                             │  │ Native C ABI Shared Library  │  │
│  │ (ANSI Terminal, Metering, Progress) │  │ (libhalo_upmix_native.so)   │  │
│  └──────────────────┬──────────────────┘  └──────────────┬───────────────┘  │
└─────────────────────┼────────────────────────────────────┼──────────────────┘
                      │ Observes / Binds                   │ Invokes
                      ▼                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              VIEWMODEL LAYER                                │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ UpmixViewModel                                                        │  │
│  │ - Pipeline Orchestration (Pass 1 Analysis -> Pass 2 Synthesis)        │  │
│  │ - State Machine (Idle, Pass1, Smoothing, Pass2, Completed, Error)     │  │
│  │ - Progress & Error Callback Dispatch                                  │  │
│  │ - Peak dBFS & Speedup Ratio Aggregation                               │  │
│  └───────────────────────────────────┬───────────────────────────────────┘  │
└──────────────────────────────────────┼──────────────────────────────────────┘
                                       │ Calls
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                                 MODEL LAYER                                 │
│  ┌────────────────────────┐  ┌────────────────────────┐  ┌───────────────┐  │
│  │ PresetConfig           │  │ NapPresetParser        │  │ AudioStreamIO │  │
│  │ (Config properties)    │  │ (XML .nap deserializer)│  │ (AudioReader/ │  │
│  │                        │  │                        │  │  AudioWriter) │  │
│  └────────────────────────┘  └────────────────────────┘  └───────────────┘  │
│  ┌────────────────────────┐  ┌────────────────────────┐  ┌───────────────┐  │
│  │ BiquadFilter           │  │ AllPassLattice         │  │ ZwickerBark   │  │
│  │ (DF2T Butterworth/EQ)  │  │ (Schroeder Dispersion) │  │ (37-Band STFT)│  │
│  └────────────────────────┘  └────────────────────────┘  └───────────────┘  │
│  ┌────────────────────────┐  ┌───────────────────────────────────────────┐  │
│  │ NeuralDialogDetector   │  │ PhaseCoherenceEngine                      │  │
│  │ (FANN 2.1 + Ballistics)│  │ (Center Pocket, Decorrelation, Routing)   │  │
│  └────────────────────────┘  └───────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Directory Layout

The native engine is structured under [hatim_engine/cpp_engine/](file:///home/ubuntu/hatim/hatim_engine/cpp_engine/) as follows:

```
hatim_engine/cpp_engine/
├── include/
│   ├── models/
│   │   ├── PresetConfig.hpp         # Domain configuration parameters & profiles
│   │   ├── NapPresetParser.hpp      # Robust XML .nap preset parser
│   │   ├── AudioStreamIO.hpp        # libsndfile RAII streaming reader & writer
│   │   ├── BiquadFilter.hpp         # RBJ Direct Form II Transposed IIR filter
│   │   ├── AllPassLattice.hpp       # Schroeder all-pass phase dispersion network
│   │   ├── ZwickerBark.hpp          # 37-band Zwicker critical band filterbank
│   │   ├── NeuralDialogDetector.hpp # FANN 2.1 inference & ballistic smoothing
│   │   └── PhaseCoherenceEngine.hpp # 5.1 multichannel synthesis & peak tracking
│   ├── viewmodels/
│   │   └── UpmixViewModel.hpp       # Pipeline state machine & orchestration
│   └── views/
│       └── CliView.hpp              # ANSI terminal UI & progress rendering
├── src/
│   ├── main.cpp                     # CLI executable entry point
│   └── halo_native_api.cpp          # Shared library C ABI exports
└── Makefile                         # High-performance GCC compilation script
```

---

## 3. Detailed Component Breakdown

### A. Model Layer

1. **[PresetConfig.hpp](file:///home/ubuntu/hatim/hatim_engine/cpp_engine/include/models/PresetConfig.hpp)**
   - Houses the mathematical parameterization of the upmixer:
     - `divergence`: Front soundstage spread $[0.0, 1.0]$.
     - `space`: Rear diffuse ambience width $[0.0, 1.0]$.
     - `lfe_gain`: Subwoofer channel gain scalar (calibrated to $0.0580$).
     - `shelf_freq` & `shelf_gain`: High-shelf surround EQ filter parameters.
     - `dialog_isolate`: Coherent phantom center vs. speech isolation toggle.
     - `surround_mode`: All-pass phase dispersion vs. Haas psychoacoustic delay.
   - Built-in factory profile initializers: `apply_og_default()` and `apply_cinema_enhanced()`.

2. **[NapPresetParser.hpp](file:///home/ubuntu/hatim/hatim_engine/cpp_engine/include/models/NapPresetParser.hpp)**
   - Deserializes factory NUGEN `.nap` XML presets from disk.
   - Converts calibrated XML attribute ranges into native floating-point scalars:
     - `ShelfGain`: Maps raw $[0.0, 1.0]$ to $[-12\text{ dB}, +12\text{ dB}]$.
     - `ShelfFreq`: Maps $[0.0, 1.0]$ to $[1\text{ kHz}, 9\text{ kHz}]$.
     - `LfeGain`: Calibrated with scalar $0.2127$ to match Halo internal unity gain.

3. **[AudioStreamIO.hpp](file:///home/ubuntu/hatim/hatim_engine/cpp_engine/include/models/AudioStreamIO.hpp)**
   - Encapsulates `libsndfile` handles via RAII: `AudioReader` and `AudioWriter`.
   - Streaming architecture guarantees zero dynamic RAM allocation during I/O loops.
   - Enforces 24-bit PCM WAV or FLAC multi-channel format compliance.

4. **[BiquadFilter.hpp](file:///home/ubuntu/hatim/hatim_engine/cpp_engine/include/models/BiquadFilter.hpp)**
   - Implements Robert Bristow-Johnson Direct Form II Transposed (DF2T) biquad topology.
   - Provides Butterworth 2nd-order low-pass ($Q = 0.7071$) for LFE and High-Shelf filters for surrounds.
   - `inline` execution with zero state aliasing across Left and Right channels.

5. **[AllPassLattice.hpp](file:///home/ubuntu/hatim/hatim_engine/cpp_engine/include/models/AllPassLattice.hpp)**
   - Schroeder all-pass phase dispersion filter:
     $$H(z) = \frac{-g + z^{-D}}{1 - g z^{-D}}$$
   - Cascades 3 prime delay stages per surround channel to produce dense, diffuse ambience without comb filtering.

6. **[ZwickerBark.hpp](file:///home/ubuntu/hatim/hatim_engine/cpp_engine/include/models/ZwickerBark.hpp)**
   - Computes Zwicker auditory Bark transformations from 80 Hz to 16 kHz across 37 critical bands.
   - Extracts Mid-to-Total spectral energy flux for neural network evaluation.

7. **[NeuralDialogDetector.hpp](file:///home/ubuntu/hatim/hatim_engine/cpp_engine/include/models/NeuralDialogDetector.hpp)**
   - RAII wrapper for Fast Artificial Neural Network (FANN 2.1).
   - Evaluates frame dialogue probability and performs asymmetric ballistic envelope smoothing (attack time 10ms, release time 60ms).

8. **[PhaseCoherenceEngine.hpp](file:///home/ubuntu/hatim/hatim_engine/cpp_engine/include/models/PhaseCoherenceEngine.hpp)**
   - Implements the complete 5.1 multichannel synthesis kernel:
     - Center extraction with divergence pocket cancellation.
     - LFE filtering via DF2T Butterworth low-pass.
     - Surround spatial haze decorrelation.
     - Real-time per-channel peak meter calculation.

---

### B. ViewModel Layer

**[UpmixViewModel.hpp](file:///home/ubuntu/hatim/hatim_engine/cpp_engine/include/viewmodels/UpmixViewModel.hpp)**
- Acts as the central mediator between domain logic and views.
- **State Machine:**
  - `Idle`: Engine initialized, ready for input.
  - `Pass1_STFT_Neural`: Streaming 37-band STFT analysis and FANN forward evaluation.
  - `Smoothing_Ballistics`: In-cache envelope smoothing of frame dialogue weights.
  - `Pass2_Synthesis`: Multichannel synthesis and direct file streaming.
  - `Completed`: Output flushed, peak statistics computed.
  - `Error`: Catches file I/O or model exceptions and dispatches error callbacks.
- **Streaming Guarantees:**
  - Uses 64k frame streaming chunks (`CHUNK_FRAMES = 65536`).
  - Total resident RAM is capped at **11.5 MB** regardless of input audio duration (tested on 43-minute masters).

---

### C. View Layer

1. **[CliView.hpp](file:///home/ubuntu/hatim/hatim_engine/cpp_engine/include/views/CliView.hpp)**
   - Parses command-line flags (`--profile`, `--preset`, `--surround`, `--dialog-isolate`, etc.).
   - Renders ANSI terminal headers, dynamic percentage progress meters, and execution summaries.

2. **[halo_native_api.cpp](file:///home/ubuntu/hatim/hatim_engine/cpp_engine/src/halo_native_api.cpp)**
   - Exports pure C ABI functions for integration into external hosts (Python, Rust, Swift, DAWs):
     ```c
     const char* halo_upmix_get_version(); // returns "2.5.0-mvvm-advanced"
     const char* halo_upmix_get_last_error();
     int halo_upmix_process_file(const char* in_file,
                                 const char* out_file,
                                 const char* model_path,
                                 const char* preset_path,
                                 const char* profile_name,
                                 float divergence,
                                 float space,
                                 float lfe_gain);
     int halo_upmix_process_file_advanced(const char* in_file,
                                          const char* out_file,
                                          const char* model_path,
                                          const char* preset_path,
                                          const char* profile_name,
                                          float divergence,
                                          float space,
                                          float lfe_gain,
                                          float diffusion,
                                          int c_lf_split,
                                          float c_lf_freq,
                                          float c_lf_divergence,
                                          int lfe_split,
                                          int exact_downmix);
     ```

---

## 4. Build Instructions

The engine is built with standard `g++` (C++17) and link-time optimizations:

```bash
cd /home/ubuntu/hatim/hatim_engine/cpp_engine
make clean
make -j$(nproc)
```

Outputs:
- **`halo_upmix_cpp`**: Standalone command-line executable.
- **`libhalo_upmix_native.so`**: High-performance dynamic shared object.
