#pragma once

#include <vector>
#include <algorithm>
#include <cstddef>

namespace HatimDSP {

// All-Pass Phase Dispersion Lattice Filter (Halo Spatial Haze / Schroeder Lattice)
// H(z) = (-g + z^-D) / (1 - g * z^-D)
// Completely flat magnitude response |H(w)| == 1.0 (Zero Comb Filtering)
class AllPassFilter {
public:
    std::vector<float> buffer;
    size_t index = 0;
    float g = 0.6f;
    size_t delay = 1;

    void init(size_t delay_samples, float feedback_gain = 0.6f) {
        delay = std::max<size_t>(delay_samples, 1);
        g = feedback_gain;
        buffer.assign(delay, 0.0f);
        index = 0;
    }

    void reset() {
        std::fill(buffer.begin(), buffer.end(), 0.0f);
        index = 0;
    }

    inline float process(float in) noexcept {
        float buf_out = buffer[index];
        float v = in + g * buf_out;
        float out = -g * v + buf_out;
        buffer[index] = v;
        index = (index + 1) % delay;
        return out;
    }
};

class SurroundDispersionNetwork {
public:
    AllPassFilter ap_l1, ap_l2, ap_l3;
    AllPassFilter ap_r1, ap_r2, ap_r3;

    void init(int sample_rate) {
        // Prime delay lengths mapped to sample rate
        size_t d_l1 = static_cast<size_t>(0.00338f * sample_rate); // ~3.38 ms (149 samples @ 44.1k)
        size_t d_l2 = static_cast<size_t>(0.00787f * sample_rate); // ~7.87 ms (347 samples)
        size_t d_l3 = static_cast<size_t>(0.01277f * sample_rate); // ~12.77 ms (563 samples)

        size_t d_r1 = static_cast<size_t>(0.00447f * sample_rate); // ~4.47 ms (197 samples)
        size_t d_r2 = static_cast<size_t>(0.00950f * sample_rate); // ~9.50 ms (419 samples)
        size_t d_r3 = static_cast<size_t>(0.01390f * sample_rate); // ~13.90 ms (613 samples)

        ap_l1.init(d_l1, 0.60f);
        ap_l2.init(d_l2, 0.50f);
        ap_l3.init(d_l3, 0.40f);

        ap_r1.init(d_r1, 0.60f);
        ap_r2.init(d_r2, 0.50f);
        ap_r3.init(d_r3, 0.40f);
    }

    void reset() {
        ap_l1.reset();
        ap_l2.reset();
        ap_l3.reset();
        ap_r1.reset();
        ap_r2.reset();
        ap_r3.reset();
    }

    inline float process_l(float in) noexcept {
        return ap_l3.process(ap_l2.process(ap_l1.process(in)));
    }

    inline float process_r(float in) noexcept {
        return ap_r3.process(ap_r2.process(ap_r1.process(in)));
    }
};

} // namespace HatimDSP
