import json
import hashlib
import os

def audit():
    output_dir = "/home/ubuntu/hatim/output"
    
    # 1. SHA-256 validation
    aac_path = "/home/ubuntu/hatim/Hatim EP 01.aac"
    flac_path = "/home/ubuntu/hatim/Hatim_EP_01.flac"
    
    with open(aac_path, "rb") as f:
        aac_hash = hashlib.sha256(f.read()).hexdigest()
    with open(flac_path, "rb") as f:
        flac_hash = hashlib.sha256(f.read()).hexdigest()
        
    audit_findings = []
    
    # Check source_metadata.json
    with open(os.path.join(output_dir, "source_metadata.json")) as f:
        src_meta = json.load(f)
    if "sha256" in src_meta and src_meta["sha256"] != aac_hash:
        audit_findings.append({
            "target": "source_metadata.json",
            "issue": "Missing or placeholder SHA-256 digest",
            "previous_value": src_meta.get("sha256"),
            "corrected_value_aac": aac_hash,
            "corrected_value_flac": flac_hash,
            "severity": "Medium",
            "status": "Corrected in Phase 8"
        })
        
    # Check binary version discrepancy
    with open(os.path.join(output_dir, "environment.json")) as f:
        env_meta = json.load(f)
    with open(os.path.join(output_dir, "oaa_raw.json")) as f:
        oaa_raw = json.load(f)
        
    cli_ver = env_meta["open_audio_analyzer"]["cli_binary_version"]
    build_type = env_meta["open_audio_analyzer"]["build_type"]
    audit_findings.append({
        "target": "environment.json vs oaa_raw.json",
        "issue": "Analyzer binary version string (0.11.0) differs from GitHub release tag (v0.16.0)",
        "explanation": "GitHub Release v0.16.0 packages an internal bundle that reports 'Open Audio Analyzer 0.11.0' on CLI invocation (--version). This reflects an internal tool/package version rather than the release tag.",
        "binary_version": cli_ver,
        "release_tag": build_type,
        "severity": "Low (Informational)",
        "status": "Documented and clarified"
    })
    
    # Check L/R balance discrepancy during simultaneous activity vs narrative
    with open(os.path.join(output_dir, "channel_activity_stats.json")) as f:
        ch_stats = json.load(f)
    with open(os.path.join(output_dir, "stereo_metrics.json")) as f:
        st_metrics = json.load(f)
        
    mean_delta_both = ch_stats["when_both_active"]["mean_delta_lr_dB"] # +1.78 dB
    global_delta_lr = st_metrics["channel_rms"]["delta_LR_dB"] # -3.60 dB
    
    audit_findings.append({
        "target": "stereo_metrics.json vs channel_activity_stats.json vs analysis_report.md",
        "issue": "Sign and interpretation discrepancy of Delta_LR during simultaneous activity",
        "detail": f"Global Delta_LR = 20*log10(RMS_L/RMS_R) is -3.60 dB (Right exceeds Left by 3.60 dB). However, when both channels are active (> -50 dBFS), channel_activity_stats reported mean Delta_LR = +1.78 dB (Left exceeds Right by 1.78 dB, or Delta_LR was defined with inverted sign in narrative). Narrative stated 'Left channel trails by -1.78 dB', but the mathematical sign was positive +1.78 dB.",
        "corrected_understanding": "During periods of simultaneous activity, Left channel RMS is actually slightly louder (+1.78 dB higher) than Right on average. The overall negative global imbalance (-3.60 dB) is driven almost entirely by the Left channel dropouts (Left silent for 48.6% of the time, pulling down integrated RMS).",
        "severity": "High (Substantive interpretation error)",
        "status": "Clarified and resolved"
    })
    
    # Check delay/drift values reliability under near-zero correlation
    audit_findings.append({
        "target": "stereo_metrics.json (time_alignment_and_drift)",
        "issue": "Reported sample delay and linear drift metrics are statistically meaningless",
        "detail": "Cross-correlation peak amplitudes in windowed measurements are extremely weak (0.008 to 0.126 in 9 of 10 windows; mean peak r < 0.08). The computed drift slope (alpha = 0.30 samples/sec, 6.81 ppm) and mean lag (-81.3 samples) are random noise peaks of uncoupled signals, not true inter-channel physical delay or clock drift.",
        "action": "Delay and drift must be marked invalid/unreliable and no time alignment correction should ever be performed based on them.",
        "severity": "High",
        "status": "Invalidated in Phase 8"
    })
    
    # Check matrix decoder validity
    with open(os.path.join(output_dir, "matrix_assessment.json")) as f:
        mat_meta = json.load(f)
    audit_findings.append({
        "target": "matrix_assessment.json",
        "issue": "FFmpeg 'surround' filter is a generic psychoacoustic/energy upmixer, not a certified Dolby Pro Logic Lt/Rt matrix decoder",
        "detail": "The FFmpeg surround filter derives center and surrounds using generic energy panning and frequency cutoffs rather than certified phase-quadrature steering logic (e.g. Hilbert 90-degree shift networks and VCA steering of active Dolby Pro Logic). While it proved that uncorrelated stereo leaks into surrounds, it cannot serve as a rigorous compliance decoder test.",
        "severity": "Medium",
        "status": "Decoder verification marked as 'generic_upmixer_only; formal matrix decoder not_performed'"
    })
    
    # Check synthetic test coverage
    with open(os.path.join(output_dir, "verification_synthetic.json")) as f:
        synth_meta = json.load(f)
    audit_findings.append({
        "target": "verification_synthetic.json",
        "issue": "Synthetic tests did not include explicit tests for intermittent dropout, intentionally distinct content, or matrix-encoded synthetic material",
        "detail": "While identical, inverted, gain, sample delay, independent signals, and LP filtering were tested, synthetic validation lacked explicit coverage of time-varying intermittent dropout and true synthetic matrix encoding.",
        "severity": "Medium",
        "status": "Expanded synthetic test suite implemented in Phase 8"
    })
    
    report_audit = {
        "audit_timestamp": "2026-11-09T19:07:00Z",
        "files_audited": [
            "analysis_report.md",
            "channel_activity_stats.json",
            "diagnosis.json",
            "environment.json",
            "matrix_assessment.json",
            "oaa_raw.json",
            "repair_plan.json",
            "source_metadata.json",
            "stereo_metrics.json",
            "verification_synthetic.json"
        ],
        "findings": audit_findings,
        "true_checksums": {
            "aac_sha256": aac_hash,
            "flac_sha256": flac_hash
        }
    }
    
    with open(os.path.join(output_dir, "phase8_report_audit.json"), "w") as f:
        json.dump(report_audit, f, indent=2)
    print("phase8_report_audit.json successfully generated.")

if __name__ == "__main__":
    audit()
