#pragma once

#include <cmath>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

namespace HatimDSP {

// Robert Bristow-Johnson Audio EQ Cookbook Biquad Filter (Direct Form Transposed II)
class BiquadFilter {
public:
    float b0 = 1.0f, b1 = 0.0f, b2 = 0.0f;
    float a1 = 0.0f, a2 = 0.0f;
    float z1_l = 0.0f, z2_l = 0.0f;
    float z1_r = 0.0f, z2_r = 0.0f;

    void reset() {
        z1_l = z2_l = 0.0f;
        z1_r = z2_r = 0.0f;
    }

    void setLowPass(float cutoff_hz, float sample_rate, float q = 0.70710678f) {
        float omega = 2.0f * (float)M_PI * cutoff_hz / sample_rate;
        float sn = std::sin(omega);
        float cs = std::cos(omega);
        float alpha = sn / (2.0f * q);

        float a0 = 1.0f + alpha;
        b0 = ((1.0f - cs) / 2.0f) / a0;
        b1 = (1.0f - cs) / a0;
        b2 = ((1.0f - cs) / 2.0f) / a0;
        a1 = (-2.0f * cs) / a0;
        a2 = (1.0f - alpha) / a0;
    }

    void setHighPass(float cutoff_hz, float sample_rate, float q = 0.70710678f) {
        float omega = 2.0f * (float)M_PI * cutoff_hz / sample_rate;
        float sn = std::sin(omega);
        float cs = std::cos(omega);
        float alpha = sn / (2.0f * q);

        float a0 = 1.0f + alpha;
        b0 = ((1.0f + cs) / 2.0f) / a0;
        b1 = (-(1.0f + cs)) / a0;
        b2 = ((1.0f + cs) / 2.0f) / a0;
        a1 = (-2.0f * cs) / a0;
        a2 = (1.0f - alpha) / a0;
    }

    void setHighShelf(float cutoff_hz, float sample_rate, float gain_db, float q = 0.70710678f) {
        float A = std::pow(10.0f, gain_db / 40.0f);
        float omega = 2.0f * (float)M_PI * cutoff_hz / sample_rate;
        float sn = std::sin(omega);
        float cs = std::cos(omega);
        float alpha = sn / (2.0f * q);
        float beta = 2.0f * std::sqrt(A) * alpha;

        float a0 = (A + 1.0f) - (A - 1.0f) * cs + beta;
        b0 = (A * ((A + 1.0f) + (A - 1.0f) * cs + beta)) / a0;
        b1 = (-2.0f * A * ((A - 1.0f) + (A + 1.0f) * cs)) / a0;
        b2 = (A * ((A + 1.0f) + (A - 1.0f) * cs - beta)) / a0;
        a1 = (2.0f * ((A - 1.0f) - (A + 1.0f) * cs)) / a0;
        a2 = ((A + 1.0f) - (A - 1.0f) * cs - beta) / a0;
    }

    inline float process_l(float in) noexcept {
        float out = b0 * in + z1_l;
        z1_l = b1 * in - a1 * out + z2_l;
        z2_l = b2 * in - a2 * out;
        return out;
    }

    inline float process_r(float in) noexcept {
        float out = b0 * in + z1_r;
        z1_r = b1 * in - a1 * out + z2_r;
        z2_r = b2 * in - a2 * out;
        return out;
    }
};

} // namespace HatimDSP
