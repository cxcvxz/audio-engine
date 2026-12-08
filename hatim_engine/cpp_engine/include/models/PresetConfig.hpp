#pragma once

#include <string>

namespace HatimDSP {

enum class SurroundMode {
    AllPassDispersion = 0, // NUGEN Halo factory default all-pass phase dispersion
    HaasDelay = 1          // Haas psychoacoustic delay
};

struct PresetConfig {
    std::string name = "OG Factory Default (Profile 1)";
    float divergence = 0.5f;
    float space = 0.80f;
    float lfe_gain = 0.058f; // Calibrated to Halo's 0.2727 factory default (-30.00 dB)
    float lfe_freq = 95.0f;  // Halo factory default LFE cutoff (95 Hz)
    float shelf_freq = 18000.0f; // Halo factory default rear shelf (18.0 kHz)
    float shelf_gain = -0.50f;   // Halo factory default rear shelf gain (-0.50 dB)
    bool shelf_enable = true;
    bool dialog_isolate = false; // Halo factory default: coherent phantom center
    SurroundMode surround_mode = SurroundMode::AllPassDispersion;

    // Advanced Halo Features
    float diffusion = 0.70f;         // Spatial haze / diffusion (Halo factory default: 70%)
    bool c_lf_split = false;         // Center Channel Low Frequency Split toggle
    float c_lf_freq = 80.0f;         // Center LF Crossover Frequency (Hz, 40-1000)
    float c_lf_divergence = 0.5f;    // Center LF Divergence to L/R (0.0 to 1.0)
    bool lfe_split = false;          // LFE Split mode (crossover highpass on front main channels)
    bool exact_downmix = true;       // Exact Downmix mode (Halo factory default: engaged)

    void apply_og_default() {
        name = "OG Factory Default (Profile 1)";
        divergence = 0.5f;
        space = 0.80f;
        lfe_gain = 0.058f;
        lfe_freq = 95.0f;
        shelf_freq = 18000.0f;
        shelf_gain = -0.50f;
        shelf_enable = true;
        dialog_isolate = false;
        surround_mode = SurroundMode::AllPassDispersion;
        diffusion = 0.70f;
        c_lf_split = false;
        c_lf_freq = 80.0f;
        c_lf_divergence = 0.5f;
        lfe_split = false;
        exact_downmix = true;
    }

    void apply_cinema_enhanced() {
        name = "Hatim Cinema Enhanced (Profile 2)";
        divergence = 0.5f;
        space = 0.85f;
        lfe_gain = 0.116f;
        shelf_freq = 7500.0f;
        shelf_gain = -6.0f;
        shelf_enable = true;
        dialog_isolate = true;
        surround_mode = SurroundMode::AllPassDispersion;
        diffusion = 0.65f;
        c_lf_split = true;
        c_lf_freq = 100.0f;
        c_lf_divergence = 0.35f;
        lfe_split = false;
        exact_downmix = false;
    }
};

} // namespace HatimDSP
