# SatQuery AI — Satellite Data Sources, APIs & Provenance (`docs/DATA_PROVENANCE.md`)

> **Core Distinction:** *Scene Discovery* (searching metadata JSON over STAC/Catalog APIs) and *Pixel Ingestion* (downloading actual radiometric multi-band GeoTIFF arrays via HTTP Range reads or Processing APIs) are strictly separated in SatQuery AI. The application never passes off preview `.jpg`/`.png` thumbnails or basemap tiles as scientific satellite rasters.

---

## 1. Live & Archive Satellite Providers Integrated

| Provider / Endpoint | Purpose in SatQuery AI | Auth Required? | Pixels vs Metadata | Archive Coverage | Source Module | Operational Status |
|---|---|---|---|---|---|---|
| **Copernicus Data Space Ecosystem (CDSE) STAC** (`https://catalogue.dataspace.copernicus.eu/stac/search`) & **Resto Fallback** | Scene discovery by AOI bbox, satellite (`sentinel-2-l2a` / `sentinel-1-grd`), year, cloud filter | Optional (`CDSE_CLIENT_ID` / `CDSE_CLIENT_SECRET` via `copernicus_auth.py`) | **Metadata + quicklook previews** | Sentinel-1: `2014+`<br>Sentinel-2: `2015+` | `backend/app/providers/stac_client.py` | **Operational (Metadata/Search)** |
| **Element 84 Earth Search Open STAC + AWS S3 COGs** (`https://earth-search.aws.element84.com/v1/search`) | **Unauthenticated 16-bit Sentinel-2 L2A multi-band pixel retrieval** (`B02`, `B03`, `B04`, `B08` at `20m` COG overview + UTM/WGS84 GeoTIFF metadata) | **None** | **Genuine 4-band uint16 scientific pixels** (HTTP Keep-Alive Range requests) | Sentinel-2 L2A COGs (`2017+` global, earlier scenes subject to AWS COG backfill) | `backend/app/providers/open_cog_client.py` (`fetch_sentinel2_cog_pair`) | **Fully Operational (Pixels, unauthenticated)** |
| **Microsoft Planetary Computer Open STAC + Public SAS** (`https://planetarycomputer.microsoft.com/api/stac/v1/search`) | **Unauthenticated Sentinel-1 GRD RTC SAR (`VV`, `VH` float32 `Predictor=3` COG)** + optional Sentinel-2 fallback (`HAS_IMAGECODECS`) | **None** (public SAS token endpoint) | **Genuine calibrated `float32` SAR RTC backscatter pixels** | Sentinel-1 RTC / Sentinel-2 | `backend/app/providers/open_cog_client.py` | **Fully Operational for S1-RTC (pure-NumPy Predictor=3 decoder); conditional S2 fallback** |
| **Copernicus Process API** (`https://sh.dataspace.copernicus.eu/api/v1/process`) | Authenticated multi-band EO extraction (`evalscript`) when AWS COG window lacks an exact requested date | **Yes** (`.env` CDSE OAuth2 credentials) | **Genuine multi-band TIFF pixels** | Full CDSE Sentinel-1/2 archive | `backend/app/providers/process_client.py` | **Operational with CDSE OAuth; automatic open-COG fallback when unconfigured** |
| **OpenStreetMap Nominatim** | Converts place names (e.g., `"Vijayawada, India"`) into geographic bounding boxes | None | Geocoding metadata only | Global | `backend/app/utils/geo_utils.py` | **Fully Operational** |
| **User Uploaded Files (`.tif/.tiff/.png/.jpg/.webp`)** | Local scientific GeoTIFFs or visual images uploaded in Mission Control (`/`) or Evidence Workbench (`/workbench`) | None | Pixels directly inspected from upload | N/A | `backend/app/utils/image_io.py`, `provenance.py` | **Fully Operational (GeoTIFF CRS/Scale enforced before reporting hectares)** |

### Platforms Investigated but Explicitly Not Used as Scientific Raster Sources
- **Google Earth Engine (GEE):** Non-commercial/research licensing & account OAuth constraints; kept out of core runtime to ensure zero-credential public portability.
- **NASA Worldview / GIBS / Esri World Imagery Tiles:** Visual RGB Web Mercator map tiles lack near-infrared (`B08`), SWIR (`B11`), calibration scale (`DN / 10000`), and acquisition guarantees for pixel-level change verification. Used only as optional web map backdrop/comparison visual, never for scientific area math.

---

## 2. Provenance Fields Captured per Scene (`SceneProvenance`)

Implemented in `backend/app/evidence/provenance.py` (`build_scene_provenance`) and stored in SQLite (`traces` table) + Claim-to-Evidence Ledger:

| Field | How Extracted | Missing-Field Behavior |
|---|---|---|
| `provider`, `mission`, `sensor`, `processing_level` | Read from live STAC/COG/Demo metadata when present | Defaults cleanly to `"Unknown"` / `None` (never fabricated) |
| `product_id`, `scene_id` | Supplied by STAC item ID or scene metadata | Set to `None` if absent (e.g., raw PNG upload) |
| `acquisition_datetime` | Read from STAC datetime / EXIF DateTimeOriginal / verified GeoTIFF metadata | Flagged in `missing_metadata_fields` -> Quality Gate warning |
| `cloud_cover_pct` | Read from catalog `eo:cloud_cover` (scene-level) + pixel cloud mask computed locally | `None` if omitted by upload |
| `crs` | Parsed from TIFF GeoKeyDirectoryTag (`3072` ProjectedCRS / `2048` GeographicCRS, `4326` GPS EXIF) via `rasterio`/`tifffile` | `"Unreferenced"` -> blocks metric hectare output |
| `spatial_resolution_m` | Computed from `ModelPixelScaleTag` or projected/haversine extent divided by `(width, height)` | `None` -> blocks metric hectare output |
| `bbox` | `[min_lon, min_lat, max_lon, max_lat]` from TIFF `ModelTiepointTag` + UTM->WGS84 inverse transform or EXIF GPS tags | `None` if unreferenced |
| `bands` | Mapped from channel count + dtype (`4ch` -> `[B02, B03, B04, B08]`, `2ch SAR` -> `[VV, VH]`, `3ch` -> `[Red, Green, Blue]`) | Drives `has_true_nir` flag |
| `retrieval_source` | Identifies live Earth Search COG / Planetary Computer / CDSE Process / User Upload / Archived Verified Demo | Displayed verbatim in Provenance Panel & PDF Dossier |
| `sha256_checksum` | `hashlib.sha256(file_bytes).hexdigest()` (or canonical `.tobytes()` digest if array-only) | Embedded in `ClaimEvidenceRecord` and PDF |

---

## 3. Offline Verified Copernicus Cache Layout (`data/copernicus_cache/process_rasters/`)

For **zero-network hackathon demonstration reliability**, genuine multi-band GeoTIFF scenes already retrieved via ESA/Earth Search/Planetary Computer are cached on disk with matching preview PNGs:

- **Vijayawada 2024 Flood Package (`vijayawada_flood_2024_verified`)**:
  - `S2B_20240618_VJA_2024-06-18_f5639e27cc5f.tif` (Sentinel-2B L2A, 4 bands `B02/B03/B04/B08`)
  - `S2A_20241001_VJA_2024-10-01_49c09472f56b.tif` (Sentinel-2A L2A, 4 bands `B02/B03/B04/B08`)
  - `S1A_20240820_VJA_2024-08-20_a1b5596f873f.tif` (Sentinel-1A RTC, 2 bands `VV/VH`)
  - `S1A_20240901_VJA_2024-09-01_ef2381cbd805.tif` (Sentinel-1A RTC, 2 bands `VV/VH`)
- **Vijayawada Multi-Year Package (`vijayawada_multiyear_2020_2024_verified`)**:
  - `S2B_MSIL2A_20201206T050159_N0500_R119_T44QMD_20230302T093318_2020-12-06_0674ca4ad7c3.tif` (Dec 6, 2020)
  - `S2A_MSIL2A_20241230T050221_N0511_R119_T44QMD_20241230T080646_2024-12-30_44dcb2534152.tif` (Dec 30, 2024)
- **Additional Cached Live Acquisitions** (`2019-11-27`, `2020-11-14` S1, `2021-12-31`, `2025-12-30`, `2026-12-08` S1) stored in the same directory so repeated `Load Both Scenes` tests succeed deterministically.

*(Legacy synthetic files from early prototypes in `data/andhra_pradesh/` and `data/bigearthnet/` remain unused by the Evidence Workbench v2 pipeline and clearly separated from real Copernicus data.)*
