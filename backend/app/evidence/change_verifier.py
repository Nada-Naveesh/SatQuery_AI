"""
SatQuery AI v2 - Evidence-Based Change Verification Engine
Tests change detections through 7 explicit falsification & corroboration rules
before issuing a structured scientific verdict.
"""

from typing import Dict, Any, List, Optional, Tuple
import numpy as np
from PIL import Image
from scipy import ndimage

from backend.app.evidence.schemas import (
    VerificationCheckItem,
    ChangeVerificationReport,
)
from backend.app.processing.alignment import AlignmentResult
from backend.app.processing.cloud_mask import CloudMaskResult
from backend.app.processing.indices import SpectralIndices
from backend.app.processing.change_detection import (
    ChangeClassificationResult,
    CLASS_UNCHANGED,
    CLASS_CLOUD_INVALID,
)


def _sar_to_sigma0_db(arr: np.ndarray) -> np.ndarray:
    """Converts Sentinel-1 RTC / amplitude array (VV channel) to approximate log backscatter in dB."""
    band = arr[:, :, 0].astype(np.float32) if arr.ndim == 3 else arr.astype(np.float32)
    if arr.dtype == np.uint16 or float(np.max(band)) > 255.0:
        amp = np.clip(band / 10000.0, 1e-4, 1.0)
    else:
        amp = np.clip(band / 255.0, 1e-4, 1.0)
    return 10.0 * np.log10(amp ** 2)


def _resize_2d(arr: np.ndarray, target_h: int, target_w: int) -> np.ndarray:
    if arr.shape[:2] == (target_h, target_w):
        return arr
    pil = Image.fromarray(arr.astype(np.float32), mode="F").resize((target_w, target_h), Image.BILINEAR)
    return np.array(pil, dtype=np.float32)


def verify_change_evidence(
    alignment: AlignmentResult,
    cloud_res: CloudMaskResult,
    indices1: SpectralIndices,
    indices2: SpectralIndices,
    change_res: ChangeClassificationResult,
    sar_pre: Optional[np.ndarray] = None,
    sar_post: Optional[np.ndarray] = None,
) -> Tuple[ChangeVerificationReport, Optional[np.ndarray]]:
    """
    Runs the 7-check Evidence-Based Change Verification pipeline.
    Returns (ChangeVerificationReport, sar_delta_db_map or None).
    """
    h, w = change_res.classified_mask.shape
    valid_mask = cloud_res.valid_mask
    changed_mask = (change_res.classified_mask != CLASS_UNCHANGED) & (change_res.classified_mask != CLASS_CLOUD_INVALID)
    changed_px = int(np.sum(changed_mask))
    valid_px = max(1, int(np.sum(valid_mask)))
    changed_pct = (changed_px / valid_px) * 100.0

    checks: List[VerificationCheckItem] = []
    alt_explanations: List[str] = []

    # ------------------------------------------------------------------
    # Check 1: Physical change signal above noise floor
    # ------------------------------------------------------------------
    min_significant_px = max(25, int(0.0005 * valid_px))
    mean_delta_changed = float(np.mean(change_res.spectral_diff[changed_mask])) if changed_px > 0 else 0.0
    if changed_px >= min_significant_px and mean_delta_changed >= 0.045:
        checks.append(VerificationCheckItem(
            check_id="C1", name="Signal Above Noise Floor", status="PASS", passed=True,
            measured_value=f"{changed_px:,} px ({changed_pct:.2f}%), mean Δ={mean_delta_changed:.3f}",
            rule_threshold=f">= {min_significant_px} px and mean Δ >= 0.045",
            explanation="Detected surface transition magnitude exceeds radiometric sensor noise floor."
        ))
    else:
        checks.append(VerificationCheckItem(
            check_id="C1", name="Signal Above Noise Floor", status="FAIL", passed=False,
            measured_value=f"{changed_px:,} px ({changed_pct:.2f}%), mean Δ={mean_delta_changed:.3f}",
            rule_threshold=f">= {min_significant_px} px and mean Δ >= 0.045",
            explanation="No significant spectral or surface difference exceeds the minimum detection threshold."
        ))

    # ------------------------------------------------------------------
    # Check 2: Spatial contiguity & cohesive cluster formation
    # ------------------------------------------------------------------
    cluster_count = 0
    cohesive_ratio = 0.0
    if changed_px > 0:
        labeled, num_comp = ndimage.label(changed_mask, structure=np.ones((3, 3), dtype=bool))
        if num_comp > 0:
            counts = np.bincount(labeled.ravel())[1:]
            cohesive_counts = counts[counts >= 12]
            cluster_count = int(len(cohesive_counts))
            cohesive_ratio = float(np.sum(cohesive_counts) / changed_px)

    if changed_px == 0:
        checks.append(VerificationCheckItem(
            check_id="C2", name="Spatial Contiguity", status="NOT_APPLICABLE", passed=None,
            measured_value="0 clusters", rule_threshold=">= 1 cluster (>=12px), >= 65% cohesive",
            explanation="No changed pixels to evaluate spatial cohesion."
        ))
    elif cluster_count >= 1 and cohesive_ratio >= 0.65:
        checks.append(VerificationCheckItem(
            check_id="C2", name="Spatial Contiguity", status="PASS", passed=True,
            measured_value=f"{cluster_count} cohesive regions ({cohesive_ratio*100:.1f}% cohesive px)",
            rule_threshold=">= 1 cluster (>=12px) and >= 65% cohesive pixels",
            explanation="Change forms contiguous spatial objects rather than isolated salt-and-pepper speckle."
        ))
    else:
        checks.append(VerificationCheckItem(
            check_id="C2", name="Spatial Contiguity", status="WARN", passed=False,
            measured_value=f"{cluster_count} cohesive regions ({cohesive_ratio*100:.1f}% cohesive px)",
            rule_threshold=">= 65% cohesive pixels",
            explanation="Detected pixels are fragmented, increasing risk of sensor noise or texture flicker."
        ))
        alt_explanations.append("Fragmented pixel-level speckle rather than coherent physical land-cover blocks.")

    # ------------------------------------------------------------------
    # Check 3: Cloud & shadow edge bleed test
    # ------------------------------------------------------------------
    cloud_halo_pct = 0.0
    if changed_px > 0 and np.any(cloud_res.mask):
        cloud_halo = ndimage.binary_dilation(cloud_res.mask, structure=np.ones((9, 9), dtype=bool))
        cloud_halo_pct = float(np.sum(changed_mask & cloud_halo) / changed_px) * 100.0

    if changed_px == 0:
        checks.append(VerificationCheckItem(
            check_id="C3", name="Cloud & Shadow Edge Exclusion", status="NOT_APPLICABLE", passed=None,
            measured_value="N/A", rule_threshold="< 35% change adjacent to clouds",
            explanation="No changed pixels detected."
        ))
    elif cloud_halo_pct > 35.0 or cloud_res.cloud_masked_percentage > 50.0:
        checks.append(VerificationCheckItem(
            check_id="C3", name="Cloud & Shadow Edge Exclusion", status="WARN", passed=False,
            measured_value=f"{cloud_halo_pct:.1f}% near cloud borders (scene cloud={cloud_res.cloud_masked_percentage:.1f}%)",
            rule_threshold="< 35% change within 4px cloud halo",
            explanation="Substantial portion of detected change hugs masked clouds; cloud shadows may mimic dark water."
        ))
        alt_explanations.append(
            f"Unmasked cloud shadows or thin cirrus edges ({cloud_halo_pct:.1f}% of change pixels hug cloud boundaries)."
        )
    else:
        checks.append(VerificationCheckItem(
            check_id="C3", name="Cloud & Shadow Edge Exclusion", status="PASS", passed=True,
            measured_value=f"{cloud_halo_pct:.1f}% near cloud borders",
            rule_threshold="< 35% change within 4px cloud halo",
            explanation="Detected changes are spatially decoupled from masked cloud margins."
        ))

    # ------------------------------------------------------------------
    # Check 4: Seasonal phenology & global illumination drift test
    # ------------------------------------------------------------------
    bg_mask = valid_mask & (~changed_mask)
    if changed_px > 0 and np.any(bg_mask):
        bg_bright_shift = abs(float(np.median(indices2.brightness[bg_mask]) - np.median(indices1.brightness[bg_mask])))
        fg_bright_shift = abs(float(np.median(indices2.brightness[changed_mask]) - np.median(indices1.brightness[changed_mask])))
        bg_ndvi_shift = abs(float(np.median(indices2.ndvi[bg_mask]) - np.median(indices1.ndvi[bg_mask])))
        fg_ndvi_shift = abs(float(np.median(indices2.ndvi[changed_mask]) - np.median(indices1.ndvi[changed_mask])))
        fg_ndwi_shift = abs(float(np.median(indices2.ndwi[changed_mask]) - np.median(indices1.ndwi[changed_mask])))
        contrast_ratio = max(fg_bright_shift, fg_ndvi_shift, fg_ndwi_shift) / max(0.015, max(bg_bright_shift, bg_ndvi_shift))

        # Check for multiplicative solar exposure/gain drift where structural spatial pattern & spectral ratios are unchanged
        b1_fg = indices1.brightness[changed_mask]
        b2_fg = indices2.brightness[changed_mask]
        fg_corr = float(np.corrcoef(b1_fg, b2_fg)[0, 1]) if b1_fg.size > 10 and float(np.std(b1_fg)) > 1e-5 and float(np.std(b2_fg)) > 1e-5 else 0.0
        is_multiplicative_exposure_only = (fg_corr >= 0.96) and (fg_ndvi_shift < 0.025) and (fg_ndwi_shift < 0.025)

        if is_multiplicative_exposure_only:
            checks.append(VerificationCheckItem(
                check_id="C4", name="Seasonal & Illumination Drift Test", status="WARN", passed=False,
                measured_value=f"Luminance r={fg_corr:.3f}, ΔNDVI={fg_ndvi_shift:.3f}, ΔNDWI={fg_ndwi_shift:.3f}",
                rule_threshold="Genuine physical transition (not pure exposure scaling)",
                explanation="Brightness changed uniformly/multiplicatively without normalized index shift (ΔNDVI/ΔNDWI ≈ 0); solar gain or exposure difference likely."
            ))
            alt_explanations.append(
                "Solar illumination angle or radiometric exposure scaling without real land-cover transition."
            )
        elif contrast_ratio < 1.35 and (bg_bright_shift > 0.05 or bg_ndvi_shift > 0.12):
            checks.append(VerificationCheckItem(
                check_id="C4", name="Seasonal & Illumination Drift Test", status="WARN", passed=False,
                measured_value=f"BG drift Δbright={bg_bright_shift:.3f}, ΔNDVI={bg_ndvi_shift:.3f}; FG/BG ratio={contrast_ratio:.2f}x",
                rule_threshold="Localized FG/BG shift ratio >= 1.35x",
                explanation="Background terrain shifted strongly; illumination angle or seasonal crop phenology may explain differences."
            ))
            alt_explanations.append(
                "Seasonal vegetation phenology or solar illumination differences between acquisition dates."
            )
        else:
            checks.append(VerificationCheckItem(
                check_id="C4", name="Seasonal & Illumination Drift Test", status="PASS", passed=True,
                measured_value=f"FG/BG contrast ratio={contrast_ratio:.2f}x (BG Δbright={bg_bright_shift:.3f})",
                rule_threshold="Localized FG/BG shift ratio >= 1.35x",
                explanation="Detected region shifts significantly more than unchanged background, ruling out global exposure drift."
            ))
    else:
        checks.append(VerificationCheckItem(
            check_id="C4", name="Seasonal & Illumination Drift Test", status="NOT_APPLICABLE", passed=None,
            measured_value="N/A", rule_threshold="FG/BG contrast >= 1.35x",
            explanation="Requires both changed and unchanged valid background pixels."
        ))

    # ------------------------------------------------------------------
    # Check 5: Misregistration edge-ring artifact test
    # ------------------------------------------------------------------
    # Detect whether change pixels are mostly thin hollow rings hugging T1 intensity edges
    t1_gray = alignment.scene1.true_color.mean(axis=2).astype(np.float32) / 255.0
    gx = ndimage.sobel(t1_gray, axis=1)
    gy = ndimage.sobel(t1_gray, axis=0)
    grad_mag = np.hypot(gx, gy)
    edge_thresh = float(np.percentile(grad_mag, 82)) if grad_mag.size > 0 else 0.1
    edge_zone = grad_mag > max(0.05, edge_thresh)

    if changed_px > 0:
        edge_overlap_pct = float(np.sum(changed_mask & edge_zone) / changed_px) * 100.0
        uncorrected_shift = 0.0 if alignment.shift_corrected else alignment.shift_magnitude_px
        if uncorrected_shift > 3.5 or edge_overlap_pct > 72.0:
            checks.append(VerificationCheckItem(
                check_id="C5", name="Misregistration Edge-Ring Check", status="WARN", passed=False,
                measured_value=f"FFT shift={uncorrected_shift:.2f}px, edge-overlap={edge_overlap_pct:.1f}%",
                rule_threshold="Residual shift <= 3.5px and edge-overlap <= 72%",
                explanation="High proportion of change pixels align along static T1 structural edges, consistent with spatial offset."
            ))
            alt_explanations.append(
                f"Sub-pixel/geometric misregistration creating false border rings ({edge_overlap_pct:.1f}% along T1 edges)."
            )
        else:
            checks.append(VerificationCheckItem(
                check_id="C5", name="Misregistration Edge-Ring Check", status="PASS", passed=True,
                measured_value=f"Residual shift={uncorrected_shift:.2f}px, edge-overlap={edge_overlap_pct:.1f}%",
                rule_threshold="Residual shift <= 3.5px and edge-overlap <= 72%",
                explanation="Changes occupy filled spatial interiors rather than edge halos from misregistration."
            ))
    else:
        checks.append(VerificationCheckItem(
            check_id="C5", name="Misregistration Edge-Ring Check", status="PASS", passed=True,
            measured_value=f"FFT shift={alignment.shift_magnitude_px:.2f}px",
            rule_threshold="Residual shift <= 3.5px",
            explanation="No misregistration-induced false change detected."
        ))

    # ------------------------------------------------------------------
    # Check 6: Independent Second-Sensor Corroboration (Sentinel-1 C-Band SAR)
    # ------------------------------------------------------------------
    sar_delta_db_map: Optional[np.ndarray] = None
    sar_status = "NOT_AVAILABLE_SINGLE_SENSOR"
    sar_summary = (
        "No co-registered Sentinel-1 SAR pair was supplied for this time window. "
        "Observation is derived from optical data alone and cannot be independently corroborated by radar."
    )

    if sar_pre is not None and sar_post is not None and changed_px > 0:
        db_pre = _resize_2d(_sar_to_sigma0_db(sar_pre), h, w)
        db_post = _resize_2d(_sar_to_sigma0_db(sar_post), h, w)
        sar_delta_db_map = db_post - db_pre

        water_mask = change_res.water_increase_mask
        built_mask = change_res.builtup_mask

        # Evaluate SAR backscatter agreement against dominant physical transition
        if int(np.sum(water_mask)) >= 15:
            target_mask = water_mask
            target_name = "water expansion"
            fg_sar_delta = float(np.mean(sar_delta_db_map[target_mask]))
            bg_sar_delta = float(np.mean(sar_delta_db_map[bg_mask])) if np.any(bg_mask) else 0.0
            fg_sar_post_db = float(np.mean(db_post[target_mask]))
            bg_sar_post_db = float(np.mean(db_post[bg_mask])) if np.any(bg_mask) else -10.5
            sar_contrast_db = fg_sar_post_db - bg_sar_post_db

            backscatter_drop_pct = float(np.mean(sar_delta_db_map[target_mask] < -1.0)) * 100.0
            specular_water_pct = float(np.mean(db_post[target_mask] < -13.0)) * 100.0

            if backscatter_drop_pct >= 35.0 and (fg_sar_delta - bg_sar_delta) <= -1.0:
                sar_status = "CORROBORATED"
                sar_summary = (
                    f"Independent Sentinel-1 SAR corroborates {target_name} via temporal backscatter drop: "
                    f"{backscatter_drop_pct:.1f}% of pixels dropped < -1.0 dB (mean Δσ0={fg_sar_delta:+.2f} dB vs bg {bg_sar_delta:+.2f} dB; "
                    f"post σ0={fg_sar_post_db:.2f} dB)."
                )
                checks.append(VerificationCheckItem(
                    check_id="C6", name="Independent SAR Sensor Corroboration", status="PASS", passed=True,
                    measured_value=f"Δσ0={fg_sar_delta:+.2f} dB ({backscatter_drop_pct:.1f}% dropped; post={fg_sar_post_db:.2f} dB)",
                    rule_threshold=">= 35% drop < -1 dB or >= 55% post σ0 < -13 dB with <= -2 dB land contrast",
                    explanation=sar_summary
                ))
            elif specular_water_pct >= 55.0 and sar_contrast_db <= -2.0:
                sar_status = "CORROBORATED"
                sar_summary = (
                    f"Post-event Sentinel-1 SAR exhibits strong dark specular water signature "
                    f"(σ0_post={fg_sar_post_db:.2f} dB vs land {bg_sar_post_db:.2f} dB, contrast {sar_contrast_db:+.2f} dB; "
                    f"{specular_water_pct:.1f}% < -13 dB; {backscatter_drop_pct:.1f}% dropped < -1 dB from pre-SAR baseline)."
                )
                checks.append(VerificationCheckItem(
                    check_id="C6", name="Independent SAR Sensor Corroboration", status="PASS", passed=True,
                    measured_value=f"post σ0={fg_sar_post_db:.2f} dB ({sar_contrast_db:+.2f} dB vs land, {specular_water_pct:.1f}% specular)",
                    rule_threshold=">= 55% post σ0 < -13 dB and <= -2.0 dB contrast vs background land",
                    explanation=sar_summary
                ))
            else:
                sar_status = "WEAK_OR_CONFLICTING"
                sar_summary = (
                    f"Sentinel-1 SAR shows weak/conflicting backscatter in optical {target_name} zones "
                    f"(Δσ0={fg_sar_delta:+.2f} dB, post={fg_sar_post_db:.2f} dB vs land {bg_sar_post_db:.2f} dB; "
                    f"{backscatter_drop_pct:.1f}% drop, {specular_water_pct:.1f}% < -13 dB)."
                )
                checks.append(VerificationCheckItem(
                    check_id="C6", name="Independent SAR Sensor Corroboration", status="WARN", passed=False,
                    measured_value=f"Δσ0={fg_sar_delta:+.2f} dB, post={fg_sar_post_db:.2f} dB",
                    rule_threshold=">= 35% drop < -1 dB or >= 55% specular (< -13 dB)",
                    explanation=sar_summary
                ))
                alt_explanations.append("Optical water signature is only weakly corroborated by C-band SAR (possible flooded vegetation / wind roughness).")
        elif int(np.sum(built_mask)) >= 15:
            fg_sar_delta = float(np.mean(sar_delta_db_map[built_mask]))
            bg_sar_delta = float(np.mean(sar_delta_db_map[bg_mask])) if np.any(bg_mask) else 0.0
            if (fg_sar_delta - bg_sar_delta) >= 0.8:
                sar_status = "CORROBORATED"
                sar_summary = f"Sentinel-1 SAR shows dihedral backscatter increase (+{fg_sar_delta - bg_sar_delta:.2f} dB above background) over built-up zone."
                checks.append(VerificationCheckItem(
                    check_id="C6", name="Independent SAR Sensor Corroboration", status="PASS", passed=True,
                    measured_value=f"Δσ0={fg_sar_delta:+.2f} dB",
                    rule_threshold="Relative Δσ0 >= +0.8 dB",
                    explanation=sar_summary
                ))
            else:
                sar_status = "WEAK_OR_CONFLICTING"
                sar_summary = f"Sentinel-1 SAR backscatter shift ({fg_sar_delta:+.2f} dB) does not strongly corroborate optical structural change."
                checks.append(VerificationCheckItem(
                    check_id="C6", name="Independent SAR Sensor Corroboration", status="WARN", passed=False,
                    measured_value=f"Δσ0={fg_sar_delta:+.2f} dB",
                    rule_threshold="Relative Δσ0 >= +0.8 dB",
                    explanation=sar_summary
                ))
        else:
            checks.append(VerificationCheckItem(
                check_id="C6", name="Independent SAR Sensor Corroboration", status="NOT_APPLICABLE", passed=None,
                measured_value="SAR loaded; no dominant water/built-up mask",
                rule_threshold=">= 15 water or built-up pixels",
                explanation="Sentinel-1 SAR loaded, but detected change class is primarily vegetation/minor shift."
            ))
    else:
        checks.append(VerificationCheckItem(
            check_id="C6", name="Independent SAR Sensor Corroboration", status="NOT_APPLICABLE", passed=None,
            measured_value="Single-sensor analysis only",
            rule_threshold="Co-registered Sentinel-1 pre/post SAR pair",
            explanation=sar_summary
        ))

    # ------------------------------------------------------------------
    # Check 7: Multispectral Band Fidelity (NIR vs Visible RGB Proxy)
    # ------------------------------------------------------------------
    if indices1.has_true_nir and indices2.has_true_nir:
        checks.append(VerificationCheckItem(
            check_id="C7", name="True Spectral Band Physics", status="PASS", passed=True,
            measured_value="B02, B03, B04, B08 (NIR) verified",
            rule_threshold="Near-Infrared (B08) required for true NDVI/NDWI",
            explanation="Physical McFeeters NDWI and Rouse NDVI computed from genuine 16-bit NIR reflectance."
        ))
    else:
        checks.append(VerificationCheckItem(
            check_id="C7", name="True Spectral Band Physics", status="WARN", passed=False,
            measured_value="Visible RGB only (no NIR/SWIR)",
            rule_threshold="Near-Infrared (B08) required for true NDVI/NDWI",
            explanation="True NIR band unavailable; indices are uncalibrated visible RGB approximations."
        ))
        alt_explanations.append("True NIR/SWIR bands absent; RGB proxies cannot reliably separate dark tarmac/shadows from shallow water.")

    # ------------------------------------------------------------------
    # Rule-based Final Verdict Assignment
    # ------------------------------------------------------------------
    passed_cnt = sum(1 for c in checks if c.status == "PASS")
    fail_cnt = sum(1 for c in checks if c.status == "FAIL")
    warn_cnt = sum(1 for c in checks if c.status == "WARN")

    c1_pass = checks[0].status == "PASS"
    c2_pass = checks[1].status == "PASS"
    c3_pass = checks[2].status == "PASS"
    c4_pass = checks[3].status in ("PASS", "NOT_APPLICABLE")
    c5_pass = checks[4].status == "PASS"
    c7_pass = checks[6].status == "PASS"

    if not c1_pass:
        verdict = "No supported change detected"
        rationale = "Detected pixel differences did not exceed the minimum spatial & radiometric noise floor."
    elif c1_pass and c2_pass and c3_pass and c4_pass and c5_pass and c7_pass and (sar_status == "CORROBORATED" or (warn_cnt == 0)):
        verdict = "Verified change candidate"
        rationale = (
            "Cohesive localized change passed signal, spatial contiguity, cloud-exclusion, "
            "registration edge-ring, and true NIR spectral physics checks"
            + (" with independent Sentinel-1 SAR corroboration." if sar_status == "CORROBORATED" else ".")
        )
    elif "solar illumination" in checks[3].explanation.lower() or "exposure" in checks[3].explanation.lower():
        verdict = "Inconclusive observation"
        rationale = (
            "Detected brightness difference correlates strongly with multiplicative exposure/illumination scaling "
            "without significant normalized spectral index change (ΔNDVI/ΔNDWI ≈ 0)."
        )
    elif c1_pass and (fail_cnt == 0) and warn_cnt <= 2:
        verdict = "Probable change"
        rationale = (
            f"Localized change exceeds detection thresholds, with {warn_cnt} cautionary flag(s) "
            "(e.g., missing NIR band, single-sensor mode, or partial cloud/drift warning)."
        )
    else:
        verdict = "Inconclusive observation"
        rationale = (
            "Potential differences were observed, but verification flags (clouds, fragmentation, "
            "misregistration edges, seasonal drift, or conflicting SAR backscatter) prevent confident confirmation."
        )

    if not alt_explanations and verdict != "No supported change detected":
        alt_explanations.append("Sub-resolution mixed pixels or moisture variation along wet soil banks.")

    return ChangeVerificationReport(
        verdict=verdict,
        verdict_rationale=rationale,
        sar_corroboration_status=sar_status,
        sar_corroboration_summary=sar_summary,
        checks=checks,
        checks_passed_count=passed_cnt,
        checks_failed_count=fail_cnt,
        checks_warn_count=warn_cnt,
        alternative_explanations=alt_explanations,
        spatial_clusters_count=cluster_count,
    ), sar_delta_db_map
