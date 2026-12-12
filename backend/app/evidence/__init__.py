"""
Evidence-First Satellite Intelligence Subsystem (SatQuery AI v2).
Provides deterministic data provenance, suitability quality gating,
7-check change verification with optional Sentinel-1 SAR corroboration,
geospatially verified area measurement, transparent evidence-strength scoring,
and a persistent Claim-to-Evidence Ledger.
"""

from backend.app.evidence.pipeline import run_evidence_investigation

__all__ = ["run_evidence_investigation"]
