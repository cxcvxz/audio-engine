#pragma once

#include "PresetConfig.hpp"
#include <string>
#include <fstream>
#include <sstream>
#include <cmath>

namespace HatimDSP {

class NapPresetParser {
public:
    static bool parse(const std::string& path, PresetConfig& cfg) {
        std::ifstream file(path);
        if (!file.is_open()) {
            return false;
        }

        std::string content((std::istreambuf_iterator<char>(file)), std::istreambuf_iterator<char>());
        if (content.empty()) {
            return false;
        }

        auto get_attr = [&](const std::string& key, float default_val) -> float {
            std::string pattern = key + "=\"";
            size_t pos = content.find(pattern);
            if (pos == std::string::npos) return default_val;
            pos += pattern.length();
            size_t end_pos = content.find("\"", pos);
            if (end_pos == std::string::npos) return default_val;
            try {
                return std::stof(content.substr(pos, end_pos - pos));
            } catch (...) {
                return default_val;
            }
        };

        cfg.divergence = get_attr("Divergence", cfg.divergence);
        cfg.space = get_attr("UpmixPsdWidth", cfg.space);

        // Halo LfeGain calibration: raw 0.2727 maps to 0.0580 scalar (-30.00 dB)
        float raw_lfe = get_attr("LfeGain", 0.2727f);
        cfg.lfe_gain = raw_lfe * 0.2127f;

        // Halo LfeFreq mapping: 20 Hz to 120 Hz linear (raw 0.75 -> 95 Hz)
        float raw_lfe_freq = get_attr("LfeFreq", 0.75f);
        cfg.lfe_freq = 20.0f + raw_lfe_freq * 100.0f;

        float d_iso = get_attr("DialogIsolate", 0.0f);
        cfg.dialog_isolate = (d_iso > 0.5f);

        float s_en = get_attr("ShelfEnable", 1.0f);
        cfg.shelf_enable = (s_en > 0.5f);

        // Halo ShelfGain mapping: -10 dB to +10 dB (raw 0.475 -> -0.50 dB)
        float raw_shelf_gain = get_attr("ShelfGain", 0.475f);
        cfg.shelf_gain = (raw_shelf_gain - 0.5f) * 20.0f;

        // Halo ShelfFreq mapping: 1000 Hz to 22000 Hz log (raw 0.93508 -> 18000 Hz)
        float raw_shelf_freq = get_attr("ShelfFreq", 0.93508f);
        cfg.shelf_freq = 1000.0f * std::pow(22.0f, raw_shelf_freq);

        // Advanced Halo parameters
        cfg.diffusion = get_attr("Diffusion", cfg.diffusion);
        cfg.c_lf_split = (get_attr("DivergeLfcEnable", cfg.c_lf_split ? 1.0f : 0.0f) > 0.5f);
        cfg.c_lf_divergence = get_attr("DivergeLfcAmount", cfg.c_lf_divergence);

        float raw_clf_freq = get_attr("DivergeLfcFreq", -1.0f);
        if (raw_clf_freq >= 0.0f) {
            // Logarithmic mapping: 40 Hz to 1000 Hz
            cfg.c_lf_freq = 40.0f * std::pow(10.0f, raw_clf_freq * 1.39794000867f);
        }

        cfg.lfe_split = (get_attr("LfeSplit", cfg.lfe_split ? 1.0f : 0.0f) > 0.5f);
        cfg.exact_downmix = (get_attr("DownmixExact", cfg.exact_downmix ? 1.0f : 0.0f) > 0.5f);
        if (cfg.exact_downmix) {
            cfg.lfe_split = false; // Disallowed by Exact Downmix in Halo
        }

        cfg.name = path;
        return true;
    }
};

} // namespace HatimDSP
