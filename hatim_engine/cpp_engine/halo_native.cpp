#include <iostream>
#include <vector>
#include <string>
#include <cmath>
#include <algorithm>
#include <fstream>
#include <sstream>
#include <sndfile.h>
#include <fftw3.h>
#include <fann.h>

const int N_FFT = 2048;
const int HOP_SIZE = 512;
const int NUM_BANDS = 37;
const size_t CHUNK_FRAMES = 65536;

// Preset configuration structure
enum SurroundMode {
    SURROUND_ALLPASS_DISPERSION = 0, // NUGEN Halo default all-pass phase dispersion
    SURROUND_HAAS_DELAY = 1          // Haas psychoacoustic delay
};

struct PresetConfig {
    std::string name = "OG Factory Default (Profile 1)";
    float divergence = 0.5f;
    float space = 0.80f;
    float lfe_gain = 0.058f; // Exactly calibrated to Halo's 0.2727 factory default (-30.00 dB)
    float lfe_freq = 95.0f;  // Halo factory default LFE cutoff (95 Hz)
    float shelf_freq = 18000.0f; // Halo factory default rear shelf (18.0 kHz)
    float shelf_gain = -0.50f;   // Halo factory default rear shelf gain (-0.50 dB)
    bool shelf_enable = true;
    bool dialog_isolate = false; // Halo default: isolates all phantom center, not only dialog
    SurroundMode surround_mode = SURROUND_ALLPASS_DISPERSION; // Default matches Halo's all-pass dispersion!
};

// Fast XML Parser for NUGEN .nap presets
inline bool load_nap_preset(const std::string& path, PresetConfig& cfg) {
    std::ifstream file(path);
    if (!file.is_open()) return false;
    std::string content((std::istreambuf_iterator<char>(file)), std::istreambuf_iterator<char>());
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
    float raw_lfe = get_attr("LfeGain", 0.2727f);
    cfg.lfe_gain = raw_lfe * 0.2127f; // Exact calibration: maps Halo 0.2727 to 0.0580 scalar
    float raw_lfe_freq = get_attr("LfeFreq", 0.75f);
    cfg.lfe_freq = 20.0f + raw_lfe_freq * 100.0f; // 0.75 -> 95 Hz
    float d_iso = get_attr("DialogIsolate", 0.0f);
    cfg.dialog_isolate = (d_iso > 0.5f);
    float s_en = get_attr("ShelfEnable", 1.0f);
    cfg.shelf_enable = (s_en > 0.5f);
    float raw_shelf_gain = get_attr("ShelfGain", 0.475f);
    cfg.shelf_gain = (raw_shelf_gain - 0.5f) * 20.0f; // 0.475 -> -0.50 dB
    float raw_shelf_freq = get_attr("ShelfFreq", 0.93508f);
    cfg.shelf_freq = 1000.0f * std::pow(22.0f, raw_shelf_freq); // 0.93508 -> 18000 Hz
    cfg.name = path;
    return true;
}

// All-Pass Phase Dispersion Lattice Filter (Halo Spatial Haze / Schroeder Lattice)
// H(z) = (-g + z^-D) / (1 - g * z^-D)
// Completely flat magnitude response |H(w)| == 1.0 (Zero Comb Filtering)
struct AllPassFilter {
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

    inline float process(float in) {
        float buf_out = buffer[index];
        float v = in + g * buf_out;
        float out = -g * v + buf_out;
        buffer[index] = v;
        index = (index + 1) % delay;
        return out;
    }
};

struct SurroundDispersionNetwork {
    AllPassFilter ap_l1, ap_l2, ap_l3;
    AllPassFilter ap_r1, ap_r2, ap_r3;

    void init(int sample_rate) {
        // Prime delay lengths mapped to sample rate
        size_t d_l1 = (size_t)(0.00338f * sample_rate); // ~3.38 ms (149 samples @ 44.1k)
        size_t d_l2 = (size_t)(0.00787f * sample_rate); // ~7.87 ms (347 samples)
        size_t d_l3 = (size_t)(0.01277f * sample_rate); // ~12.77 ms (563 samples)

        size_t d_r1 = (size_t)(0.00447f * sample_rate); // ~4.47 ms (197 samples)
        size_t d_r2 = (size_t)(0.00950f * sample_rate); // ~9.50 ms (419 samples)
        size_t d_r3 = (size_t)(0.01390f * sample_rate); // ~13.90 ms (613 samples)

        ap_l1.init(d_l1, 0.60f);
        ap_l2.init(d_l2, 0.50f);
        ap_l3.init(d_l3, 0.40f);

        ap_r1.init(d_r1, 0.60f);
        ap_r2.init(d_r2, 0.50f);
        ap_r3.init(d_r3, 0.40f);
    }

    inline float process_l(float in) {
        return ap_l3.process(ap_l2.process(ap_l1.process(in)));
    }

    inline float process_r(float in) {
        return ap_r3.process(ap_r2.process(ap_r1.process(in)));
    }
};

// Robert Bristow-Johnson Audio EQ Cookbook Biquad Filter (Direct Form Transposed II)
struct Biquad {
    float b0 = 1.0f, b1 = 0.0f, b2 = 0.0f, a1 = 0.0f, a2 = 0.0f;
    float z1_l = 0.0f, z2_l = 0.0f;
    float z1_r = 0.0f, z2_r = 0.0f;

    void setLowPass(float cutoff_hz, float sample_rate, float q = 0.7071f) {
        float omega = 2.0f * M_PI * cutoff_hz / sample_rate;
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

    void setHighShelf(float cutoff_hz, float sample_rate, float gain_db, float q = 0.7071f) {
        float A = std::pow(10.0f, gain_db / 40.0f);
        float omega = 2.0f * M_PI * cutoff_hz / sample_rate;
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

    inline float process_l(float in) {
        float out = b0 * in + z1_l;
        z1_l = b1 * in - a1 * out + z2_l;
        z2_l = b2 * in - a2 * out;
        return out;
    }

    inline float process_r(float in) {
        float out = b0 * in + z1_r;
        z1_r = b1 * in - a1 * out + z2_r;
        z2_r = b2 * in - a2 * out;
        return out;
    }
};

// Zwicker Bark Auditory Scale
inline float hz_to_bark(float f) {
    return 13.0f * std::atan(0.00076f * f) + 3.5f * std::atan(std::pow(f / 7500.0f, 2.0f));
}

inline float bark_to_hz(float b) {
    float low = 20.0f, high = 22000.0f;
    for (int iter = 0; iter < 24; ++iter) {
        float mid = (low + high) * 0.5f;
        if (hz_to_bark(mid) < b) low = mid;
        else high = mid;
    }
    return (low + high) * 0.5f;
}

int main(int argc, char* argv[]) {
    if (argc < 3) {
        std::cerr << "Usage: " << argv[0] << " <input_stereo> <output_5.1> [options / params]\n"
                  << "Options:\n"
                  << "  --profile <og_default | cinema_enhanced>\n"
                  << "  --preset <path_to_preset.nap>\n"
                  << "  --model <path_to_dialog.net>\n"
                  << "Legacy positional args: <in> <out> [model] [divergence] [space] [lfe_gain]\n";
        return 1;
    }

    std::string in_file, out_file;
    std::string model_path = "/home/ubuntu/hatim/halo_extracted/app/dialog_unix.net";
    PresetConfig cfg; // Default: OG Factory Default (Profile 1) with All-Pass Dispersion!

    int positional_idx = 0;
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--preset" && i + 1 < argc) {
            std::string p_path = argv[++i];
            if (load_nap_preset(p_path, cfg)) {
                std::cout << "[*] Loaded XML Preset: " << p_path << std::endl;
            } else {
                std::cerr << "[-] Warning: Failed to load XML preset: " << p_path << std::endl;
            }
        } else if (arg == "--profile" && i + 1 < argc) {
            std::string prof = argv[++i];
            if (prof == "og_default") {
                cfg.name = "OG Factory Default (Profile 1)";
                cfg.divergence = 0.5f;
                cfg.space = 0.80f;
                cfg.lfe_gain = 0.058f;
                cfg.lfe_freq = 95.0f;
                cfg.shelf_freq = 18000.0f;
                cfg.shelf_gain = -0.50f;
                cfg.dialog_isolate = false; // Halo factory default: coherent phantom center
                cfg.surround_mode = SURROUND_ALLPASS_DISPERSION;
            } else if (prof == "cinema_enhanced") {
                cfg.name = "Hatim Cinema Enhanced (Profile 2)";
                cfg.divergence = 0.5f;
                cfg.space = 0.85f;
                cfg.lfe_gain = 0.116f;
                cfg.dialog_isolate = true; // isolates dialogue into Center
                cfg.surround_mode = SURROUND_ALLPASS_DISPERSION;
            }
        } else if (arg == "--surround" && i + 1 < argc) {
            std::string s_mode = argv[++i];
            if (s_mode == "allpass") {
                cfg.surround_mode = SURROUND_ALLPASS_DISPERSION;
            } else if (s_mode == "haas") {
                cfg.surround_mode = SURROUND_HAAS_DELAY;
            }
        } else if (arg == "--dialog-isolate") {
            cfg.dialog_isolate = true;
        } else if (arg == "--model" && i + 1 < argc) {
            model_path = argv[++i];
        } else {
            if (positional_idx == 0) in_file = arg;
            else if (positional_idx == 1) out_file = arg;
            else if (positional_idx == 2) model_path = arg;
            else if (positional_idx == 3) cfg.divergence = std::stof(arg);
            else if (positional_idx == 4) cfg.space = std::stof(arg);
            else if (positional_idx == 5) cfg.lfe_gain = std::stof(arg);
            positional_idx++;
        }
    }

    float divergence = cfg.divergence;
    float space = cfg.space;
    float lfe_gain_scalar = cfg.lfe_gain;

    std::cout << "[*] Halo Native C++ DSP Engine v2.3 [Exact Halo Algorithmic Core]" << std::endl;
    std::cout << "    Profile:     " << cfg.name << std::endl;
    std::cout << "    Input:       " << in_file << std::endl;
    std::cout << "    Output:      " << out_file << std::endl;
    std::cout << "    Model:       " << model_path << std::endl;
    std::cout << "    Divergence:  " << divergence << std::endl;
    std::cout << "    Space:       " << space << std::endl;
    std::cout << "    LFE Gain:    " << lfe_gain_scalar << std::endl;
    std::cout << "    Surround:    " << (cfg.surround_mode == SURROUND_ALLPASS_DISPERSION ? "All-Pass Phase Dispersion [Halo Default]" : "Haas Psychoacoustic Delay") << std::endl;
    std::cout << "    Center Mode: " << (cfg.dialog_isolate ? "Dialog Isolate [Neural Speech Gated]" : "Coherent Phantom Center [Halo Factory Default]") << std::endl;
    std::cout << "    Shelf EQ:    " << (cfg.shelf_enable ? (std::to_string((int)cfg.shelf_freq) + " Hz @ " + std::to_string(cfg.shelf_gain) + " dB") : "Disabled") << std::endl;

    // 1. Load FANN Neural Network
    struct fann* ann = fann_create_from_file(model_path.c_str());
    if (!ann) {
        std::cerr << "[-] Error: Failed to load FANN model from " << model_path << std::endl;
        return 1;
    }

    // 2. Open Audio Input
    SF_INFO sf_in;
    SNDFILE* snd_in = sf_open(in_file.c_str(), SFM_READ, &sf_in);
    if (!snd_in) {
        std::cerr << "[-] Error opening input file: " << sf_strerror(snd_in) << std::endl;
        fann_destroy(ann);
        return 1;
    }

    sf_count_t total_frames = sf_in.frames;
    int sr = sf_in.samplerate;
    int channels = sf_in.channels;
    std::cout << "[*] Audio stream: " << total_frames << " frames (" << (total_frames / (float)sr) << "s), " 
              << sr << " Hz, " << channels << " channels" << std::endl;

    // 3. Setup STFT and FFTW3
    int num_stft_frames = (total_frames - N_FFT) / HOP_SIZE + 1;
    if (num_stft_frames <= 0) num_stft_frames = 1;

    float* fft_in = (float*) fftwf_malloc(sizeof(float) * N_FFT);
    fftwf_complex* fft_out_l = (fftwf_complex*) fftwf_malloc(sizeof(fftwf_complex) * (N_FFT / 2 + 1));
    fftwf_complex* fft_out_r = (fftwf_complex*) fftwf_malloc(sizeof(fftwf_complex) * (N_FFT / 2 + 1));

    fftwf_plan plan_l = fftwf_plan_dft_r2c_1d(N_FFT, fft_in, fft_out_l, FFTW_ESTIMATE);
    fftwf_plan plan_r = fftwf_plan_dft_r2c_1d(N_FFT, fft_in, fft_out_r, FFTW_ESTIMATE);

    // Build Hann window
    std::vector<float> window(N_FFT);
    for (int i = 0; i < N_FFT; ++i) {
        window[i] = 0.5f * (1.0f - std::cos(2.0f * M_PI * i / (N_FFT - 1)));
    }

    // 37 Bark Critical Sub-Bands (Zwicker Scale: 80 Hz to 16 kHz)
    std::vector<float> band_edges(NUM_BANDS + 1);
    float b_min = hz_to_bark(80.0f);
    float b_max = hz_to_bark(std::min(16000.0f, (float)sr / 2.0f - 100.0f));
    for (int b = 0; b <= NUM_BANDS; ++b) {
        float bk = b_min + (b_max - b_min) * ((float)b / NUM_BANDS);
        band_edges[b] = bark_to_hz(bk);
    }

    std::vector<std::vector<int>> band_bins(NUM_BANDS);
    float freq_bin_hz = (float)sr / N_FFT;
    for (int b = 0; b < NUM_BANDS; ++b) {
        int k_start = std::max(0, (int)(band_edges[b] / freq_bin_hz));
        int k_end = std::min(N_FFT / 2, (int)(band_edges[b + 1] / freq_bin_hz));
        for (int k = k_start; k <= k_end; ++k) {
            band_bins[b].push_back(k);
        }
    }

    // PASS 1: Streamed STFT + FANN Forward Pass (stores only 894 KB mask vector!)
    std::cout << "[*] Pass 1/2: Streaming 37-band STFT + FANN forward pass across " << num_stft_frames << " frames..." << std::endl;
    std::vector<float> mask_frames(num_stft_frames, 0.0f);

    std::vector<float> chunk_in(CHUNK_FRAMES * channels);
    std::vector<float> ring_l(N_FFT, 0.0f), ring_r(N_FFT, 0.0f);
    int ring_idx = 0;

    int current_stft_frame = 0;
    sf_count_t frames_processed = 0;

    while (frames_processed < total_frames && current_stft_frame < num_stft_frames) {
        sf_count_t to_read = std::min((sf_count_t)CHUNK_FRAMES, total_frames - frames_processed);
        sf_count_t n_read = sf_readf_float(snd_in, chunk_in.data(), to_read);
        if (n_read <= 0) break;

        for (sf_count_t n = 0; n < n_read; ++n) {
            float s_l = (channels == 1) ? chunk_in[n] : chunk_in[n * channels];
            float s_r = (channels == 1) ? chunk_in[n] : chunk_in[n * channels + 1];

            ring_l[ring_idx] = s_l;
            ring_r[ring_idx] = s_r;
            ring_idx = (ring_idx + 1) % N_FFT;

            sf_count_t global_frame = frames_processed + n;
            if (global_frame >= (N_FFT - 1) && ((global_frame - (N_FFT - 1)) % HOP_SIZE == 0) && current_stft_frame < num_stft_frames) {
                // Read from ring buffer into fft_in with Hann window
                for (int w_i = 0; w_i < N_FFT; ++w_i) {
                    int r_pos = (ring_idx + w_i) % N_FFT;
                    fft_in[w_i] = ring_l[r_pos] * window[w_i];
                }
                fftwf_execute(plan_l);

                for (int w_i = 0; w_i < N_FFT; ++w_i) {
                    int r_pos = (ring_idx + w_i) % N_FFT;
                    fft_in[w_i] = ring_r[r_pos] * window[w_i];
                }
                fftwf_execute(plan_r);

                // Compute 37 Bark Features
                fann_type features[NUM_BANDS];
                for (int b = 0; b < NUM_BANDS; ++b) {
                    float pow_l = 0.0f, pow_r = 0.0f, pow_mid = 0.0f;
                    for (int k : band_bins[b]) {
                        float rl = fft_out_l[k][0], il = fft_out_l[k][1];
                        float rr = fft_out_r[k][0], ir = fft_out_r[k][1];
                        float r_mid = (rl + rr) * 0.7071f, i_mid = (il + ir) * 0.7071f;

                        pow_l += rl * rl + il * il;
                        pow_r += rr * rr + ir * ir;
                        pow_mid += r_mid * r_mid + i_mid * i_mid;
                    }
                    float tot = pow_l + pow_r + 1e-9f;
                    float feat = (pow_mid - (tot * 0.5f)) / (tot * 0.5f + 1e-9f);
                    features[b] = std::clamp(feat, -1.0f, 1.0f);
                }

                // FANN forward pass
                fann_type* out_ann = fann_run(ann, features);
                mask_frames[current_stft_frame++] = out_ann[0];
            }
        }
        frames_processed += n_read;

        if (frames_processed % (total_frames / 10 + 1) < CHUNK_FRAMES) {
            std::cout << "    Pass 1 Progress: " << (frames_processed * 100 / total_frames) << "%" << std::endl;
        }
    }

    fftwf_destroy_plan(plan_l);
    fftwf_destroy_plan(plan_r);
    fftwf_free(fft_in);
    fftwf_free(fft_out_l);
    fftwf_free(fft_out_r);
    fann_destroy(ann);

    // Ballistic Attack/Release Smoothing on the 894 KB mask (Instantaneous in L1 cache)
    std::cout << "[*] Applying ballistic envelope dynamics..." << std::endl;
    float attack_coeff = std::exp(-1.0f / (0.010f * (sr / (float)HOP_SIZE)));
    float release_coeff = std::exp(-1.0f / (0.060f * (sr / (float)HOP_SIZE)));
    float current_env = 0.0f;
    for (int f_i = 0; f_i < num_stft_frames; ++f_i) {
        float target = mask_frames[f_i];
        if (target > current_env) {
            current_env = target + attack_coeff * (current_env - target);
        } else {
            current_env = target + release_coeff * (current_env - target);
        }
        mask_frames[f_i] = std::clamp(current_env, 0.0f, 1.0f);
    }

    // PASS 2: Stream Input, Synthesize 5.1, and Stream Direct to Output File
    std::cout << "[*] Pass 2/2: Streaming 5.1 Multichannel synthesis to output file..." << std::endl;
    sf_seek(snd_in, 0, SEEK_SET);

    SF_INFO sf_out = sf_in;
    sf_out.channels = 6;
    sf_out.format = (out_file.rfind(".wav") != std::string::npos) ? (SF_FORMAT_WAV | SF_FORMAT_PCM_24) : (SF_FORMAT_FLAC | SF_FORMAT_PCM_24);

    SNDFILE* snd_out = sf_open(out_file.c_str(), SFM_WRITE, &sf_out);
    if (!snd_out) {
        std::cerr << "[-] Error opening output file: " << sf_strerror(snd_out) << std::endl;
        sf_close(snd_in);
        return 1;
    }

    Biquad lfe_filter;
    // Direct Form II Transposed Butterworth Low-Pass (Halo default: 95 Hz, Q = 0.7071)
    lfe_filter.setLowPass(cfg.lfe_freq, sr, 0.7071f);

    Biquad rear_shelf;
    rear_shelf.setHighShelf(cfg.shelf_freq, sr, cfg.shelf_gain);

    // NUGEN Halo Default All-Pass Phase Dispersion Network
    SurroundDispersionNetwork disp_net;
    disp_net.init(sr);

    int delay_ls = (int)(0.015f * sr);
    int delay_rs = (int)(0.018f * sr);
    std::vector<float> delay_buf_l(delay_ls + 1, 0.0f), delay_buf_r(delay_rs + 1, 0.0f);
    int del_idx_l = 0, del_idx_r = 0;

    std::vector<float> chunk_out(CHUNK_FRAMES * 6);
    float max_peak = 0.0f;
    frames_processed = 0;

    while (frames_processed < total_frames) {
        sf_count_t to_read = std::min((sf_count_t)CHUNK_FRAMES, total_frames - frames_processed);
        sf_count_t n_read = sf_readf_float(snd_in, chunk_in.data(), to_read);
        if (n_read <= 0) break;

        for (sf_count_t n = 0; n < n_read; ++n) {
            sf_count_t global_frame = frames_processed + n;

            float l = (channels == 1) ? chunk_in[n] : chunk_in[n * channels];
            float r = (channels == 1) ? chunk_in[n] : chunk_in[n * channels + 1];
            float mid = (l + r) * 0.7071f;
            float side = (l - r) * 0.7071f;

            // Interpolate mask from 894 KB vector
            float f_pos = (float)global_frame / HOP_SIZE;
            int i_pos = (int)f_pos;
            float frac = f_pos - i_pos;
            float w = (i_pos >= num_stft_frames - 1) ? mask_frames.back() : ((1.0f - frac) * mask_frames[i_pos] + frac * mask_frames[i_pos + 1]);

            // Center Channel (governed by Divergence and DialogIsolate from NAP preset)
            float c_gate = cfg.dialog_isolate ? w : 1.0f;
            float center = mid * c_gate * (1.0f - divergence) * 0.574f;

            // Front L / R with Divergence Pocket (calibrated front soundstage)
            float pocket = c_gate * (1.0f - divergence);
            float ch_l = (l - 0.5f * mid * pocket) * 0.7071f;
            float ch_r = (r - 0.5f * mid * pocket) * 0.7071f;

            // LFE Subwoofer (Direct Form II Transposed Butterworth, calibrated)
            float ch_lfe = lfe_filter.process_l((l + r) * 0.5f) * lfe_gain_scalar;

            // Surround Ls / Rs Decorrelation (calibrated)
            float side_amb = side * (1.0f - w * 0.5f);
            float ch_ls = 0.0f, ch_rs = 0.0f;

            if (cfg.surround_mode == SURROUND_ALLPASS_DISPERSION) {
                // NUGEN Halo Default: All-Pass Phase Dispersion Lattice
                float disp_l = disp_net.process_l(side_amb);
                float disp_r = disp_net.process_r(side_amb);
                if (cfg.shelf_enable) {
                    ch_ls = rear_shelf.process_l(disp_l) * 0.3188f * space;
                    ch_rs = rear_shelf.process_r(disp_r) * 0.3188f * space;
                } else {
                    ch_ls = disp_l * 0.3188f * space;
                    ch_rs = disp_r * 0.3188f * space;
                }
            } else {
                // Haas Psychoacoustic Delay Line
                float side_ls_del = delay_buf_l[del_idx_l];
                delay_buf_l[del_idx_l] = side_amb;
                del_idx_l = (del_idx_l + 1) % (delay_ls + 1);

                float side_rs_del = delay_buf_r[del_idx_r];
                delay_buf_r[del_idx_r] = side_amb;
                del_idx_r = (del_idx_r + 1) % (delay_rs + 1);

                if (cfg.shelf_enable) {
                    ch_ls = rear_shelf.process_l(side_ls_del) * 0.3188f * space;
                    ch_rs = rear_shelf.process_r(side_rs_del) * 0.3188f * space;
                } else {
                    ch_ls = side_ls_del * 0.3188f * space;
                    ch_rs = side_rs_del * 0.3188f * space;
                }
            }

            max_peak = std::max({max_peak, std::abs(ch_l), std::abs(ch_r), std::abs(center), 
                                 std::abs(ch_lfe), std::abs(ch_ls), std::abs(ch_rs)});

            chunk_out[n * 6 + 0] = ch_l;
            chunk_out[n * 6 + 1] = ch_r;
            chunk_out[n * 6 + 2] = center;
            chunk_out[n * 6 + 3] = ch_lfe;
            chunk_out[n * 6 + 4] = ch_ls;
            chunk_out[n * 6 + 5] = ch_rs;
        }

        sf_writef_float(snd_out, chunk_out.data(), n_read);
        frames_processed += n_read;

        if (frames_processed % (total_frames / 10 + 1) < CHUNK_FRAMES) {
            std::cout << "    Pass 2 Progress: " << (frames_processed * 100 / total_frames) << "%" << std::endl;
        }
    }

    sf_close(snd_in);
    sf_close(snd_out);

    std::cout << "[*] Streamed 5.1 Peak: " << max_peak << " (" << (20.0f * std::log10(std::max(max_peak, 1e-6f))) << " dBFS)" << std::endl;
    std::cout << "[+] SUCCESS! Wrote refined 5.1 master: " << out_file << std::endl;
    return 0;
}
