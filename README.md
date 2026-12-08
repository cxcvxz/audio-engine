# Hatim Television Series Audio Restoration & Forensic Suite

A modular, production-ready audio forensic and restoration architecture designed for vintage television soundtracks. 
Engineered for both **sample-accurate local CPU processing** and **GPU-accelerated cloud batch processing** (Google Colab / NVIDIA CUDA).

---

## 1. Project Directory Architecture

```
/home/ubuntu/hatim/
├── episodes/
│   └── ep01/
│       ├── raw/                 # Original untouched source: 'Hatim EP 01.aac'
│       ├── forensic_audit/      # Complete forensic investigation, timeline.csv, plots, manifest
│       ├── masters/             # Final Master: Restored MP3 (320k) and Lossless FLAC
│       ├── stems/               # Multitrack Stems: Dialogue (Mono), BGM (Stereo), BGM (Dry Mono)
│       └── scripts/             # Exact standalone scripts used for Episode 01 restoration
│
├── hatim_engine/                # MODERN MODULAR REUSABLE SUITE (Clean Layered Architecture)
│   ├── cli.py                   # Unified CLI tool entrypoint (`hatim-cli`)
│   ├── models/                  # Data structures (AudioChunk, TimelineState, ForensicMetrics)
│   ├── dsp/                     # Core DSP filters (Linkwitz-Riley crossovers, expander, spatializer)
│   ├── services/                # Services: AnalyzerService, RestorationService, ExporterService
│   └── colab/                   # Google Colab GPU scripts (Silero VAD, Demucs neural stems)
│
├── hatim-cli                    # Executable CLI shortcut in workspace root
└── legacy_archive/              # Previous exploratory research scripts preserved for reference
```

---

## 2. Using the Modern CLI (`hatim-cli`)

You can analyze, restore, or export stems for any episode in the series with a single command:

### 1. Forensic Acoustic Analysis
```bash
./hatim-cli analyze "/path/to/Hatim EP 02.aac" -o "./episodes/ep02/audit"
```
*Generates sample-accurate `timeline.csv` (1s sliding frames) and a complete JSON forensic report.*

### 2. Generate Master Files (MP3 + FLAC)
```bash
./hatim-cli restore "/path/to/Hatim EP 02.aac" -o "./episodes/ep02/masters"
```
*Outputs broadcast-calibrated (-24.0 LUFS) Master MP3 (320 kbps) and Master Lossless FLAC.*

### 3. Generate Multitrack Stems
```bash
./hatim-cli stems "/path/to/Hatim EP 02.aac" -o "./episodes/ep02/stems"
```
*Outputs:*
1. `_Stem_Dialogue.flac` (Clean isolated mono dialogue, gated, dropout-patched).
2. `_Stem_BGM_Effects.flac` (Spatialized stereo music & foley bed).
3. `_Stem_BGM_Dry_Mono.flac` (Pure dry mono music bed optimized for Nuendo upmixers like Anymix Pro / Halo Upmix).

### 4. All-in-One Execution (Analyze + Restore + Stems)
```bash
./hatim-cli process "/path/to/Hatim EP 02.aac" -o "./episodes/ep02"
```

### 5. Batch Process Entire Folder of Episodes
```bash
./hatim-cli batch "/path/to/all_episodes/" -o "./restored_series/"
```

---

## 3. Google Colab GPU Batch Processing

For processing all 47 episodes with neural models (Silero VAD + HTDemucs v4):
- Refer to [hatim_engine/colab/README_COLAB.md](file:///home/ubuntu/hatim/hatim_engine/colab/README_COLAB.md).
- Ready-to-run runner: [hatim_engine/colab/colab_runner.py](file:///home/ubuntu/hatim/hatim_engine/colab/colab_runner.py).

---

## 4. Episode 01 Restored Deliverables Catalog

- **Master MP3 (320k, -24 LUFS):** [Hatim_EP01_Restored_Master.mp3](file:///home/ubuntu/hatim/episodes/ep01/masters/Hatim_EP01_Restored_Master.mp3)
- **Master FLAC (Lossless Stereo):** [Hatim_EP01_Restored_Master.flac](file:///home/ubuntu/hatim/episodes/ep01/masters/Hatim_EP01_Restored_Master.flac)
- **Dialogue Stem (Mono):** [Hatim_EP01_Stem_Dialogue.flac](file:///home/ubuntu/hatim/episodes/ep01/stems/Hatim_EP01_Stem_Dialogue.flac)
- **BGM Stereo Stem (Spatialized):** [Hatim_EP01_Stem_BGM_Effects.flac](file:///home/ubuntu/hatim/episodes/ep01/stems/Hatim_EP01_Stem_BGM_Effects.flac)
- **BGM Dry Mono Stem (For Nuendo Upmixers):** [Hatim_EP01_Stem_BGM_Dry_Mono.flac](file:///home/ubuntu/hatim/episodes/ep01/stems/Hatim_EP01_Stem_BGM_Dry_Mono.flac)
- **Forensic Audit & Reports:** [episodes/ep01/forensic_audit/5z/](file:///home/ubuntu/hatim/episodes/ep01/forensic_audit/5z/)

---

## 5. Engineering Nuances, Exceptions & Filtering Guidelines

For an exhaustive guide on critical filtering decisions, frequency crossovers, noise gating pitfalls, and how to inspect future episodes for channel migration anomalies:
- **Read the complete reference manual:** [hatim_engine/docs/NUANCES_AND_EXCEPTIONS.md](file:///home/ubuntu/hatim/hatim_engine/docs/NUANCES_AND_EXCEPTIONS.md)
