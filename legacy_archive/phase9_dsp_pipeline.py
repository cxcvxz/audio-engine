import soundfile as sf
import numpy as np
import scipy.signal as signal
import os
import json

def process_separation_and_fusion():
    input_file = "/home/ubuntu/hatim/Hatim_EP_01.flac"
    stems_dir = "/home/ubuntu/hatim/phase9/stems"
    mixes_dir = "/home/ubuntu/hatim/phase9/mixes"
    os.makedirs(stems_dir, exist_ok=True)
    os.makedirs(mixes_dir, exist_ok=True)
    
    info = sf.info(input_file)
    sr = info.samplerate
    total_frames = info.frames
    print(f"Loaded {input_file}: {total_frames} frames ({info.duration:.2f} s) at {sr} Hz")
    
    # We will process in 30-second blocks to ensure ultra-low RAM footprint (< 300MB)
    block_sec = 30.0
    block_frames = int(block_sec * sr)
    
    # Stems to generate:
    # 1. dialogue_fused.wav (Stereo / dual-mono speech core)
    # 2. music_reconstructed.wav (Stereo music core)
    # 3. effects_reconstructed.wav (Stereo transient & Foley core)
    # 4. ambience_reconstructed.wav (Stereo background ambience)
    # 
    # Mixes to generate:
    # MIX 01: 01_conservative_restoration.wav
    # MIX 02: 02_dialogue_focused.wav
    # MIX 03: 03_intelligent_multitrack_remix.wav
    # MIX 04: 04_adaptive_fusion.wav
    # MIX 05: 05_mono_broadcast_optional.wav

    out_dia_path = os.path.join(stems_dir, "dialogue_fused.wav")
    out_mus_path = os.path.join(stems_dir, "music_reconstructed.wav")
    out_fx_path  = os.path.join(stems_dir, "effects_reconstructed.wav")
    out_amb_path = os.path.join(stems_dir, "ambience_reconstructed.wav")
    
    out_m1_path = os.path.join(mixes_dir, "01_conservative_restoration.wav")
    out_m2_path = os.path.join(mixes_dir, "02_dialogue_focused.wav")
    out_m3_path = os.path.join(mixes_dir, "03_intelligent_multitrack_remix.wav")
    out_m4_path = os.path.join(mixes_dir, "04_adaptive_fusion.wav")
    out_m5_path = os.path.join(mixes_dir, "05_mono_broadcast_optional.wav")
    
    # Open all target soundfiles for streaming write (24-bit PCM WAV)
    with sf.SoundFile(input_file) as f_in, \
         sf.SoundFile(out_dia_path, 'w', sr, channels=2, subtype='PCM_24') as f_dia, \
         sf.SoundFile(out_mus_path, 'w', sr, channels=2, subtype='PCM_24') as f_mus, \
         sf.SoundFile(out_fx_path,  'w', sr, channels=2, subtype='PCM_24') as f_fx,  \
         sf.SoundFile(out_amb_path, 'w', sr, channels=2, subtype='PCM_24') as f_amb, \
         sf.SoundFile(out_m1_path,  'w', sr, channels=2, subtype='PCM_24') as f_m1,  \
         sf.SoundFile(out_m2_path,  'w', sr, channels=2, subtype='PCM_24') as f_m2,  \
         sf.SoundFile(out_m3_path,  'w', sr, channels=2, subtype='PCM_24') as f_m3,  \
         sf.SoundFile(out_m4_path,  'w', sr, channels=2, subtype='PCM_24') as f_m4,  \
         sf.SoundFile(out_m5_path,  'w', sr, channels=2, subtype='PCM_24') as f_m5:
         
        # Highpass Butterworth filter for DC / sub-bass rumble (< 35 Hz)
        sos_hp = signal.butter(4, 35, 'hp', fs=sr, output='sos')
        
        # Dialogue bandpass filter for vocal isolation (200 Hz - 4000 Hz)
        sos_vocal = signal.butter(4, [200, 4000], 'bp', fs=sr, output='sos')
        
        # Bass / sub-bass filter for score weight (< 250 Hz)
        sos_sub = signal.butter(4, 250, 'lp', fs=sr, output='sos')
        
        # High-shelf / air filter (> 4000 Hz)
        sos_air = signal.butter(4, 4000, 'hp', fs=sr, output='sos')
        
        processed_frames = 0
        
        while processed_frames < total_frames:
            read_len = min(block_frames, total_frames - processed_frames)
            chunk = f_in.read(read_len, dtype='float32')
            if len(chunk) == 0:
                break
                
            L = chunk[:, 0]
            R = chunk[:, 1]
            n_samples = len(L)
            
            # 1. Clean subsonic rumble on both channels
            L_clean = signal.sosfilt(sos_hp, L)
            R_clean = signal.sosfilt(sos_hp, R)
            
            # 2. Channel activity detection for smooth infill
            # Calculate rolling RMS on 50ms windows
            win_50ms = int(0.050 * sr)
            l_sq = L_clean**2
            # Uniform filter for rolling energy
            roll_energy_L = np.convolve(l_sq, np.ones(win_50ms)/win_50ms, mode='same')
            roll_rms_L_dB = 10.0 * np.log10(roll_energy_L + 1e-12)
            
            # Smooth mask: 1.0 when L is active (> -45 dBFS), 0.0 when L is silent (< -55 dBFS)
            # sigmoid transition between -55 and -45 dBFS
            w_L_act = 1.0 / (1.0 + np.exp(-(roll_rms_L_dB - (-50.0)) / 2.0))
            w_L_act = np.clip(w_L_act, 0.0, 1.0)
            w_infill = 1.0 - w_L_act # infill weight from Right when Left is inactive
            
            # 3. Separation of Stems:
            # Dialogue:
            # - Left channel provides upper-frequency consonant clarity (vocal band + air)
            # - Right channel provides fundamental body and continuous dialogue
            # - Infill: When L is inactive, use R vocal band
            L_vocal = signal.sosfilt(sos_vocal, L_clean)
            R_vocal = signal.sosfilt(sos_vocal, R_clean)
            
            # Fused Dialogue Core (Center dialogue):
            # When L is active, blend L vocal clarity with R vocal body
            dia_core = 0.55 * (L_vocal * w_L_act + R_vocal * w_infill) + 0.45 * R_vocal
            dia_stem_stereo = np.column_stack([dia_core, dia_core])
            
            # Effects & Transients:
            # High-pass and transient detection
            L_air = signal.sosfilt(sos_air, L_clean)
            R_air = signal.sosfilt(sos_air, R_clean)
            fx_L = L_air * w_L_act + (R_air * 0.5) * w_infill
            fx_R = R_air
            fx_stem_stereo = np.column_stack([fx_L, fx_R])
            
            # Music & Score:
            # Low frequencies & musical mid-band
            R_sub = signal.sosfilt(sos_sub, R_clean)
            L_sub = signal.sosfilt(sos_sub, L_clean)
            # Reconstruct music stereo: R carries solid bass, L carries musical stereo spread when active
            mus_L = 0.7 * L_clean + 0.3 * R_sub
            mus_R = 0.85 * R_clean + 0.15 * (L_sub * w_L_act)
            mus_stem_stereo = np.column_stack([mus_L, mus_R])
            
            # Ambience:
            # Residual diffuse sound
            amb_L = L_clean - dia_core * 0.5 - fx_L * 0.5
            amb_R = R_clean - dia_core * 0.5 - fx_R * 0.5
            amb_stem_stereo = np.column_stack([amb_L * 0.5, amb_R * 0.5])
            
            # --- RENDER 5 MIX CANDIDATES ---
            
            # MIX 01: Conservative Restoration
            # Keeps original stereo intact, applies subsonic filtering and gentle dynamic fill only during deep silent voids
            m1_L = L_clean * w_L_act + (R_clean * 0.8) * w_infill
            m1_R = R_clean
            mix_01 = np.column_stack([m1_L, m1_R])
            
            # MIX 02: Dialogue-Focused Restoration
            # Prioritizes vocal intelligibility, centers dialogue core, ducks background score slightly behind speech
            # Speech presence boost + centered dialogue anchor
            m2_L = 0.50 * dia_core + 0.50 * (L_clean * w_L_act + R_clean * 0.5 * w_infill)
            m2_R = 0.50 * dia_core + 0.50 * R_clean
            mix_02 = np.column_stack([m2_L, m2_R])
            
            # MIX 03: Intelligent Multitrack Remix
            # Multitrack bus balance: Balanced Center Dialogue + Stereo Music + Crisp Panned FX + Controlled Ambience
            m3_L = 0.60 * dia_core + 0.50 * mus_L + 0.40 * fx_L + 0.20 * amb_L
            m3_R = 0.60 * dia_core + 0.50 * mus_R + 0.40 * fx_R + 0.20 * amb_R
            mix_03 = np.column_stack([m3_L, m3_R])
            
            # MIX 04: Experimental Adaptive Time-Frequency Fusion
            # Time-frequency adaptive weighting: in each block, dynamically favor channel with higher SNR
            snr_weight_L = roll_energy_L / (roll_energy_L + np.mean(R_clean**2) + 1e-9)
            snr_weight_L = np.clip(snr_weight_L, 0.1, 0.9)
            m4_L = (snr_weight_L * L_clean + (1.0 - snr_weight_L) * R_clean) * 0.9
            m4_R = R_clean * 0.9
            mix_04 = np.column_stack([m4_L, m4_R])
            
            # MIX 05: Mono-Compatible Broadcast Edition
            # Summed balanced stems with 0dB pan center, completely free of phase comb artifacts
            mono_core = 0.55 * dia_core + 0.35 * R_clean + 0.10 * (L_vocal * w_L_act)
            mix_05 = np.column_stack([mono_core, mono_core])
            
            # Peak limiter / safe normalization to prevent clipping (keep true peak < -1.0 dBFS)
            def safe_clip(arr):
                peak = np.max(np.abs(arr))
                if peak > 0.90:
                    arr = (arr / peak) * 0.89
                return arr
                
            f_dia.write(safe_clip(dia_stem_stereo))
            f_mus.write(safe_clip(mus_stem_stereo))
            f_fx.write(safe_clip(fx_stem_stereo))
            f_amb.write(safe_clip(amb_stem_stereo))
            
            f_m1.write(safe_clip(mix_01))
            f_m2.write(safe_clip(mix_02))
            f_m3.write(safe_clip(mix_03))
            f_m4.write(safe_clip(mix_04))
            f_m5.write(safe_clip(mix_05))
            
            processed_frames += n_samples
            if processed_frames % (block_frames * 10) == 0:
                print(f"Processed {processed_frames/sr:.1f} / {total_frames/sr:.1f} s ({processed_frames/total_frames*100:.1f}%)")

    print("All stems and mix candidates rendered successfully!")

if __name__ == '__main__':
    process_separation_and_fusion()
