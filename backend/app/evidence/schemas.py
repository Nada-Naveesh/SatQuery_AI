"""
Pydantic Schemas for Evidence-First Satellite Intelligence (SatQuery AI v2).
Strictly distinguishes source observations, calculated measurements,
model predictions, and AI-generated interpretive summaries.
"""

from typing import List, Dict, Any, Optional, Literal
from pydantic import BaseModel, Field


class SceneProvenance(BaseModel):
    """Verifiable metadata & cryptographic checksum for a single satellite scene."""
    role: Literal["T1_BASELINE", "T2_FOLLOWUP", "SAR_PRE", "SAR_POST", "SINGLE_SCENE"]
    provider: Optional[str] = None
    mission: Optional[str] = None
    sensor: Optional[str] = None
    product_id: Optional[str] = None
    scene_id: Optional[str] = None
    acquisition_datetime: Optional[str] = None
    processing_level: Optional[str] = None
    cloud_cover_pct: Optional[float] = None
    crs: Optional[str] = None
    epsg: Optional[int] = None
    spatial_resolution_m: Optional[float] = None
    pixel_width_m: Optional[float] = None
    pixel_height_m: Optional[float] = None
    dimensions: List[int] = Field(default_factory=list)
    bands: List[str] = Field(default_factory=list)
    bbox: Optional[List[float]] = None
    is_georeferenced: bool = False
    has_true_nir: bool = False
    retrieval_source: str
    sha256_checksum: str
    missing_metadata_fields: List[str] = Field(default_factory=list)


class QualityCheckItem(BaseModel):
    """Single deterministic check inside the Satellite Data Quality Gate."""
    check_name: str
    status: Literal["PASS", "WARN", "FAIL"]
    measured_value: str
    criterion: str
    detail: str


class QualityGateReport(BaseModel):
    """Pre-analysis suitability verdict for a multi-temporal or cross-sensor scene set."""
    suitability: Literal["SUITABLE", "SUITABLE_WITH_WARNINGS", "UNSUITABLE"]
    can_compute_physical_area: bool
    can_compute_spectral_indices: bool
    alignment_dx_px: float = 0.0
    alignment_dy_px: float = 0.0
    alignment_shift_px: float = 0.0
    phase_correlation_peak: float = 0.0
    overlap_percentage: float = 100.0
    cloud_masked_pct: float = 0.0
    valid_pixel_pct: float = 100.0
    checks: List[QualityCheckItem] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    blocking_reasons: List[str] = Field(default_factory=list)


class VerificationCheckItem(BaseModel):
    """One falsification or corroboration test inside the Change Verification Engine."""
    check_id: str
    name: str
    status: Literal["PASS", "WARN", "FAIL", "NOT_APPLICABLE"]
    passed: Optional[bool] = None
    measured_value: str
    rule_threshold: str
    explanation: str


class ChangeVerificationReport(BaseModel):
    """Structured result of the 7-check evidence verification pipeline."""
    verdict: Literal[
        "Verified change candidate",
        "Probable change",
        "Inconclusive observation",
        "No supported change detected",
    ]
    verdict_rationale: str
    sar_corroboration_status: Literal[
        "CORROBORATED",
        "WEAK_OR_CONFLICTING",
        "NOT_AVAILABLE_SINGLE_SENSOR",
    ]
    sar_corroboration_summary: str
    checks: List[VerificationCheckItem] = Field(default_factory=list)
    checks_passed_count: int = 0
    checks_failed_count: int = 0
    checks_warn_count: int = 0
    alternative_explanations: List[str] = Field(default_factory=list)
    spatial_clusters_count: int = 0


class MeasurementVerification(BaseModel):
    """Transparent geospatial area calculation with explicit formulas and assumptions."""
    is_georeferenced: bool
    area_reported: bool
    primary_class: str
    pixel_count: int
    valid_pixel_count: int
    total_pixels: int
    resolution_m: Optional[float] = None
    pixel_width_m: Optional[float] = None
    pixel_height_m: Optional[float] = None
    area_per_pixel_m2: Optional[float] = None
    total_changed_area_m2: Optional[float] = None
    total_changed_area_ha: Optional[float] = None
    primary_class_pixel_count: int = 0
    primary_class_area_m2: Optional[float] = None
    primary_class_area_ha: Optional[float] = None
    class_pixel_counts: Dict[str, int] = Field(default_factory=dict)
    class_areas_ha: Dict[str, Optional[float]] = Field(default_factory=dict)
    unit: str = "pixels"
    crs: Optional[str] = None
    calculation_method: str
    formula_expression: str
    assumptions: List[str] = Field(default_factory=list)
    blocked_reason: Optional[str] = None


class EvidenceStrengthFactor(BaseModel):
    """Single transparent component of the deterministic Evidence Strength Index."""
    factor_name: str
    score_contribution: float
    max_possible: float
    raw_observation: str
    rationale: str


class EvidenceStrengthAssessment(BaseModel):
    """Honest quality & evidence-strength scoring (explicitly NOT a calibrated probability)."""
    evidence_strength_score: float = Field(..., ge=0.0, le=100.0)
    evidence_tier: Literal["Strong Evidence", "Moderate Evidence", "Weak / Cautionary Evidence"]
    is_calibrated_probability: bool = False
    calibration_disclosure: str
    factors: List[EvidenceStrengthFactor] = Field(default_factory=list)
    explanation: str


class DetectedRegionEvidence(BaseModel):
    """Inspectable evidence bundle for one detected spatial polygon/cluster."""
    region_id: str
    category: str
    label: str
    pixel_count: int
    area_ha: Optional[float] = None
    bbox_pixels: List[int]  # [xmin, ymin, xmax, ymax]
    bbox_wgs84: Optional[List[float]] = None  # [min_lat, min_lon, max_lat, max_lon]
    polygon_pixels: List[List[int]] = Field(default_factory=list)
    polygon_wgs84: Optional[List[List[float]]] = None
    mean_delta_ndwi: Optional[float] = None
    mean_delta_ndvi: Optional[float] = None
    mean_spectral_diff: float = 0.0
    mean_sar_delta_db: Optional[float] = None
    t1_patch_b64: Optional[str] = None
    t2_patch_b64: Optional[str] = None
    diff_patch_b64: Optional[str] = None
    index_patch_b64: Optional[str] = None


class ClaimEvidenceRecord(BaseModel):
    """Claim-to-Evidence Ledger record separating facts, math, models, and narrative."""
    claim_id: str
    claim_statement: str
    verdict: str
    algorithm_version: str
    execution_timestamp_utc: str
    aoi_coordinates: Optional[Dict[str, Any]] = None
    source_observations: Dict[str, Any] = Field(default_factory=dict)
    calculated_measurements: Dict[str, Any] = Field(default_factory=dict)
    model_predictions: Dict[str, Any] = Field(default_factory=dict)
    ai_explanation: str
    quality_warnings: List[str] = Field(default_factory=list)
    supporting_overlays: Dict[str, Optional[str]] = Field(default_factory=dict)
    regions: List[DetectedRegionEvidence] = Field(default_factory=list)
    geojson_feature_collection: Dict[str, Any] = Field(default_factory=dict)
    sha256_evidence_hash: str


class ExecutionStepRecord(BaseModel):
    """Timing and I/O audit step across the full investigation DAG."""
    step_order: int
    step_name: str
    status: Literal["COMPLETED", "WARNING", "BLOCKED", "SKIPPED"]
    duration_ms: float
    inputs_summary: str
    outputs_summary: str


class InvestigationPackage(BaseModel):
    """Full response contract for POST /api/v2/investigate."""
    trace_id: str
    status: Literal["completed", "unsuitable_warning", "rejected"]
    use_case: str
    query: str
    provenance: List[SceneProvenance]
    quality_gate: QualityGateReport
    verification: ChangeVerificationReport
    measurement: MeasurementVerification
    uncertainty: EvidenceStrengthAssessment
    claim_ledger: ClaimEvidenceRecord
    visuals: Dict[str, Optional[str]] = Field(default_factory=dict)
    execution_steps: List[ExecutionStepRecord] = Field(default_factory=list)
    total_duration_ms: float
    reproducibility: Dict[str, Any] = Field(default_factory=dict)
    report_download_url: str
