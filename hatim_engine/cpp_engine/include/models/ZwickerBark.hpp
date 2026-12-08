#pragma once

#include <vector>
#include <cmath>
#include <algorithm>
#include <fftw3.h>
#include <fann.h>

namespace HatimDSP {

inline float hz_to_bark(float f) noexcept {
    return 13.0f * std::atan(0.00076f * f) + 3.5f * std::atan(std::pow(f / 7500.0f, 2.0f));
}

inline float bark_to_hz(float b) noexcept {
    float low = 20.0f, high = 22000.0f;
    for (int iter = 0; iter < 24; ++iter) {
        float mid = (low + high) * 0.5f;
        if (hz_to_bark(mid) < b) low = mid;
        else high = mid;
    }
    return (low + high) * 0.5f;
}

class ZwickerFilterBank {
public:
    static constexpr int NUM_BANDS = 37;
    std::vector<std::vector<int>> band_bins;

    ZwickerFilterBank() : band_bins(NUM_BANDS) {}

    void init(int sample_rate, int n_fft) {
        for (int b = 0; b < NUM_BANDS; ++b) {
            band_bins[b].clear();
        }

        std::vector<float> band_edges(NUM_BANDS + 1);
        float b_min = hz_to_bark(80.0f);
        float b_max = hz_to_bark(std::min(16000.0f, (float)sample_rate / 2.0f - 100.0f));
        for (int b = 0; b <= NUM_BANDS; ++b) {
            float bk = b_min + (b_max - b_min) * (static_cast<float>(b) / NUM_BANDS);
            band_edges[b] = bark_to_hz(bk);
        }

        float freq_bin_hz = static_cast<float>(sample_rate) / n_fft;
        for (int b = 0; b < NUM_BANDS; ++b) {
            int k_start = std::max(0, static_cast<int>(band_edges[b] / freq_bin_hz));
            int k_end = std::min(n_fft / 2, static_cast<int>(band_edges[b + 1] / freq_bin_hz));
            for (int k = k_start; k <= k_end; ++k) {
                band_bins[b].push_back(k);
            }
        }
    }

    void extract_features(const fftwf_complex* fft_out_l,
                          const fftwf_complex* fft_out_r,
                          fann_type* features) const noexcept {
        for (int b = 0; b < NUM_BANDS; ++b) {
            float pow_l = 0.0f, pow_r = 0.0f, pow_mid = 0.0f;
            for (int k : band_bins[b]) {
                float rl = fft_out_l[k][0], il = fft_out_l[k][1];
                float rr = fft_out_r[k][0], ir = fft_out_r[k][1];
                float r_mid = (rl + rr) * 0.70710678f;
                float i_mid = (il + ir) * 0.70710678f;

                pow_l += rl * rl + il * il;
                pow_r += rr * rr + ir * ir;
                pow_mid += r_mid * r_mid + i_mid * i_mid;
            }
            float tot = pow_l + pow_r + 1e-9f;
            float feat = (pow_mid - (tot * 0.5f)) / (tot * 0.5f + 1e-9f);
            features[b] = std::clamp(feat, -1.0f, 1.0f);
        }
    }
};

} // namespace HatimDSP
