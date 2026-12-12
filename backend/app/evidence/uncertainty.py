"""
SatQuery AI v2 - Transparent Uncertainty & Evidence-Strength Assessor
Replaces uncalibrated "confidence percentages" with an itemized, deterministic
Evidence Strength Score (0-100) that explicitly states what reduced or raised it.
"""

from typing import List
from backend.app.evidence.schemas import (
    SceneProvenance,
    QualityGateReport,
    ChangeVerificationReport,
    EvidenceStrengthFactor,
    EvidenceStrengthAssessment,
)


def assess_evidence_strength(
    prov1: SceneProvenance,
    prov2: SceneProvenance,
    quality_gate: QualityGateReport,
    verification: ChangeVerificationReport,
) -> EvidenceStrengthAssessment:
    """
    Computes an itemized deterministic Evidence Strength Index [0, 100].
    Explicitly NOT a calibrated Bayesian or statistical probability.
    """
    factors: List[EvidenceStrengthFactor] = []

    # 1. Atmospheric clarity / valid pixels (max 20)
    valid_pct = quality_gate.valid_pixel_pct
    f_cloud = round((valid_pct / 100.0) * 20.0, 1)
    factors.append(EvidenceStrengthFactor(
        factor_name="Atmospheric Clarity & Valid Data",
        score_contribution=f_cloud,
        max_possible=20.0,
        raw_observation=f"{valid_pct:.1f}% clear pixels ({quality_gate.cloud_masked_pct:.1f}% masked)",
        rationale="Penalizes cloud/shadow/nodata obscuration linearly."
    ))

    # 2. Geometric co-registration & overlap (max 20)
    shift = 0.0 if any("auto-corrected" in c.detail for c in quality_gate.checks) else quality_gate.alignment_shift_px
    overlap_term = (quality_gate.overlap_percentage / 100.0) * 10.0
    shift_term = max(0.0, 10.0 - shift * 2.0)
    f_align = round(overlap_term + shift_term, 1)
    factors.append(EvidenceStrengthFactor(
        factor_name="Alignment & Footprint Overlap",
        score_contribution=f_align,
        max_possible=20.0,
        raw_observation=f"{quality_gate.overlap_percentage:.1f}% overlap, residual FFT shift={shift:.2f} px",
        rationale="Rewards verified spatial overlap and low phase-correlation drift."
    ))

    # 3. Spectral band & georeferencing fidelity (max 20)
    both_nir = prov1.has_true_nir and prov2.has_true_nir
    both_georef = prov1.is_georeferenced and prov2.is_georeferenced
    f_sensor = (12.0 if both_nir else 4.0) + (8.0 if both_georef else 0.0)
    factors.append(EvidenceStrengthFactor(
        factor_name="Sensor Spectral & CRS Fidelity",
        score_contribution=round(f_sensor, 1),
        max_possible=20.0,
        raw_observation=f"NIR={'Yes (B08)' if both_nir else 'No (RGB proxy)'}, GeoTIFF CRS={'Yes' if both_georef else 'No'}",
        rationale="True 16-bit NIR/B08 + GeoTIFF pixel scale provide stronger physical evidence than RGB heuristics."
    ))

    # 4. Spatial stability & falsification checks (max 25)
    # Checks C1 (signal), C2 (contiguity), C3 (cloud edge), C4 (drift), C5 (edge ring)
    core_checks = [c for c in verification.checks if c.check_id in ("C1", "C2", "C3", "C4", "C5")]
    f_checks = 0.0
    for c in core_checks:
        if c.status == "PASS":
            f_checks += 5.0
        elif c.status == "WARN":
            f_checks += 2.0
    f_checks = round(f_checks, 1)
    factors.append(EvidenceStrengthFactor(
        factor_name="Falsification Checks (Noise, Cohesion, Shadows, Drift, Edges)",
        score_contribution=f_checks,
        max_possible=25.0,
        raw_observation=f"{verification.checks_passed_count} passed, {verification.checks_warn_count} warn, {verification.checks_failed_count} failed",
        rationale="5 points per passed falsification test; partial credit on warnings."
    ))

    # 5. Independent cross-sensor corroboration (max 15)
    if verification.sar_corroboration_status == "CORROBORATED":
        f_sar = 15.0
    elif verification.sar_corroboration_status == "WEAK_OR_CONFLICTING":
        f_sar = 3.0
    else:
        f_sar = 5.0  # Single-sensor baseline without independent radar check
    factors.append(EvidenceStrengthFactor(
        factor_name="Independent Cross-Sensor Corroboration (Sentinel-1 SAR)",
        score_contribution=f_sar,
        max_possible=15.0,
        raw_observation=verification.sar_corroboration_status,
        rationale="Full points only when an independent radar sensor confirms the optical surface transition."
    ))

    total_score = round(min(100.0, max(0.0, sum(f.score_contribution for f in factors))), 1)

    if total_score >= 78.0 and verification.verdict == "Verified change candidate":
        tier = "Strong Evidence"
    elif total_score >= 52.0:
        tier = "Moderate Evidence"
    else:
        tier = "Weak / Cautionary Evidence"

    low_factors = [f.factor_name for f in factors if f.score_contribution < (f.max_possible * 0.7)]
    if low_factors:
        expl = f"Evidence Strength {total_score}/100 ({tier}). Score reduced primarily by: {', '.join(low_factors)}."
    else:
        expl = f"Evidence Strength {total_score}/100 ({tier}). All spectral, geometric, atmospheric, and corroboration factors scored strongly."

    return EvidenceStrengthAssessment(
        evidence_strength_score=total_score,
        evidence_tier=tier,
        is_calibrated_probability=False,
        calibration_disclosure=(
            "This Evidence Strength Index (0-100) summarizes deterministic data-quality, registration, "
            "spectral-physics, and cross-sensor checks. It is NOT a statistically calibrated posterior probability."
        ),
        factors=factors,
        explanation=expl,
    )
