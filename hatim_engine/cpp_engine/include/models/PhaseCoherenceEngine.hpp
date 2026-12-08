#pragma once

#include "PresetConfig.hpp"
#include "BiquadFilter.hpp"
#include "AllPassLattice.hpp"
#include <vector>
#include <cmath>
#include <algorithm>

namespace HatimDSP {

struct ChannelPeaks {
    float left = 0.0f;
    float right = 0.0f;
    float center = 0.0f;
    float lfe = 0.0f;
    float surround_left = 0.0f;
    float surround_right = 0.0f;
    float max_peak = 0.0f;

    void update(float l, float r, float c, float lfe_val, float ls, float rs) noexcept {
        left = std::max(left, std::abs(l));
        right = std::max(right, std::abs(r));
        center = std::max(center, std::abs(c));
        lfe = std::max(lfe, std::abs(lfe_val));
        surround_left = std::max(surround_left, std::abs(ls));
        surround_right = std::max(surround_right, std::abs(rs));
        max_peak = std::max({max_peak, left, right, center, lfe, surround_left, surround_right});
    }

    static float to_dbfs(float linear) noexcept {
        return 20.0f * std::log10(std::max(linear, 1e-6f));
    }
};

class PhaseCoherenceEngine {
private:
    BiquadFilter lfe_filter_;
    BiquadFilter lfe_hp_l_;
    BiquadFilter lfe_hp_r_;
    BiquadFilter c_lf_filter_;
    BiquadFilter rear_shelf_;
    SurroundDispersionNetwork disp_net_;

    // Haas delay buffers
    std::vector<float> delay_buf_l_;
    std::vector<float> delay_buf_r_;
    int delay_ls_ = 0;
    int delay_rs_ = 0;
    int del_idx_l_ = 0;
    int del_idx_r_ = 0;

    ChannelPeaks peaks_{};

public:
    void init(int sample_rate, const PresetConfig& cfg) {
        // Direct Form II Transposed Butterworth Low-Pass (Halo default: 95 Hz, Q = 0.7071)
        lfe_filter_.reset();
        lfe_filter_.setLowPass(cfg.lfe_freq, static_cast<float>(sample_rate), 0.70710678f);

        // LFE Split Crossover High-Pass filters (matches LFE cutoff)
        lfe_hp_l_.reset();
        lfe_hp_l_.setHighPass(cfg.lfe_freq, static_cast<float>(sample_rate), 0.70710678f);
        lfe_hp_r_.reset();
        lfe_hp_r_.setHighPass(cfg.lfe_freq, static_cast<float>(sample_rate), 0.70710678f);

        // Center Low Frequency Split Crossover Low-Pass
        c_lf_filter_.reset();
        c_lf_filter_.setLowPass(cfg.c_lf_freq, static_cast<float>(sample_rate), 0.70710678f);

        // Rear High Shelf EQ
        rear_shelf_.reset();
        rear_shelf_.setHighShelf(cfg.shelf_freq, static_cast<float>(sample_rate), cfg.shelf_gain);

        // Schroeder All-Pass Dispersion Lattice
        disp_net_.init(sample_rate);

        // Haas Psychoacoustic delay buffers
        delay_ls_ = static_cast<int>(0.015f * sample_rate); // 15 ms
        delay_rs_ = static_cast<int>(0.018f * sample_rate); // 18 ms
        delay_buf_l_.assign(delay_ls_ + 1, 0.0f);
        delay_buf_r_.assign(delay_rs_ + 1, 0.0f);
        del_idx_l_ = 0;
        del_idx_r_ = 0;

        peaks_ = ChannelPeaks{};
    }

    inline void process_sample(float in_l, float in_r, float speech_weight,
                               const PresetConfig& cfg,
                               float& out_l, float& out_r, float& out_c,
                               float& out_lfe, float& out_ls, float& out_rs) noexcept {
        constexpr float INV_SQRT2 = 0.70710678f;
        float mid = (in_l + in_r) * INV_SQRT2;
        float side = (in_l - in_r) * INV_SQRT2;

        // Exact Halo Reverse-Engineered DSP Formulae:
        // 1. Center Channel extraction with exact 0.35355 scalar (INV_SQRT2 * 0.5)
        float c_gate = cfg.dialog_isolate ? speech_weight : 1.0f;
        out_c = mid * c_gate * (1.0f - cfg.divergence) * 0.3535534f;

        // 2. Front L / R Soundstage with Divergence Pocket
        if (cfg.exact_downmix) {
            // In Exact Downmix mode, pocket precisely balances center downmix coefficient (INV_SQRT2)
            float pocket = out_c * INV_SQRT2;
            out_l = in_l - pocket;
            out_r = in_r - pocket;
        } else {
            // Standard Halo soundstage: unity front preservation with direct sound pocket
            float pocket = 0.5f * mid * c_gate * (1.0f - cfg.divergence) * INV_SQRT2;
            out_l = in_l - pocket;
            out_r = in_r - pocket;
        }

        // 3. Center Low Frequency Split (C LF Split)
        if (cfg.c_lf_split) {
            float c_lf = c_lf_filter_.process_l(out_c);
            float c_hf = out_c - c_lf;
            float c_diverted = c_lf * cfg.c_lf_divergence;
            out_c = c_hf + c_lf * (1.0f - cfg.c_lf_divergence);

            // Psychoacoustic LF redistribution to Front L/R preserving exact downmix
            out_l += c_diverted * INV_SQRT2;
            out_r += c_diverted * INV_SQRT2;
        }

        // 4. LFE Subwoofer (Direct Form II Transposed Butterworth, calibrated)
        out_lfe = lfe_filter_.process_l((in_l + in_r) * 0.5f) * cfg.lfe_gain;

        // LFE Split mode (bypassed if Exact Downmix is active)
        if (cfg.lfe_split && !cfg.exact_downmix) {
            out_l = lfe_hp_l_.process_l(out_l);
            out_r = lfe_hp_r_.process_r(out_r);
        }

        // 5. Surround Ambience synthesis with Diffusion modulation
        float side_amb = side * (1.0f - speech_weight * 0.5f);
        float raw_ls = 0.0f;
        float raw_rs = 0.0f;

        if (cfg.surround_mode == SurroundMode::AllPassDispersion) {
            float disp_l = disp_net_.process_l(side_amb);
            float disp_r = disp_net_.process_r(side_amb);

            // Diffusion blend: 0.0 = detailed direct side, 1.0 = smooth dispersed lattice
            raw_ls = (1.0f - cfg.diffusion) * side_amb + cfg.diffusion * disp_l;
            raw_rs = (1.0f - cfg.diffusion) * side_amb + cfg.diffusion * disp_r;
        } else {
            float side_ls_del = delay_buf_l_[del_idx_l_];
            delay_buf_l_[del_idx_l_] = side_amb;
            del_idx_l_ = (del_idx_l_ + 1) % (delay_ls_ + 1);

            float side_rs_del = delay_buf_r_[del_idx_r_];
            delay_buf_r_[del_idx_r_] = side_amb;
            del_idx_r_ = (del_idx_r_ + 1) % (delay_rs_ + 1);

            raw_ls = (1.0f - cfg.diffusion) * side_amb + cfg.diffusion * side_ls_del;
            raw_rs = (1.0f - cfg.diffusion) * side_amb + cfg.diffusion * side_rs_del;
        }

        if (cfg.shelf_enable) {
            out_ls = rear_shelf_.process_l(raw_ls) * 0.3188f * cfg.space;
            out_rs = rear_shelf_.process_r(raw_rs) * 0.3188f * cfg.space;
        } else {
            out_ls = raw_ls * 0.3188f * cfg.space;
            out_rs = raw_rs * 0.3188f * cfg.space;
        }

        peaks_.update(out_l, out_r, out_c, out_lfe, out_ls, out_rs);
    }

    const ChannelPeaks& get_peaks() const noexcept {
        return peaks_;
    }
};

} // namespace HatimDSP
