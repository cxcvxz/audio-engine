#pragma once

#include <vector>
#include <string>
#include <cmath>
#include <algorithm>
#include <fann.h>

namespace HatimDSP {

class NeuralDialogDetector {
private:
    struct fann* ann_ = nullptr;

public:
    NeuralDialogDetector() = default;

    ~NeuralDialogDetector() {
        unload();
    }

    NeuralDialogDetector(const NeuralDialogDetector&) = delete;
    NeuralDialogDetector& operator=(const NeuralDialogDetector&) = delete;

    NeuralDialogDetector(NeuralDialogDetector&& other) noexcept : ann_(other.ann_) {
        other.ann_ = nullptr;
    }

    NeuralDialogDetector& operator=(NeuralDialogDetector&& other) noexcept {
        if (this != &other) {
            unload();
            ann_ = other.ann_;
            other.ann_ = nullptr;
        }
        return *this;
    }

    bool load_model(const std::string& model_path) {
        unload();
        ann_ = fann_create_from_file(model_path.c_str());
        return (ann_ != nullptr);
    }

    void unload() {
        if (ann_) {
            fann_destroy(ann_);
            ann_ = nullptr;
        }
    }

    bool is_loaded() const noexcept {
        return ann_ != nullptr;
    }

    float predict(fann_type* features) const noexcept {
        if (!ann_) return 0.0f;
        fann_type* out = fann_run(ann_, features);
        return out ? out[0] : 0.0f;
    }

    static void apply_ballistics(std::vector<float>& frames,
                                 int sample_rate,
                                 int hop_size,
                                 float attack_sec = 0.010f,
                                 float release_sec = 0.060f) {
        if (frames.empty()) return;
        float frames_per_sec = static_cast<float>(sample_rate) / hop_size;
        float attack_coeff = std::exp(-1.0f / (attack_sec * frames_per_sec));
        float release_coeff = std::exp(-1.0f / (release_sec * frames_per_sec));

        float current_env = 0.0f;
        for (float& target : frames) {
            if (target > current_env) {
                current_env = target + attack_coeff * (current_env - target);
            } else {
                current_env = target + release_coeff * (current_env - target);
            }
            target = std::clamp(current_env, 0.0f, 1.0f);
        }
    }
};

} // namespace HatimDSP
