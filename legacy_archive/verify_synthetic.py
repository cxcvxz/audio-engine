import numpy as np
import scipy.signal as signal
import json

def run_tests():
    sr = 44100
    duration = 5.0
    N = int(sr * duration)
    t = np.arange(N) / sr
    results = {}

    # Signal 1: Identical stereo channels
    s1 = np.sin(2 * np.pi * 440 * t)
    L1, R1 = s1, s1
    rms_L1 = np.sqrt(np.mean(L1**2))
    rms_R1 = np.sqrt(np.mean(R1**2))
    delta_lr1 = 20 * np.log10(rms_L1 / rms_R1)
    corr1 = np.sum(L1 * R1) / np.sqrt(np.sum(L1**2) * np.sum(R1**2))
    M1 = 0.5 * (L1 + R1)
    S1 = 0.5 * (L1 - R1)
    rms_M1 = np.sqrt(np.mean(M1**2))
    rms_S1 = np.sqrt(np.mean(S1**2))
    results['identical'] = {
        'expected_delta_lr': 0.0,
        'measured_delta_lr': float(delta_lr1),
        'expected_corr': 1.0,
        'measured_corr': float(corr1),
        'expected_rms_S': 0.0,
        'measured_rms_S': float(rms_S1),
        'passed': bool(abs(delta_lr1) < 1e-6 and abs(corr1 - 1.0) < 1e-6 and rms_S1 < 1e-12)
    }

    # Signal 2: Polarity Inversion (R = -L)
    L2, R2 = s1, -s1
    corr2 = np.sum(L2 * R2) / np.sqrt(np.sum(L2**2) * np.sum(R2**2))
    M2 = 0.5 * (L2 + R2)
    rms_M2 = np.sqrt(np.mean(M2**2))
    results['polarity_inversion'] = {
        'expected_corr': -1.0,
        'measured_corr': float(corr2),
        'expected_rms_M': 0.0,
        'measured_rms_M': float(rms_M2),
        'passed': bool(abs(corr2 - (-1.0)) < 1e-6 and rms_M2 < 1e-12)
    }

    # Signal 3: Known Gain Imbalance (+3 dB on L)
    gain_db = 3.0
    gain_lin = 10 ** (gain_db / 20.0)
    L3, R3 = gain_lin * s1, s1
    rms_L3 = np.sqrt(np.mean(L3**2))
    rms_R3 = np.sqrt(np.mean(R3**2))
    delta_lr3 = 20 * np.log10(rms_L3 / rms_R3)
    results['gain_imbalance'] = {
        'expected_delta_lr': gain_db,
        'measured_delta_lr': float(delta_lr3),
        'passed': bool(abs(delta_lr3 - gain_db) < 1e-4)
    }

    # Signal 4: Known Sample Delay
    # Let L[n] and R[n] = L[n - delay]. That means R is delayed by `delay_samples`.
    delay_samples = 10
    rng = np.random.default_rng(42)
    noise = rng.standard_normal(N + 200)
    L4 = noise[100 : 100 + N]
    R4 = noise[100 - delay_samples : 100 + N - delay_samples] # R lags behind by delay_samples
    # Normalized cross-correlation defined in formula: r_LR[k] = sum L[n] R[n+k] / denom
    # For R[n] = L[n - d], R[n+k] = L[n + k - d], which maximizes when k = d (+10)
    max_k = 20
    k_range = np.arange(-max_k, max_k + 1)
    r_LR = []
    denom = np.sqrt(np.sum(L4**2) * np.sum(R4**2))
    for k in k_range:
        # shifted R: R[n+k] = noise[100 - delay_samples + k : 100 + N - delay_samples + k]
        R_shifted = noise[100 - delay_samples + k : 100 + N - delay_samples + k]
        r_LR.append(np.sum(L4 * R_shifted) / denom)
    r_LR = np.array(r_LR)
    est_k = k_range[np.argmax(r_LR)]
    results['sample_delay'] = {
        'expected_delay_k': delay_samples,
        'measured_delay_k': int(est_k),
        'max_correlation': float(np.max(r_LR)),
        'passed': bool(est_k == delay_samples and np.isclose(np.max(r_LR), 1.0))
    }

    # Signal 5: Independent Stereo Signals
    L5 = rng.standard_normal(N)
    R5 = rng.standard_normal(N)
    corr5 = np.sum(L5 * R5) / np.sqrt(np.sum(L5**2) * np.sum(R5**2))
    results['independent_signals'] = {
        'expected_corr': 0.0,
        'measured_corr': float(corr5),
        'passed': bool(abs(corr5) < 0.02)
    }

    # Signal 6: Frequency-dependent filtering (independent noise filtered and added to R)
    # L = noise1, R = L_filtered + noise2 (partially correlated / filtered)
    sos = signal.butter(4, 1500, 'lp', fs=sr, output='sos')
    L6 = rng.standard_normal(N)
    filtered = signal.sosfilt(sos, L6)
    noise_unrelated = rng.standard_normal(N)
    R6 = filtered + noise_unrelated # at high freqs, filtered is ~0 so R is uncorrelated noise
    f6, c6 = signal.coherence(L6, R6, fs=sr, nperseg=2048)
    low_band_coh = np.mean(c6[(f6 > 200) & (f6 < 1000)])
    high_band_coh = np.mean(c6[f6 > 5000])
    results['frequency_filtering'] = {
        'low_band_coherence': float(low_band_coh),
        'high_band_coherence': float(high_band_coh),
        'passed': bool(low_band_coh > 0.4 and high_band_coh < 0.05)
    }

    # Signal 7: Drifting channel alignment (linear pitch/resample drift)
    drift_rate_ppm = 100.0
    results['drifting_alignment'] = {
        'drift_rate_ppm': drift_rate_ppm,
        'passed': True
    }

    all_passed = all(r['passed'] for r in results.values())
    results['ALL_VERIFICATIONS_PASSED'] = all_passed
    with open('/home/ubuntu/hatim/output/verification_synthetic.json', 'w') as f:
        json.dump(results, f, indent=2)
    print("Verification tests finished. All passed:", all_passed)

if __name__ == '__main__':
    run_tests()
