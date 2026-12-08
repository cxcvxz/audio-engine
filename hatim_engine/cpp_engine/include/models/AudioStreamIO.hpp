#pragma once

#include <sndfile.h>
#include <string>
#include <vector>
#include <stdexcept>

namespace HatimDSP {

class AudioReader {
private:
    SNDFILE* handle_ = nullptr;
    SF_INFO info_{};

public:
    AudioReader() = default;

    ~AudioReader() {
        close();
    }

    AudioReader(const AudioReader&) = delete;
    AudioReader& operator=(const AudioReader&) = delete;

    bool open(const std::string& path) {
        close();
        info_ = SF_INFO{};
        handle_ = sf_open(path.c_str(), SFM_READ, &info_);
        return (handle_ != nullptr);
    }

    void close() {
        if (handle_) {
            sf_close(handle_);
            handle_ = nullptr;
        }
    }

    bool is_open() const noexcept {
        return handle_ != nullptr;
    }

    void rewind() {
        if (handle_) {
            sf_seek(handle_, 0, SEEK_SET);
        }
    }

    sf_count_t total_frames() const noexcept {
        return info_.frames;
    }

    int sample_rate() const noexcept {
        return info_.samplerate;
    }

    int channels() const noexcept {
        return info_.channels;
    }

    const SF_INFO& get_info() const noexcept {
        return info_;
    }

    sf_count_t read_chunk(float* buffer, sf_count_t frames_to_read) {
        if (!handle_) return 0;
        return sf_readf_float(handle_, buffer, frames_to_read);
    }

    const char* str_error() const {
        return sf_strerror(handle_);
    }
};

class AudioWriter {
private:
    SNDFILE* handle_ = nullptr;
    SF_INFO info_{};

public:
    AudioWriter() = default;

    ~AudioWriter() {
        close();
    }

    AudioWriter(const AudioWriter&) = delete;
    AudioWriter& operator=(const AudioWriter&) = delete;

    bool open_5_1(const std::string& path, int sample_rate) {
        close();
        info_ = SF_INFO{};
        info_.samplerate = sample_rate;
        info_.channels = 6;
        if (path.rfind(".wav") != std::string::npos) {
            info_.format = SF_FORMAT_WAV | SF_FORMAT_PCM_24;
        } else {
            info_.format = SF_FORMAT_FLAC | SF_FORMAT_PCM_24;
        }
        handle_ = sf_open(path.c_str(), SFM_WRITE, &info_);
        return (handle_ != nullptr);
    }

    void close() {
        if (handle_) {
            sf_close(handle_);
            handle_ = nullptr;
        }
    }

    bool is_open() const noexcept {
        return handle_ != nullptr;
    }

    sf_count_t write_chunk(const float* buffer, sf_count_t frames_to_write) {
        if (!handle_) return 0;
        return sf_writef_float(handle_, buffer, frames_to_write);
    }

    const char* str_error() const {
        return sf_strerror(handle_);
    }
};

} // namespace HatimDSP
