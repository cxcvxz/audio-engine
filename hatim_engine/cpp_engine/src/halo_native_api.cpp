#include "viewmodels/UpmixViewModel.hpp"
#include <cstring>
#include <string>

static std::string g_last_error;

extern "C" {

#if defined(_WIN32)
#define HALO_API __declspec(dllexport)
#else
#define HALO_API __attribute__((visibility("default")))
#endif

HALO_API const char* halo_upmix_get_version() {
    return "2.5.0-mvvm-advanced";
}

HALO_API const char* halo_upmix_get_last_error() {
    return g_last_error.c_str();
}

HALO_API int halo_upmix_process_file_advanced(const char* in_file,
                                              const char* out_file,
                                              const char* model_path,
                                              const char* preset_path,
                                              const char* profile_name,
                                              float divergence,
                                              float space,
                                              float lfe_gain,
                                              float diffusion,
                                              int c_lf_split,
                                              float c_lf_freq,
                                              float c_lf_divergence,
                                              int lfe_split,
                                              int exact_downmix) {
    if (!in_file || !out_file || !model_path) {
        g_last_error = "Invalid null file arguments";
        return -1;
    }

    try {
        HatimDSP::UpmixViewModel vm;

        // Apply profile if specified
        if (profile_name && std::strlen(profile_name) > 0) {
            vm.set_profile(profile_name);
        }

        // Apply XML preset if provided
        if (preset_path && std::strlen(preset_path) > 0) {
            if (!vm.load_preset(preset_path)) {
                g_last_error = vm.get_last_error();
                return -2;
            }
        }

        // Override explicit parameters if set (> -0.5)
        if (divergence >= 0.0f) vm.set_divergence(divergence);
        if (space >= 0.0f) vm.set_space(space);
        if (lfe_gain >= 0.0f) vm.set_lfe_gain(lfe_gain);
        if (diffusion >= 0.0f) vm.set_diffusion(diffusion);
        if (c_lf_split >= 0) vm.set_c_lf_split(c_lf_split != 0);
        if (c_lf_freq > 0.0f) vm.set_c_lf_freq(c_lf_freq);
        if (c_lf_divergence >= 0.0f) vm.set_c_lf_divergence(c_lf_divergence);
        if (lfe_split >= 0) vm.set_lfe_split(lfe_split != 0);
        if (exact_downmix >= 0) vm.set_exact_downmix(exact_downmix != 0);

        bool success = vm.execute(in_file, out_file, model_path);
        if (!success) {
            g_last_error = vm.get_last_error();
            return -3;
        }

        return 0;
    } catch (const std::exception& ex) {
        g_last_error = ex.what();
        return -4;
    } catch (...) {
        g_last_error = "Unknown native exception occurred";
        return -5;
    }
}

HALO_API int halo_upmix_process_file(const char* in_file,
                                     const char* out_file,
                                     const char* model_path,
                                     const char* preset_path,
                                     const char* profile_name,
                                     float divergence,
                                     float space,
                                     float lfe_gain) {
    return halo_upmix_process_file_advanced(in_file, out_file, model_path, preset_path, profile_name,
                                            divergence, space, lfe_gain,
                                            -1.0f, -1, -1.0f, -1.0f, -1, -1);
}

} // extern "C"
