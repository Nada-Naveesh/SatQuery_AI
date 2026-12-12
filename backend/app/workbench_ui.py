"""
SatQuery AI v2 — Scientific Investigation & Evidence-First Evaluator Dashboard
Implements all 7 Evaluator Panels wired strictly to /api/v2/investigate & /api/v1/copernicus/*.
"""

WORKBENCH_HTML = """<!DOCTYPE html>
<html lang="en" class="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>SatQuery AI — Scientific Evidence Investigation Workbench</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css" />
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" crossorigin="" />
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" crossorigin=""></script>
  <style>
    body { background: #060a13; color: #e2e8f0; font-family: Inter, system-ui, sans-serif; }
    .panel { background: #0c1322; border: 1px solid #1e293b; border-radius: 0.75rem; }
    .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
    .leaflet-container { background: #050911 !important; border-radius: 0.5rem; }
    .split-wrap { position: relative; overflow: hidden; user-select: none; }
    .split-divider { position: absolute; top: 0; bottom: 0; width: 3px; background: #38bdf8; cursor: ew-resize; z-index: 20; box-shadow: 0 0 10px #38bdf8; }
    #aoiRect { position: absolute; border: 2px dashed #22d3ee; background: rgba(34, 211, 238, 0.12); pointer-events: none; z-index: 25; display: none; }
  </style>
</head>
<body class="min-h-screen flex flex-col">
  <!-- Top Header -->
  <header class="border-b border-slate-800 bg-slate-950/90 backdrop-blur sticky top-0 z-50 px-5 py-3 flex flex-wrap items-center justify-between gap-3">
    <div class="flex items-center gap-3">
      <div class="w-9 h-9 rounded-lg bg-gradient-to-tr from-cyan-500 to-blue-600 flex items-center justify-center shadow">
        <i class="fa-solid fa-microscope text-white"></i>
      </div>
      <div>
        <div class="flex items-center gap-2">
          <h1 class="font-bold text-base text-white">SatQuery AI <span class="text-cyan-400">Evidence Workbench</span></h1>
          <span class="text-[10px] px-2 py-0.5 rounded-full bg-cyan-950 text-cyan-300 border border-cyan-800 mono">v2.0 Scientific Audit</span>
        </div>
        <p class="text-[11px] text-slate-400">Evidence-First Satellite Intelligence · Provenance · Quality Gate · 7-Check Falsification · Claim Ledger</p>
      </div>
    </div>
    <div class="flex items-center gap-2 text-xs">
      <a href="/" class="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-300">
        <i class="fa-solid fa-satellite mr-1 text-cyan-400"></i>Mission Control v1
      </a>
      <button id="btnExportPdf" onclick="downloadEvidencePdf()" disabled class="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-white font-semibold">
        <i class="fa-solid fa-file-pdf mr-1"></i>Export Scientific Dossier (PDF)
      </button>
    </div>
  </header>

  <main class="max-w-[1440px] w-full mx-auto p-4 grid grid-cols-1 lg:grid-cols-12 gap-4 flex-1">
    <!-- Left Sidebar: Source Ingestion & Parameters -->
    <aside class="lg:col-span-4 space-y-4">
      <section class="panel p-4 space-y-3">
        <div class="flex items-center justify-between">
          <h2 class="text-xs font-bold uppercase tracking-wider text-cyan-400"><i class="fa-solid fa-database mr-1.5"></i>1. Satellite Observation Input</h2>
          <span class="text-[10px] text-slate-400 mono">Real EO + Offline Demo</span>
        </div>

        <!-- Source Mode Tabs -->
        <div class="grid grid-cols-3 gap-1.5 text-[11px] bg-slate-950 p-1 rounded-lg border border-slate-800">
          <button onclick="setSourceMode('demo')" id="tabDemo" class="py-1.5 rounded bg-cyan-600 text-white font-semibold">Verified Demo</button>
          <button onclick="setSourceMode('upload')" id="tabUpload" class="py-1.5 rounded text-slate-400 hover:text-white">Custom Upload</button>
          <button onclick="setSourceMode('live')" id="tabLive" class="py-1.5 rounded text-slate-400 hover:text-white">Live Copernicus</button>
        </div>

        <!-- Mode A: Verified Offline Demo Packages -->
        <div id="modeDemo" class="space-y-2">
          <label class="block text-[11px] text-slate-400">Select Archived Real Sentinel-2 + Sentinel-1 Bundle</label>
          <select id="demoCaseSelect" class="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-2 text-xs text-slate-100"></select>
          <p id="demoCaseMeta" class="text-[11px] text-slate-400 leading-relaxed bg-slate-950/70 p-2 rounded border border-slate-800/80"></p>
        </div>

        <!-- Mode B: Custom GeoTIFF / PNG Upload -->
        <div id="modeUpload" class="hidden space-y-2 text-xs">
          <div>
            <label class="block text-[11px] text-slate-400 mb-1">T1 Baseline Raster (GeoTIFF / PNG / JPG) *</label>
            <input type="file" id="t1FileInput" accept=".tif,.tiff,.png,.jpg,.jpeg,.webp" class="w-full text-[11px] bg-slate-950 border border-slate-700 rounded p-1.5" />
          </div>
          <div>
            <label class="block text-[11px] text-slate-400 mb-1">T2 Follow-up Raster (GeoTIFF / PNG / JPG) *</label>
            <input type="file" id="t2FileInput" accept=".tif,.tiff,.png,.jpg,.jpeg,.webp" class="w-full text-[11px] text-slate-100 bg-slate-950 border border-slate-700 rounded p-1.5" />
          </div>
          <div class="grid grid-cols-2 gap-2">
            <div>
              <label class="block text-[10px] text-slate-400">Optional SAR Pre (VV/VH)</label>
              <input type="file" id="sarPreInput" accept=".tif,.tiff,.png,.jpg" class="w-full text-[10px] bg-slate-950 border border-slate-700 rounded p-1" />
            </div>
            <div>
              <label class="block text-[10px] text-slate-400">Optional SAR Post (VV/VH)</label>
              <input type="file" id="sarPostInput" accept=".tif,.tiff,.png,.jpg" class="w-full text-[10px] bg-slate-950 border border-slate-700 rounded p-1" />
            </div>
          </div>
          <div class="grid grid-cols-2 gap-2">
            <input type="text" id="uploadDate1" placeholder="T1 Date (YYYY-MM-DD)" class="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-[11px]" />
            <input type="text" id="uploadDate2" placeholder="T2 Date (YYYY-MM-DD)" class="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-[11px]" />
          </div>
          <p class="text-[10px] text-amber-300/90 bg-amber-950/30 border border-amber-800/50 p-2 rounded">
            <i class="fa-solid fa-shield-halved mr-1"></i>Note: Unreferenced PNG/JPG uploads automatically block hectare calculation to prevent ungrounded claims.
          </p>
        </div>

        <!-- Mode C: Live Copernicus Search & Load Pair -->
        <div id="modeLive" class="hidden space-y-2 text-xs">
          <div class="flex gap-1.5">
            <input type="text" id="livePlaceInput" value="Vijayawada" placeholder="City / Region / Lat,Lon" class="flex-1 bg-slate-950 border border-slate-700 rounded px-2.5 py-1.5 text-xs" />
            <button onclick="searchLiveCompare()" class="px-3 py-1.5 rounded bg-blue-600 hover:bg-blue-500 text-white font-semibold">Search</button>
          </div>
          <div class="grid grid-cols-2 gap-2">
            <input type="number" id="liveY1" value="2020" min="2015" max="2026" class="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs" />
            <input type="number" id="liveY2" value="2024" min="2015" max="2026" class="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs" />
          </div>
          <div id="livePairStatus" class="text-[11px] text-slate-400 bg-slate-950 p-2 rounded border border-slate-800">Enter an AOI and click Search to query live Copernicus STAC & Open Sentinel-2 COGs.</div>
        </div>

        <div>
          <label class="block text-[11px] text-slate-400 mb-1">Investigation Question</label>
          <textarea id="queryInput" rows="2" class="w-full bg-slate-950 border border-slate-700 rounded-lg p-2 text-xs text-slate-100">Verify surface water expansion and land-cover change using optical indices and independent radar corroboration.</textarea>
        </div>

        <div class="flex items-center justify-between text-[11px] text-slate-400">
          <span id="aoiBadge" class="mono text-cyan-300">AOI: Full Scene</span>
          <button onclick="clearAoiCrop()" class="text-slate-400 hover:text-white underline">Reset AOI</button>
        </div>

        <button id="btnRunInvestigation" onclick="runInvestigation()" class="w-full py-2.5 rounded-lg bg-gradient-to-r from-cyan-600 to-blue-600 hover:from-cyan-500 hover:to-blue-500 text-white font-bold text-xs shadow-lg">
          <i class="fa-solid fa-flask-vial mr-1.5"></i>Run Verified Investigation
        </button>
      </section>

      <!-- Panel 1: Data Overview & Provenance -->
      <section class="panel p-4 space-y-2.5">
        <div class="flex items-center justify-between">
          <h2 class="text-xs font-bold uppercase tracking-wider text-cyan-400"><i class="fa-solid fa-fingerprint mr-1.5"></i>Data Overview &amp; Provenance</h2>
          <span id="suitabilityPill" class="text-[10px] px-2 py-0.5 rounded-full bg-slate-800 text-slate-400 mono">AWAITING RUN</span>
        </div>
        <div id="provenanceContainer" class="text-[11px] text-slate-400 space-y-2">
          Run an investigation to inspect satellite missions, acquisition timestamps, CRS, GSD, band schemas, and SHA-256 checksums.
        </div>
        <div id="qualityChecksContainer" class="space-y-1 pt-2 border-t border-slate-800"></div>
      </section>
    </aside>

    <!-- Right Workspace: 6 Scientific Evaluator Panels -->
    <section class="lg:col-span-8 space-y-4">
      <!-- Top KPI Strip: Verdict, Evidence Strength, Primary Measurement -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div class="panel p-3.5">
          <div class="text-[10px] uppercase tracking-wider text-slate-400">Change Verification Verdict</div>
          <div id="kpiVerdict" class="text-sm font-bold text-slate-200 mt-1">—</div>
          <div id="kpiSarStatus" class="text-[11px] text-slate-400 mt-1">SAR Corroboration: —</div>
        </div>
        <div class="panel p-3.5">
          <div class="text-[10px] uppercase tracking-wider text-slate-400">Evidence Strength (Non-Probabilistic)</div>
          <div id="kpiStrength" class="text-lg font-bold text-cyan-300 mt-0.5">— / 100</div>
          <div id="kpiTier" class="text-[11px] text-slate-400">Deterministic quality &amp; physics score</div>
        </div>
        <div class="panel p-3.5">
          <div class="text-[10px] uppercase tracking-wider text-slate-400">Verified Spatial Measurement</div>
          <div id="kpiArea" class="text-lg font-bold text-emerald-300 mt-0.5">—</div>
          <div id="kpiPixels" class="text-[11px] text-slate-400">Pixel count &amp; resolution</div>
        </div>
      </div>

      <!-- Panel 2: Interactive Imagery Viewport + Leaflet Map -->
      <section class="panel p-4 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-xs font-bold uppercase tracking-wider text-cyan-400"><i class="fa-solid fa-layer-group mr-1.5"></i>2. Interactive Map &amp; Visual Evidence Stage</h2>
          <div class="flex flex-wrap gap-1.5 text-[11px]">
            <button onclick="setVisualTab('overlay')" id="vTabOverlay" class="px-2.5 py-1 rounded bg-cyan-600 text-white font-semibold">Evidence Overlay</button>
            <button onclick="setVisualTab('split')" id="vTabSplit" class="px-2.5 py-1 rounded bg-slate-800 text-slate-300">T1 / T2 Swipe</button>
            <button onclick="setVisualTab('sar')" id="vTabSar" class="px-2.5 py-1 rounded bg-slate-800 text-slate-300">SAR View</button>
            <button onclick="setVisualTab('map')" id="vTabMap" class="px-2.5 py-1 rounded bg-slate-800 text-slate-300">Leaflet Map &amp; Polygons</button>
            <button onclick="toggleDrawCrop()" id="btnDrawCrop" class="px-2.5 py-1 rounded bg-slate-900 border border-cyan-700 text-cyan-300">
              <i class="fa-solid fa-crop-simple mr-1"></i>Draw AOI Box
            </button>
          </div>
        </div>

        <div id="visualStageWrap" class="bg-slate-950 rounded-lg border border-slate-800 p-2 min-h-[320px] flex items-center justify-center relative">
          <!-- Single / Overlay Canvas -->
          <div id="viewOverlayBox" class="relative inline-block max-w-full cursor-crosshair">
            <img id="imgBaseStage" class="max-h-[380px] rounded block" alt="Satellite Stage" />
            <img id="imgOverlayStage" class="max-h-[380px] rounded absolute inset-0 w-full h-full pointer-events-none" style="opacity:0.65" alt="Change Overlay" />
            <div id="aoiRect"></div>
          </div>

          <!-- Split Swipe Canvas -->
          <div id="viewSplitBox" class="hidden split-wrap relative max-w-full">
            <img id="splitImgAfter" class="max-h-[380px] block rounded" />
            <div id="splitBeforeWrap" class="absolute inset-y-0 left-0 overflow-hidden" style="width:50%">
              <img id="splitImgBefore" class="max-h-[380px] max-w-none block rounded" />
            </div>
            <div id="splitHandle" class="split-divider" style="left:50%"></div>
          </div>

          <!-- SAR Pre / Post Side-by-Side -->
          <div id="viewSarBox" class="hidden grid grid-cols-2 gap-3 w-full">
            <div class="text-center">
              <div class="text-[11px] text-slate-400 mb-1">Sentinel-1 Pre-Event SAR (VV Backscatter)</div>
              <img id="sarPreImg" class="max-h-[340px] mx-auto rounded border border-slate-800" />
            </div>
            <div class="text-center">
              <div class="text-[11px] text-slate-400 mb-1">Sentinel-1 Post/Peak SAR (Specular Water = Dark)</div>
              <img id="sarPostImg" class="max-h-[340px] mx-auto rounded border border-slate-800" />
            </div>
          </div>

          <!-- Leaflet AOI & Change Polygons Map -->
          <div id="viewMapBox" class="hidden w-full h-[380px]">
            <div id="leafletMap" class="w-full h-full"></div>
          </div>
        </div>

        <div class="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
          <div class="flex flex-wrap gap-3">
            <span><span class="inline-block w-2.5 h-2.5 rounded-sm bg-cyan-400 mr-1"></span>Water Gain</span>
            <span><span class="inline-block w-2.5 h-2.5 rounded-sm bg-red-500 mr-1"></span>New Built-up</span>
            <span><span class="inline-block w-2.5 h-2.5 rounded-sm bg-emerald-500 mr-1"></span>Vegetation Gain</span>
            <span><span class="inline-block w-2.5 h-2.5 rounded-sm bg-amber-400 mr-1"></span>Vegetation Loss</span>
            <span><span class="inline-block w-2.5 h-2.5 rounded-sm bg-purple-500 mr-1"></span>Water Loss</span>
          </div>
          <div class="flex items-center gap-2">
            <span>Overlay Opacity</span>
            <input type="range" id="opacitySlider" min="0" max="100" value="65" oninput="document.getElementById('imgOverlayStage').style.opacity=this.value/100" class="w-24 accent-cyan-500" />
          </div>
        </div>
      </section>

      <!-- Panel 3 & 4: Verification Checks + Mathematical Measurement Panel -->
      <div class="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <section class="panel p-4 space-y-2.5">
          <h2 class="text-xs font-bold uppercase tracking-wider text-cyan-400"><i class="fa-solid fa-check-double mr-1.5"></i>3. Verification &amp; Falsification Panel</h2>
          <p id="verdictRationale" class="text-xs text-slate-300 bg-slate-950 p-2.5 rounded border border-slate-800">—</p>
          <div id="verificationChecksList" class="space-y-1.5 text-[11px]"></div>
          <div id="altExplanationsBox" class="text-[11px] text-amber-300/90 bg-amber-950/20 border border-amber-800/40 rounded p-2.5 hidden"></div>
        </section>

        <section class="panel p-4 space-y-2.5">
          <h2 class="text-xs font-bold uppercase tracking-wider text-cyan-400"><i class="fa-solid fa-ruler-combined mr-1.5"></i>4. Measurement &amp; Uncertainty Panel</h2>
          <div id="measurementBox" class="text-xs space-y-2">
            <div class="bg-slate-950 p-2.5 rounded border border-slate-800 mono text-[11px] text-emerald-300" id="formulaDisplay">Awaiting calculation...</div>
            <div id="measurementDetails" class="text-[11px] text-slate-300 space-y-1"></div>
          </div>
          <div class="pt-2 border-t border-slate-800">
            <div class="text-[11px] font-semibold text-slate-200 mb-1">Evidence Strength Decomposition</div>
            <div id="uncertaintyFactorsList" class="space-y-1.5 text-[11px]"></div>
            <p id="calibrationDisclosure" class="text-[10px] text-slate-400 italic mt-2"></p>
          </div>
        </section>
      </div>

      <!-- Panel 5: Evidence Explorer & Claim-to-Evidence Ledger -->
      <section class="panel p-4 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-xs font-bold uppercase tracking-wider text-cyan-400"><i class="fa-solid fa-magnifying-glass-chart mr-1.5"></i>5. Evidence Explorer &amp; Claim-to-Evidence Ledger</h2>
          <span id="ledgerHashBadge" class="mono text-[10px] text-slate-400">SHA-256: —</span>
        </div>

        <!-- Region Inspector -->
        <div class="bg-slate-950 p-3 rounded-lg border border-slate-800 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <label class="text-xs font-semibold text-slate-200">Select Detected Region to Inspect:</label>
            <select id="regionSelect" onchange="renderSelectedRegion()" class="bg-slate-900 border border-slate-700 rounded px-2.5 py-1 text-xs text-cyan-300"></select>
          </div>
          <div id="regionMetricsRow" class="text-[11px] text-slate-300 grid grid-cols-2 sm:grid-cols-4 gap-2"></div>
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center text-[10px] text-slate-400">
            <div><img id="patchT1" class="w-full h-28 object-contain bg-black rounded border border-slate-800" /><div class="mt-1">T1 Original Patch</div></div>
            <div><img id="patchT2" class="w-full h-28 object-contain bg-black rounded border border-slate-800" /><div class="mt-1">T2 Original Patch</div></div>
            <div><img id="patchDiff" class="w-full h-28 object-contain bg-black rounded border border-slate-800" /><div class="mt-1">Spectral Difference</div></div>
            <div><img id="patchIdx" class="w-full h-28 object-contain bg-black rounded border border-slate-800" /><div class="mt-1">Index Δ (NDWI/NDVI)</div></div>
          </div>
        </div>

        <!-- 4-Way Ledger Separation -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-[11px]">
          <div class="bg-slate-950 p-3 rounded border border-slate-800">
            <div class="font-bold text-cyan-300 mb-1">A. Source Observations (Measured Inputs)</div>
            <pre id="ledgerObs" class="mono text-[10px] text-slate-300 whitespace-pre-wrap overflow-x-auto max-h-40"></pre>
          </div>
          <div class="bg-slate-950 p-3 rounded border border-slate-800">
            <div class="font-bold text-emerald-300 mb-1">B. Calculated Measurements (Deterministic Math)</div>
            <pre id="ledgerCalc" class="mono text-[10px] text-slate-300 whitespace-pre-wrap overflow-x-auto max-h-40"></pre>
          </div>
          <div class="bg-slate-950 p-3 rounded border border-slate-800">
            <div class="font-bold text-amber-300 mb-1">C. Model Predictions (Auxiliary Context Only)</div>
            <pre id="ledgerModel" class="mono text-[10px] text-slate-300 whitespace-pre-wrap overflow-x-auto max-h-32"></pre>
          </div>
          <div class="bg-slate-950 p-3 rounded border border-slate-800">
            <div class="font-bold text-purple-300 mb-1">D. Grounded Narrative Explanation</div>
            <p id="ledgerNarrative" class="text-slate-300 leading-relaxed"></p>
          </div>
        </div>
      </section>

      <!-- Panel 6: Execution Trace -->
      <section class="panel p-4 space-y-2.5">
        <div class="flex items-center justify-between">
          <h2 class="text-xs font-bold uppercase tracking-wider text-cyan-400"><i class="fa-solid fa-diagram-project mr-1.5"></i>6. Execution Trace &amp; Reproducibility DAG</h2>
          <span id="traceDurationBadge" class="mono text-[11px] text-slate-400">—</span>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-[11px] text-left border-collapse">
            <thead>
              <tr class="border-b border-slate-800 text-slate-400">
                <th class="py-1.5 px-2">#</th>
                <th class="py-1.5 px-2">Stage</th>
                <th class="py-1.5 px-2">Status</th>
                <th class="py-1.5 px-2">Duration</th>
                <th class="py-1.5 px-2">Inputs</th>
                <th class="py-1.5 px-2">Outputs</th>
              </tr>
            </thead>
            <tbody id="traceTableBody" class="divide-y divide-slate-800/70"></tbody>
          </table>
        </div>
      </section>
    </section>
  </main>

<script>
let currentSourceMode = 'demo';
let demoCases = [];
let currentPkg = null;
let loadedCopPairId = null;
let aoiCropBox = null;
let drawCropActive = false;
let dragStart = null;
let mapInstance = null;
let mapLayerGroup = null;

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

async function init() {
  try {
    const r = await fetch('/api/v2/demo-investigations');
    const data = await r.json();
    demoCases = data.cases || [];
    const sel = document.getElementById('demoCaseSelect');
    sel.innerHTML = demoCases.map(c => `<option value="${esc(c.id)}">${esc(c.title)}</option>`).join('');
    sel.onchange = updateDemoMeta;
    updateDemoMeta();
  } catch (e) {
    console.error(e);
  }
  initSplitSwipe();
  initAoiDraw();
}

function updateDemoMeta() {
  const sel = document.getElementById('demoCaseSelect');
  const item = demoCases.find(c => c.id === sel.value);
  const el = document.getElementById('demoCaseMeta');
  if (!item) { el.textContent = 'No archived cases available.'; return; }
  el.innerHTML = `
    <div><b class="text-slate-200">AOI:</b> ${esc(item.aoi)}</div>
    <div><b class="text-slate-200">Optical Dates:</b> ${esc(item.t1_date)} → ${esc(item.t2_date)}</div>
    <div><b class="text-slate-200">Sentinel-1 SAR:</b> ${item.has_sar_corroboration ? esc(item.sar_dates) + ' (Available)' : 'Not attached'}</div>
  `;
  document.getElementById('queryInput').value = item.default_query;
}

function setSourceMode(mode) {
  currentSourceMode = mode;
  ['demo', 'upload', 'live'].forEach(m => {
    document.getElementById('mode' + m[0].toUpperCase() + m.slice(1)).classList.toggle('hidden', m !== mode);
    const btn = document.getElementById('tab' + m[0].toUpperCase() + m.slice(1));
    btn.className = m === mode ? 'py-1.5 rounded bg-cyan-600 text-white font-semibold' : 'py-1.5 rounded text-slate-400 hover:text-white';
  });
}

async function searchLiveCompare() {
  const loc = document.getElementById('livePlaceInput').value.trim();
  const y1 = document.getElementById('liveY1').value;
  const y2 = document.getElementById('liveY2').value;
  const statusEl = document.getElementById('livePairStatus');
  statusEl.innerHTML = '<i class="fa-solid fa-spinner fa-spin mr-1"></i>Querying Copernicus STAC &amp; Open COGs...';
  try {
    const cmpRes = await fetch(`/api/v1/copernicus/historical/compare?location=${encodeURIComponent(loc)}&satellite=sentinel-2&t1_year=${y1}&t2_year=${y2}&max_cloud=30`);
    const cmp = await cmpRes.json();
    if (!cmp.compatible || !cmp.t1_selected || !cmp.t2_selected) {
      statusEl.innerHTML = `<span class="text-amber-300">${esc(cmp.message || 'No compatible pair found.')}</span>`;
      return;
    }
    statusEl.innerHTML = `<i class="fa-solid fa-cloud-arrow-down mr-1"></i>Downloading 4-band Sentinel-2 COGs (${esc(cmp.t1_selected.date)} vs ${esc(cmp.t2_selected.date)})...`;
    const loadRes = await fetch('/api/v1/copernicus/load-pair', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        aoi_name: loc,
        satellite: 'sentinel-2',
        bbox: cmp.t1_selected.bbox || [80.58, 16.45, 80.71, 16.57],
        t1_scene_id: cmp.t1_selected.id,
        t1_date: cmp.t1_selected.date,
        t1_bbox: cmp.t1_selected.bbox,
        t2_scene_id: cmp.t2_selected.id,
        t2_date: cmp.t2_selected.date,
        t2_bbox: cmp.t2_selected.bbox,
      })
    });
    const lp = await loadRes.json();
    if (!lp.ready_for_analysis) {
      statusEl.innerHTML = `<span class="text-red-400">${esc(lp.error || 'Failed to load raster pair.')}</span>`;
      return;
    }
    loadedCopPairId = lp.pair_id;
    statusEl.innerHTML = `<span class="text-emerald-300 font-semibold">Ready:</span> ${esc(lp.t1_date)} vs ${esc(lp.t2_date)} (${esc(lp.dimensions)})`;
  } catch (e) {
    statusEl.innerHTML = `<span class="text-red-400">Network error: ${esc(e.message)}</span>`;
  }
}

async function runInvestigation() {
  const btn = document.getElementById('btnRunInvestigation');
  btn.disabled = true;
  btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin mr-1.5"></i>Running Verification DAG...';

  try {
    const fd = new FormData();
    fd.append('query', document.getElementById('queryInput').value.trim() || 'Verify surface change.');
    if (aoiCropBox) fd.append('aoi_bbox', JSON.stringify(aoiCropBox));

    if (currentSourceMode === 'demo') {
      fd.append('demo_case_id', document.getElementById('demoCaseSelect').value);
    } else if (currentSourceMode === 'live') {
      if (!loadedCopPairId) throw new Error('Search and load a Copernicus pair first.');
      fd.append('loaded_pair_id', loadedCopPairId);
    } else {
      const f1 = document.getElementById('t1FileInput').files[0];
      const f2 = document.getElementById('t2FileInput').files[0];
      if (!f1 || !f2) throw new Error('Select both T1 and T2 files.');
      fd.append('t1_file', f1);
      fd.append('t2_file', f2);
      const s1 = document.getElementById('sarPreInput').files[0];
      const s2 = document.getElementById('sarPostInput').files[0];
      if (s1 && s2) { fd.append('sar_pre_file', s1); fd.append('sar_post_file', s2); }
      const d1 = document.getElementById('uploadDate1').value.trim();
      const d2 = document.getElementById('uploadDate2').value.trim();
      if (d1) fd.append('date1', d1);
      if (d2) fd.append('date2', d2);
    }

    const resp = await fetch('/api/v2/investigate', { method: 'POST', body: fd });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || 'Investigation failed.');
    currentPkg = data;
    renderInvestigation(data);
  } catch (err) {
    alert(err.message);
  } finally {
    btn.disabled = false;
    btn.innerHTML = '<i class="fa-solid fa-flask-vial mr-1.5"></i>Run Verified Investigation';
  }
}

function renderInvestigation(pkg) {
  document.getElementById('btnExportPdf').disabled = false;

  // KPI strip
  const v = pkg.verification;
  const u = pkg.uncertainty;
  const m = pkg.measurement;
  const qg = pkg.quality_gate;

  const vColor = v.verdict === 'Verified change candidate' ? 'text-emerald-400'
    : v.verdict === 'Probable change' ? 'text-cyan-300'
    : v.verdict === 'Inconclusive observation' ? 'text-amber-300' : 'text-slate-300';
  document.getElementById('kpiVerdict').className = 'text-sm font-bold mt-1 ' + vColor;
  document.getElementById('kpiVerdict').textContent = v.verdict;
  document.getElementById('kpiSarStatus').textContent = 'SAR: ' + v.sar_corroboration_status;

  document.getElementById('kpiStrength').textContent = `${u.evidence_strength_score} / 100`;
  document.getElementById('kpiTier').textContent = `${u.evidence_tier} (Quality/Physics Index)`;

  document.getElementById('kpiArea').textContent = m.area_reported
    ? `${m.total_changed_area_ha.toLocaleString()} ha`
    : `${m.pixel_count.toLocaleString()} px (Scale Blocked)`;
  document.getElementById('kpiPixels').textContent = `${m.pixel_count.toLocaleString()} changed / ${m.valid_pixel_count.toLocaleString()} valid px`;

  // Suitability pill
  const sPill = document.getElementById('suitabilityPill');
  sPill.textContent = qg.suitability;
  sPill.className = 'text-[10px] px-2 py-0.5 rounded-full mono font-bold ' + (
    qg.suitability === 'SUITABLE' ? 'bg-emerald-950 text-emerald-300 border border-emerald-700'
    : qg.suitability === 'SUITABLE_WITH_WARNINGS' ? 'bg-amber-950 text-amber-300 border border-amber-700'
    : 'bg-red-950 text-red-300 border border-red-700'
  );

  // Provenance
  document.getElementById('provenanceContainer').innerHTML = pkg.provenance.map(p => `
    <div class="bg-slate-950 p-2 rounded border border-slate-800 space-y-0.5">
      <div class="flex justify-between"><b class="text-cyan-300">${esc(p.role)}</b><span class="mono text-[10px] text-slate-400">${esc(p.acquisition_datetime || 'Date Unknown')}</span></div>
      <div>${esc(p.mission || 'Unknown Mission')} · ${esc(p.sensor || 'Unknown Sensor')}</div>
      <div>CRS: <span class="mono">${esc(p.crs || 'None')}</span> · GSD: <span class="mono">${p.spatial_resolution_m ? p.spatial_resolution_m + 'm' : 'N/A'}</span> · Cloud: ${p.cloud_cover_pct != null ? p.cloud_cover_pct + '%' : 'N/A'}</div>
      <div class="text-[10px] text-slate-400">Bands: ${esc((p.bands || []).join(', '))}</div>
      <div class="mono text-[9px] text-slate-500 truncate">SHA256: ${esc(p.sha256_checksum)}</div>
    </div>
  `).join('');

  // Quality checks
  document.getElementById('qualityChecksContainer').innerHTML = qg.checks.map(c => {
    const col = c.status === 'PASS' ? 'text-emerald-400' : c.status === 'WARN' ? 'text-amber-400' : 'text-red-400';
    return `<div class="flex justify-between text-[10px]"><span>${esc(c.check_name)}</span><span class="mono ${col}">${esc(c.status)} (${esc(c.measured_value)})</span></div>`;
  }).join('');

  // Visuals
  document.getElementById('imgBaseStage').src = pkg.visuals.t2_true_color_b64;
  document.getElementById('imgOverlayStage').src = pkg.visuals.change_overlay_b64;
  document.getElementById('splitImgBefore').src = pkg.visuals.t1_true_color_b64;
  document.getElementById('splitImgAfter').src = pkg.visuals.t2_true_color_b64;
  if (pkg.visuals.sar_pre_b64 && pkg.visuals.sar_post_b64) {
    document.getElementById('sarPreImg').src = pkg.visuals.sar_pre_b64;
    document.getElementById('sarPostImg').src = pkg.visuals.sar_post_b64;
  }

  // Verification panel
  document.getElementById('verdictRationale').textContent = v.verdict_rationale;
  document.getElementById('verificationChecksList').innerHTML = v.checks.map(c => {
    const badge = c.status === 'PASS' ? 'bg-emerald-950 text-emerald-300 border-emerald-800'
      : c.status === 'WARN' ? 'bg-amber-950 text-amber-300 border-amber-800'
      : c.status === 'FAIL' ? 'bg-red-950 text-red-300 border-red-800'
      : 'bg-slate-900 text-slate-400 border-slate-700';
    return `
      <div class="bg-slate-950 p-2 rounded border border-slate-800">
        <div class="flex items-center justify-between gap-2">
          <span class="font-semibold text-slate-200">${esc(c.check_id)} · ${esc(c.name)}</span>
          <span class="text-[10px] px-1.5 py-0.5 rounded border mono ${badge}">${esc(c.status)}</span>
        </div>
        <div class="text-[10px] text-cyan-300 mono mt-0.5">${esc(c.measured_value)}</div>
        <div class="text-[10px] text-slate-400 mt-0.5">${esc(c.explanation)}</div>
      </div>
    `;
  }).join('');

  const altBox = document.getElementById('altExplanationsBox');
  if (v.alternative_explanations && v.alternative_explanations.length) {
    altBox.classList.remove('hidden');
    altBox.innerHTML = '<b>Alternative Explanations / Error Sources:</b><ul class="list-disc ml-4 mt-1">' +
      v.alternative_explanations.map(a => `<li>${esc(a)}</li>`).join('') + '</ul>';
  } else {
    altBox.classList.add('hidden');
  }

  // Measurement & uncertainty panel
  document.getElementById('formulaDisplay').textContent = m.formula_expression;
  const areaLines = [
    `<div><b>Method:</b> ${esc(m.calculation_method)}</div>`,
    `<div><b>CRS:</b> ${esc(m.crs || 'None')} | <b>Primary Class:</b> ${esc(m.primary_class)}</div>`,
    m.blocked_reason ? `<div class="text-amber-300 font-semibold"><i class="fa-solid fa-triangle-exclamation mr-1"></i>${esc(m.blocked_reason)}</div>` : '',
    '<div class="text-[10px] text-slate-400 mt-1">Assumptions: ' + m.assumptions.map(esc).join(' · ') + '</div>'
  ];
  document.getElementById('measurementDetails').innerHTML = areaLines.join('');

  document.getElementById('uncertaintyFactorsList').innerHTML = u.factors.map(f => {
    const pct = Math.round((f.score_contribution / Math.max(1, f.max_possible)) * 100);
    return `
      <div class="bg-slate-950 p-2 rounded border border-slate-800">
        <div class="flex justify-between text-[10px]">
          <span>${esc(f.factor_name)}</span>
          <span class="mono text-cyan-300">${f.score_contribution} / ${f.max_possible}</span>
        </div>
        <div class="w-full h-1.5 bg-slate-800 rounded mt-1 overflow-hidden">
          <div class="h-full bg-cyan-500" style="width:${pct}%"></div>
        </div>
        <div class="text-[10px] text-slate-400 mt-0.5">${esc(f.raw_observation)}</div>
      </div>
    `;
  }).join('');
  document.getElementById('calibrationDisclosure').textContent = u.calibration_disclosure;

  // Claim Ledger & Region Explorer
  const led = pkg.claim_ledger;
  document.getElementById('ledgerHashBadge').textContent = 'SHA-256: ' + led.sha256_evidence_hash.slice(0, 20) + '...';
  document.getElementById('ledgerObs').textContent = JSON.stringify(led.source_observations, null, 2);
  document.getElementById('ledgerCalc').textContent = JSON.stringify(led.calculated_measurements, null, 2);
  document.getElementById('ledgerModel').textContent = JSON.stringify(led.model_predictions, null, 2);
  document.getElementById('ledgerNarrative').textContent = led.ai_explanation;

  const regSel = document.getElementById('regionSelect');
  const regs = led.regions || [];
  regSel.innerHTML = regs.length
    ? regs.map((r, i) => `<option value="${i}">${esc(r.region_id)} — ${esc(r.label)} (${r.area_ha != null ? r.area_ha + ' ha' : r.pixel_count + ' px'})</option>`).join('')
    : '<option value="-1">No contiguous regions above MMU</option>';
  renderSelectedRegion();

  // Execution Trace
  document.getElementById('traceDurationBadge').textContent = `Total: ${pkg.total_duration_ms} ms | Trace: ${pkg.trace_id}`;
  document.getElementById('traceTableBody').innerHTML = pkg.execution_steps.map(s => `
    <tr>
      <td class="py-1.5 px-2 mono">${s.step_order}</td>
      <td class="py-1.5 px-2 font-semibold text-slate-200">${esc(s.step_name)}</td>
      <td class="py-1.5 px-2 mono text-[10px] ${s.status === 'COMPLETED' ? 'text-emerald-400' : 'text-amber-300'}">${esc(s.status)}</td>
      <td class="py-1.5 px-2 mono">${s.duration_ms} ms</td>
      <td class="py-1.5 px-2 text-slate-400">${esc(s.inputs_summary)}</td>
      <td class="py-1.5 px-2 text-cyan-300">${esc(s.outputs_summary)}</td>
    </tr>
  `).join('');

  if (document.getElementById('viewMapBox').classList.contains('hidden') === false) {
    renderLeafletPolygons();
  }
}

function renderSelectedRegion() {
  if (!currentPkg) return;
  const idx = parseInt(document.getElementById('regionSelect').value, 10);
  const regs = currentPkg.claim_ledger.regions || [];
  const r = regs[idx];
  const mRow = document.getElementById('regionMetricsRow');
  if (!r) {
    mRow.innerHTML = '<div class="col-span-4 text-slate-500">No region selected.</div>';
    return;
  }
  mRow.innerHTML = `
    <div class="bg-slate-900 p-2 rounded"><b>Area:</b> ${r.area_ha != null ? r.area_ha + ' ha' : r.pixel_count + ' px'}</div>
    <div class="bg-slate-900 p-2 rounded"><b>Mean ΔNDWI:</b> ${r.mean_delta_ndwi ?? 'N/A'}</div>
    <div class="bg-slate-900 p-2 rounded"><b>Mean ΔNDVI:</b> ${r.mean_delta_ndvi ?? 'N/A'}</div>
    <div class="bg-slate-900 p-2 rounded"><b>SAR Δσ0:</b> ${r.mean_sar_delta_db != null ? r.mean_sar_delta_db + ' dB' : 'Single-Sensor'}</div>
  `;
  document.getElementById('patchT1').src = r.t1_patch_b64 || '';
  document.getElementById('patchT2').src = r.t2_patch_b64 || '';
  document.getElementById('patchDiff').src = r.diff_patch_b64 || '';
  document.getElementById('patchIdx').src = r.index_patch_b64 || '';
}

function setVisualTab(tab) {
  ['overlay', 'split', 'sar', 'map'].forEach(t => {
    document.getElementById('view' + t[0].toUpperCase() + t.slice(1) + 'Box').classList.toggle('hidden', t !== tab);
    const b = document.getElementById('vTab' + t[0].toUpperCase() + t.slice(1));
    b.className = t === tab ? 'px-2.5 py-1 rounded bg-cyan-600 text-white font-semibold' : 'px-2.5 py-1 rounded bg-slate-800 text-slate-300';
  });
  if (tab === 'map') renderLeafletPolygons();
}

function renderLeafletPolygons() {
  if (!mapInstance) {
    mapInstance = L.map('leafletMap').setView([16.51, 80.64], 12);
    L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
      attribution: 'Esri Reference Basemap (not analysis raster)'
    }).addTo(mapInstance);
    mapLayerGroup = L.layerGroup().addTo(mapInstance);
  }
  setTimeout(() => mapInstance.invalidateSize(), 100);
  if (!currentPkg) return;
  mapLayerGroup.clearLayers();
  const fc = currentPkg.claim_ledger.geojson_feature_collection;
  const p2 = currentPkg.provenance[1] || currentPkg.provenance[0];
  if (p2 && p2.bbox && p2.bbox.length === 4) {
    const [minLat, minLon, maxLat, maxLon] = p2.bbox;
    if (Math.abs(minLat) <= 90 && Math.abs(maxLat) <= 90) {
      const aoiBounds = [[minLat, minLon], [maxLat, maxLon]];
      L.rectangle(aoiBounds, { color: '#38bdf8', weight: 2, fillOpacity: 0.05 }).addTo(mapLayerGroup);
      mapInstance.fitBounds(aoiBounds);
    }
  }
  if (fc && fc.features && fc.features.length) {
    L.geoJSON(fc, {
      style: f => ({
        color: f.properties.category === 'water_increase' ? '#06b6d4' : '#ef4444',
        weight: 2,
        fillOpacity: 0.35
      }),
      onEachFeature: (f, layer) => {
        layer.bindPopup(`<b>${esc(f.properties.label)}</b><br/>Area: ${f.properties.area_ha ?? f.properties.pixel_count} ha<br/>ΔNDWI: ${f.properties.mean_delta_ndwi}`);
      }
    }).addTo(mapLayerGroup);
  }
}

function initSplitSwipe() {
  const wrap = document.getElementById('viewSplitBox');
  const handle = document.getElementById('splitHandle');
  const beforeWrap = document.getElementById('splitBeforeWrap');
  let sliding = false;
  handle.addEventListener('mousedown', () => sliding = true);
  window.addEventListener('mouseup', () => sliding = false);
  wrap.addEventListener('mousemove', e => {
    if (!sliding) return;
    const rect = wrap.getBoundingClientRect();
    const pct = Math.max(5, Math.min(95, ((e.clientX - rect.left) / rect.width) * 100));
    handle.style.left = pct + '%';
    beforeWrap.style.width = pct + '%';
  });
}

function toggleDrawCrop() {
  drawCropActive = !drawCropActive;
  document.getElementById('btnDrawCrop').classList.toggle('bg-cyan-700', drawCropActive);
  setVisualTab('overlay');
}

function clearAoiCrop() {
  aoiCropBox = null;
  document.getElementById('aoiRect').style.display = 'none';
  document.getElementById('aoiBadge').textContent = 'AOI: Full Scene';
}

function initAoiDraw() {
  const box = document.getElementById('viewOverlayBox');
  const rectEl = document.getElementById('aoiRect');
  box.addEventListener('mousedown', e => {
    if (!drawCropActive) return;
    const r = box.getBoundingClientRect();
    dragStart = { x: e.clientX - r.left, y: e.clientY - r.top, w: r.width, h: r.height };
    rectEl.style.display = 'block';
  });
  window.addEventListener('mousemove', e => {
    if (!dragStart) return;
    const r = box.getBoundingClientRect();
    const cx = Math.max(0, Math.min(r.width, e.clientX - r.left));
    const cy = Math.max(0, Math.min(r.height, e.clientY - r.top));
    const x0 = Math.min(dragStart.x, cx), y0 = Math.min(dragStart.y, cy);
    const x1 = Math.max(dragStart.x, cx), y1 = Math.max(dragStart.y, cy);
    rectEl.style.left = x0 + 'px'; rectEl.style.top = y0 + 'px';
    rectEl.style.width = (x1 - x0) + 'px'; rectEl.style.height = (y1 - y0) + 'px';
  });
  window.addEventListener('mouseup', e => {
    if (!dragStart) return;
    const r = box.getBoundingClientRect();
    const cx = Math.max(0, Math.min(r.width, e.clientX - r.left));
    const cy = Math.max(0, Math.min(r.height, e.clientY - r.top));
    const x0 = Math.min(dragStart.x, cx) / r.width;
    const y0 = Math.min(dragStart.y, cy) / r.height;
    const x1 = Math.max(dragStart.x, cx) / r.width;
    const y1 = Math.max(dragStart.y, cy) / r.height;
    dragStart = null;
    drawCropActive = false;
    document.getElementById('btnDrawCrop').classList.remove('bg-cyan-700');
    if (x1 - x0 >= 0.06 && y1 - y0 >= 0.06) {
      aoiCropBox = [Number(x0.toFixed(3)), Number(y0.toFixed(3)), Number(x1.toFixed(3)), Number(y1.toFixed(3))];
      document.getElementById('aoiBadge').textContent = `AOI Crop: [${aoiCropBox.join(', ')}]`;
    }
  });
}

function downloadEvidencePdf() {
  if (!currentPkg) return;
  window.open(currentPkg.report_download_url, '_blank');
}

window.addEventListener('DOMContentLoaded', init);
</script>
</body>
</html>
"""
