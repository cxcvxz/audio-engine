#pragma once

#include "../viewmodels/UpmixViewModel.hpp"
#include <iostream>
#include <iomanip>
#include <string>
#include <vector>

namespace HatimDSP {

class CliView {
private:
    UpmixViewModel& viewModel_;
    std::string input_path_;
    std::string output_path_;
    std::string model_path_ = "/home/ubuntu/hatim/halo_extracted/app/dialog_unix.net";
    int last_pass_printed_ = 0;
    int last_pct_printed_ = -1;

public:
    explicit CliView(UpmixViewModel& vm) : viewModel_(vm) {
        // Bind ViewModel callbacks to CLI rendering methods
        viewModel_.on_progress = [this](int pass, float pct, const std::string& msg) {
            render_progress(pass, pct, msg);
        };
        viewModel_.on_error = [this](const std::string& err) {
            render_error(err);
        };
    }

    bool parse_args(int argc, char* argv[]) {
        if (argc < 3) {
            print_usage(argv[0]);
            return false;
        }

        int positional_idx = 0;
        for (int i = 1; i < argc; ++i) {
            std::string arg = argv[i];
            if (arg == "--preset" && i + 1 < argc) {
                std::string p_path = argv[++i];
                if (viewModel_.load_preset(p_path)) {
                    std::cout << "\033[1;32m[*] Loaded XML Preset: \033[0m" << p_path << std::endl;
                } else {
                    std::cerr << "\033[1;31m[-] Warning: Failed to load XML preset: \033[0m" << p_path << std::endl;
                }
            } else if (arg == "--profile" && i + 1 < argc) {
                viewModel_.set_profile(argv[++i]);
            } else if (arg == "--surround" && i + 1 < argc) {
                std::string s_mode = argv[++i];
                if (s_mode == "allpass") {
                    viewModel_.set_surround_mode(SurroundMode::AllPassDispersion);
                } else if (s_mode == "haas") {
                    viewModel_.set_surround_mode(SurroundMode::HaasDelay);
                }
            } else if (arg == "--dialog-isolate") {
                viewModel_.set_dialog_isolate(true);
            } else if (arg == "--model" && i + 1 < argc) {
                model_path_ = argv[++i];
            } else if (arg == "--divergence" && i + 1 < argc) {
                viewModel_.set_divergence(std::stof(argv[++i]));
            } else if (arg == "--space" && i + 1 < argc) {
                viewModel_.set_space(std::stof(argv[++i]));
            } else if (arg == "--lfe-gain" && i + 1 < argc) {
                viewModel_.set_lfe_gain(std::stof(argv[++i]));
            } else if (arg == "--lfe-freq" && i + 1 < argc) {
                viewModel_.set_lfe_freq(std::stof(argv[++i]));
            } else if (arg == "--shelf-freq" && i + 1 < argc) {
                viewModel_.set_shelf_freq(std::stof(argv[++i]));
            } else if (arg == "--shelf-gain" && i + 1 < argc) {
                viewModel_.set_shelf_gain(std::stof(argv[++i]));
            } else if (arg == "--diffusion" && i + 1 < argc) {
                viewModel_.set_diffusion(std::stof(argv[++i]));
            } else if (arg == "--c-lf-split") {
                viewModel_.set_c_lf_split(true);
            } else if (arg == "--c-lf-freq" && i + 1 < argc) {
                viewModel_.set_c_lf_freq(std::stof(argv[++i]));
            } else if (arg == "--c-lf-divergence" && i + 1 < argc) {
                viewModel_.set_c_lf_divergence(std::stof(argv[++i]));
            } else if (arg == "--lfe-split") {
                viewModel_.set_lfe_split(true);
            } else if (arg == "--exact-downmix") {
                viewModel_.set_exact_downmix(true);
            } else if (arg == "--no-exact-downmix") {
                viewModel_.set_exact_downmix(false);
            } else {
                if (positional_idx == 0) input_path_ = arg;
                else if (positional_idx == 1) output_path_ = arg;
                else if (positional_idx == 2) model_path_ = arg;
                else if (positional_idx == 3) viewModel_.set_divergence(std::stof(arg));
                else if (positional_idx == 4) viewModel_.set_space(std::stof(arg));
                else if (positional_idx == 5) viewModel_.set_lfe_gain(std::stof(arg));
                positional_idx++;
            }
        }

        if (input_path_.empty() || output_path_.empty()) {
            print_usage(argv[0]);
            return false;
        }

        return true;
    }

    void print_header() const {
        const auto& cfg = viewModel_.get_config();
        std::cout << "\033[1;36m======================================================================\033[0m\n";
        std::cout << "\033[1;36m  Hatim Native C++ DSP Engine v2.4 (Modern MVVM Architecture)         \033[0m\n";
        std::cout << "\033[1;36m======================================================================\033[0m\n";
        std::cout << "  \033[1;33mProfile:\033[0m     " << cfg.name << "\n";
        std::cout << "  \033[1;33mInput:\033[0m       " << input_path_ << "\n";
        std::cout << "  \033[1;33mOutput:\033[0m      " << output_path_ << "\n";
        std::cout << "  \033[1;33mModel:\033[0m       " << model_path_ << "\n";
        std::cout << "  \033[1;33mDivergence:\033[0m  " << cfg.divergence << "\n";
        std::cout << "  \033[1;33mSpace:\033[0m       " << cfg.space << "\n";
        std::cout << "  \033[1;33mLFE Gain:\033[0m    " << cfg.lfe_gain << "\n";
        std::cout << "  \033[1;33mSurround:\033[0m    "
                  << (cfg.surround_mode == SurroundMode::AllPassDispersion ? "All-Pass Phase Dispersion [Halo Default]" : "Haas Psychoacoustic Delay") << "\n";
        std::cout << "  \033[1;33mDiffusion:\033[0m   " << static_cast<int>(cfg.diffusion * 100.0f) << "%\n";
        std::cout << "  \033[1;33mCenter Mode:\033[0m "
                  << (cfg.dialog_isolate ? "Dialog Isolate [Neural Speech Gated]" : "Coherent Phantom Center [Halo Factory Default]") << "\n";
        std::cout << "  \033[1;33mC LF Split:\033[0m  "
                  << (cfg.c_lf_split ? ("Active (" + std::to_string(static_cast<int>(cfg.c_lf_freq)) + " Hz, Divergence " + std::to_string(static_cast<int>(cfg.c_lf_divergence * 100.0f)) + "%)") : "Off") << "\n";
        std::cout << "  \033[1;33mLFE Mode:\033[0m    "
                  << (cfg.lfe_split ? ("Split Mode (Crossover " + std::to_string(static_cast<int>(cfg.lfe_freq)) + " Hz HPF on Fronts)") : ("Normal Mode (Subwoofer LF Augmentation, " + std::to_string(static_cast<int>(cfg.lfe_freq)) + " Hz) [Halo Default]")) << "\n";
        std::cout << "  \033[1;33mExact Downmix:\033[0m "
                  << (cfg.exact_downmix ? "\033[1;32mEngaged [Halo Default] (Lt/Rt Roundtrip Unity Enforced)\033[0m" : "Off") << "\n";
        std::cout << "  \033[1;33mShelf EQ:\033[0m    "
                  << (cfg.shelf_enable ? (std::to_string(static_cast<int>(cfg.shelf_freq)) + " Hz @ " + std::to_string(cfg.shelf_gain) + " dB [Halo Default]") : "Disabled") << "\n";
        std::cout << "\033[1;36m----------------------------------------------------------------------\033[0m\n";
    }

    bool run() {
        print_header();
        return viewModel_.execute(input_path_, output_path_, model_path_);
    }

    void print_summary() const {
        const auto& stats = viewModel_.get_stats();
        std::cout << "\n\033[1;32m======================================================================\033[0m\n";
        std::cout << "\033[1;32m  UPMIX EXECUTION SUMMARY                                             \033[0m\n";
        std::cout << "\033[1;32m======================================================================\033[0m\n";
        std::cout << "  Total Frames:    " << stats.total_frames << " (" << std::fixed << std::setprecision(2) << stats.duration_sec << "s)\n";
        std::cout << "  Processing Time: " << std::fixed << std::setprecision(2) << stats.elapsed_sec << "s\n";
        std::cout << "  Speedup Factor:  \033[1;32m" << std::fixed << std::setprecision(1) << stats.speedup_ratio << "x real-time\033[0m\n";
        std::cout << "  Channel Peaks (dBFS):\n";
        std::cout << "    Front Left:    " << std::setw(6) << ChannelPeaks::to_dbfs(stats.peaks.left) << " dBFS\n";
        std::cout << "    Front Right:   " << std::setw(6) << ChannelPeaks::to_dbfs(stats.peaks.right) << " dBFS\n";
        std::cout << "    Center:        " << std::setw(6) << ChannelPeaks::to_dbfs(stats.peaks.center) << " dBFS\n";
        std::cout << "    LFE:           " << std::setw(6) << ChannelPeaks::to_dbfs(stats.peaks.lfe) << " dBFS\n";
        std::cout << "    Surround Left: " << std::setw(6) << ChannelPeaks::to_dbfs(stats.peaks.surround_left) << " dBFS\n";
        std::cout << "    Surround Right:" << std::setw(6) << ChannelPeaks::to_dbfs(stats.peaks.surround_right) << " dBFS\n";
        std::cout << "    Master Peak:   \033[1;33m" << std::setw(6) << ChannelPeaks::to_dbfs(stats.peaks.max_peak) << " dBFS\033[0m\n";
        std::cout << "  \033[1;32m[+] Output Master Wrote: \033[0m" << output_path_ << "\n";
        std::cout << "\033[1;32m======================================================================\033[0m\n";
    }

private:
    void render_progress(int pass, float pct, const std::string& msg) {
        int int_pct = static_cast<int>(pct);
        if (pass != last_pass_printed_ || int_pct >= last_pct_printed_ + 10 || int_pct == 100) {
            last_pass_printed_ = pass;
            last_pct_printed_ = int_pct;
            std::cout << "  [*] [Pass " << pass << "/2] " << std::setw(3) << int_pct << "% - " << msg << std::endl;
        }
    }

    void render_error(const std::string& err) {
        std::cerr << "\033[1;31m[-] ERROR: " << err << "\033[0m\n";
    }

    void print_usage(const char* bin_name) const {
        std::cerr << "Usage: " << bin_name << " <input_stereo> <output_5.1> [options / params]\n"
                  << "Options:\n"
                  << "  --profile <og_default | cinema_enhanced>\n"
                  << "  --preset <path_to_preset.nap>\n"
                  << "  --model <path_to_dialog.net>\n"
                  << "  --surround <allpass | haas>\n"
                  << "  --diffusion <0.0 - 1.0>\n"
                  << "  --dialog-isolate\n"
                  << "  --divergence <0.0 - 1.0>\n"
                  << "  --space <0.0 - 1.0>\n"
                  << "  --lfe-gain <float>\n"
                  << "  --c-lf-split\n"
                  << "  --c-lf-freq <Hz>\n"
                  << "  --c-lf-divergence <0.0 - 1.0>\n"
                  << "  --lfe-split\n"
                  << "  --exact-downmix\n"
                  << "Legacy positional args: <in> <out> [model] [divergence] [space] [lfe_gain]\n";
    }
};

} // namespace HatimDSP
