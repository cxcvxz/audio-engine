#pragma once

#include "../models/PresetConfig.hpp"
#include "../models/NapPresetParser.hpp"
#include "../models/ZwickerBark.hpp"
#include "../models/NeuralDialogDetector.hpp"
#include "../models/PhaseCoherenceEngine.hpp"
#include "../models/AudioStreamIO.hpp"

#include <string>
#include <vector>
#include <functional>
#include <chrono>
#include <cmath>
#include <iostream>

namespace HatimDSP {

enum class UpmixState {
    Idle,
    Pass1_STFT_Neural,
    Smoothing_Ballistics,
    Pass2_Synthesis,
    Completed,
    Error
};

struct UpmixStatistics {
    sf_count_t total_frames = 0;
    int sample_rate = 44100;
    int channels = 2;
    double duration_sec = 0.0;
    double elapsed_sec = 0.0;
    double speedup_ratio = 0.0;
    ChannelPeaks peaks{};
};

class UpmixViewModel {
private:
    PresetConfig config_{};
    UpmixStatistics stats_{};
    UpmixState state_ = UpmixState::Idle;
    std::string last_error_;

    static constexpr int N_FFT = 2048;
    static constexpr int HOP_SIZE = 512;
    static constexpr size_t CHUNK_FRAMES = 65536;

public:
    using ProgressCallback = std::function<void(int pass, float progress_percent, const std::string& message)>;
    using ErrorCallback = std::function<void(const std::string& error_message)>;

    ProgressCallback on_progress = nullptr;
    ErrorCallback on_error = nullptr;

    UpmixViewModel() = default;

    const PresetConfig& get_config() const noexcept { return config_; }
    PresetConfig& get_config_mut() noexcept { return config_; }
    const UpmixStatistics& get_stats() const noexcept { return stats_; }
    UpmixState get_state() const noexcept { return state_; }
    const std::string& get_last_error() const noexcept { return last_error_; }

    bool load_preset(const std::string& preset_path) {
        if (NapPresetParser::parse(preset_path, config_)) {
            return true;
        }
        report_error("Failed to load XML preset: " + preset_path);
        return false;
    }

    void set_profile(const std::string& profile_name) {
        if (profile_name == "og_default") {
            config_.apply_og_default();
        } else if (profile_name == "cinema_enhanced") {
            config_.apply_cinema_enhanced();
        }
    }

    void set_divergence(float val) noexcept { config_.divergence = val; }
    void set_space(float val) noexcept { config_.space = val; }
    void set_lfe_gain(float val) noexcept { config_.lfe_gain = val; }
    void set_lfe_freq(float val) noexcept { config_.lfe_freq = val; }
    void set_shelf_freq(float val) noexcept { config_.shelf_freq = val; }
    void set_shelf_gain(float val) noexcept { config_.shelf_gain = val; }
    void set_shelf_enable(bool val) noexcept { config_.shelf_enable = val; }
    void set_dialog_isolate(bool val) noexcept { config_.dialog_isolate = val; }
    void set_surround_mode(SurroundMode mode) noexcept { config_.surround_mode = mode; }
    void set_diffusion(float val) noexcept { config_.diffusion = val; }
    void set_c_lf_split(bool val) noexcept { config_.c_lf_split = val; }
    void set_c_lf_freq(float val) noexcept { config_.c_lf_freq = val; }
    void set_c_lf_divergence(float val) noexcept { config_.c_lf_divergence = val; }
    void set_lfe_split(bool val) noexcept { config_.lfe_split = val; }
    void set_exact_downmix(bool val) noexcept {
        config_.exact_downmix = val;
        if (val) config_.lfe_split = false;
    }

    bool execute(const std::string& in_file,
                 const std::string& out_file,
                 const std::string& model_path) {
        auto start_time = std::chrono::steady_clock::now();
        state_ = UpmixState::Idle;
        stats_ = UpmixStatistics{};

        // 1. Open Audio Input
        AudioReader reader;
        if (!reader.open(in_file)) {
            report_error(std::string("Error opening input file: ") + reader.str_error());
            return false;
        }

        sf_count_t total_frames = reader.total_frames();
        int sr = reader.sample_rate();
        int channels = reader.channels();

        stats_.total_frames = total_frames;
        stats_.sample_rate = sr;
        stats_.channels = channels;
        stats_.duration_sec = static_cast<double>(total_frames) / sr;

        // 2. Load Neural Dialog Model
        NeuralDialogDetector detector;
        if (!detector.load_model(model_path)) {
            report_error("Failed to load FANN model from: " + model_path);
            return false;
        }

        // 3. Setup STFT and FFTW3
        int num_stft_frames = (total_frames - N_FFT) / HOP_SIZE + 1;
        if (num_stft_frames <= 0) num_stft_frames = 1;

        float* fft_in = static_cast<float*>(fftwf_malloc(sizeof(float) * N_FFT));
        fftwf_complex* fft_out_l = static_cast<fftwf_complex*>(fftwf_malloc(sizeof(fftwf_complex) * (N_FFT / 2 + 1)));
        fftwf_complex* fft_out_r = static_cast<fftwf_complex*>(fftwf_malloc(sizeof(fftwf_complex) * (N_FFT / 2 + 1)));

        fftwf_plan plan_l = fftwf_plan_dft_r2c_1d(N_FFT, fft_in, fft_out_l, FFTW_ESTIMATE);
        fftwf_plan plan_r = fftwf_plan_dft_r2c_1d(N_FFT, fft_in, fft_out_r, FFTW_ESTIMATE);

        std::vector<float> window(N_FFT);
        for (int i = 0; i < N_FFT; ++i) {
            window[i] = 0.5f * (1.0f - std::cos(2.0f * (float)M_PI * i / (N_FFT - 1)));
        }

        ZwickerFilterBank filterbank;
        filterbank.init(sr, N_FFT);

        // PASS 1: Streamed STFT + FANN Forward Pass (stores only lightweight mask vector)
        state_ = UpmixState::Pass1_STFT_Neural;
        if (on_progress) {
            on_progress(1, 0.0f, "Starting 37-band STFT + FANN forward pass...");
        }

        std::vector<float> mask_frames(num_stft_frames, 0.0f);
        std::vector<float> chunk_in(CHUNK_FRAMES * channels);
        std::vector<float> ring_l(N_FFT, 0.0f), ring_r(N_FFT, 0.0f);
        int ring_idx = 0;

        int current_stft_frame = 0;
        sf_count_t frames_processed = 0;

        while (frames_processed < total_frames && current_stft_frame < num_stft_frames) {
            sf_count_t to_read = std::min(static_cast<sf_count_t>(CHUNK_FRAMES), total_frames - frames_processed);
            sf_count_t n_read = reader.read_chunk(chunk_in.data(), to_read);
            if (n_read <= 0) break;

            for (sf_count_t n = 0; n < n_read; ++n) {
                float s_l = (channels == 1) ? chunk_in[n] : chunk_in[n * channels];
                float s_r = (channels == 1) ? chunk_in[n] : chunk_in[n * channels + 1];

                ring_l[ring_idx] = s_l;
                ring_r[ring_idx] = s_r;
                ring_idx = (ring_idx + 1) % N_FFT;

                sf_count_t global_frame = frames_processed + n;
                if (global_frame >= (N_FFT - 1) && ((global_frame - (N_FFT - 1)) % HOP_SIZE == 0) && current_stft_frame < num_stft_frames) {
                    // Left channel FFT
                    for (int w_i = 0; w_i < N_FFT; ++w_i) {
                        int r_pos = (ring_idx + w_i) % N_FFT;
                        fft_in[w_i] = ring_l[r_pos] * window[w_i];
                    }
                    fftwf_execute(plan_l);

                    // Right channel FFT
                    for (int w_i = 0; w_i < N_FFT; ++w_i) {
                        int r_pos = (ring_idx + w_i) % N_FFT;
                        fft_in[w_i] = ring_r[r_pos] * window[w_i];
                    }
                    fftwf_execute(plan_r);

                    // Compute 37 Bark Features
                    fann_type features[ZwickerFilterBank::NUM_BANDS];
                    filterbank.extract_features(fft_out_l, fft_out_r, features);

                    // FANN forward pass
                    mask_frames[current_stft_frame++] = detector.predict(features);
                }
            }
            frames_processed += n_read;

            if (on_progress && total_frames > 0) {
                float pct = (static_cast<float>(frames_processed) * 100.0f) / total_frames;
                on_progress(1, pct, "Pass 1 Analysis");
            }
        }

        fftwf_destroy_plan(plan_l);
        fftwf_destroy_plan(plan_r);
        fftwf_free(fft_in);
        fftwf_free(fft_out_l);
        fftwf_free(fft_out_r);
        detector.unload();

        // Ballistic Attack/Release Smoothing
        state_ = UpmixState::Smoothing_Ballistics;
        if (on_progress) {
            on_progress(1, 100.0f, "Applying ballistic envelope dynamics...");
        }
        NeuralDialogDetector::apply_ballistics(mask_frames, sr, HOP_SIZE);

        // PASS 2: Stream Input, Synthesize 5.1, and Stream Direct to Output File
        state_ = UpmixState::Pass2_Synthesis;
        reader.rewind();

        AudioWriter writer;
        if (!writer.open_5_1(out_file, sr)) {
            report_error(std::string("Error opening output file: ") + writer.str_error());
            return false;
        }

        PhaseCoherenceEngine coherence_engine;
        coherence_engine.init(sr, config_);

        std::vector<float> chunk_out(CHUNK_FRAMES * 6);
        frames_processed = 0;

        while (frames_processed < total_frames) {
            sf_count_t to_read = std::min(static_cast<sf_count_t>(CHUNK_FRAMES), total_frames - frames_processed);
            sf_count_t n_read = reader.read_chunk(chunk_in.data(), to_read);
            if (n_read <= 0) break;

            for (sf_count_t n = 0; n < n_read; ++n) {
                sf_count_t global_frame = frames_processed + n;

                float l = (channels == 1) ? chunk_in[n] : chunk_in[n * channels];
                float r = (channels == 1) ? chunk_in[n] : chunk_in[n * channels + 1];

                // Interpolate mask from vector
                float f_pos = static_cast<float>(global_frame) / HOP_SIZE;
                int i_pos = static_cast<int>(f_pos);
                float frac = f_pos - i_pos;
                float w = (i_pos >= num_stft_frames - 1)
                              ? mask_frames.back()
                              : ((1.0f - frac) * mask_frames[i_pos] + frac * mask_frames[i_pos + 1]);

                float out_l, out_r, out_c, out_lfe, out_ls, out_rs;
                coherence_engine.process_sample(l, r, w, config_, out_l, out_r, out_c, out_lfe, out_ls, out_rs);

                chunk_out[n * 6 + 0] = out_l;
                chunk_out[n * 6 + 1] = out_r;
                chunk_out[n * 6 + 2] = out_c;
                chunk_out[n * 6 + 3] = out_lfe;
                chunk_out[n * 6 + 4] = out_ls;
                chunk_out[n * 6 + 5] = out_rs;
            }

            writer.write_chunk(chunk_out.data(), n_read);
            frames_processed += n_read;

            if (on_progress && total_frames > 0) {
                float pct = (static_cast<float>(frames_processed) * 100.0f) / total_frames;
                on_progress(2, pct, "Pass 2 Synthesis");
            }
        }

        reader.close();
        writer.close();

        auto end_time = std::chrono::steady_clock::now();
        std::chrono::duration<double> diff = end_time - start_time;
        stats_.elapsed_sec = diff.count();
        if (stats_.elapsed_sec > 0.0) {
            stats_.speedup_ratio = stats_.duration_sec / stats_.elapsed_sec;
        }
        stats_.peaks = coherence_engine.get_peaks();

        state_ = UpmixState::Completed;
        if (on_progress) {
            on_progress(2, 100.0f, "Completed successfully!");
        }
        return true;
    }

private:
    void report_error(const std::string& err) {
        state_ = UpmixState::Error;
        last_error_ = err;
        if (on_error) {
            on_error(err);
        }
    }
};

} // namespace HatimDSP
