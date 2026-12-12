"""
SatQuery AI - Autonomous Vision-Language Satellite Intelligence (SIH 2026 PS 26167)
Dominance-Grade Black & Red Defense Intelligence Theme.
Integrates:
  1. Evaluation Layer: 4 Input Modes (Optical, SAR, Bi-Temporal, Optical+SAR),
     Remote-Sensing Domain Adaptation (BigEarthNet.txt), Agentic Controller with
     7 Specialist Tools, and Empirical Benchmark Evaluation (RSVQA, VRSBench, CDVQA, LEVIR-CD).
  2. Demo Layer: Interactive Map Viewport with Pan, Mouse-Wheel/Touch Zoom,
     Interactive AOI Draw Tool (thin cyan/red boundary, live coords, area in ha/km²),
     Split-Screen Comparison Slider, Calibrated Evidence View, and Live Copernicus Discovery.
"""

MISSION_CONTROL_HTML = """<!DOCTYPE html>
<html lang="en" class="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>SatQuery AI — Autonomous Vision-Language Satellite Intelligence</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="" />
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin=""></script>
  <script>
    tailwind.config = {
      darkMode: 'class',
      theme: {
        extend: {
          colors: {
            void: {
              950: '#070b14', // Deep Aerospace Slate Navy
              900: '#0d1527', // Slate Navy Cockpit
              850: '#111b33', 
              800: '#17233f', 
              700: '#223259',
              600: '#32477a'
            },
            crimson: {
              300: '#7dd3fc', // Light Sky Blue
              400: '#38bdf8', // Vibrant Sky Blue
              500: '#0ea5e9', // Ocean Blue
              600: '#2563eb', // ISRO Satellite Blue
              700: '#1d4ed8', // Deep Royal Blue
              800: '#1e40af', // Dark Cobalt
              900: '#1e3a8a', // Deep Navy Blue
              950: '#0c1a3a'  // Darkest Aerospace Blue
            }
          }
        }
      }
    }
  </script>
  <style>
    /* Comparison slider styles */
    .slider-container {
      position: relative;
      overflow: hidden;
    }
    .slider-handle {
      position: absolute;
      top: 0;
      bottom: 0;
      width: 3px;
      background-color: #38bdf8;
      cursor: ew-resize;
      z-index: 25;
      box-shadow: 0 0 12px rgba(56, 189, 248, 0.8);
    }
    .slider-handle::after {
      content: '< >';
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      background: #2563eb;
      color: white;
      font-size: 10px;
      font-weight: 800;
      padding: 4px 6px;
      border-radius: 9999px;
      box-shadow: 0 0 10px rgba(0,0,0,0.8);
      border: 1px solid rgba(255,255,255,0.4);
    }

    /* Interactive Viewport Pan & Zoom Layer */
    #viewportStage {
      transform-origin: 0 0;
      transition: transform 0.05s ease-out;
      will-change: transform;
    }
    .canvas-panning {
      cursor: grab !important;
    }
    .canvas-panning:active {
      cursor: grabbing !important;
    }
    .canvas-drawing {
      cursor: crosshair !important;
    }

    /* AOI Boundary Box: Thin cyan outline with subtle glow, never solid/opaque */
    #aoiBox {
      border: 2px solid #00f0ff;
      background: rgba(0, 240, 255, 0.08);
      box-shadow: 0 0 10px rgba(0, 240, 255, 0.35);
      position: absolute;
      pointer-events: none;
      z-index: 30;
      box-sizing: border-box;
    }
    #aoiBox.red-outline {
      border-color: #38bdf8;
      background: rgba(56, 189, 248, 0.08);
      box-shadow: 0 0 10px rgba(56, 189, 248, 0.35);
    }

    /* Custom Leaflet overrides */
    .leaflet-container {
      background: #070b14 !important;
      font-family: inherit !important;
    }
    .leaflet-control-zoom a {
      background-color: #0d1527 !important;
      color: #38bdf8 !important;
      border: 1px solid #1e3a8a !important;
    }
    .leaflet-control-zoom a:hover {
      background-color: #17233f !important;
      color: #ffffff !important;
    }
    .leaflet-control-scale-line {
      background: rgba(7, 11, 20, 0.85) !important;
      color: #38bdf8 !important;
      border-color: #38bdf8 !important;
      font-family: monospace !important;
      font-size: 10px !important;
      font-weight: bold !important;
    }
    .map-tooltip {
      background: rgba(7, 11, 20, 0.95) !important;
      color: #e2e8f0 !important;
      border: 1px solid #0284c7 !important;
      border-radius: 4px !important;
      font-size: 10px !important;
      padding: 3px 6px !important;
      box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.5) !important;
    }

    /* Smooth custom scrollbars */
    ::-webkit-scrollbar {
      width: 6px;
      height: 6px;
    }
    ::-webkit-scrollbar-track {
      background: #070b14;
    }
    ::-webkit-scrollbar-thumb {
      background: #1e293b;
      border-radius: 3px;
    }
    ::-webkit-scrollbar-thumb:hover {
      background: #2563eb;
    }
  </style>
</head>
<body class="bg-void-950 text-slate-100 min-h-screen flex flex-col font-sans antialiased overflow-x-hidden selection:bg-crimson-600 selection:text-white">

  <!-- Top Header Navigation -->
  <header class="border-b border-crimson-950/80 bg-void-900/90 backdrop-blur sticky top-0 z-50">
    <div class="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 min-h-[3.75rem] py-2 flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center space-x-2.5 min-w-0">
        <div class="w-9 h-9 sm:w-10 sm:h-10 shrink-0 rounded-lg bg-gradient-to-tr from-blue-600 to-cyan-500 flex items-center justify-center shadow-lg shadow-blue-600/30">
          <i class="fa-solid fa-satellite text-white text-base sm:text-lg"></i>
        </div>
        <div class="min-w-0">
          <div class="flex items-center space-x-1.5 sm:space-x-2">
            <span class="font-bold text-base sm:text-lg tracking-tight bg-gradient-to-r from-white via-blue-200 to-cyan-400 bg-clip-text text-transparent truncate">SatQuery AI</span>
            <span class="text-[10px] sm:text-xs px-1.5 sm:px-2 py-0.5 rounded-full bg-blue-950 text-cyan-400 border border-blue-800 font-mono font-semibold shrink-0">EO Intelligence</span>
          </div>
          <p class="text-[10px] sm:text-xs text-slate-400 truncate max-w-[210px] sm:max-w-none">Multimodal Remote Sensing &amp; Earth Observation Assistant</p>
        </div>
      </div>
      
      <div class="flex items-center space-x-1.5 sm:space-x-2.5 shrink-0">
        <div class="hidden lg:flex items-center space-x-2 text-xs text-slate-400 bg-void-950 px-3 py-1.5 rounded-md border border-void-700">
          <span class="w-2 h-2 rounded-full bg-cyan-400 animate-pulse"></span>
          <span>Router: <b class="text-cyan-400">Deterministic</b></span>
          <span class="text-slate-600">|</span>
          <span class="w-2 h-2 rounded-full bg-emerald-400"></span>
          <span>CDSE: <b class="text-emerald-400">Online</b></span>
          <span class="text-slate-600">|</span>
          <span class="text-cyan-400 font-mono">BigEarthNet Adapted</span>
        </div>
        <button onclick="openDataModal()" class="inline-flex items-center space-x-1.5 bg-void-850 hover:bg-void-800 text-slate-300 hover:text-white text-[11px] sm:text-xs font-medium px-2 sm:px-2.5 py-1.5 rounded-lg border border-void-700 hover:border-blue-600 transition shadow-sm">
          <i class="fa-solid fa-circle-question text-blue-400"></i>
          <span class="hidden sm:inline">Free Data</span>
        </button>
        <a href="/workbench" class="inline-flex items-center space-x-1.5 bg-cyan-950 hover:bg-cyan-900 text-cyan-200 hover:text-white text-[11px] sm:text-xs font-semibold px-2.5 py-1.5 rounded-lg border border-cyan-700 transition shadow-sm">
          <i class="fa-solid fa-microscope text-cyan-400"></i>
          <span>Evidence Workbench (v2)</span>
        </a>
        <button onclick="openTraceModal()" id="headerTraceBtn" class="inline-flex items-center space-x-1.5 bg-void-850 hover:bg-void-800 text-slate-300 hover:text-white text-[11px] sm:text-xs font-medium px-2 sm:px-2.5 py-1.5 rounded-lg border border-void-700 hover:border-blue-600 transition shadow-sm">
          <i class="fa-solid fa-microchip text-blue-400"></i>
          <span class="hidden sm:inline">Trace</span>
        </button>
        <button onclick="downloadLatestReport()" id="headerDownloadBtn" disabled class="disabled:opacity-40 disabled:cursor-not-allowed inline-flex items-center space-x-1.5 bg-gradient-to-r from-blue-700 to-cyan-600 hover:from-blue-600 hover:to-cyan-500 text-white text-[11px] sm:text-xs font-medium px-2.5 sm:px-3 py-1.5 rounded-lg transition shadow-md shadow-blue-900/30">
          <i class="fa-solid fa-file-pdf"></i>
          <span><span class="hidden sm:inline">Mission </span>PDF</span>
        </button>
      </div>
    </div>
  </header>

  <!-- Top "How to Use SatQuery AI" Guide Ribbon (Hidden from display) -->
  <section id="howToUseGuide" class="hidden bg-gradient-to-r from-void-900 via-void-850 to-void-900 border-b border-crimson-900/60 transition-all duration-300">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-2.5">
      <div class="flex items-center justify-between mb-2">
        <div class="flex items-center space-x-2">
          <span class="w-2.5 h-2.5 rounded-full bg-crimson-500 animate-ping"></span>
          <h2 class="text-xs font-bold uppercase tracking-wider text-crimson-300 flex items-center space-x-1.5">
            <i class="fa-solid fa-circle-info text-crimson-400"></i>
            <span>Quick Start Guide &mdash; How to Use SatQuery AI</span>
          </h2>
          <span class="text-[10px] bg-crimson-950 text-crimson-400 px-2 py-0.5 rounded border border-crimson-800 font-mono">4 Modes &bull; GeoTIFF/TIFF &bull; BigEarthNet Adapted</span>
        </div>
        <button onclick="toggleHowToUseGuide()" class="text-xs text-slate-400 hover:text-white flex items-center space-x-1 px-2 py-1 rounded bg-void-950 border border-void-700 hover:border-void-600">
          <span id="guideToggleText">Collapse Guide</span>
          <i id="guideToggleIcon" class="fa-solid fa-chevron-up text-[10px]"></i>
        </button>
      </div>

      <div id="guideStepsGrid" class="grid grid-cols-1 md:grid-cols-4 gap-2.5 text-xs">
        <div class="bg-void-950/80 border border-void-800 p-2.5 rounded-lg">
          <div class="flex items-center space-x-2 mb-1">
            <span class="w-5 h-5 rounded-full bg-crimson-600 text-white flex items-center justify-center font-bold text-[10px]">1</span>
            <span class="font-bold text-slate-200">Select Location &amp; Input Mode</span>
          </div>
          <p class="text-[11px] text-slate-400 leading-snug">
            Choose from 4 input types: <b>Single Optical</b>, <b>Single SAR</b>, <b>Bi-Temporal Pair</b>, or <b>Optical + SAR Pair</b>. GeoTIFF / TIFF supported.
          </p>
        </div>
        <div class="bg-void-950/80 border border-void-800 p-2.5 rounded-lg">
          <div class="flex items-center space-x-2 mb-1">
            <span class="w-5 h-5 rounded-full bg-crimson-600 text-white flex items-center justify-center font-bold text-[10px]">2</span>
            <span class="font-bold text-slate-200">Discover Scenes &amp; Draw AOI</span>
          </div>
          <p class="text-[11px] text-slate-400 leading-snug">
            Use <b>Draw AOI</b> to isolate target areas with a thin cyan boundary. View coordinates and live computed area in hectares / km².
          </p>
        </div>
        <div class="bg-void-950/80 border border-void-800 p-2.5 rounded-lg">
          <div class="flex items-center space-x-2 mb-1">
            <span class="w-5 h-5 rounded-full bg-crimson-600 text-white flex items-center justify-center font-bold text-[10px]">3</span>
            <span class="font-bold text-slate-200">Load Both Scenes &amp; Ask Natural Language Query</span>
          </div>
          <p class="text-[11px] text-slate-400 leading-snug">
            Type any question. SatQuery automatically routes to <b>VQA</b>, <b>Captioning</b>, <b>Grounding</b>, <b>Change Analysis</b>, or <b>Optical-SAR Fusion</b>.
          </p>
        </div>
        <div class="bg-void-950/80 border border-void-800 p-2.5 rounded-lg">
          <div class="flex items-center space-x-2 mb-1">
            <span class="w-5 h-5 rounded-full bg-crimson-600 text-white flex items-center justify-center font-bold text-[10px]">4</span>
            <span class="font-bold text-slate-200">Detect &amp; Quantify &mdash; Evidence &amp; Trace</span>
          </div>
          <p class="text-[11px] text-slate-400 leading-snug">
            Inspect split slider comparison, semi-transparent evidence overlays, physical hectare breakdown, and export official mission PDF dossier.
          </p>
        </div>
      </div>
    </div>
  </section>

  <!-- Primary Tab Bar: Evaluation & Operational Modules -->
  <nav class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-4 w-full" aria-label="Mission Control Workspace">
    <div class="flex flex-wrap gap-2 border-b border-void-800 pb-2" role="tablist">
      <button type="button" role="tab" aria-selected="true" onclick="switchMainTab('upload_analyze')" id="navTabUpload" class="px-4 py-2 rounded-lg text-xs font-bold transition flex items-center space-x-2 bg-crimson-600 text-white shadow-md shadow-crimson-900/30">
        <i class="fa-solid fa-cloud-arrow-up"></i>
        <span>Upload &amp; Analyze</span>
      </button>
      <button type="button" role="tab" aria-selected="false" onclick="switchMainTab('copernicus_aoi')" id="navTabCopernicus" class="px-4 py-2 rounded-lg text-xs font-semibold transition flex items-center space-x-2 bg-void-900 text-slate-400 hover:text-white border border-void-800 hover:border-void-700">
        <i class="fa-solid fa-satellite"></i>
        <span>Live Copernicus AOI (Data Acquisition)</span>
      </button>
      <button type="button" role="tab" aria-selected="false" onclick="switchMainTab('benchmarks')" id="navTabBenchmarks" class="px-4 py-2 rounded-lg text-xs font-semibold transition flex items-center space-x-2 bg-void-900 text-slate-400 hover:text-white border border-void-800 hover:border-void-700">
        <i class="fa-solid fa-chart-line text-cyan-400"></i>
        <span>Benchmark Evaluation (Judging Layer)</span>
      </button>
      <button type="button" role="tab" aria-selected="false" onclick="switchMainTab('traces_dossier')" id="navTabTraces" class="px-4 py-2 rounded-lg text-xs font-semibold transition flex items-center space-x-2 bg-void-900 text-slate-400 hover:text-white border border-void-800 hover:border-void-700">
        <i class="fa-solid fa-shield-halved text-emerald-400"></i>
        <span>Audit Traces &amp; Mission Records</span>
      </button>
    </div>
  </nav>

  <!-- Main Workspace Container -->
  <main class="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-4 grid grid-cols-1 lg:grid-cols-12 gap-5">

    <!-- Left Controls Panel (5 Cols) -->
    <div class="lg:col-span-5 space-y-4 flex flex-col">

      <!-- =================================================================== -->
      <!-- TAB 1: UPLOAD & ANALYZE (Primary Hero Interface)                     -->
      <!-- =================================================================== -->
      <div id="sectionUploadAnalyze" class="space-y-4">
        
        <!-- 4 Input Modes Selector -->
        <div class="bg-void-900 border border-void-800 rounded-xl p-3.5 shadow-sm space-y-2.5">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center space-x-1.5">
              <i class="fa-solid fa-sliders text-crimson-400"></i>
              <span>Select Input Mode</span>
            </span>
            <span id="activeInputModeBadge" class="text-[10px] text-crimson-300 bg-crimson-950/80 px-2 py-0.5 rounded border border-crimson-800 font-mono">Mode: Bi-Temporal Pair</span>
          </div>

          <div class="grid grid-cols-2 gap-2 text-xs">
            <!-- Mode 1: Single Optical -->
            <button onclick="selectInputMode('single_optical')" id="modeBtnOptical" class="p-2.5 rounded-lg border border-void-700 bg-void-950 text-left hover:border-crimson-500 transition space-y-1">
              <div class="flex items-center justify-between">
                <b class="text-slate-200 text-[11px]">1. Single Optical</b>
                <i class="fa-solid fa-sun text-amber-400 text-xs"></i>
              </div>
              <p class="text-[10px] text-slate-400 leading-tight">Sentinel-2 / Cartosat-2S True-color RGB or VNIR</p>
            </button>

            <!-- Mode 2: Single SAR -->
            <button onclick="selectInputMode('single_sar')" id="modeBtnSar" class="p-2.5 rounded-lg border border-void-700 bg-void-950 text-left hover:border-crimson-500 transition space-y-1">
              <div class="flex items-center justify-between">
                <b class="text-slate-200 text-[11px]">2. Single SAR</b>
                <i class="fa-solid fa-satellite-dish text-cyan-400 text-xs"></i>
              </div>
              <p class="text-[10px] text-slate-400 leading-tight">Sentinel-1 / RISAT C-band backscatter (VV/VH)</p>
            </button>

            <!-- Mode 3: Bi-Temporal Pair -->
            <button onclick="selectInputMode('bitemporal_pair')" id="modeBtnBiTemporal" class="p-2.5 rounded-lg border border-crimson-500 bg-crimson-950/40 text-left transition space-y-1">
              <div class="flex items-center justify-between">
                <b class="text-white text-[11px]">3. Bi-Temporal Pair</b>
                <i class="fa-solid fa-code-compare text-crimson-400 text-xs"></i>
              </div>
              <p class="text-[10px] text-slate-300 leading-tight">Same area, two dates (T1 baseline &amp; T2 follow-up)</p>
            </button>

            <!-- Mode 4: Optical + SAR Pair -->
            <button onclick="selectInputMode('optical_sar_pair')" id="modeBtnOptSar" class="p-2.5 rounded-lg border border-void-700 bg-void-950 text-left hover:border-crimson-500 transition space-y-1">
              <div class="flex items-center justify-between">
                <b class="text-slate-200 text-[11px]">4. Optical + SAR</b>
                <i class="fa-solid fa-layer-group text-purple-400 text-xs"></i>
              </div>
              <p class="text-[10px] text-slate-400 leading-tight">Co-registered pair for all-weather cloud penetration</p>
            </button>
          </div>
        </div>

        <!-- GeoTIFF / TIFF File Upload Drop Zone -->
        <div class="bg-void-900 border border-void-800 rounded-xl p-4 shadow-sm space-y-2.5">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center space-x-1.5">
              <i class="fa-solid fa-file-arrow-up text-blue-400"></i>
              <span>Upload Imagery Files</span>
            </span>
            <div class="flex items-center space-x-1.5">
              <button type="button" id="clearFilesBtn" onclick="clearUploadedFiles()" class="hidden text-[10px] text-slate-300 hover:text-white bg-void-850 hover:bg-void-800 px-2 py-0.5 rounded border border-void-700 transition">Clear</button>
              <span class="text-[10px] text-emerald-400 font-mono bg-emerald-950/80 px-2 py-0.5 rounded border border-emerald-900">All Formats &bull; GeoTIFF &amp; WebP</span>
            </div>
          </div>

          <!-- Mode-Specific Dynamic Upload Slots -->
          <div id="uploadPanelSingleOpt" class="hidden">
            <div class="border-2 border-dashed border-void-700 hover:border-blue-500 rounded-lg p-4 text-center cursor-pointer transition bg-void-950/60" onclick="document.getElementById('fileInputSingleOpt').click()">
              <input type="file" id="fileInputSingleOpt" accept=".tif,.tiff,.png,.jpg,.jpeg,.webp" class="hidden" onchange="handleSingleFileSelect(event, 'single_optical')">
              <i class="fa-solid fa-sun text-amber-400 text-xl mb-1"></i>
              <p class="text-xs text-slate-200 font-medium" id="uploadLabelSingleOpt">Upload 1 Optical Satellite Image (GeoTIFF, PNG, JPEG, WEBP)</p>
              <p class="text-[10px] text-slate-400 mt-1">Single-scene VQA, Captioning &amp; Grounding</p>
            </div>
          </div>

          <div id="uploadPanelSingleSar" class="hidden">
            <div class="border-2 border-dashed border-void-700 hover:border-cyan-500 rounded-lg p-4 text-center cursor-pointer transition bg-void-950/60" onclick="document.getElementById('fileInputSingleSar').click()">
              <input type="file" id="fileInputSingleSar" accept=".tif,.tiff,.png,.jpg,.jpeg,.webp" class="hidden" onchange="handleSingleFileSelect(event, 'single_sar')">
              <i class="fa-solid fa-satellite-dish text-cyan-400 text-xl mb-1"></i>
              <p class="text-xs text-slate-200 font-medium" id="uploadLabelSingleSar">Upload 1 SAR Radar Image (Sentinel-1 / RISAT GeoTIFF, TIFF, PNG)</p>
              <p class="text-[10px] text-slate-400 mt-1">Single-scene C-band Radar Backscatter Analysis</p>
            </div>
          </div>

          <div id="uploadPanelBiTemporal" class="space-y-2">
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
              <div class="border-2 border-dashed border-void-700 hover:border-blue-500 rounded-lg p-3 text-center cursor-pointer transition bg-void-950/60" onclick="document.getElementById('fileInputT1').click()">
                <input type="file" id="fileInputT1" accept=".tif,.tiff,.png,.jpg,.jpeg,.webp" class="hidden" onchange="handleBiTemporalFileSelect(event, 't1')">
                <i class="fa-solid fa-clock-rotate-left text-blue-400 text-lg mb-1"></i>
                <p class="text-[11px] font-bold text-slate-200">T1 &ndash; Earlier Satellite Image</p>
                <p class="text-[10px] text-slate-400 truncate mt-0.5" id="uploadLabelT1">Click to upload Baseline (Required)</p>
              </div>
              <div class="border-2 border-dashed border-void-700 hover:border-cyan-500 rounded-lg p-3 text-center cursor-pointer transition bg-void-950/60" onclick="document.getElementById('fileInputT2').click()">
                <input type="file" id="fileInputT2" accept=".tif,.tiff,.png,.jpg,.jpeg,.webp" class="hidden" onchange="handleBiTemporalFileSelect(event, 't2')">
                <i class="fa-solid fa-clock text-cyan-400 text-lg mb-1"></i>
                <p class="text-[11px] font-bold text-slate-200">T2 &ndash; Later Satellite Image</p>
                <p class="text-[10px] text-slate-400 truncate mt-0.5" id="uploadLabelT2">Click to upload Follow-up (Required)</p>
              </div>
            </div>
            <p class="text-[10px] text-slate-400" id="uploadLabel">Both T1 (Earlier) and T2 (Later) distinct images are required for Bi-Temporal comparison.</p>
          </div>

          <div id="uploadPanelOptSar" class="hidden">
            <div class="border-2 border-dashed border-void-700 hover:border-purple-500 rounded-lg p-4 text-center cursor-pointer transition bg-void-950/60" onclick="document.getElementById('fileInputOptSar').click()">
              <input type="file" id="fileInputOptSar" accept=".tif,.tiff,.png,.jpg,.jpeg,.webp" class="hidden" onchange="handleSingleFileSelect(event, 'optical_sar_pair')">
              <i class="fa-solid fa-layer-group text-purple-400 text-xl mb-1"></i>
              <p class="text-xs text-slate-200 font-medium" id="uploadLabelOptSar">Upload 1 Co-Registered Multi-Band Optical+SAR GeoTIFF (&ge;4 bands)</p>
              <p class="text-[10px] text-slate-400 mt-1">Or select the verified paired Cartosat + RISAT preset below</p>
            </div>
          </div>

          <div id="uploadProgressBar" class="hidden text-[10px] text-cyan-300 bg-cyan-950/40 border border-cyan-800/70 rounded px-2.5 py-1.5 font-mono"></div>

          <!-- Separate T1 / T2 Raster Loading & Alignment Status Panel -->
          <div id="pairLoadStatusBox" class="hidden rounded-lg bg-void-950 border border-void-800 p-2.5 space-y-1.5 text-[10px]">
            <div class="flex items-center justify-between border-b border-void-800 pb-1">
              <span class="font-bold text-slate-200 uppercase tracking-wider text-[9px]">Sentinel Raster Retrieval &amp; Alignment</span>
              <span id="pairGridSummary" class="font-mono text-cyan-300">Pending</span>
            </div>
            <div id="t1LoadStatus" class="flex items-center justify-between text-slate-300">
              <span><b>T1 (Earlier):</b> Waiting...</span>
            </div>
            <div id="t2LoadStatus" class="flex items-center justify-between text-slate-300">
              <span><b>T2 (Later):</b> Waiting...</span>
            </div>
          </div>

          <!-- Quick Preset Demo Scenarios Selector -->
          <div class="pt-1 space-y-1.5">
            <div class="flex items-center justify-between text-[11px] text-slate-400">
              <span class="font-semibold uppercase tracking-wider text-[10px]">Or Quick-Load Verified Competition Datasets:</span>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-[11px]">
              <button onclick="loadPresetScenario('scenario_3_optical_sar')" class="p-2 rounded bg-void-950 border border-void-700 hover:border-purple-500 text-left transition flex items-center space-x-2">
                <i class="fa-solid fa-layer-group text-purple-400 text-xs"></i>
                <div>
                  <b class="text-slate-200 block text-[10px]">Optical + SAR Fusion</b>
                  <span class="text-[9px] text-slate-400">Cartosat-2S + RISAT SAR pair</span>
                </div>
              </button>

              <button onclick="loadPresetScenario('nepal_flood')" class="p-2 rounded bg-void-950 border border-void-700 hover:border-cyan-500 text-left transition flex items-center space-x-2">
                <i class="fa-solid fa-water text-cyan-400 text-xs"></i>
                <div>
                  <b class="text-slate-200 block text-[10px]">Nepal Flood Corridor</b>
                  <span class="text-[9px] text-slate-400">Rasuwa Bhote Koshi S2 &amp; S1</span>
                </div>
              </button>

              <button onclick="loadPresetScenario('amaravati_corridor_growth')" class="p-2 rounded bg-void-950 border border-void-700 hover:border-amber-500 text-left transition flex items-center space-x-2">
                <i class="fa-solid fa-city text-amber-400 text-xs"></i>
                <div>
                  <b class="text-slate-200 block text-[10px]">Amaravati Corridor Growth</b>
                  <span class="text-[9px] text-slate-400">Sentinel-2 2025 vs 2026</span>
                </div>
              </button>

              <button onclick="loadPresetScenario('scenario_4_coastal')" class="p-2 rounded bg-void-950 border border-void-700 hover:border-emerald-500 text-left transition flex items-center space-x-2">
                <i class="fa-solid fa-anchor text-emerald-400 text-xs"></i>
                <div>
                  <b class="text-slate-200 block text-[10px]">Coastal Port Expansion</b>
                  <span class="text-[9px] text-slate-400">Visakhapatnam Breakwater</span>
                </div>
              </button>
            </div>
          </div>
        </div>

      </div>

      <!-- =================================================================== -->
      <!-- TAB 2: LIVE COPERNICUS AOI (Data Acquisition Support Module)         -->
      <!-- =================================================================== -->
      <div id="sectionCopernicusAOI" class="space-y-4 hidden">
        <div class="bg-void-900 border border-void-800 rounded-xl p-4 shadow-sm space-y-3">
          <div class="flex items-center justify-between">
            <h2 class="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center space-x-1.5">
              <i class="fa-solid fa-satellite text-blue-400"></i>
              <span>Live Copernicus Sentinel-2 &amp; SAR Discovery</span>
            </h2>
            <span class="text-[10px] text-emerald-400 font-mono bg-emerald-950/80 px-2 py-0.5 rounded border border-emerald-900">Data Acquisition Module</span>
          </div>

          <div class="space-y-2.5">
            <div class="flex gap-1.5">
              <input type="text" id="copernicusPlaceInput" value="" placeholder="Location (e.g. Vijayawada, India · Amaravati · Visakhapatnam · 16.51, 80.65)..." class="flex-1 bg-void-950 border border-void-700 rounded px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-blue-500" onkeydown="if(event.key==='Enter') executeCopernicusSearch()">
              <button onclick="executeCopernicusSearch()" id="btnCopernicusSearch" class="bg-blue-600 hover:bg-blue-500 text-white text-xs px-4 py-2 rounded font-semibold transition flex items-center space-x-1.5 shadow shadow-blue-900/40">
                <i class="fa-solid fa-magnifying-glass text-[10px]"></i>
                <span>Search Scenes</span>
              </button>
            </div>

            <div class="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs">
              <div>
                <label class="text-[10px] text-slate-400 block mb-0.5">Satellite Mission</label>
                <select id="copernicusSatSelect" onchange="updateYearOptionsForSatellite()" class="w-full bg-void-950 border border-void-700 rounded px-2 py-1.5 text-xs text-slate-200">
                  <option value="sentinel-2">Sentinel-2 (Optical, 2015+)</option>
                  <option value="sentinel-1">Sentinel-1 (SAR, 2014+)</option>
                </select>
              </div>
              <div>
                <label class="text-[10px] text-slate-400 block mb-0.5">Archive Year</label>
                <select id="copernicusYearSelect" class="w-full bg-void-950 border border-void-700 rounded px-2 py-1.5 text-xs text-slate-200">
                  <option value="">Latest / Regional Pair</option>
                  <option value="2026">2026</option>
                  <option value="2025">2025</option>
                  <option value="2024">2024</option>
                  <option value="2023">2023</option>
                  <option value="2022">2022</option>
                  <option value="2021">2021</option>
                  <option value="2020">2020</option>
                  <option value="2019">2019</option>
                  <option value="2018">2018</option>
                  <option value="2017">2017</option>
                  <option value="2016">2016</option>
                  <option value="2015">2015</option>
                </select>
              </div>
              <div class="col-span-2 sm:col-span-1 flex flex-col justify-end">
                <span class="text-[10px] text-slate-400 mb-0.5">Max Cloud: <b id="cloudCoverVal" class="text-cyan-400">25%</b></span>
                <input type="range" id="cloudCoverSlider" min="5" max="80" value="25" class="w-full accent-blue-500 cursor-pointer" oninput="document.getElementById('cloudCoverVal').innerText = this.value + '%'">
              </div>
            </div>

            <!-- Historical Bi-Temporal Comparison (T1 Year vs T2 Year) -->
            <div class="p-2.5 rounded-lg bg-void-950/80 border border-void-800 space-y-2">
              <div class="flex items-center justify-between">
                <span class="text-[11px] font-bold text-slate-200">Historical Period Comparison (Same AOI)</span>
                <span class="text-[10px] text-slate-400">STAC Metadata &amp; Footprint Check</span>
              </div>
              <div class="flex flex-wrap items-center gap-2 text-xs">
                <select id="histT1Year" class="bg-void-900 border border-void-700 rounded px-2 py-1 text-xs text-slate-200">
                  <option value="2020" selected>T1: 2020</option>
                  <option value="2019">T1: 2019</option>
                  <option value="2021">T1: 2021</option>
                  <option value="2022">T1: 2022</option>
                  <option value="2023">T1: 2023</option>
                  <option value="2024">T1: 2024</option>
                </select>
                <span class="text-slate-500 text-xs">vs</span>
                <select id="histT2Year" class="bg-void-900 border border-void-700 rounded px-2 py-1 text-xs text-slate-200">
                  <option value="2021" selected>T2: 2021</option>
                  <option value="2022">T2: 2022</option>
                  <option value="2023">T2: 2023</option>
                  <option value="2024">T2: 2024</option>
                  <option value="2025">T2: 2025</option>
                  <option value="2026">T2: 2026</option>
                </select>
                <button type="button" onclick="executeHistoricalComparison()" id="btnHistCompare" class="ml-auto bg-cyan-700 hover:bg-cyan-600 text-white text-[11px] font-semibold px-3 py-1 rounded transition">
                  Compare Years
                </button>
              </div>
            </div>

            <!-- Copernicus Live Results Container -->
            <div id="copernicusResultsList" class="space-y-2 max-h-[260px] overflow-y-auto pr-1 pt-1">
              <div class="text-center py-6 text-xs text-slate-500">
                Enter location, satellite, and year, then click <b>Search Scenes</b> or <b>Compare Years</b>.
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- =================================================================== -->
      <!-- TAB 3: BENCHMARK EVALUATION (SIH Judging Layer)                     -->
      <!-- =================================================================== -->
      <div id="sectionBenchmarks" class="space-y-4 hidden">
        <div class="bg-void-900 border border-void-800 rounded-xl p-4 shadow-sm space-y-3">
          <div class="flex items-center justify-between">
            <h2 class="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center space-x-1.5">
              <i class="fa-solid fa-chart-line text-cyan-400"></i>
              <span>Empirical Benchmark Evaluation Harness</span>
            </h2>
            <span class="text-[10px] text-cyan-400 font-mono bg-cyan-950/80 px-2 py-0.5 rounded border border-cyan-800">Zero Fake Metrics</span>
          </div>

          <p class="text-xs text-slate-400 leading-relaxed">
            Evaluates the adapted PyTorch specialist pipelines against official public benchmark splits: <b>RSVQA-HR</b>, <b>VRSBench</b>, <b>LEVIR-CD</b>, and <b>BigEarthNet.txt</b>. Computes real empirical metrics.
          </p>

          <div class="flex gap-2">
            <select id="benchmarkSuiteSelect" class="flex-1 bg-void-950 border border-void-700 rounded px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-500">
              <option value="all">Run All Standard Benchmarks</option>
              <option value="rsvqa">RSVQA-HR (Remote-Sensing VQA)</option>
              <option value="grounding">VRSBench (Referring Expression Grounding)</option>
              <option value="levir">LEVIR-CD (Bi-Temporal Change Detection)</option>
              <option value="bigearthnet">BigEarthNet.txt (Multimodal Domain Adaptation)</option>
            </select>

            <button onclick="triggerLiveBenchmarks()" id="btnRunBenchmarks" class="bg-cyan-600 hover:bg-cyan-500 text-white text-xs px-4 py-1.5 rounded font-bold transition flex items-center space-x-1.5 shadow">
              <i class="fa-solid fa-play text-[10px]"></i>
              <span>Evaluate</span>
            </button>
          </div>

          <!-- Benchmark Results Table Container -->
          <div id="benchmarkResultsTableCont" class="border border-void-800 rounded-lg overflow-hidden bg-void-950 text-xs">
            <div class="p-3 text-center text-slate-500">
              Click <b>Evaluate</b> to run live test inferences and calculate authentic accuracy, IoU, and F1-scores.
            </div>
          </div>
        </div>
      </div>

      <!-- =================================================================== -->
      <!-- TAB 4: AUDIT TRACES & MISSION DOSSIER                               -->
      <!-- =================================================================== -->
      <div id="sectionTracesDossier" class="space-y-4 hidden">
        <div class="bg-void-900 border border-void-800 rounded-xl p-4 shadow-sm space-y-3">
          <div class="flex items-center justify-between">
            <h2 class="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center space-x-1.5">
              <i class="fa-solid fa-shield-halved text-emerald-400"></i>
              <span>Operational Execution Traces</span>
            </h2>
            <span class="text-[10px] text-emerald-400 font-mono bg-emerald-950/80 px-2 py-0.5 rounded border border-emerald-900">Cryptographically Hashed</span>
          </div>

          <div id="recentTracesList" class="space-y-2 max-h-[300px] overflow-y-auto">
            <div class="p-3 bg-void-950 border border-void-800 rounded text-xs text-slate-400 text-center">
              Execute an analysis query to generate auditable mission traces.
            </div>
          </div>
        </div>
      </div>

      <!-- Natural Language Query Card (Shared across tabs) -->
      <div class="bg-void-900 border border-void-800 rounded-xl p-4 shadow-sm space-y-3">
        <div>
          <label class="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-1">
            Natural Language Query
          </label>
          <div class="relative">
            <textarea id="queryInput" rows="3" class="w-full bg-void-950 border border-void-700 rounded-lg p-3 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500 resize-none font-medium" placeholder="E.g. What infrastructure and environmental changes occurred in this monitored area?">What infrastructure and environmental changes occurred between these two dates?</textarea>
            <div class="absolute right-2.5 bottom-2.5 text-[10px] text-slate-500 font-mono">
              Plain English &bull; Auto-Routed
            </div>
          </div>
        </div>

        <!-- Notification Banner -->
        <div id="toastNotice" class="p-2 rounded-lg bg-void-950 border border-blue-700/80 text-blue-200 text-xs font-medium flex items-center space-x-1.5">
          <i class="fa-solid fa-satellite-dish text-cyan-400"></i>
          <span id="toastNoticeText">Ready for multi-spectral analysis. Draw an AOI or click <b>Analyze Satellite Images</b> below!</span>
        </div>

        <!-- Suggestion Pills -->
        <div class="flex flex-wrap gap-1.5">
          <button onclick="setQuery('What changed between these two acquisition dates?')" class="text-[10px] bg-void-950 border border-blue-900/80 hover:border-blue-500 px-2.5 py-1 rounded text-cyan-300 transition">🔄 What changed here?</button>
          <button onclick="setQuery('Describe the land cover and main landscape features in this image.')" class="text-[10px] bg-void-950 border border-void-700 hover:border-slate-400 px-2.5 py-1 rounded text-slate-300 transition">📝 Describe scene</button>
          <button onclick="setQuery('Highlight the water reservoir and river drainage boundaries.')" class="text-[10px] bg-void-950 border border-void-700 hover:border-slate-400 px-2.5 py-1 rounded text-slate-300 transition">💧 Highlight water body</button>
          <button onclick="setQuery('Use the optical and SAR images together to identify built-up and water-covered regions.')" class="text-[10px] bg-void-950 border border-purple-900 hover:border-purple-500 px-2.5 py-1 rounded text-purple-300 transition">🛰️ Optical-SAR cloud penetration</button>
        </div>

        <!-- Execute Action Button -->
        <button onclick="executeAnalysis()" id="executeBtn" class="w-full bg-gradient-to-r from-blue-700 via-blue-600 to-cyan-600 hover:from-blue-600 hover:to-cyan-500 text-white font-semibold py-2.5 px-4 rounded-lg text-xs flex items-center justify-center space-x-2 transition shadow-lg shadow-blue-900/40">
          <i class="fa-solid fa-wand-magic-sparkles"></i>
          <span>Analyze Satellite Images</span>
        </button>
      </div>

    </div>

    <!-- Right Visualization & Result Panel (7 Cols) -->
    <div class="lg:col-span-7 space-y-4">

      <!-- Viewport Card with Interactive AOI Draw, Pan, Zoom, Modes & Opacity Controls -->
      <div class="bg-void-900 border border-void-800 rounded-xl p-4 shadow-sm">
        
        <!-- Viewport Top Bar: Modes & Interactive Tools -->
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-2">
          <div class="flex items-center space-x-2">
            <span class="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center space-x-1.5">
              <i class="fa-solid fa-satellite text-blue-400"></i>
              <span>Main Satellite Viewport</span>
            </span>
            <span id="detectedBadge" class="hidden text-[10px] px-2 py-0.5 rounded font-mono font-medium bg-crimson-950 text-crimson-400 border border-crimson-800">
              Task: Change Detection
            </span>
          </div>

          <!-- Viewport Mode & Map Layer Selectors -->
          <div class="flex items-center space-x-1.5 bg-void-950 p-1 rounded-md border border-void-700 text-xs flex-wrap">
            <div class="flex items-center space-x-1 pr-1 border-r border-void-700">
              <button onclick="setMapLayer('satellite')" id="btnLayerSatellite" title="Satellite Reference Layer (Clean Imagery)" class="px-2 py-1 rounded text-slate-300 hover:text-white bg-slate-900 border border-slate-700 hover:border-blue-600 font-medium text-[10px] transition flex items-center space-x-1">
                <i class="fa-solid fa-earth-asia text-[10px]"></i>
                <span>Satellite Map</span>
              </button>
            </div>
            <button onclick="setViewMode('satellite')" id="btnViewSatellite" class="px-2.5 py-1 rounded bg-blue-600 text-white font-semibold text-[10px] transition flex items-center space-x-1 shadow">
              <i class="fa-solid fa-satellite text-[10px]"></i>
              <span>Satellite Image</span>
            </button>
            <button onclick="setViewMode('split')" id="btnViewSplit" class="px-2.5 py-1 rounded text-slate-400 hover:text-white font-medium text-[10px] transition flex items-center space-x-1">
              <i class="fa-solid fa-arrows-split-up-and-left text-[10px]"></i>
              <span>Split Comparison</span>
            </button>
            <button onclick="setViewMode('evidence')" id="btnViewEvidence" class="px-2.5 py-1 rounded text-slate-400 hover:text-white font-medium text-[10px] transition flex items-center space-x-1">
              <i class="fa-solid fa-bullseye text-[10px]"></i>
              <span>Evidence View</span>
            </button>
          </div>
        </div>

        <!-- Viewport Interactive Toolbar: Draw AOI, Pan/Zoom, Fit, Reset, Fullscreen -->
        <div class="flex flex-wrap items-center justify-between gap-2 mb-2 px-2.5 py-1.5 rounded-lg bg-void-950/90 border border-void-800 text-[11px]">
          
          <!-- Viewport Manipulation Controls -->
          <div class="flex items-center space-x-1.5">
            <button onclick="toggleDrawAOI()" id="btnDrawAOI" title="Click and drag on the map to draw Area of Interest" class="px-2 py-1 rounded bg-void-900 hover:bg-void-850 text-cyan-300 border border-cyan-800/80 hover:border-cyan-500 transition flex items-center space-x-1 font-semibold text-[10px]">
              <i class="fa-solid fa-draw-polygon"></i>
              <span id="drawAoiBtnText">Draw AOI</span>
            </button>

            <button onclick="fitToAOI()" id="btnFitAOI" title="Fit viewport to target location" class="px-2 py-1 rounded bg-void-900 hover:bg-void-850 text-slate-300 border border-void-700 transition flex items-center space-x-1 text-[10px]">
              <i class="fa-solid fa-crosshairs"></i>
              <span>Center</span>
            </button>

            <button onclick="resetZoomPan()" id="btnResetView" title="Reset Zoom to 100%" class="px-2 py-1 rounded bg-void-900 hover:bg-void-850 text-slate-300 border border-void-700 transition flex items-center space-x-1 text-[10px]">
              <i class="fa-solid fa-rotate-left"></i>
              <span>Reset</span>
            </button>

            <div class="flex items-center space-x-1 pl-1 border-l border-void-700">
              <button onclick="zoomViewport(1.2)" title="Zoom In" class="w-6 h-6 rounded bg-void-900 hover:bg-void-800 text-slate-300 flex items-center justify-center border border-void-700 text-xs">+</button>
              <button onclick="zoomViewport(0.833)" title="Zoom Out" class="w-6 h-6 rounded bg-void-900 hover:bg-void-800 text-slate-300 flex items-center justify-center border border-void-700 text-xs">-</button>
              <span id="zoomLevelIndicator" class="text-[10px] font-mono text-slate-400 px-1">100%</span>
            </div>

            <button onclick="toggleFullscreen()" title="Fullscreen Viewport" class="w-6 h-6 rounded bg-void-900 hover:bg-void-800 text-slate-300 flex items-center justify-center border border-void-700 text-xs">
              <i class="fa-solid fa-expand text-[10px]"></i>
            </button>
          </div>

          <!-- Basemap Switcher & Disclaimers -->
          <div class="flex items-center space-x-2">
            <div id="imageSourceBadge" class="inline-flex items-center space-x-1 text-[10px] bg-blue-950/80 text-cyan-300 px-2 py-0.5 rounded border border-blue-700/80 font-mono">
              <i id="imageSourceIcon" class="fa-solid fa-satellite text-blue-400"></i>
              <span id="imageSourceBadgeText">Analysis Image: Sentinel-2 L2A</span>
            </div>
            <button onclick="toggleReferenceBasemap()" id="btnToggleBasemap" class="text-[10px] text-slate-300 hover:text-white bg-void-900 border border-void-700 hover:border-blue-600 px-2 py-0.5 rounded transition flex items-center space-x-1">
              <i class="fa-solid fa-map text-slate-400"></i>
              <span id="toggleBasemapText">Toggle Satellite Tile</span>
            </button>
          </div>

          <!-- Evidence View Controls -->
          <div id="evidenceControlsBar" class="hidden flex-wrap items-center gap-2">
            <label class="flex items-center space-x-1 text-[10px] text-slate-300 cursor-pointer">
              <input type="checkbox" id="overlayToggleCheck" checked onchange="toggleOverlayVisibility(this.checked)" class="accent-blue-500 rounded">
              <span class="font-medium">Changes Overlay: <b id="overlayStateText" class="text-emerald-400">ON</b></span>
            </label>

            <div class="flex items-center space-x-1.5 pl-2 border-l border-void-700">
              <span class="text-slate-400 text-[10px]">Opacity:</span>
              <input type="range" id="overlayOpacitySlider" min="10" max="100" value="40" class="w-16 accent-blue-500 cursor-pointer" oninput="updateOverlayOpacity(this.value)">
              <span id="overlayOpacityVal" class="text-cyan-400 font-mono text-[10px] font-bold">40%</span>
            </div>

            <div class="flex items-center space-x-1 pl-2 border-l border-void-700">
              <button onclick="filterCategory('all')" id="catBtnAll" class="px-1.5 py-0.5 rounded text-[9px] font-bold bg-blue-600 text-white">All</button>
              <button onclick="filterCategory('water')" id="catBtnWater" class="px-1.5 py-0.5 rounded text-[9px] font-medium bg-void-900 text-cyan-300 border border-cyan-800 hover:bg-cyan-950/60">Water</button>
              <button onclick="filterCategory('builtup')" id="catBtnBuiltup" class="px-1.5 py-0.5 rounded text-[9px] font-medium bg-void-900 text-red-300 border border-red-800 hover:bg-red-950/60">Built-up</button>
              <button onclick="filterCategory('veg')" id="catBtnVeg" class="px-1.5 py-0.5 rounded text-[9px] font-medium bg-void-900 text-yellow-300 border border-yellow-800 hover:bg-yellow-950/60">Vegetation</button>
              <button onclick="filterCategory('uncertain')" id="catBtnUncertain" class="px-1.5 py-0.5 rounded text-[9px] font-medium bg-void-900 text-slate-400 border border-void-700 hover:bg-void-800">Uncertain</button>
            </div>
          </div>
        </div>

        <!-- Interactive Leaflet Canvas Viewport (Supports Real Map Zooming, Streets/Satellite, Pan, and Thin Cyan AOI Boundary) -->
        <div id="canvasViewport" class="relative w-full h-[450px] bg-slate-950 rounded-lg border border-void-800 overflow-hidden select-none cursor-grab" onwheel="handleViewportWheel(event)">
          
          <!-- 1. Real Interactive Map (Leaflet) with OpenStreetMap Streets, Esri Satellite, and Place Labels -->
          <div id="leafletMap" class="absolute inset-0 w-full h-full z-0 hidden"></div>

          <!-- Zoomable / Pannable Stage for Static Scene Overlay & Split Slider -->
          <div id="viewportStage" class="absolute inset-0 w-full h-full flex items-center justify-center pointer-events-auto z-10">
            <!-- 1. Real Analysis Image -->
            <img id="viewerBaseImg" src="/static/thumbs/rasuwa_s2_2026.jpg" onerror="this.onerror=null; this.src='/static/thumbs/vja_s2_2026_09_02.jpg'" alt="Analysis Image: Sentinel-2 L2A" class="absolute inset-0 w-full h-full object-contain pointer-events-none">
            
            <!-- 2. Optional Reference Basemap (Esri World Imagery) -->
            <img id="viewerBasemapImg" src="" alt="Reference basemap — not the image used for analysis." class="absolute inset-0 w-full h-full object-contain hidden pointer-events-none">

            <!-- 3. Semi-Transparent Evidence Overlay (Default 40% vivid color visibility) -->
            <img id="viewerOverlayImg" src="" alt="Evidence Overlay" class="absolute inset-0 w-full h-full object-contain transition-opacity z-10 hidden pointer-events-none" style="opacity: 0.40;">

            <!-- Split Screen Slider Container -->
            <div id="splitContainer" class="absolute inset-0 hidden z-15 pointer-events-none">
              <img id="viewerSplitImg" src="/static/thumbs/rasuwa_s2_2025.jpg" onerror="this.onerror=null; this.src='/static/thumbs/vja_s2_2025_08_15.jpg'" class="absolute inset-0 w-full h-full object-contain pointer-events-none" style="clip-path: inset(0 calc(100% - 50%) 0 0);">
              <div id="splitHandle" class="slider-handle pointer-events-auto" tabindex="0" role="slider" aria-label="Split Comparison Slider" aria-valuenow="50" style="left: 50%;"></div>
              <div class="absolute bottom-2.5 left-2.5 bg-void-950/90 border border-void-700 px-2 py-0.5 rounded text-[9px] font-mono text-slate-300 pointer-events-none shadow">
                <span>BEFORE (T1): <b id="splitDateBefore" class="text-white">2025-08-15</b></span>
              </div>
              <div class="absolute bottom-2.5 right-2.5 bg-void-950/90 border border-void-700 px-2 py-0.5 rounded text-[9px] font-mono text-slate-300 pointer-events-none shadow">
                <span>AFTER (T2): <b id="splitDateAfter" class="text-white">2026-09-02</b></span>
              </div>
            </div>

            <!-- Dynamic Drawn AOI Box (Thin High-Contrast Outline) -->
            <div id="aoiBox" class="hidden">
              <div id="aoiTag" class="absolute -top-5 left-0 bg-void-950/90 border border-cyan-400 text-cyan-300 text-[9px] font-mono px-1 rounded whitespace-nowrap shadow">
                AOI: ~45.2 ha
              </div>
            </div>
          </div>

          <!-- Real-Time Tactical Coordinates & Scene Details HUD -->
          <div id="viewerCoordsOverlay" class="absolute top-2.5 left-2.5 bg-void-950/90 border border-blue-600/70 rounded-md px-2.5 py-1.5 text-[11px] font-mono backdrop-blur-md shadow-lg z-20 pointer-events-none flex flex-col space-y-0.5">
            <div class="flex items-center space-x-1.5 text-blue-400 font-bold tracking-wider uppercase text-[10px]">
              <i class="fa-solid fa-crosshairs animate-pulse"></i>
              <span id="hudLocationName">VIJAYAWADA &bull; KRISHNA RIVER BASIN</span>
            </div>
            <div class="text-slate-200 font-semibold tracking-wide flex items-center space-x-1 text-[11px]">
              <span class="text-slate-400 text-[10px]">COORDS:</span>
              <span id="hudLatLon" class="text-emerald-400 font-bold">16.5062° N, 80.6480° E</span>
              <span id="sceneCoordinatesBadge" class="hidden">LAT/LON: 16.5062° N, 80.6480° E</span>
            </div>
            <div class="text-[9px] text-slate-400 flex items-center space-x-2">
              <span>BBOX: <b id="hudBbox" class="text-slate-300 font-normal">[16.46° N, 80.60° E] to [16.56° N, 80.70° E]</b></span>
            </div>
            <div id="hudAoiStats" class="text-[9px] text-cyan-300 pt-0.5 border-t border-void-800">
              Selected AOI Extent: <b id="hudAoiArea">Interactive Region (~262.1 ha)</b>
            </div>
          </div>

          <!-- Explainable Map Legend (Floating on Viewport) -->
          <div id="mapLegend" class="absolute bottom-3 left-3 bg-void-950/95 border border-blue-900/70 rounded-lg p-2.5 text-[10px] space-y-1 backdrop-blur shadow-2xl z-20 hidden pointer-events-none">
            <span class="font-bold text-slate-200 block border-b border-void-700 pb-0.5 uppercase tracking-wider text-[9px] flex items-center space-x-1">
              <i class="fa-solid fa-layer-group text-blue-400 text-[8px]"></i>
              <span>Evidence Legend</span>
            </span>
            <div class="flex items-center space-x-1.5"><span class="w-2.5 h-2.5 rounded-full bg-cyan-400 shadow-sm shadow-cyan-400/50"></span><span class="text-slate-300">Water expansion / Flood</span></div>
            <div class="flex items-center space-x-1.5"><span class="w-2.5 h-2.5 rounded-full bg-red-500 shadow-sm shadow-red-500/50"></span><span class="text-slate-300">New built-up / Impervious</span></div>
            <div class="flex items-center space-x-1.5"><span class="w-2.5 h-2.5 rounded-full bg-emerald-400 shadow-sm shadow-emerald-400/50"></span><span class="text-slate-300">Vegetation increase</span></div>
            <div class="flex items-center space-x-1.5"><span class="w-2.5 h-2.5 rounded-full bg-yellow-400 shadow-sm shadow-yellow-400/50"></span><span class="text-slate-300">Vegetation loss / Clearing</span></div>
            <div class="flex items-center space-x-1.5"><span class="w-2.5 h-2.5 rounded-full bg-slate-500 shadow-sm shadow-slate-500/50"></span><span class="text-slate-300">Uncertain / Cloud shadow</span></div>
          </div>

          <!-- Loading Spinner -->
          <div id="loadingOverlay" class="absolute inset-0 bg-void-950/85 backdrop-blur-sm flex flex-col items-center justify-center space-y-2 hidden z-40">
            <i class="fa-solid fa-circle-notch fa-spin text-blue-500 text-3xl"></i>
            <span class="text-xs text-slate-200 font-medium animate-pulse" id="loadingStatusText">Analyzing satellite imagery and preparing answer...</span>
          </div>
        </div>

        <!-- Ground-Truth Physical Hectare Statistics Card (Hidden per user request) -->
        <div id="hectareStatsCard" class="hidden">
          <b id="statTotalChanged">0.0 ha</b>
          <span id="statChangedPct">0.0% of AOI</span>
          <b id="statBuiltup">0.0 ha</b>
          <b id="statVegLoss">0.0 ha</b>
          <b id="statWaterInc">0.0 ha</b>
        </div>

        <!-- Viewport Metadata Footer -->
        <div class="mt-2 flex flex-col sm:flex-row sm:items-center justify-between text-[11px] text-slate-400 px-1 gap-1 border-t border-void-800 pt-2">
          <div class="flex items-center space-x-1.5 overflow-hidden text-ellipsis whitespace-nowrap">
            <span class="text-slate-500 font-semibold uppercase text-[10px]">Source:</span>
            <span id="sceneDataSource" class="text-crimson-300 font-medium">Copernicus Sentinel-2 L2A</span>
            <span>&bull;</span>
            <span>Date: <b id="footerDate" class="text-white">02 Sep 2026</b></span>
            <span>&bull;</span>
            <span>Cloud: <b id="footerCloud" class="text-emerald-400">2.8%</b></span>
          </div>
          <div class="flex items-center space-x-2 text-slate-400 font-mono text-[10px]">
            <span id="sceneCoordinatesBadge" class="text-crimson-400 font-bold bg-crimson-950/60 px-2 py-0.5 rounded border border-crimson-900/60">LAT/LON: 16.4387° N, 80.7647° E</span>
            <span>&bull;</span>
            <span id="sceneDimensions">512 x 512 px</span>
            <span>&bull;</span>
            <span id="sceneResolution">10 m GSD</span>
            <span>&bull;</span>
            <span id="sceneCRS">EPSG:4326 (WGS84)</span>
          </div>
        </div>
      </div>

      <!-- Direct Answer & Multi-Query Session Card -->
      <div class="bg-void-900 border border-void-800 rounded-xl p-4 shadow-sm space-y-3">
        <div class="flex items-center justify-between">
          <h3 class="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center space-x-1.5">
            <i class="fa-solid fa-clipboard-check text-crimson-400"></i>
            <span>Direct Answer</span>
          </h3>
          <div class="flex items-center space-x-2">
            <span class="text-[11px] text-slate-400">Confidence:</span>
            <div class="w-24 bg-void-950 rounded-full h-2 overflow-hidden border border-void-700">
              <div id="confidenceBar" class="bg-gradient-to-r from-red-600 to-emerald-500 h-full rounded-full transition-all duration-500" style="width: 94%"></div>
            </div>
            <span id="confidenceValue" class="text-xs font-mono font-bold text-crimson-400">94%</span>
          </div>
        </div>

        <!-- Confidence Calibration Explanation Box -->
        <div id="confidenceReasonBox" class="p-2 rounded bg-void-950 border border-void-700 text-[11px] text-slate-300">
          <i class="fa-solid fa-shield-halved text-crimson-400 mr-1.5"></i>
          <span id="confidenceReasonText">High confidence (93.8%): Clear optical/radar reflectance, minimal cloud haze, and verified spectral edge contrast.</span>
        </div>

        <div id="answerText" class="p-3 bg-void-950 border border-void-700 rounded-lg text-xs leading-relaxed text-slate-200">
          Scenes loaded. Click <b>Analyze Satellite Images</b> to execute deterministic routing, spectral change computation, or optical-SAR fusion.
        </div>

        <!-- Key Observations Bullets -->
        <div id="bulletContainer" class="hidden space-y-1 pt-0.5">
          <span class="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">Key Observations &amp; Summary</span>
          <ul id="bulletList" class="text-[11px] text-slate-300 space-y-1 list-disc list-inside"></ul>
        </div>

        <!-- Multi-Query Interactive Session Box -->
        <div class="border-t border-void-800 pt-2.5">
          <div class="flex items-center justify-between mb-1.5">
            <span class="text-[10px] font-bold uppercase tracking-wider text-slate-400 flex items-center space-x-1">
              <i class="fa-solid fa-comments text-crimson-400"></i>
              <span>Multi-Query Session Thread</span>
            </span>
            <span id="sessionActiveBadge" class="hidden text-[9px] text-emerald-400 font-mono bg-emerald-950 px-1.5 py-0.2 rounded">Active Context Cached</span>
          </div>
          <div id="chatHistoryBox" class="space-y-1.5 max-h-36 overflow-y-auto mb-2 text-xs"></div>
          <div class="flex gap-1.5">
            <input type="text" id="followUpQueryInput" placeholder="Ask another question about this imagery (e.g. 'Where are buildings?')..." class="flex-1 bg-void-950 border border-void-700 rounded px-2.5 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-crimson-500" onkeydown="if(event.key==='Enter') executeFollowUpQuery()">
            <button onclick="executeFollowUpQuery()" id="btnFollowUp" class="bg-void-800 hover:bg-crimson-600 text-slate-200 hover:text-white px-3 py-1.5 rounded text-xs font-semibold transition border border-void-700 hover:border-crimson-500">
              Ask
            </button>
          </div>
        </div>
      </div>



    </div>

  </main>

  <!-- Modal 1: How to Get Free Satellite Data Guide -->
  <div id="dataGuideModal" class="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 hidden">
    <div class="bg-void-900 border border-crimson-800/80 rounded-2xl max-w-2xl w-full p-6 space-y-4 shadow-2xl relative">
      <button onclick="closeDataModal()" class="absolute top-4 right-4 text-slate-400 hover:text-white text-lg">
        <i class="fa-solid fa-xmark"></i>
      </button>

      <div class="flex items-center space-x-3 border-b border-void-800 pb-3">
        <div class="w-10 h-10 rounded-lg bg-crimson-950 border border-crimson-800 text-crimson-400 flex items-center justify-center">
          <i class="fa-solid fa-earth-asia text-lg"></i>
        </div>
        <div>
          <h3 class="text-base font-bold text-white">How to Get Free Satellite Images &amp; Open Data</h3>
          <p class="text-xs text-slate-400">Official open-access Copernicus &amp; ISRO portals for remote sensing data</p>
        </div>
      </div>

      <div class="space-y-3 text-xs leading-relaxed text-slate-300">
        <div class="p-3 rounded-lg bg-void-950 border border-void-800 space-y-1.5">
          <b class="text-crimson-300 flex items-center space-x-1.5">
            <i class="fa-solid fa-globe text-emerald-400"></i>
            <span>1. Copernicus Data Space Ecosystem (CDSE) &mdash; Recommended</span>
          </b>
          <p>Register a free account on <a href="https://dataspace.copernicus.eu/browser" target="_blank" class="text-crimson-400 underline font-mono">dataspace.copernicus.eu/browser</a>. Search any location globally, filter by Sentinel-2 L2A (10m optical) or Sentinel-1 (SAR), and download free full-swath scenes or visual GeoTIFF crops.</p>
        </div>

        <div class="p-3 rounded-lg bg-void-950 border border-void-800 space-y-1.5">
          <b class="text-crimson-300 flex items-center space-x-1.5">
            <i class="fa-solid fa-satellite-dish text-cyan-400"></i>
            <span>2. ISRO Bhuvan Open Data Portal</span>
          </b>
          <p>Access free Indian remote sensing data at <a href="https://bhuvan.nrsc.gov.in" target="_blank" class="text-crimson-400 underline font-mono">bhuvan.nrsc.gov.in</a>. Includes Cartosat-1 DEMs, Resourcesat AWIFS/LISS-III multispectral mosaics, and flood hazard archives.</p>
        </div>

        <div class="p-3 rounded-lg bg-void-950 border border-void-800 space-y-1.5">
          <b class="text-crimson-300 flex items-center space-x-1.5">
            <i class="fa-solid fa-file-arrow-down text-purple-400"></i>
            <span>3. Direct Drop-In Upload</span>
          </b>
          <p>You can drag-and-drop any downloaded GeoTIFF or standard PNG/JPEG satellite images into the <b>Upload Images</b> tab to execute instant multi-band change detection or VQA.</p>
        </div>
      </div>

      <div class="flex justify-end pt-2 border-t border-void-800">
        <button onclick="closeDataModal()" class="bg-crimson-600 hover:bg-crimson-500 text-white font-medium text-xs px-4 py-2 rounded-lg transition">
          Got It, Return to Mission Control
        </button>
      </div>
    </div>
  </div>

  <!-- Modal 2: Audit Trace JSON Modal -->
  <div id="traceModal" class="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 hidden">
    <div class="bg-void-900 border border-crimson-800/80 rounded-2xl max-w-3xl w-full p-6 space-y-3 shadow-2xl relative flex flex-col max-h-[85vh]">
      <div class="flex items-center justify-between border-b border-void-800 pb-3 flex-shrink-0">
        <div class="flex items-center space-x-2">
          <i class="fa-solid fa-code text-crimson-400"></i>
          <h3 class="text-sm font-bold text-white">Full Post-Mission Audit Trace Record</h3>
          <span id="modalTraceId" class="text-[10px] font-mono text-slate-400 bg-void-950 px-2 py-0.5 rounded border border-void-700">Trace ID</span>
        </div>
        <button onclick="closeTraceModal()" class="text-slate-400 hover:text-white">
          <i class="fa-solid fa-xmark"></i>
        </button>
      </div>

      <div class="flex-1 overflow-y-auto bg-void-950 p-3 rounded-lg border border-void-800 font-mono text-[11px] text-emerald-400 select-all">
        <pre id="traceJsonViewer">No trace data available.</pre>
      </div>

      <div class="flex justify-between items-center pt-2 border-t border-void-800 flex-shrink-0">
        <button onclick="copyTraceJson()" class="bg-void-800 hover:bg-void-700 text-slate-200 text-xs px-3 py-1.5 rounded transition">
          Copy JSON Trace
        </button>
        <button onclick="closeTraceModal()" class="bg-crimson-600 hover:bg-crimson-500 text-white text-xs px-4 py-1.5 rounded font-semibold transition">
          Close
        </button>
      </div>
    </div>
  </div>

  <!-- JavaScript Application Logic -->
  <script>
    let activeInputMode = 'bitemporal_pair';
    let selectedFiles = [];
    let t1File = null;
    let t2File = null;
    let activeSceneIds = null;
    let loadedPairId = null;
    let activeAnalysisMode = null;
    let currentSessionTraceId = null;
    let currentResponse = null;
    let viewMode = 'satellite';
    let currentDisplayMode = 'image'; // 'image' (uploaded & satellite data) or 'map' (clean satellite tile map)

    function escapeHtml(val) {
      return String(val ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }

    function showToast(msg, isError = false) {
      const toast = document.getElementById('toastNotice');
      const txt = document.getElementById('toastNoticeText');
      if (!toast || !txt) return;
      toast.className = isError
        ? 'p-2 rounded-lg bg-red-950/80 border border-red-600/80 text-red-200 text-xs font-medium flex items-center space-x-1.5'
        : 'p-2 rounded-lg bg-void-950 border border-blue-700/80 text-blue-200 text-xs font-medium flex items-center space-x-1.5';
      txt.textContent = msg;
      toast.classList.remove('hidden');
    }

    // Interactive Viewport Pan/Zoom state
    let zoomLevel = 1.0;
    let panX = 0;
    let panY = 0;
    let isPanning = false;
    let startX = 0;
    let startY = 0;

    // Interactive AOI Drawing state
    let isDrawingAOI = false;
    let aoiStartX = 0;
    let aoiStartY = 0;
    let drawnAOIBbox = null; // [minX, minY, maxX, maxY] normalized 0..1

    // Interactive Leaflet Spatial Map State
    let leafletMap = null;
    let satelliteTileLayer = null;
    let currentTileLayer = null;
    let currentTileLayerName = 'satellite';
    let mapOverlayLayer = null;
    let mapBoxesLayer = null;
    let mapAoiLayer = null;
    let mapAoiStartLatLng = null;

    // Data Authenticity & Viewport HUD metadata
    let isBasemapActive = false;
    let activeSceneMetadata = {
      provider: "Copernicus Data Space Ecosystem",
      sensor: "Sentinel-2 L2A",
      scene_id: "S2B_MSIL2A_20260902T045929_44QND_T2",
      acquisition_date: "2026-09-02",
      aoi_bbox: [80.74, 16.42, 80.78, 16.46],
      resolution_m: 10.0,
      analysis_trace_id: "trace-copernicus-baseline"
    };

    window.addEventListener('DOMContentLoaded', () => {
      initLeafletMap();
      initSplitSlider();
      initViewportPanZoomAndAOI();
      selectInputMode('bitemporal_pair');
      activeSceneIds = 'rasuwa_s2_2025,rasuwa_s2_2026';
      activeAnalysisMode = 'change';
      updateYearOptionsForSatellite();
      updateDataAuthenticityRecord();
      loadRecentAuditTraces();
    });

    // -------------------------------------------------------------------------
    // Main Tab Switching
    // -------------------------------------------------------------------------
    function switchMainTab(tabId) {
      const tabs = ['upload_analyze', 'copernicus_aoi', 'benchmarks', 'traces_dossier'];
      tabs.forEach(t => {
        const sec = document.getElementById(
          t === 'upload_analyze' ? 'sectionUploadAnalyze' :
          t === 'copernicus_aoi' ? 'sectionCopernicusAOI' :
          t === 'benchmarks' ? 'sectionBenchmarks' : 'sectionTracesDossier'
        );
        const btn = document.getElementById(
          t === 'upload_analyze' ? 'navTabUpload' :
          t === 'copernicus_aoi' ? 'navTabCopernicus' :
          t === 'benchmarks' ? 'navTabBenchmarks' : 'navTabTraces'
        );

        if (t === tabId) {
          if (sec) sec.classList.remove('hidden');
          if (btn) {
            btn.className = 'px-4 py-2 rounded-lg text-xs font-bold transition flex items-center space-x-2 bg-blue-600 text-white shadow-md shadow-blue-900/30';
            btn.setAttribute('aria-selected', 'true');
          }
        } else {
          if (sec) sec.classList.add('hidden');
          if (btn) {
            btn.className = 'px-4 py-2 rounded-lg text-xs font-semibold transition flex items-center space-x-2 bg-void-900 text-slate-400 hover:text-white border border-void-800 hover:border-void-700';
            btn.setAttribute('aria-selected', 'false');
          }
        }
      });

      if (tabId === 'benchmarks') {
        loadBenchmarkResults();
      } else if (tabId === 'traces_dossier') {
        loadRecentAuditTraces();
      } else if (tabId === 'upload_analyze') {
        if (leafletMap) setTimeout(() => leafletMap.invalidateSize(), 150);
      }
    }

    // -------------------------------------------------------------------------
    // 4 Input Mode Selection
    // -------------------------------------------------------------------------
    function selectInputMode(mode) {
      activeInputMode = mode;
      const modes = ['single_optical', 'single_sar', 'bitemporal_pair', 'optical_sar_pair'];
      modes.forEach(m => {
        const btnId = m === 'single_optical' ? 'modeBtnOptical' :
                      m === 'single_sar' ? 'modeBtnSar' :
                      m === 'bitemporal_pair' ? 'modeBtnBiTemporal' : 'modeBtnOptSar';
        const btn = document.getElementById(btnId);
        if (btn) {
          if (m === mode) {
            btn.className = 'p-2.5 rounded-lg border border-crimson-500 bg-crimson-950/40 text-left transition space-y-1 shadow-sm shadow-crimson-900/20';
          } else {
            btn.className = 'p-2.5 rounded-lg border border-void-700 bg-void-950 text-left hover:border-crimson-500 transition space-y-1';
          }
        }
      });

      const badge = document.getElementById('activeInputModeBadge');
      if (badge) {
        badge.innerText = 'Mode: ' + mode.replace(/_/g, ' ').replace(/\\b\\w/g, l => l.toUpperCase());
      }

      // Dynamically show exact upload panel per mode and clear stale uploads
      const panelMap = {
        single_optical: 'uploadPanelSingleOpt',
        single_sar: 'uploadPanelSingleSar',
        bitemporal_pair: 'uploadPanelBiTemporal',
        optical_sar_pair: 'uploadPanelOptSar'
      };
      Object.entries(panelMap).forEach(([m, pid]) => {
        const el = document.getElementById(pid);
        if (el) el.classList.toggle('hidden', m !== mode);
      });
      clearUploadedFiles(true);
      activeSceneIds = null;
      loadedPairId = null;
      activeAnalysisMode = null;
      currentSessionTraceId = null;
      const statusBox = document.getElementById('pairLoadStatusBox');
      if (statusBox) statusBox.classList.add('hidden');
      const execBtn = document.getElementById('executeBtn');
      if (execBtn) execBtn.disabled = false;

      // Update suggested query based on mode
      if (mode === 'single_optical') {
        setQuery('Describe the land cover and main objects visible in this optical scene.');
      } else if (mode === 'single_sar') {
        setQuery('Analyze C-band SAR backscatter to map rough double-bounce structures and calm specular water.');
      } else if (mode === 'bitemporal_pair') {
        setQuery('What infrastructure and environmental changes occurred between these two acquisition dates?');
      } else if (mode === 'optical_sar_pair') {
        setQuery('Use the optical and SAR images together to identify built-up and water-covered regions.');
      }
    }

    function quickJumpCity(city) {
      const input = document.getElementById('copernicusPlaceInput');
      if (input) input.value = city;
      executeCopernicusSearch();
    }

    // -------------------------------------------------------------------------
    // Preset Demo Packages Loader
    // -------------------------------------------------------------------------
    function loadPresetScenario(scenarioKey) {
      switchToImageView('satellite');
      resetZoomPan();
      if (scenarioKey === 'scenario_3_optical_sar') {
        selectInputMode('optical_sar_pair');
        activeSceneIds = 'scenario_3_optical_sar';
        activeAnalysisMode = 'fusion';
        selectedFiles = [];

        document.getElementById('viewerBaseImg').src = '/static/demo_scenarios/scenario_3_optical_sar/optical.png';
        document.getElementById('viewerSplitImg').src = '/static/demo_scenarios/scenario_3_optical_sar/sar.png';
        document.getElementById('sceneDataSource').innerText = 'Cartosat-2S Optical + RISAT C-band SAR Pair';
        updateCoordinatesHUD('Coastal Port Terminal', '17.69° N, 83.22° E', '[17.65° N, 83.18° E] to [17.73° N, 83.26° E]');
        setQuery('Penetrate cloud cover using paired optical and SAR data to map storage tanks and coastline.');
        resetViewerOverlays();
      } else if (scenarioKey === 'nepal_flood') {
        selectInputMode('bitemporal_pair');
        activeSceneIds = 'rasuwa_s2_2025,rasuwa_s2_2026';
        activeAnalysisMode = 'change';
        selectedFiles = [];

        document.getElementById('viewerBaseImg').src = '/static/thumbs/rasuwa_s2_2026.jpg';
        document.getElementById('viewerSplitImg').src = '/static/thumbs/rasuwa_s2_2025.jpg';
        document.getElementById('sceneDataSource').innerText = 'Copernicus Sentinel-2 L2A (2025 vs 2026), Rasuwa';
        updateCoordinatesHUD('River Corridor near Rasuwa / Bhote Koshi', '28.1754° N, 85.4776° E', '[28.08° N, 85.32° E] to [28.25° N, 85.50° E]');
        setQuery('Detect satellite-observed newly water-covered area along the Bhote Koshi river corridor.');
        resetViewerOverlays();
      } else if (scenarioKey === 'amaravati_corridor_growth') {
        selectInputMode('bitemporal_pair');
        activeSceneIds = 'amr_s2_2025_08_12,amr_s2_2026_09_01';
        activeAnalysisMode = 'change';
        selectedFiles = [];

        document.getElementById('viewerBaseImg').src = '/static/thumbs/amaravati_s2_2026.jpg';
        document.getElementById('viewerSplitImg').src = '/static/thumbs/amaravati_s2_2025.jpg';
        document.getElementById('splitDateBefore').innerText = '2025-08-12';
        document.getElementById('splitDateAfter').innerText = '2026-09-01';
        document.getElementById('sceneDataSource').innerText = 'Copernicus Sentinel-2 L2A (2025 vs 2026), Amaravati';
        updateCoordinatesHUD('Amaravati Capital Region, AP', '16.5400° N, 80.5100° E', '[16.48° N, 80.45° E] to [16.60° N, 80.58° E]');
        activeSceneMetadata.aoi_bbox = [80.45, 16.48, 80.58, 16.60];
        setQuery('Quantify urban expansion and infrastructure corridors in Amaravati Capital Region between 2025 and 2026.');
        resetViewerOverlays();
      } else if (scenarioKey === 'scenario_4_coastal') {
        selectInputMode('bitemporal_pair');
        activeSceneIds = 'scenario_4_coastal';
        activeAnalysisMode = 'change';
        selectedFiles = [];

        document.getElementById('viewerBaseImg').src = '/static/demo_scenarios/scenario_4_coastal/t2.png';
        document.getElementById('viewerSplitImg').src = '/static/demo_scenarios/scenario_4_coastal/t1.png';
        document.getElementById('sceneDataSource').innerText = 'Sentinel-2 L2A Coastal Corridor, Visakhapatnam Port';
        updateCoordinatesHUD('Visakhapatnam Port & Breakwater Extension', '17.69° N, 83.22° E', '[17.62° N, 83.15° E] to [17.75° N, 83.32° E]');
        setQuery('What new coastal infrastructure or breakwater structures were constructed between T1 and T2?');
        resetViewerOverlays();
      }

      const toast = document.getElementById('toastNotice');
      if (toast) {
        document.getElementById('toastNoticeText').innerHTML = `Loaded verified preset dataset. Click <b>Analyze Satellite Images</b> to execute!`;
        toast.classList.remove('hidden');
      }
    }

    function loadNepalFloodAOI(useSar) {
      switchToImageView('satellite');
      resetZoomPan();
      if (useSar) {
        selectInputMode('optical_sar_pair');
        activeSceneIds = 'scenario_3_optical_sar';
        activeAnalysisMode = 'fusion';
        document.getElementById('sceneDataSource').innerText = 'Sentinel-1 C-band SAR + Sentinel-2, Rasuwa / Bhote Koshi';
        setQuery('Penetrate cloud cover using Sentinel-1 SAR to map water accumulation along the Bhote Koshi corridor.');
      } else {
        selectInputMode('bitemporal_pair');
        activeSceneIds = 'rasuwa_s2_2025,rasuwa_s2_2026';
        activeAnalysisMode = 'change';
        document.getElementById('sceneDataSource').innerText = 'Sentinel-2 L2A Clear Optical, Rasuwa / Bhote Koshi';
        setQuery('Detect satellite-observed newly water-covered area along the Bhote Koshi river corridor.');
      }
      resetViewerOverlays();
    }

    // -------------------------------------------------------------------------
    // Interactive Spatial Map Viewport (Leaflet & Satellite Imagery)
    // -------------------------------------------------------------------------
    function initLeafletMap() {
      const mapCont = document.getElementById('leafletMap');
      if (!mapCont || leafletMap) return;

      try {
        leafletMap = L.map('leafletMap', {
          center: [16.5062, 80.6480], // Vijayawada / Krishna River basin
          zoom: 13,
          minZoom: 3,
          maxBounds: [[-85, -180], [85, 180]],
          maxBoundsViscosity: 1.0,
          worldCopyJump: false,
          zoomControl: false,
          attributionControl: true
        });

        // Esri World Imagery (Clean High-Resolution Satellite Reference without road/street clutter)
        satelliteTileLayer = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
          maxZoom: 19,
          noWrap: true,
          attribution: 'Tiles &copy; Esri, Maxar'
        });

        currentTileLayer = satelliteTileLayer;
        currentTileLayer.addTo(leafletMap);
        currentTileLayerName = 'satellite';

        // Layer group for colored bounding boxes and changes
        mapBoxesLayer = L.layerGroup().addTo(leafletMap);

        // Track live coordinates on mouse move
        leafletMap.on('mousemove', (e) => {
          const lat = e.latlng.lat;
          const lng = e.latlng.lng;
          const latStr = `${Math.abs(lat).toFixed(4)}° ${lat >= 0 ? 'N' : 'S'}, ${Math.abs(lng).toFixed(4)}° ${lng >= 0 ? 'E' : 'W'}`;
          const coordsEl = document.getElementById('hudLatLon');
          const badgeEl = document.getElementById('sceneCoordinatesBadge');
          if (coordsEl) coordsEl.innerText = latStr;
          if (badgeEl) badgeEl.innerText = 'LAT/LON: ' + latStr;
        });

        // Track bounding box changes
        leafletMap.on('moveend', () => {
          const b = leafletMap.getBounds();
          const bboxEl = document.getElementById('hudBbox');
          if (bboxEl) {
            bboxEl.innerText = `[${b.getSouth().toFixed(2)}° N, ${b.getWest().toFixed(2)}° E] to [${b.getNorth().toFixed(2)}° N, ${b.getEast().toFixed(2)}° E]`;
          }
        });

        setupMapAoiDraw();

        setTimeout(() => {
          if (leafletMap) leafletMap.invalidateSize();
        }, 300);
      } catch (e) {
        console.warn('Leaflet map initialization deferred:', e);
      }
    }

    function switchToImageView(mode) {
      currentDisplayMode = 'image';
      const stage = document.getElementById('viewportStage');
      const mapCont = document.getElementById('leafletMap');
      if (stage) stage.classList.remove('hidden');
      if (mapCont) mapCont.classList.add('hidden');

      const btnSat = document.getElementById('btnLayerSatellite');
      if (btnSat) btnSat.className = 'px-2 py-1 rounded text-slate-300 hover:text-white bg-slate-900 border border-slate-700 hover:border-blue-600 font-medium text-[10px] transition flex items-center space-x-1';

      if (mode) {
        setViewMode(mode);
      }
    }

    function switchToMapView(layerName) {
      currentDisplayMode = 'map';
      const stage = document.getElementById('viewportStage');
      const mapCont = document.getElementById('leafletMap');
      if (stage) stage.classList.add('hidden');
      if (mapCont) mapCont.classList.remove('hidden');

      ['btnViewSatellite', 'btnViewSplit', 'btnViewEvidence'].forEach(id => {
        const b = document.getElementById(id);
        if (b) b.className = 'px-2.5 py-1 rounded text-slate-400 hover:text-white font-medium text-[10px] transition flex items-center space-x-1';
      });

      const splitCont = document.getElementById('splitContainer');
      if (splitCont) splitCont.classList.add('hidden');

      setMapLayer('satellite');
      if (leafletMap) {
        setTimeout(() => {
          leafletMap.invalidateSize();
          if (leafletMap.getZoom() < 4 && activeSceneMetadata.aoi_bbox) {
            flyToLocation(null, null, 13, activeSceneMetadata.aoi_bbox);
          }
        }, 60);
      }
    }

    function setMapLayer(layerName) {
      currentDisplayMode = 'map';
      const stage = document.getElementById('viewportStage');
      const mapCont = document.getElementById('leafletMap');
      if (stage) stage.classList.add('hidden');
      if (mapCont) mapCont.classList.remove('hidden');

      ['btnViewSatellite', 'btnViewSplit', 'btnViewEvidence'].forEach(id => {
        const b = document.getElementById(id);
        if (b) b.className = 'px-2.5 py-1 rounded text-slate-400 hover:text-white font-medium text-[10px] transition flex items-center space-x-1';
      });

      if (!leafletMap) initLeafletMap();
      currentTileLayerName = 'satellite';

      if (currentTileLayer && leafletMap && leafletMap.hasLayer(currentTileLayer)) {
        leafletMap.removeLayer(currentTileLayer);
      }
      currentTileLayer = satelliteTileLayer;
      if (currentTileLayer && leafletMap) {
        leafletMap.addLayer(currentTileLayer);
        setTimeout(() => leafletMap.invalidateSize(), 50);
      }

      const btnSat = document.getElementById('btnLayerSatellite');
      if (btnSat) {
        btnSat.className = 'px-2 py-1 rounded bg-blue-600 text-white font-semibold text-[10px] transition shadow flex items-center space-x-1';
      }

      const badgeText = document.getElementById('imageSourceBadgeText');
      if (badgeText) {
        badgeText.innerText = 'Map: Satellite Reference Imagery';
      }
    }

    function flyToLocation(lat, lon, zoom, bbox) {
      if (!leafletMap) return;
      if (bbox && bbox.length === 4) {
        let south = bbox[0], west = bbox[1], north = bbox[2], east = bbox[3];
        if (south > north) { const t = south; south = north; north = t; }
        if (west > east) { const t = west; west = east; east = t; }
        if (Math.abs(south) > 50 && Math.abs(west) < 50) {
          const ts = south, tw = west, tn = north, te = east;
          west = ts; south = tw; east = tn; north = te;
        }
        leafletMap.fitBounds([[south, west], [north, east]], { maxZoom: 15, animate: true });
      } else if (lat && lon) {
        leafletMap.flyTo([lat, lon], zoom || 13, { animate: true, duration: 1.0 });
      }
    }

    function setupMapAoiDraw() {
      if (!leafletMap) return;

      leafletMap.on('mousedown', (e) => {
        if (!isDrawingAOI) return;
        mapAoiStartLatLng = e.latlng;
        if (mapAoiLayer) {
          leafletMap.removeLayer(mapAoiLayer);
          mapAoiLayer = null;
        }
        const bounds = L.latLngBounds(e.latlng, e.latlng);
        mapAoiLayer = L.rectangle(bounds, {
          color: '#06b6d4',
          weight: 2,
          dashArray: '5, 5',
          fillColor: '#06b6d4',
          fillOpacity: 0.15
        }).addTo(leafletMap);
      });

      leafletMap.on('mousemove', (e) => {
        if (!isDrawingAOI || !mapAoiStartLatLng || !mapAoiLayer) return;
        const bounds = L.latLngBounds(mapAoiStartLatLng, e.latlng);
        mapAoiLayer.setBounds(bounds);

        const sw = bounds.getSouthWest();
        const ne = bounds.getNorthEast();
        const dLatM = Math.abs(ne.lat - sw.lat) * 111320;
        const dLonM = Math.abs(ne.lng - sw.lng) * 111320 * Math.cos(((sw.lat + ne.lat) / 2) * Math.PI / 180);
        const approxHa = ((dLatM * dLonM) / 10000).toFixed(1);

        const aoiTag = document.getElementById('aoiTag');
        if (aoiTag) aoiTag.innerText = `AOI: ~${approxHa} ha`;
        const hudArea = document.getElementById('hudAoiArea');
        if (hudArea) hudArea.innerText = `Drawn AOI: ~${approxHa} ha`;

        drawnAOIBbox = [sw.lng, sw.lat, ne.lng, ne.lat];
      });

      leafletMap.on('mouseup', () => {
        if (!isDrawingAOI || !mapAoiStartLatLng) return;
        mapAoiStartLatLng = null;
        toggleDrawAOI(false);
      });
    }

    function renderMapChanges(data) {
      if (!leafletMap) return;

      const bbox = activeSceneMetadata.aoi_bbox;
      if (!bbox || bbox.length !== 4) {
        if (mapOverlayLayer && leafletMap.hasLayer(mapOverlayLayer)) leafletMap.removeLayer(mapOverlayLayer);
        if (mapBoxesLayer) mapBoxesLayer.clearLayers();
        return;
      }

      // 1. Overlay image on map if available
      if (data && data.result && data.result.visual_evidence && data.result.visual_evidence.overlay_base64) {
        let south = bbox[1], west = bbox[0], north = bbox[3], east = bbox[2];
        if (south > north) { const t = south; south = north; north = t; }
        if (west > east) { const t = west; west = east; east = t; }
        if (Math.abs(south) > 50 && Math.abs(west) < 50) {
          const ts = south, tw = west, tn = north, te = east;
          west = ts; south = tw; east = tn; north = te;
        }

        const imageBounds = [[south, west], [north, east]];

        if (mapOverlayLayer) {
          leafletMap.removeLayer(mapOverlayLayer);
        }
        const currentOpacity = (parseInt(document.getElementById('overlayOpacitySlider')?.value) || 70) / 100;
        mapOverlayLayer = L.imageOverlay(data.result.visual_evidence.overlay_base64, imageBounds, {
          opacity: currentOpacity,
          interactive: false
        }).addTo(leafletMap);
      }

      // 2. Clear and draw real detected bounding boxes for observed changes/detections
      if (mapBoxesLayer) {
        mapBoxesLayer.clearLayers();
      } else {
        mapBoxesLayer = L.layerGroup().addTo(leafletMap);
      }

      const metrics = (data.result && data.result.visual_evidence && data.result.visual_evidence.metric_summary) || {};
      const detectedRegions = Array.isArray(metrics.detected_regions) ? metrics.detected_regions : [];

      let south = bbox[1], west = bbox[0], north = bbox[3], east = bbox[2];
      if (south > north) { const t = south; south = north; north = t; }
      if (west > east) { const t = west; west = east; east = t; }
      if (Math.abs(south) > 50 && Math.abs(west) < 50) {
        const ts = south, tw = west, tn = north, te = east;
        west = ts; south = tw; east = tn; north = te;
      }

      const dLat = north - south;
      const dLon = east - west;
      const catColorMap = {
        water: '#06b6d4',
        builtup: '#ef4444',
        veg: '#eab308'
      };

      detectedRegions.forEach(reg => {
        if (
          typeof reg.ymin_norm !== 'number' || typeof reg.xmin_norm !== 'number' ||
          typeof reg.ymax_norm !== 'number' || typeof reg.xmax_norm !== 'number'
        ) {
          return;
        }
        // Image y=0 is top (north), y=1 is bottom (south)
        const rNorth = north - reg.ymin_norm * dLat;
        const rSouth = north - reg.ymax_norm * dLat;
        const rWest = west + reg.xmin_norm * dLon;
        const rEast = west + reg.xmax_norm * dLon;
        const col = catColorMap[reg.category] || '#38bdf8';

        const rect = L.rectangle([[rSouth, rWest], [rNorth, rEast]], {
          color: col,
          weight: 2.5,
          dashArray: '6, 4',
          fillColor: col,
          fillOpacity: 0.25
        });
        rect.category = reg.category || 'all';
        const areaText = (typeof reg.area_ha === 'number') ? `${reg.area_ha.toFixed(2)} ha` : 'Detected Region';
        const confText = (typeof reg.confidence === 'number') ? `<br>Confidence: ${reg.confidence}%` : '';
        rect.bindTooltip(
          `<div class="p-1 font-sans text-xs"><b>${escapeHtml(reg.label || 'Detected Change')}</b><br>Measured: <b>${escapeHtml(areaText)}</b>${confText}</div>`,
          { sticky: true }
        );
        mapBoxesLayer.addLayer(rect);
      });

      const legend = document.getElementById('mapLegend');
      if (legend) legend.classList.remove('hidden');
      const evidenceControls = document.getElementById('evidenceControlsBar');
      if (evidenceControls) {
        evidenceControls.classList.remove('hidden');
        evidenceControls.classList.add('flex');
      }
    }

    // -------------------------------------------------------------------------
    // Interactive Map Viewport Pan, Zoom, and AOI Drawing
    // -------------------------------------------------------------------------
    function initViewportPanZoomAndAOI() {
      const viewport = document.getElementById('canvasViewport');
      const stage = document.getElementById('viewportStage');
      const aoiBox = document.getElementById('aoiBox');
      if (!viewport || !stage) return;

      // Mouse drag handlers for Pan OR Draw AOI
      viewport.addEventListener('mousedown', (e) => {
        if (e.target.id === 'splitHandle' || e.target.closest('#splitHandle')) return;

        const rect = viewport.getBoundingClientRect();
        const clickX = e.clientX - rect.left;
        const clickY = e.clientY - rect.top;

        if (isDrawingAOI) {
          aoiStartX = clickX;
          aoiStartY = clickY;
          if (aoiBox) {
            aoiBox.style.left = clickX + 'px';
            aoiBox.style.top = clickY + 'px';
            aoiBox.style.width = '0px';
            aoiBox.style.height = '0px';
            aoiBox.classList.remove('hidden');
          }
        } else if (currentDisplayMode === 'image') {
          isPanning = true;
          startX = e.clientX - panX;
          startY = e.clientY - panY;
          viewport.style.cursor = 'grabbing';
        }
        e.preventDefault();
      });

      window.addEventListener('mousemove', (e) => {
        const rect = viewport.getBoundingClientRect();
        if (isDrawingAOI && aoiStartX !== 0) {
          const curX = Math.max(0, Math.min(rect.width, e.clientX - rect.left));
          const curY = Math.max(0, Math.min(rect.height, e.clientY - rect.top));

          const left = Math.min(aoiStartX, curX);
          const top = Math.min(aoiStartY, curY);
          const width = Math.abs(curX - aoiStartX);
          const height = Math.abs(curY - aoiStartY);

          if (aoiBox) {
            aoiBox.style.left = left + 'px';
            aoiBox.style.top = top + 'px';
            aoiBox.style.width = width + 'px';
            aoiBox.style.height = height + 'px';

            // Calculate approximate physical hectares for selected drawn box
            const normW = width / rect.width;
            const normH = height / rect.height;
            const approxHa = (normW * normH * 262.1).toFixed(1);
            const aoiTag = document.getElementById('aoiTag');
            if (aoiTag) aoiTag.innerText = `Selected AOI: ~${approxHa} ha (${width}x${height}px)`;
            const hudArea = document.getElementById('hudAoiArea');
            if (hudArea) hudArea.innerText = `Drawn AOI: ~${approxHa} ha`;

            drawnAOIBbox = [
              left / rect.width,
              top / rect.height,
              (left + width) / rect.width,
              (top + height) / rect.height
            ];
          }
        } else if (isPanning && currentDisplayMode === 'image') {
          panX = e.clientX - startX;
          panY = e.clientY - startY;
          applyTransform();
        }
      });

      window.addEventListener('mouseup', () => {
        if (isDrawingAOI && aoiStartX !== 0) {
          aoiStartX = 0;
          aoiStartY = 0;
          toggleDrawAOI(false); // finish drawing mode
        }
        if (isPanning) {
          isPanning = false;
          if (viewport) viewport.style.cursor = 'grab';
        }
      });
    }

    function handleViewportWheel(e) {
      e.preventDefault();
      const zoomFactor = e.deltaY < 0 ? 1.15 : 0.87;
      zoomViewport(zoomFactor);
    }

    function zoomViewport(factor) {
      if (currentDisplayMode === 'image') {
        zoomLevel = Math.max(0.2, Math.min(8.0, zoomLevel * factor));
        applyTransform();
        const indicator = document.getElementById('zoomLevelIndicator');
        if (indicator) indicator.innerText = Math.round(zoomLevel * 100) + '%';
      } else if (leafletMap) {
        if (factor > 1) {
          leafletMap.zoomIn();
        } else {
          leafletMap.zoomOut();
        }
        const indicator = document.getElementById('zoomLevelIndicator');
        if (indicator) indicator.innerText = Math.round(leafletMap.getZoom() * 10) + '%';
      }
    }

    function resetZoomPan() {
      if (currentDisplayMode === 'image') {
        zoomLevel = 1.0;
        panX = 0;
        panY = 0;
        applyTransform();
        const indicator = document.getElementById('zoomLevelIndicator');
        if (indicator) indicator.innerText = '100%';
      } else if (leafletMap) {
        const bbox = activeSceneMetadata?.aoi_bbox;
        if (bbox && bbox.length === 4) {
          flyToLocation(null, null, 13, bbox);
        } else {
          leafletMap.setView([16.5062, 80.6480], 13);
        }
        const indicator = document.getElementById('zoomLevelIndicator');
        if (indicator) indicator.innerText = '100%';
      }
    }

    function fitToAOI() {
      if (currentDisplayMode === 'map' && leafletMap && activeSceneMetadata?.aoi_bbox) {
        flyToLocation(null, null, 13, activeSceneMetadata.aoi_bbox);
        return;
      }
      if (drawnAOIBbox) {
        const viewport = document.getElementById('canvasViewport');
        const rect = viewport.getBoundingClientRect();
        const aoiW = (drawnAOIBbox[2] - drawnAOIBbox[0]) * rect.width;
        const aoiH = (drawnAOIBbox[3] - drawnAOIBbox[1]) * rect.height;
        if (aoiW >= 10 && aoiH >= 10) {
          const scaleX = rect.width / aoiW;
          const scaleY = rect.height / aoiH;
          zoomLevel = Math.min(scaleX, scaleY, 4.0);

          const centerX = ((drawnAOIBbox[0] + drawnAOIBbox[2]) / 2) * rect.width;
          const centerY = ((drawnAOIBbox[1] + drawnAOIBbox[3]) / 2) * rect.height;
          panX = (rect.width / 2 - centerX) * zoomLevel;
          panY = (rect.height / 2 - centerY) * zoomLevel;

          applyTransform();
          const indicator = document.getElementById('zoomLevelIndicator');
          if (indicator) indicator.innerText = Math.round(zoomLevel * 100) + '%';
          return;
        }
      }
      panX = 0;
      panY = 0;
      zoomLevel = 1.0;
      applyTransform();
      const indicator = document.getElementById('zoomLevelIndicator');
      if (indicator) indicator.innerText = '100%';
    }

    function applyTransform() {
      const stage = document.getElementById('viewportStage');
      if (stage) {
        stage.style.transform = `translate(${panX}px, ${panY}px) scale(${zoomLevel})`;
      }
    }

    function toggleDrawAOI(forceState) {
      isDrawingAOI = typeof forceState === 'boolean' ? forceState : !isDrawingAOI;
      const viewport = document.getElementById('canvasViewport');
      const btn = document.getElementById('btnDrawAOI');
      const btnText = document.getElementById('drawAoiBtnText');

      if (isDrawingAOI) {
        if (leafletMap) leafletMap.dragging.disable();
        viewport.className = viewport.className.replace('canvas-panning', 'canvas-drawing');
        if (btn) btn.className = 'px-2 py-1 rounded bg-blue-600 text-white border border-blue-400 transition flex items-center space-x-1 font-bold text-[10px] shadow';
        if (btnText) btnText.innerText = 'Drawing... (Click & Drag)';
      } else {
        if (leafletMap) leafletMap.dragging.enable();
        viewport.className = viewport.className.replace('canvas-drawing', 'canvas-panning');
        if (btn) btn.className = 'px-2 py-1 rounded bg-void-900 hover:bg-void-850 text-cyan-300 border border-cyan-800/80 hover:border-cyan-500 transition flex items-center space-x-1 font-semibold text-[10px]';
        if (btnText) btnText.innerText = 'Draw AOI';
      }
    }

    function toggleFullscreen() {
      const viewport = document.getElementById('canvasViewport');
      if (!document.fullscreenElement) {
        viewport.requestFullscreen().catch(err => alert(`Error enabling fullscreen: ${err.message}`));
      } else {
        document.exitFullscreen();
      }
    }

    // -------------------------------------------------------------------------
    // Benchmark Evaluation Runner (Judging Layer)
    // -------------------------------------------------------------------------
    async function triggerLiveBenchmarks() {
      const suite = document.getElementById('benchmarkSuiteSelect').value;
      const cont = document.getElementById('benchmarkResultsTableCont');
      const btn = document.getElementById('btnRunBenchmarks');

      btn.disabled = true;
      btn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin text-xs"></i> <span>Evaluating...</span>';
      cont.innerHTML = '<div class="p-5 text-center text-cyan-300 text-xs animate-pulse"><i class="fa-solid fa-microchip mr-1.5"></i> Running live test inferences over remote-sensing validation splits...</div>';

      try {
        const resp = await fetch(`/api/v1/benchmarks/evaluate?suite=${suite}`, { method: 'POST' });
        if (!resp.ok) throw new Error('Benchmark harness returned error.');
        const data = await resp.json();
        renderBenchmarkTable(data);
      } catch (err) {
        cont.innerHTML = `<div class="p-3 text-red-400 text-xs text-center">Evaluation failed: ${err.message}</div>`;
      } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-play text-[10px]"></i> <span>Evaluate</span>';
      }
    }

    function renderBenchmarkTable(data) {
      const cont = document.getElementById('benchmarkResultsTableCont');
      const rows = data.metrics_summary || [];
      const ts = escapeHtml((data.timestamp || '').slice(0, 19));

      let html = `
        <div class="p-2.5 bg-void-900 border-b border-void-800 flex items-center justify-between">
          <div class="flex items-center space-x-2">
            <span class="w-2 h-2 rounded-full bg-emerald-400"></span>
            <span class="font-bold text-slate-200">Evaluation Completed</span>
            <span class="text-[10px] text-slate-400 font-mono">(${ts}Z)</span>
          </div>
          <span class="text-[10px] bg-emerald-950 text-emerald-400 px-2 py-0.5 rounded border border-emerald-900 font-mono font-bold">
            ${data.all_passed ? 'ALL BENCHMARKS PASSED' : 'CHECK FAILED ITEMS'}
          </span>
        </div>
        <div class="overflow-x-auto w-full">
          <table class="w-full text-left border-collapse text-[11px]">
            <thead>
              <tr class="bg-void-950/80 border-b border-void-800 text-slate-400 font-mono text-[10px] uppercase">
                <th class="px-2 py-2.5">Task</th>
                <th class="px-2 py-2.5">Benchmark</th>
                <th class="px-2 py-2.5">Metric</th>
                <th class="px-2 py-2.5">Score</th>
                <th class="px-2 py-2.5">Target</th>
                <th class="px-2 py-2.5">Latency</th>
                <th class="px-2 py-2.5 pr-3">Status</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-void-800">
      `;

      rows.forEach(r => {
        const statusStr = String(r.status || 'UNKNOWN');
        const statusClass = statusStr === 'PASS' ? 'bg-emerald-950 text-emerald-400 border border-emerald-800' : 'bg-red-950 text-red-400 border border-red-800';
        html += `
          <tr class="hover:bg-void-900/60 transition font-mono">
            <td class="px-2 py-2.5 font-sans font-semibold text-slate-200">${escapeHtml(r.task)}</td>
            <td class="px-2 py-2.5 text-cyan-300 font-bold whitespace-nowrap">${escapeHtml(r.benchmark)}</td>
            <td class="px-2 py-2.5 text-slate-400 font-sans">${escapeHtml(r.metric_name)}</td>
            <td class="px-2 py-2.5 text-emerald-400 font-bold text-xs whitespace-nowrap">${escapeHtml(r.score_display)}</td>
            <td class="px-2 py-2.5 text-slate-500 whitespace-nowrap">${escapeHtml(r.target)}</td>
            <td class="px-2 py-2.5 text-slate-300 whitespace-nowrap">${escapeHtml(r.mean_latency_ms)} ms</td>
            <td class="px-2 py-2.5 pr-3 whitespace-nowrap">
              <span class="inline-block px-2 py-0.5 rounded text-[10px] font-bold ${statusClass}">
                ${escapeHtml(statusStr)}
              </span>
            </td>
          </tr>
        `;
      });

      html += `</tbody></table></div>`;
      cont.innerHTML = html;
    }

    // -------------------------------------------------------------------------
    // Execution Audit Traces Tab Loader
    // -------------------------------------------------------------------------
    async function loadRecentAuditTraces() {
      const cont = document.getElementById('recentTracesList');
      if (!cont) return;
      try {
        const resp = await fetch('/api/v1/traces?limit=10');
        if (!resp.ok) return;
        const traces = await resp.json();
        if (traces.length === 0) return;

        let html = '';
        traces.forEach(t => {
          const tid = escapeHtml(t.trace_id);
          const taskName = escapeHtml(t.detected_task || t.task_type || 'analysis');
          const cfg = escapeHtml(t.input_configuration || 'Satellite Imagery');
          const ms = escapeHtml(t.execution_time_ms || t.total_execution_time_ms || 0);
          html += `
            <div class="p-2.5 bg-void-950 border border-void-800 hover:border-crimson-800 rounded-lg text-xs space-y-1 transition cursor-pointer" onclick="viewTraceById('${tid}')">
              <div class="flex items-center justify-between">
                <b class="text-slate-200 font-mono text-[11px]">${tid}</b>
                <span class="text-[10px] text-emerald-400 font-mono">${ms} ms</span>
              </div>
              <p class="text-[11px] text-slate-400 truncate">Task: <span class="text-crimson-300 font-semibold">${taskName}</span> &bull; ${cfg}</p>
            </div>
          `;
        });
        cont.innerHTML = html;
      } catch (e) {
        // quiet error
      }
    }

    function viewTraceById(id) {
      fetch(`/api/v1/trace/${id}`).then(r => r.json()).then(tr => {
        document.getElementById('modalTraceId').innerText = id;
        document.getElementById('traceJsonViewer').innerText = JSON.stringify(tr, null, 2);
        document.getElementById('traceModal').classList.remove('hidden');
      }).catch(e => alert('Failed loading trace: ' + e));
    }

    // -------------------------------------------------------------------------
    // Scene Discovery & Upload Handlers
    // -------------------------------------------------------------------------
    function updateCoordinatesHUD(locName, latLon, bboxStr) {
      const nameEl = document.getElementById('hudLocationName');
      const coordsEl = document.getElementById('hudLatLon');
      const bboxEl = document.getElementById('hudBbox');
      const badgeEl = document.getElementById('sceneCoordinatesBadge');

      if (nameEl) nameEl.innerText = (locName || 'TARGET CORRIDOR').toUpperCase();
      if (coordsEl) coordsEl.innerText = latLon || 'Location metadata unavailable';
      if (bboxEl) bboxEl.innerText = bboxStr || 'Bounding box unavailable';
      if (badgeEl) badgeEl.innerText = latLon ? `LAT/LON: ${latLon}` : 'Location metadata unavailable';
    }

    function updateYearOptionsForSatellite() {
      const satEl = document.getElementById('copernicusSatSelect');
      const yearEl = document.getElementById('copernicusYearSelect');
      const cloudSlider = document.getElementById('cloudCoverSlider');
      if (!satEl || !yearEl) return;
      const sat = satEl.value;
      const minYear = sat === 'sentinel-1' ? 2014 : 2015;
      const prevVal = yearEl.value;
      const curYear = 2026;
      let opts = '<option value="">Latest / Regional Pair</option>';
      for (let y = curYear; y >= minYear; y--) {
        opts += `<option value="${y}">${y}</option>`;
      }
      yearEl.innerHTML = opts;
      if (prevVal && parseInt(prevVal, 10) >= minYear) {
        yearEl.value = prevVal;
      }
      if (cloudSlider) {
        cloudSlider.disabled = (sat === 'sentinel-1');
      }
    }

    async function executeCopernicusSearch() {
      const q = document.getElementById('copernicusPlaceInput').value.trim();
      const sat = document.getElementById('copernicusSatSelect')?.value || 'sentinel-2';
      const yearStr = document.getElementById('copernicusYearSelect')?.value || '';
      const maxCloud = document.getElementById('cloudCoverSlider')?.value || '25';
      const listEl = document.getElementById('copernicusResultsList');
      const btn = document.getElementById('btnCopernicusSearch');

      if (!q) {
        showToast('Enter a location name or coordinates (e.g. Vijayawada, India) before searching.', true);
        return;
      }

      btn.disabled = true;
      btn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin text-[10px]"></i> <span>Searching...</span>';
      listEl.innerHTML = '<div class="text-center py-4 text-xs text-slate-400 animate-pulse">Querying Copernicus Data Space Ecosystem Catalog...</div>';

      try {
        let data;
        if (yearStr) {
          const url = `/api/v1/copernicus/historical?location=${encodeURIComponent(q)}&satellite=${encodeURIComponent(sat)}&year=${encodeURIComponent(yearStr)}&max_cloud=${encodeURIComponent(maxCloud)}`;
          const res = await fetch(url);
          if (!res.ok) throw new Error('Historical catalog search failed');
          data = await res.json();
        } else {
          const res = await fetch(`/api/copernicus/scenes?aoi_name=${encodeURIComponent(q)}&max_cloud=${encodeURIComponent(maxCloud)}&satellite=${encodeURIComponent(sat)}`);
          if (!res.ok) throw new Error('Failed to fetch scenes');
          data = await res.json();
        }

        if (typeof data.latitude === 'number' && typeof data.longitude === 'number') {
          const bb = data.bbox || [];
          const bbTxt = bb.length === 4 ? `[${bb[0].toFixed(2)}, ${bb[1].toFixed(2)}] to [${bb[2].toFixed(2)}, ${bb[3].toFixed(2)}]` : 'N/A';
          updateCoordinatesHUD(data.display_name || q, `${data.latitude.toFixed(4)}° N, ${data.longitude.toFixed(4)}° E`, bbTxt);
          activeSceneMetadata = {
            provider: data.provider || 'Copernicus Data Space Ecosystem',
            sensor: sat === 'sentinel-1' ? 'Sentinel-1 SAR' : 'Sentinel-2 L2A',
            scene_id: data.scenes && data.scenes[0] ? data.scenes[0].scene_id : 'CDSE_SEARCH',
            acquisition_date: data.scenes && data.scenes[0] ? data.scenes[0].acquisition_date : (yearStr || ''),
            aoi_bbox: data.aoi_bbox || (bb.length === 4 ? [bb[1], bb[0], bb[3], bb[2]] : null),
            resolution_m: 10.0
          };
          if (leafletMap) {
            flyToLocation(data.latitude, data.longitude, 12, data.bbox);
          }
        }

        if (data.status === 'invalid_year' || data.status === 'no_results' || !data.scenes || data.scenes.length === 0) {
          const msg = data.message || `No matching ${sat} scenes found for ${q}${yearStr ? ' in ' + yearStr : ''}.`;
          listEl.innerHTML = `<div class="p-3 rounded-lg bg-amber-950/40 border border-amber-800/80 text-xs text-amber-200">${escapeHtml(msg)}</div>`;
          return;
        }

        let html = '';
        if (data.message) {
          const isPix = Boolean(data.pixel_retrieval_supported);
          html += `
            <div class="p-2 rounded bg-void-950 border ${isPix ? 'border-emerald-800/80 text-emerald-300' : 'border-blue-800/80 text-cyan-300'} text-[10px]">
              <b>${isPix ? 'Metadata + Live Pixel Download Ready:' : 'Metadata Discovery Mode:'}</b> ${escapeHtml(data.message)}
            </div>
          `;
        }

        data.scenes.forEach((sc) => {
          const thumb = escapeHtml(sc.quicklook_url || sc.thumbnail_url || '');
          const safeSid = escapeHtml(sc.id || sc.scene_id);
          const safeDate = escapeHtml(sc.date || sc.acquisition_date);
          const safeSat = escapeHtml(sc.platform || sc.satellite || sc.sensor || sat.toUpperCase());
          const safeDisp = escapeHtml(data.display_name || data.aoi || q);
          const cloudVal = (sc.cloud_cover !== undefined && sc.cloud_cover !== null) ? sc.cloud_cover : sc.cloud_cover_pct;
          const cloudTxt = (cloudVal === null || cloudVal === undefined)
            ? 'SAR All-Weather'
            : `Cloud: <b class="text-emerald-400">${escapeHtml(cloudVal)}%</b>`;
          const covBbox = Array.isArray(sc.bbox) && sc.bbox.length === 4
            ? `BBox: [${sc.bbox.map(x => Number(x).toFixed(2)).join(', ')}]`
            : (sc.bbox_display || '');
          const accessTxt = sc.pixel_retrieval_supported ? 'Local/Process Pixels Ready' : 'CDSE Catalog Metadata (OAuth required for swath pixels)';
          html += `
            <div class="p-2.5 rounded-lg bg-void-950 border border-void-800 hover:border-blue-700/80 transition flex items-center justify-between text-xs gap-2">
              <div class="flex items-center space-x-2.5 overflow-hidden">
                ${thumb ? `<img src="${thumb}" onerror="this.style.display='none'" class="w-11 h-11 rounded object-cover border border-void-700 flex-shrink-0">` : `<div class="w-11 h-11 rounded bg-void-900 border border-void-700 flex items-center justify-center flex-shrink-0 text-blue-400"><i class="fa-solid fa-satellite"></i></div>`}
                <div class="overflow-hidden space-y-0.5">
                  <b class="text-slate-200 block truncate font-mono text-[11px]">${safeSid}</b>
                  <span class="text-[10px] text-slate-400 block">${safeSat} &bull; Date: <b class="text-slate-200">${safeDate}</b> &bull; ${cloudTxt}</span>
                  <span class="text-[9px] text-slate-500 block truncate">${escapeHtml(covBbox)} &bull; ${escapeHtml(accessTxt)}</span>
                </div>
              </div>
              <div class="flex flex-col gap-1 flex-shrink-0">
                ${thumb || sc.file_path || sc.pixel_retrieval_supported
                  ? `<button data-sid="${safeSid}" data-date="${safeDate}" data-thumb="${thumb}" data-aoi="${safeDisp}" onclick="loadSingleCopernicusScene(this.dataset.sid, this.dataset.date, this.dataset.thumb, this.dataset.aoi)" class="px-2 py-0.5 rounded text-[10px] font-semibold bg-blue-700 hover:bg-blue-600 text-white transition">Inspect</button>`
                  : `<a href="${escapeHtml((sc.data_access && sc.data_access.browser_url) || sc.download_url || 'https://dataspace.copernicus.eu/browser')}" target="_blank" class="px-2 py-0.5 rounded text-[10px] font-semibold bg-void-800 hover:bg-void-700 text-cyan-300 border border-void-700 transition text-center">CDSE Link</a>`}
              </div>
            </div>
          `;
        });

        if (data.scenes.length >= 2 && !yearStr) {
          // Enforce strict chronological order: earlier acquisition = T1 Baseline, later acquisition = T2 Follow-up
          const sortedChrono = [...data.scenes].sort((a, b) =>
            String(a.date || a.acquisition_date || '').localeCompare(String(b.date || b.acquisition_date || ''))
          );
          const s1 = sortedChrono[0];
          const s2 = sortedChrono[sortedChrono.length - 1];
          const safeSid1 = escapeHtml(s1.id || s1.scene_id);
          const safeSid2 = escapeHtml(s2.id || s2.scene_id);
          const safeD1 = escapeHtml(s1.date || s1.acquisition_date);
          const safeD2 = escapeHtml(s2.date || s2.acquisition_date);
          const safeSatName = escapeHtml(sat || 'sentinel-2');
          const safeDisp = escapeHtml(data.display_name || data.aoi || q);
          const safeLatLon = escapeHtml(`${data.latitude.toFixed(4)}° N, ${data.longitude.toFixed(4)}° E`);
          const safeBbox = escapeHtml(JSON.stringify(data.bbox || []));
          if (safeD1 && safeD2 && safeD1 < safeD2) {
            html = `
              <div class="p-2.5 rounded-lg bg-gradient-to-r border-blue-800 from-blue-950/80 to-void-950 border mb-2 flex items-center justify-between gap-2">
                <div>
                  <b class="text-white text-xs block">Bi-Temporal Pair Available (Chronological)</b>
                  <span class="text-[10px] text-slate-300">T1 Baseline (${safeD1}) vs T2 Follow-up (${safeD2})</span>
                </div>
                <button data-sid1="${safeSid1}" data-sid2="${safeSid2}" data-d1="${safeD1}" data-d2="${safeD2}" data-sat="${safeSatName}" data-aoi="${safeDisp}" data-ll="${safeLatLon}" data-bb="${safeBbox}" onclick="loadBiTemporalPair(this.dataset.sid1, this.dataset.sid2, this.dataset.d1, this.dataset.d2, this.dataset.sat, this.dataset.aoi, this.dataset.ll, this.dataset.bb)" class="px-2.5 py-1 rounded bg-blue-600 hover:bg-blue-500 text-white font-bold text-[10px] shadow transition shrink-0">
                  Load Both Scenes
                </button>
              </div>
            ` + html;
          }
        }

        listEl.innerHTML = html;
      } catch (err) {
        listEl.innerHTML = `<div class="text-center py-4 text-xs text-red-400">Error: ${escapeHtml(err.message)}</div>`;
      } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-magnifying-glass text-[10px]"></i> <span>Search Scenes</span>';
      }
    }

    async function executeHistoricalComparison() {
      const q = document.getElementById('copernicusPlaceInput').value.trim();
      const sat = document.getElementById('copernicusSatSelect')?.value || 'sentinel-2';
      const y1 = document.getElementById('histT1Year')?.value || '2020';
      const y2 = document.getElementById('histT2Year')?.value || '2021';
      const maxCloud = document.getElementById('cloudCoverSlider')?.value || '25';
      const listEl = document.getElementById('copernicusResultsList');
      const btn = document.getElementById('btnHistCompare');

      if (!q) {
        showToast('Enter a geographical location before running historical period comparison.', true);
        return;
      }

      btn.disabled = true;
      btn.innerText = 'Checking...';
      listEl.innerHTML = '<div class="text-center py-4 text-xs text-slate-400 animate-pulse">Comparing historical Copernicus scenes &amp; footprint overlap...</div>';

      try {
        const url = `/api/v1/copernicus/historical/compare?location=${encodeURIComponent(q)}&satellite=${encodeURIComponent(sat)}&t1_year=${encodeURIComponent(y1)}&t2_year=${encodeURIComponent(y2)}&max_cloud=${encodeURIComponent(maxCloud)}`;
        const res = await fetch(url);
        if (!res.ok) throw new Error('Historical comparison request failed');
        const data = await res.json();

        if (typeof data.latitude === 'number' && typeof data.longitude === 'number') {
          flyToLocation(data.latitude, data.longitude, 12, data.bbox);
        }

        const isCompat = Boolean(data.compatible ?? data.comparable);
        const t1Obj = data.t1_selected || data.t1_scene || (data.t1 && data.t1.scenes && data.t1.scenes[0]) || null;
        const t2Obj = data.t2_selected || data.t2_scene || (data.t2 && data.t2.scenes && data.t2.scenes[0]) || null;
        const warnings = (data.warnings || []).map(w => `<li>${escapeHtml(w)}</li>`).join('');
        const t1Html = t1Obj
          ? `<div class="p-2 rounded bg-void-900 border border-void-700 text-[10px]"><b class="text-blue-300">T1 (${escapeHtml(y1)}):</b> <span class="font-mono text-slate-200">${escapeHtml(t1Obj.id || t1Obj.scene_id)}</span><br>Date: <b>${escapeHtml(t1Obj.date || t1Obj.acquisition_date)}</b> &bull; Sensor: ${escapeHtml(t1Obj.platform || t1Obj.satellite || sat)}</div>`
          : `<div class="p-2 rounded bg-red-950/40 border border-red-800 text-[10px] text-red-200">No T1 scenes found in ${escapeHtml(y1)}.</div>`;
        const t2Html = t2Obj
          ? `<div class="p-2 rounded bg-void-900 border border-void-700 text-[10px]"><b class="text-cyan-300">T2 (${escapeHtml(y2)}):</b> <span class="font-mono text-slate-200">${escapeHtml(t2Obj.id || t2Obj.scene_id)}</span><br>Date: <b>${escapeHtml(t2Obj.date || t2Obj.acquisition_date)}</b> &bull; Sensor: ${escapeHtml(t2Obj.platform || t2Obj.satellite || sat)}</div>`
          : `<div class="p-2 rounded bg-red-950/40 border border-red-800 text-[10px] text-red-200">No T2 scenes found in ${escapeHtml(y2)}.</div>`;

        const loadHistBtn = (isCompat && t1Obj && t2Obj) ? `
          <div class="pt-1 flex justify-end">
            <button
              data-sid1="${escapeHtml(t1Obj.id || t1Obj.scene_id)}"
              data-sid2="${escapeHtml(t2Obj.id || t2Obj.scene_id)}"
              data-d1="${escapeHtml(t1Obj.date || t1Obj.acquisition_date)}"
              data-d2="${escapeHtml(t2Obj.date || t2Obj.acquisition_date)}"
              data-sat="${escapeHtml(data.satellite || sat)}"
              data-aoi="${escapeHtml((data.t1 && data.t1.aoi) || q)}"
              data-ll="${escapeHtml((data.t1 && data.t1.coordinates_display) || '')}"
              data-bb="${escapeHtml(JSON.stringify((data.t1 && data.t1.bbox) || t1Obj.bbox || []))}"
              onclick="loadBiTemporalPair(this.dataset.sid1, this.dataset.sid2, this.dataset.d1, this.dataset.d2, this.dataset.sat, this.dataset.aoi, this.dataset.ll, this.dataset.bb)"
              class="px-3 py-1.5 rounded bg-blue-600 hover:bg-blue-500 text-white font-bold text-[11px] shadow transition"
            >
              Load Both Scenes (Retrieve Real Rasters)
            </button>
          </div>
        ` : '';

        listEl.innerHTML = `
          <div class="p-3 rounded-lg bg-void-950 border ${isCompat ? 'border-emerald-700' : 'border-amber-700'} space-y-2 text-xs">
            <div class="flex items-center justify-between">
              <b class="${isCompat ? 'text-emerald-300' : 'text-amber-300'}">${isCompat ? 'Spatially Compatible Period Pair Found' : 'Comparison Warning / Incomplete Pair'}</b>
              <span class="text-[10px] font-mono text-slate-400">Overlap: ${escapeHtml(data.overlap_pct ?? 0)}%</span>
            </div>
            ${t1Html}
            ${t2Html}
            ${warnings ? `<ul class="list-disc list-inside text-[10px] text-amber-300 space-y-0.5">${warnings}</ul>` : ''}
            <p class="text-[10px] text-slate-400">${escapeHtml(data.message || data.note || '')}</p>
            ${loadHistBtn}
          </div>
        `;
      } catch (err) {
        listEl.innerHTML = `<div class="text-center py-4 text-xs text-red-400">Error: ${escapeHtml(err.message)}</div>`;
      } finally {
        btn.disabled = false;
        btn.innerText = 'Compare Years';
      }
    }

    function loadSingleCopernicusScene(sid, date, thumb, aoi) {
      switchToImageView('satellite');
      resetZoomPan();
      selectInputMode('single_optical');
      activeSceneIds = sid;
      activeAnalysisMode = 'single';
      selectedFiles = [];

      document.getElementById('viewerBaseImg').src = thumb;
      document.getElementById('sceneDataSource').innerText = `Copernicus Sentinel-2 L2A (${date}), ${aoi}`;
      const fDate = document.getElementById('footerDate');
      if (fDate) fDate.innerText = date;

      setQuery(`Describe the land cover and spatial characteristics of ${aoi} observed on ${date}.`);
      resetViewerOverlays();
      if (leafletMap) flyToLocation(null, null, 13, activeSceneMetadata.aoi_bbox);
      switchMainTab('upload_analyze');
    }

    async function loadBiTemporalPair(sid1, sid2, date1, date2, sat, aoi, latLon, bboxArg) {
      switchToImageView('satellite');
      resetZoomPan();
      selectInputMode('bitemporal_pair');

      // Enforce chronological ordering strictly in UI: earlier date -> T1, later date -> T2
      let d1 = String(date1 || '').slice(0, 10);
      let d2 = String(date2 || '').slice(0, 10);
      let id1 = sid1, id2 = sid2;
      if (d1 && d2 && d1 > d2) {
        [d1, d2] = [d2, d1];
        [id1, id2] = [id2, id1];
      }
      if (!d1 || !d2 || d1 === d2 || id1 === id2) {
        showToast('Two distinct acquisition dates (T1 < T2) are required for bi-temporal change analysis.', true);
        return;
      }

      let parsedBbox = [80.58, 16.45, 80.71, 16.57];
      try {
        const rawB = typeof bboxArg === 'string' && bboxArg.startsWith('[') ? JSON.parse(bboxArg) : bboxArg;
        if (Array.isArray(rawB) && rawB.length === 4) {
          parsedBbox = rawB.map(Number);
          // Normalize [min_lat, min_lon, max_lat, max_lon] -> [min_lon, min_lat, max_lon, max_lat] if needed
          if (parsedBbox[0] < 45 && parsedBbox[1] > 45) {
            parsedBbox = [parsedBbox[1], parsedBbox[0], parsedBbox[3], parsedBbox[2]];
          }
        }
      } catch (e) {}

      selectedFiles = [];
      t1File = null;
      t2File = null;
      activeSceneIds = null;
      loadedPairId = null;
      activeAnalysisMode = 'change';

      const execBtn = document.getElementById('executeBtn');
      if (execBtn) execBtn.disabled = true;

      const box = document.getElementById('pairLoadStatusBox');
      const t1El = document.getElementById('t1LoadStatus');
      const t2El = document.getElementById('t2LoadStatus');
      const gridEl = document.getElementById('pairGridSummary');
      if (box) box.classList.remove('hidden');
      if (gridEl) gridEl.innerText = 'Fetching & Aligning...';
      if (t1El) t1El.innerHTML = `<span class="text-cyan-300"><i class="fa-solid fa-circle-notch fa-spin mr-1"></i> <b>T1 (${escapeHtml(d1)}):</b> Retrieving raster pixels...</span>`;
      if (t2El) t2El.innerHTML = `<span class="text-cyan-300"><i class="fa-solid fa-circle-notch fa-spin mr-1"></i> <b>T2 (${escapeHtml(d2)}):</b> Retrieving raster pixels...</span>`;

      switchMainTab('upload_analyze');
      showToast(`Downloading & aligning T1 (${d1}) and T2 (${d2}) satellite rasters...`, false);

      try {
        const res = await fetch('/api/v1/copernicus/load-pair', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            t1_scene_id: id1,
            t1_date: d1,
            t2_scene_id: id2,
            t2_date: d2,
            bbox: parsedBbox,
            satellite: sat || 'sentinel-2',
            aoi_name: aoi || 'Selected AOI'
          })
        });
        const data = await res.json();

        const st1 = data.t1_status || {};
        const st2 = data.t2_status || {};
        if (t1El) {
          t1El.innerHTML = st1.loaded
            ? `<span class="text-emerald-400"><i class="fa-solid fa-check mr-1"></i> <b>T1 (${escapeHtml(d1)}):</b> Loaded (${escapeHtml(st1.source)}, ${(st1.bands || []).join('/')})</span>`
            : `<span class="text-red-400"><i class="fa-solid fa-triangle-exclamation mr-1"></i> <b>T1 (${escapeHtml(d1)}):</b> ${escapeHtml(st1.error || data.error || 'Failed')}</span>`;
        }
        if (t2El) {
          t2El.innerHTML = st2.loaded
            ? `<span class="text-emerald-400"><i class="fa-solid fa-check mr-1"></i> <b>T2 (${escapeHtml(d2)}):</b> Loaded (${escapeHtml(st2.source)}, ${(st2.bands || []).join('/')})</span>`
            : `<span class="text-red-400"><i class="fa-solid fa-triangle-exclamation mr-1"></i> <b>T2 (${escapeHtml(d2)}):</b> ${escapeHtml(st2.error || data.error || 'Failed')}</span>`;
        }

        if (!res.ok || !data.ready_for_analysis) {
          loadedPairId = null;
          if (gridEl) gridEl.innerText = data.auth_required ? 'CDSE OAuth Required' : 'Load Failed';
          if (execBtn) execBtn.disabled = true;
          showToast(data.error || 'Could not retrieve both T1 and T2 satellite rasters. Upload T1/T2 manually or configure CDSE OAuth credentials.', true);
          return;
        }

        loadedPairId = data.pair_id;
        if (gridEl) gridEl.innerText = `${data.dimensions} • ${data.crs} • ${(data.bands || []).join(',')}`;
        document.getElementById('viewerBaseImg').src = data.t2_preview_url;
        document.getElementById('viewerSplitImg').src = data.t1_preview_url;
        document.getElementById('splitDateBefore').innerText = data.t1_date;
        document.getElementById('splitDateAfter').innerText = data.t2_date;
        document.getElementById('sceneDataSource').innerText = `Aligned Satellite Pair (${data.t1_date} vs ${data.t2_date}), ${aoi}`;
        const fDate = document.getElementById('footerDate');
        if (fDate) fDate.innerText = `${data.t1_date} vs ${data.t2_date}`;
        updateCoordinatesHUD(aoi, latLon || `${data.center.lat}° N, ${data.center.lon}° E`, `[${parsedBbox.map(v => v.toFixed(2)).join(', ')}]`);
        activeSceneMetadata.aoi_bbox = parsedBbox;
        if (leafletMap) flyToLocation(data.center.lat, data.center.lon, 13, parsedBbox);

        setQuery(`What infrastructure and environmental changes occurred in ${aoi} between ${data.t1_date} and ${data.t2_date}?`);
        resetViewerOverlays();
        setViewMode('split');
        if (execBtn) execBtn.disabled = false;
        showToast(data.message || 'Both real T1 & T2 satellite rasters loaded and aligned. Ready to analyze!', false);
      } catch (err) {
        loadedPairId = null;
        if (gridEl) gridEl.innerText = 'Error';
        if (execBtn) execBtn.disabled = true;
        showToast('Failed to load satellite rasters: ' + err.message, true);
      }
    }

    function clearUploadedFiles(silent = false) {
      selectedFiles = [];
      t1File = null;
      t2File = null;
      ['fileInputSingleOpt', 'fileInputSingleSar', 'fileInputT1', 'fileInputT2', 'fileInputOptSar'].forEach(id => {
        const inp = document.getElementById(id);
        if (inp) inp.value = '';
      });
      const clearBtn = document.getElementById('clearFilesBtn');
      if (clearBtn) clearBtn.classList.add('hidden');
      const bar = document.getElementById('uploadProgressBar');
      if (bar) { bar.classList.add('hidden'); bar.innerText = ''; }

      const lOpt = document.getElementById('uploadLabelSingleOpt');
      if (lOpt) lOpt.innerText = 'Upload 1 Optical Satellite Image (GeoTIFF, PNG, JPEG, WEBP)';
      const lSar = document.getElementById('uploadLabelSingleSar');
      if (lSar) lSar.innerText = 'Upload 1 SAR Radar Image (Sentinel-1 / RISAT GeoTIFF, TIFF, PNG)';
      const lT1 = document.getElementById('uploadLabelT1');
      if (lT1) lT1.innerText = 'Click to upload Baseline (Required)';
      const lT2 = document.getElementById('uploadLabelT2');
      if (lT2) lT2.innerText = 'Click to upload Follow-up (Required)';
      const lPair = document.getElementById('uploadLabel');
      if (lPair) lPair.innerText = 'Both T1 (Earlier) and T2 (Later) distinct images are required for Bi-Temporal comparison.';
      const lOptSar = document.getElementById('uploadLabelOptSar');
      if (lOptSar) lOptSar.innerText = 'Upload 1 Co-Registered Multi-Band Optical+SAR GeoTIFF (>=4 bands)';

      if (!silent) {
        showToast('Cleared uploaded files.', false);
      }
    }

    function _previewAndResetForUpload(primaryFile, beforeFile) {
      activeSceneIds = null;
      loadedPairId = null;
      activeAnalysisMode = null;
      activeSceneMetadata.aoi_bbox = null;
      const statusBox = document.getElementById('pairLoadStatusBox');
      if (statusBox) statusBox.classList.add('hidden');
      const execBtn = document.getElementById('executeBtn');
      if (execBtn) execBtn.disabled = false;

      const clearBtn = document.getElementById('clearFilesBtn');
      if (clearBtn) clearBtn.classList.remove('hidden');

      switchToImageView('satellite');
      panX = 0; panY = 0; zoomLevel = 1.0; applyTransform();
      const ind = document.getElementById('zoomLevelIndicator');
      if (ind) ind.innerText = '100%';

      updateCoordinatesHUD('UPLOADED IMAGERY', 'Extracting geospatial metadata on analysis...', 'Pending GeoTIFF / EXIF verification');
      if (mapOverlayLayer && leafletMap) leafletMap.removeLayer(mapOverlayLayer);
      if (mapBoxesLayer) mapBoxesLayer.clearLayers();

      const primaryReader = new FileReader();
      primaryReader.onload = (e) => {
        const baseImg = document.getElementById('viewerBaseImg');
        if (baseImg) {
          baseImg.src = e.target.result;
          baseImg.classList.remove('hidden');
        }
      };
      primaryReader.readAsDataURL(primaryFile);

      if (beforeFile) {
        const beforeReader = new FileReader();
        beforeReader.onload = (e) => {
          const splitImg = document.getElementById('viewerSplitImg');
          if (splitImg) splitImg.src = e.target.result;
        };
        beforeReader.readAsDataURL(beforeFile);
        const sb = document.getElementById('splitDateBefore');
        if (sb) sb.innerText = beforeFile.name;
        const sa = document.getElementById('splitDateAfter');
        if (sa) sa.innerText = primaryFile.name;
      }

      const badgeText = document.getElementById('imageSourceBadgeText');
      if (badgeText) badgeText.innerText = `Uploaded Data: ${primaryFile.name}`;
      resetViewerOverlays();
    }

    function handleSingleFileSelect(event, mode) {
      const files = event.target.files;
      if (!files || files.length === 0) return;
      const file = files[0];
      event.target.value = '';
      selectedFiles = [file];
      t1File = null;
      t2File = null;

      const lblId = mode === 'single_sar' ? 'uploadLabelSingleSar'
                  : mode === 'optical_sar_pair' ? 'uploadLabelOptSar'
                  : 'uploadLabelSingleOpt';
      const lbl = document.getElementById(lblId);
      if (lbl) lbl.innerText = `Loaded: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
      document.getElementById('sceneDataSource').innerText = `Custom Upload (${file.name})`;

      const bar = document.getElementById('uploadProgressBar');
      if (bar) {
        bar.innerText = mode === 'optical_sar_pair'
          ? `Ready: ${file.name} (Backend validates >=4-band Optical+SAR package)`
          : `Ready: ${file.name}`;
        bar.classList.remove('hidden');
      }
      _previewAndResetForUpload(file, null);
    }

    function handleBiTemporalFileSelect(event, slot) {
      const files = event.target.files;
      if (!files || files.length === 0) return;
      const file = files[0];
      event.target.value = '';

      if (slot === 't1') t1File = file;
      if (slot === 't2') t2File = file;

      if (t1File && t2File && t1File.name === t2File.name && t1File.size === t2File.size && t1File.lastModified === t2File.lastModified) {
        if (slot === 't2') t2File = null;
        else t1File = null;
        showToast('T1 and T2 cannot be the same file. Select two different acquisition images.', true);
      }

      const lT1 = document.getElementById('uploadLabelT1');
      if (lT1) lT1.innerText = t1File ? `T1: ${t1File.name}` : 'Click to upload Baseline (Required)';
      const lT2 = document.getElementById('uploadLabelT2');
      if (lT2) lT2.innerText = t2File ? `T2: ${t2File.name}` : 'Click to upload Follow-up (Required)';

      selectedFiles = [];
      if (t1File) selectedFiles.push(t1File);
      if (t2File) selectedFiles.push(t2File);

      const bar = document.getElementById('uploadProgressBar');
      if (bar) {
        if (t1File && t2File) {
          bar.innerText = `Ready Bi-Temporal Pair: T1=${t1File.name} | T2=${t2File.name}`;
        } else {
          bar.innerText = `Upload pending: ${t1File ? 'Need T2 (Later)' : 'Need T1 (Earlier)'}`;
        }
        bar.classList.remove('hidden');
      }

      if (selectedFiles.length > 0) {
        document.getElementById('sceneDataSource').innerText = `Custom Upload (${selectedFiles.map(f => f.name).join(' vs ')})`;
        _previewAndResetForUpload(t2File || t1File, t1File && t2File ? t1File : null);
      }
    }

    function updateDataAuthenticityRecord(customMeta) {
      if (customMeta) {
        activeSceneMetadata = Object.assign({}, activeSceneMetadata, customMeta);
      }
    }

    function toggleReferenceBasemap() {
      isBasemapActive = !isBasemapActive;
      const baseImg = document.getElementById('viewerBaseImg');
      const basemapImg = document.getElementById('viewerBasemapImg');
      const badge = document.getElementById('imageSourceBadge');
      const badgeIcon = document.getElementById('imageSourceIcon');
      const badgeText = document.getElementById('imageSourceBadgeText');
      const toggleText = document.getElementById('toggleBasemapText');

      if (isBasemapActive) {
        if (leafletMap) setMapLayer('satellite');
        const bbox = activeSceneMetadata.aoi_bbox || [80.74, 16.42, 80.78, 16.46];
        const minLon = bbox[0], minLat = bbox[1], maxLon = bbox[2], maxLat = bbox[3];
        const esriUrl = `https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export?bbox=${minLon},${minLat},${maxLon},${maxLat}&bboxSR=4326&imageSR=4326&size=512,512&format=png&f=image`;
        if (basemapImg) {
          basemapImg.src = esriUrl;
          basemapImg.classList.remove('hidden');
        }
        if (baseImg) baseImg.classList.add('hidden');

        if (badge) badge.className = 'inline-flex items-center space-x-1 text-[10px] bg-amber-950/80 text-amber-300 px-2 py-0.5 rounded border border-amber-700/80 font-mono';
        if (badgeIcon) badgeIcon.className = 'fa-solid fa-map text-amber-400';
        if (badgeText) badgeText.innerText = 'Reference basemap — not the image used for analysis.';
        if (toggleText) toggleText.innerText = 'Switch to Sentinel-2 Analysis Image';
      } else {
        if (leafletMap) setMapLayer('satellite');
        if (basemapImg) basemapImg.classList.add('hidden');
        if (baseImg) baseImg.classList.remove('hidden');

        if (badge) badge.className = 'inline-flex items-center space-x-1 text-[10px] bg-blue-950/80 text-cyan-300 px-2 py-0.5 rounded border border-blue-700/80 font-mono';
        if (badgeIcon) badgeIcon.className = 'fa-solid fa-satellite text-blue-400';
        if (badgeText) badgeText.innerText = 'Analysis Image: Sentinel-2 L2A';
        if (toggleText) toggleText.innerText = 'Show Reference Basemap';
      }
      updateDataAuthenticityRecord();
    }

    function toggleOverlayVisibility(visible) {
      const overlayImg = document.getElementById('viewerOverlayImg');
      const stateText = document.getElementById('overlayStateText');
      if (visible) {
        if (overlayImg) overlayImg.classList.remove('hidden');
        if (mapOverlayLayer && leafletMap && !leafletMap.hasLayer(mapOverlayLayer)) {
          leafletMap.addLayer(mapOverlayLayer);
        }
        if (mapBoxesLayer && leafletMap && !leafletMap.hasLayer(mapBoxesLayer)) {
          leafletMap.addLayer(mapBoxesLayer);
        }
        if (stateText) {
          stateText.innerText = 'ON';
          stateText.className = 'text-emerald-400';
        }
      } else {
        if (overlayImg) overlayImg.classList.add('hidden');
        if (mapOverlayLayer && leafletMap) {
          leafletMap.removeLayer(mapOverlayLayer);
        }
        if (mapBoxesLayer && leafletMap) {
          leafletMap.removeLayer(mapBoxesLayer);
        }
        if (stateText) {
          stateText.innerText = 'OFF';
          stateText.className = 'text-slate-400';
        }
      }
    }

    function filterCategory(cat) {
      const cats = ['all', 'water', 'builtup', 'veg', 'uncertain'];
      cats.forEach(c => {
        const btn = document.getElementById('catBtn' + c.charAt(0).toUpperCase() + c.slice(1));
        if (btn) {
          if (c === cat) {
            btn.className = 'px-1.5 py-0.5 rounded text-[9px] font-bold bg-blue-600 text-white shadow';
          } else {
            btn.className = 'px-1.5 py-0.5 rounded text-[9px] font-medium bg-void-900 text-slate-400 border border-void-700 hover:text-white';
          }
        }
      });

      if (mapBoxesLayer) {
        mapBoxesLayer.eachLayer(layer => {
          if (cat === 'all' || layer.category === cat) {
            if (layer.setStyle) layer.setStyle({ opacity: 1, fillOpacity: 0.25 });
          } else {
            if (layer.setStyle) layer.setStyle({ opacity: 0, fillOpacity: 0 });
          }
        });
      }

      setViewMode('evidence');
      const legend = document.getElementById('mapLegend');
      if (legend) legend.classList.remove('hidden');
    }

    function resetViewerOverlays() {
      document.getElementById('viewerOverlayImg').classList.add('hidden');
      document.getElementById('splitContainer').classList.add('hidden');
      document.getElementById('mapLegend').classList.add('hidden');
      if (mapOverlayLayer && leafletMap) leafletMap.removeLayer(mapOverlayLayer);
      if (mapBoxesLayer) mapBoxesLayer.clearLayers();
      setViewMode('satellite');
    }

    function setViewMode(mode) {
      if (mode === 'base') mode = 'satellite';
      if (mode === 'overlay') mode = 'evidence';
      viewMode = mode;

      currentDisplayMode = 'image';
      const stage = document.getElementById('viewportStage');
      const mapCont = document.getElementById('leafletMap');
      if (stage) stage.classList.remove('hidden');
      if (mapCont) mapCont.classList.add('hidden');

      ['btnLayerStreets', 'btnLayerSatellite', 'btnLayerHybrid'].forEach(id => {
        const b = document.getElementById(id);
        if (b) b.className = 'px-2 py-1 rounded text-slate-300 hover:text-white bg-slate-900 border border-slate-700 hover:border-blue-600 font-medium text-[10px] transition flex items-center space-x-1';
      });

      const overlayImg = document.getElementById('viewerOverlayImg');
      const splitCont = document.getElementById('splitContainer');
      const legend = document.getElementById('mapLegend');
      const evidenceControls = document.getElementById('evidenceControlsBar');

      const btnSat = document.getElementById('btnViewSatellite');
      const btnSplit = document.getElementById('btnViewSplit');
      const btnEvidence = document.getElementById('btnViewEvidence');

      [btnSat, btnSplit, btnEvidence].forEach(b => {
        if (b) b.className = 'px-2.5 py-1 rounded text-slate-400 hover:text-white font-medium text-[10px] transition flex items-center space-x-1';
      });

      if (overlayImg) overlayImg.classList.add('hidden');
      if (splitCont) splitCont.classList.add('hidden');
      if (legend) legend.classList.add('hidden');
      if (evidenceControls) {
        evidenceControls.classList.add('hidden');
        evidenceControls.classList.remove('flex');
      }

      if (mode === 'satellite') {
        if (btnSat) btnSat.className = 'px-2.5 py-1 rounded bg-blue-600 text-white font-semibold text-[10px] transition shadow flex items-center space-x-1';
        const badgeText = document.getElementById('imageSourceBadgeText');
        if (badgeText) {
          if (selectedFiles && selectedFiles.length > 0) {
            badgeText.innerText = `Uploaded Data: ${selectedFiles[0].name}`;
          } else {
            badgeText.innerText = 'Analysis Image: Sentinel-2 L2A';
          }
        }
      } else if (mode === 'split') {
        if (btnSplit) btnSplit.className = 'px-2.5 py-1 rounded bg-blue-600 text-white font-semibold text-[10px] transition shadow flex items-center space-x-1';
        if (splitCont) splitCont.classList.remove('hidden');
        if (isBasemapActive) toggleReferenceBasemap();
      } else if (mode === 'evidence') {
        if (btnEvidence) btnEvidence.className = 'px-2.5 py-1 rounded bg-blue-600 text-white font-semibold text-[10px] transition shadow flex items-center space-x-1';
        const chk = document.getElementById('overlayToggleCheck');
        if (!chk || chk.checked) {
          if (overlayImg) overlayImg.classList.remove('hidden');
        }
        if (legend) legend.classList.remove('hidden');
        if (evidenceControls) {
          evidenceControls.classList.remove('hidden');
          evidenceControls.classList.add('flex');
        }
      }
    }

    function updateOverlayOpacity(val) {
      const overlayImg = document.getElementById('viewerOverlayImg');
      const valLabel = document.getElementById('overlayOpacityVal');
      const norm = val / 100;
      if (overlayImg) {
        overlayImg.style.opacity = norm.toString();
      }
      if (valLabel) {
        valLabel.innerText = val + '%';
      }
      if (mapOverlayLayer) {
        mapOverlayLayer.setOpacity(norm);
      }
      if (mapBoxesLayer) {
        mapBoxesLayer.eachLayer(l => {
          if (l.setStyle) l.setStyle({ fillOpacity: norm * 0.35, opacity: Math.min(1.0, norm + 0.3) });
        });
      }
    }

    function initSplitSlider() {
      const container = document.getElementById('canvasViewport');
      const handle = document.getElementById('splitHandle');
      const splitImg = document.getElementById('viewerSplitImg');
      if (!container || !handle || !splitImg) return;

      let isDragging = false;

      const setSplitPos = (pos) => {
        pos = Math.max(0.01, Math.min(0.99, pos));
        const pct = (pos * 100).toFixed(1) + '%';
        splitImg.style.clipPath = `inset(0 calc(100% - ${pct}) 0 0)`;
        handle.style.left = pct;
        handle.setAttribute('aria-valuenow', Math.round(pos * 100));
      };

      const updateSplit = (clientX) => {
        const rect = container.getBoundingClientRect();
        let pos = (clientX - rect.left) / rect.width;
        setSplitPos(pos);
      };

      handle.addEventListener('mousedown', (e) => {
        isDragging = true;
        e.preventDefault();
      });
      window.addEventListener('mouseup', () => { isDragging = false; });
      window.addEventListener('mousemove', (e) => {
        if (isDragging) updateSplit(e.clientX);
      });

      handle.addEventListener('touchstart', (e) => {
        isDragging = true;
      }, { passive: true });
      window.addEventListener('touchend', () => { isDragging = false; });
      window.addEventListener('touchmove', (e) => {
        if (isDragging && e.touches.length > 0) {
          updateSplit(e.touches[0].clientX);
        }
      }, { passive: true });

      handle.addEventListener('keydown', (e) => {
        const curLeft = parseFloat(handle.style.left) || 50;
        if (e.key === 'ArrowLeft') {
          setSplitPos((curLeft - 5) / 100);
          e.preventDefault();
        } else if (e.key === 'ArrowRight') {
          setSplitPos((curLeft + 5) / 100);
          e.preventDefault();
        }
      });
    }

    // -------------------------------------------------------------------------
    // Execute Analysis
    // -------------------------------------------------------------------------
    async function executeAnalysis(customQuery) {
      const query = (customQuery || document.getElementById('queryInput').value).trim();
      if (!query) {
        showToast('Please enter a natural language question before running analysis.', true);
        return;
      }

      if (activeInputMode === 'bitemporal_pair' && selectedFiles.length > 0 && (!t1File || !t2File)) {
        showToast('Bi-Temporal mode requires both T1 (Earlier) and T2 (Later) distinct images.', true);
        return;
      }

      document.getElementById('loadingOverlay').classList.remove('hidden');
      document.getElementById('executeBtn').disabled = true;

      const formData = new FormData();
      formData.append('query', query);
      formData.append('input_mode', activeInputMode);

      // Send drawn image-space AOI crop box [xmin, ymin, xmax, ymax] when active
      if (currentDisplayMode === 'image' && Array.isArray(drawnAOIBbox) && drawnAOIBbox.length === 4) {
        if (drawnAOIBbox.every(v => v >= 0.0 && v <= 1.0)) {
          formData.append('aoi_bbox', JSON.stringify(drawnAOIBbox));
        }
      }

      const bar = document.getElementById('uploadProgressBar');
      if (activeInputMode === 'bitemporal_pair' && t1File && t2File) {
        formData.append('t1_file', t1File);
        formData.append('t2_file', t2File);
        if (bar) { bar.innerText = `Uploading T1 (${t1File.name}) + T2 (${t2File.name})...`; bar.classList.remove('hidden'); }
      } else if (selectedFiles.length > 0) {
        for (let i = 0; i < selectedFiles.length; i++) {
          formData.append('files', selectedFiles[i]);
        }
        if (bar) { bar.innerText = `Uploading ${selectedFiles[0].name}...`; bar.classList.remove('hidden'); }
      } else if (loadedPairId) {
        formData.append('loaded_pair_id', loadedPairId);
        formData.append('analysis_mode', 'change');
      } else if (activeSceneIds) {
        formData.append('scene_ids', activeSceneIds);
        if (activeAnalysisMode) formData.append('analysis_mode', activeAnalysisMode);
      } else if (currentSessionTraceId) {
        formData.append('session_trace_id', currentSessionTraceId);
      } else {
        document.getElementById('loadingOverlay').classList.add('hidden');
        document.getElementById('executeBtn').disabled = false;
        showToast(
          activeInputMode === 'bitemporal_pair'
            ? 'Upload T1 and T2 images or load a preset dataset first.'
            : 'Upload a satellite image for this mode or load a preset dataset first.',
          true
        );
        return;
      }

      try {
        const res = await fetch('/api/v1/analyze', {
          method: 'POST',
          body: formData
        });

        if (!res.ok) {
          const err = await res.json().catch(() => ({ detail: `Server returned HTTP ${res.status}` }));
          throw new Error(err.detail || 'Analysis request failed');
        }

        currentResponse = await res.json();
        currentSessionTraceId = currentResponse.execution_trace.trace_id;
        renderAnalysisResults(currentResponse, query);
        if (bar && selectedFiles.length > 0) bar.innerText = 'Upload & analysis complete.';
        showToast('Analysis completed successfully with verifiable audit trace.', false);
      } catch (error) {
        if (bar && selectedFiles.length > 0) bar.innerText = 'Validation / Analysis Error: ' + error.message;
        showToast('Execution error: ' + error.message, true);
      } finally {
        document.getElementById('loadingOverlay').classList.add('hidden');
        document.getElementById('executeBtn').disabled = false;
      }
    }

    async function executeFollowUpQuery() {
      const q = document.getElementById('followUpQueryInput').value.trim();
      if (!q) return;
      document.getElementById('followUpQueryInput').value = '';
      await executeAnalysis(q);
    }

    function renderAnalysisResults(data, queryUsed) {
      // 1. Task badge
      const badge = document.getElementById('detectedBadge');
      badge.classList.remove('hidden');
      badge.innerText = 'Task: ' + data.detected_task.toUpperCase().replace('_', ' ');

      // 2. Direct Answer text & Confidence
      document.getElementById('answerText').innerText = data.result.text_answer;
      const confPct = Math.round(data.result.confidence_score * 100);
      document.getElementById('confidenceValue').innerText = confPct + '%';
      document.getElementById('confidenceBar').style.width = confPct + '%';
      document.getElementById('confidenceReasonText').innerText = data.result.confidence_explanation || 'Confidence calibrated over multi-spectral sensor reflectance.';

      // 3. Observations bullets
      const bullets = data.result.summary_bullet_points || [];
      const bulletCont = document.getElementById('bulletContainer');
      const bulletList = document.getElementById('bulletList');
      if (bullets.length > 0) {
        bulletCont.classList.remove('hidden');
        bulletList.innerHTML = bullets.map(b => `<li>${escapeHtml(b)}</li>`).join('');
      } else {
        bulletCont.classList.add('hidden');
      }

      // 4. Visual Evidence Overlay
      const overlayImg = document.getElementById('viewerOverlayImg');
      if (data.result.visual_evidence && data.result.visual_evidence.overlay_base64) {
        overlayImg.src = data.result.visual_evidence.overlay_base64;
        setViewMode('evidence');
      }

      // 5. Physical Hectares
      const metrics = (data.result.visual_evidence && data.result.visual_evidence.metric_summary) || {};
      const fullText = (data.result.text_answer || '') + ' ' + ((data.result.summary_bullet_points || []).join(' '));

      // Extract metrics with all key aliases
      let totChanged = metrics.total_changed_ha ?? metrics.area_hectares ?? metrics.changed_hectares ?? metrics.affected_area_hectares ?? null;
      let builtup = metrics.new_builtup_ha ?? metrics.builtup_expansion_hectares ?? metrics.builtup_hectares ?? metrics.builtup_ha ?? null;
      let vegLoss = metrics.veg_loss_ha ?? metrics.vegetation_loss_hectares ?? metrics.veg_loss_hectares ?? null;
      let waterInc = metrics.water_increase_ha ?? metrics.water_increase_hectares ?? metrics.water_hectares ?? metrics.water_inundation_ha ?? null;
      let changedPct = metrics.coverage_pct ?? metrics.changed_pct ?? metrics.changed_percentage ?? null;

      // Robust regex fallbacks from text_answer and summary bullets if missing or 0
      if ((totChanged === null || totChanged === 0) && fullText) {
        const m = fullText.match(/(?:total (?:surface )?area changed|altered|affected|experienced visible surface alterations|overall)[^\\d]*([\\d,.]+)\\s*(?:ha|hectares)/i) ||
                  fullText.match(/([\\d,.]+)\\s*hectares/i);
        if (m) totChanged = parseFloat(m[1].replace(/,/g, ''));
      }
      if ((builtup === null || builtup === 0) && fullText) {
        const m = fullText.match(/(?:built-?up|paved|infrastructure)[^\\d]*([\\d,.]+)\\s*ha/i);
        if (m) builtup = parseFloat(m[1].replace(/,/g, ''));
      }
      if ((vegLoss === null || vegLoss === 0) && fullText) {
        const m = fullText.match(/(?:vegetation (?:canopy )?loss|clearing)[^\\d]*([\\d,.]+)\\s*ha/i);
        if (m) vegLoss = parseFloat(m[1].replace(/,/g, ''));
      }
      if ((waterInc === null || waterInc === 0) && fullText) {
        const m = fullText.match(/(?:water (?:surface )?expansion|water-covered area|flood(?:ed|ing)?)[^\\d]*([\\d,.]+)\\s*(?:ha|hectares)/i);
        if (m) waterInc = parseFloat(m[1].replace(/,/g, ''));
      }
      if ((changedPct === null || changedPct === 0) && fullText) {
        const m = fullText.match(/\\(([\\d,.]+)%\\s*of\\s*(?:monitored\\s*)?AOI\\)/i) ||
                  fullText.match(/([\\d,.]+)%\\s*(?:of the valid land area|coverage)/i);
        if (m) changedPct = parseFloat(m[1]);
      }

      totChanged = totChanged || 0.0;
      builtup = builtup || 0.0;
      vegLoss = vegLoss || 0.0;
      waterInc = waterInc || 0.0;

      const elTot = document.getElementById('statTotalChanged');
      if (elTot) elTot.innerText = totChanged.toFixed(1) + ' ha';

      const elPct = document.getElementById('statChangedPct');
      if (elPct) {
        if (changedPct !== null && changedPct !== undefined && changedPct > 0) {
          elPct.innerText = changedPct.toFixed(1) + '% of AOI';
        } else if (totChanged > 0) {
          const aoiHa = metrics.total_area_hectares || 2621.4;
          elPct.innerText = ((totChanged / aoiHa) * 100).toFixed(1) + '% of AOI';
        } else {
          elPct.innerText = '0.0% of AOI';
        }
      }

      const elBuilt = document.getElementById('statBuiltup');
      if (elBuilt) elBuilt.innerText = builtup.toFixed(1) + ' ha';

      const elVeg = document.getElementById('statVegLoss');
      if (elVeg) elVeg.innerText = vegLoss.toFixed(1) + ' ha';

      const elWater = document.getElementById('statWaterInc');
      if (elWater) elWater.innerText = waterInc.toFixed(1) + ' ha';

      // 6. Trace details (safely guarded)
      const trace = data.execution_trace;
      const elTraceId = document.getElementById('traceIdBadge');
      if (elTraceId && trace) elTraceId.innerText = 'Trace: ' + trace.trace_id;
      const elRouter = document.getElementById('traceRouterReasoning');
      if (elRouter && trace) elRouter.innerText = trace.router_reasoning;
      const elLat = document.getElementById('traceLatency');
      if (elLat && trace) elLat.innerText = trace.total_execution_time_ms + ' ms';
      const elSrc = document.getElementById('traceDataSource');
      if (elSrc && trace) elSrc.innerText = trace.data_source_label;

      const toolsList = document.getElementById('traceToolsList');
      if (toolsList && trace && trace.tools_executed) {
        toolsList.innerHTML = trace.tools_executed.map(t => `
          <div class="p-2 rounded bg-void-950 border border-void-800 text-[11px] flex justify-between items-center">
            <div>
              <b class="text-white">${escapeHtml(t.tool_name)}</b>
              <span class="text-slate-500 block text-[10px]">${escapeHtml(t.model_checkpoint)}</span>
            </div>
            <span class="text-emerald-400 font-mono text-[10px]">${escapeHtml(t.execution_time_ms)} ms</span>
          </div>
        `).join('');
      }

      // Enable PDF download
      document.getElementById('headerDownloadBtn').disabled = false;

      // Append to chat history safely (DOM textContent prevents XSS)
      const historyBox = document.getElementById('chatHistoryBox');
      const chatItem = document.createElement('div');
      chatItem.className = 'p-2 rounded bg-void-950/80 border border-void-800 space-y-1';
      chatItem.innerHTML = `
        <div class="flex items-center justify-between text-[10px] text-slate-400">
          <span class="text-crimson-300 font-bold"><i class="fa-solid fa-user text-[9px] mr-1"></i> Query</span>
          <span class="font-mono">${escapeHtml(new Date().toLocaleTimeString())}</span>
        </div>
        <p class="text-slate-200 text-[11px]">${escapeHtml(queryUsed)}</p>
        <p class="text-slate-400 text-[10px] border-t border-void-800 pt-1">${escapeHtml((data.result.text_answer || '').slice(0, 140))}...</p>
      `;
      historyBox.appendChild(chatItem);
      historyBox.scrollTop = historyBox.scrollHeight;
      document.getElementById('sessionActiveBadge').classList.remove('hidden');

      renderMapChanges(data);

      // Update Location HUD & Map centering honestly from metadata
      const inp = data.input_summary || {};
      let lat = null, lon = null;
      if (Array.isArray(inp.coordinates) && inp.coordinates.length === 2) {
        lat = Number(inp.coordinates[0]);
        lon = Number(inp.coordinates[1]);
      } else if (inp.coordinates && typeof inp.coordinates === 'object' && inp.coordinates.lat !== undefined && inp.coordinates.lon !== undefined) {
        lat = Number(inp.coordinates.lat);
        lon = Number(inp.coordinates.lon);
      }
      if (inp.location_available && lat !== null && lon !== null && !Number.isNaN(lat) && !Number.isNaN(lon)) {
        const latLonStr = `${Math.abs(lat).toFixed(4)}° ${lat >= 0 ? 'N' : 'S'}, ${Math.abs(lon).toFixed(4)}° ${lon >= 0 ? 'E' : 'W'}`;
        const bb = inp.bbox;
        const bbStr = (Array.isArray(bb) && bb.length === 4)
          ? `[${Number(bb[0]).toFixed(4)}, ${Number(bb[1]).toFixed(4)}] to [${Number(bb[2]).toFixed(4)}, ${Number(bb[3]).toFixed(4)}]`
          : `${inp.crs || 'EPSG:4326'}`;
        updateCoordinatesHUD(inp.aoi || inp.metadata_source || 'GEOREFERENCED SCENE', latLonStr, bbStr);
        if (Array.isArray(bb) && bb.length === 4) {
          activeSceneMetadata.aoi_bbox = bb;
        } else {
          activeSceneMetadata.aoi_bbox = [lon - 0.02, lat - 0.02, lon + 0.02, lat + 0.02];
        }
        if (leafletMap) flyToLocation(lat, lon, 13, activeSceneMetadata.aoi_bbox);
      } else if (inp.location_available === false) {
        activeSceneMetadata.aoi_bbox = null;
        updateCoordinatesHUD('LOCATION METADATA UNAVAILABLE', inp.location_status || 'Location metadata unavailable', 'No embedded GeoTIFF CRS or EXIF GPS tags');
      }

      loadRecentAuditTraces();
    }

    function setQuery(text) {
      document.getElementById('queryInput').value = text;
    }

    function toggleTraceAccordion() {
      const content = document.getElementById('traceContent');
      const chevron = document.getElementById('traceChevron');
      if (!content) return;
      if (content.classList.contains('hidden')) {
        content.classList.remove('hidden');
        if (chevron) chevron.classList.add('rotate-180');
      } else {
        content.classList.add('hidden');
        if (chevron) chevron.classList.remove('rotate-180');
      }
    }

    function toggleHowToUseGuide() {
      const guide = document.getElementById('howToUseGuide');
      if (guide) {
        guide.classList.toggle('hidden');
      }
    }

    function openDataModal() {
      document.getElementById('dataGuideModal').classList.remove('hidden');
    }
    function closeDataModal() {
      document.getElementById('dataGuideModal').classList.add('hidden');
    }

    function openTraceModal() {
      if (currentResponse && currentResponse.execution_trace) {
        document.getElementById('modalTraceId').innerText = currentResponse.execution_trace.trace_id;
        document.getElementById('traceJsonViewer').innerText = JSON.stringify(currentResponse.execution_trace, null, 2);
      }
      document.getElementById('traceModal').classList.remove('hidden');
    }
    function closeTraceModal() {
      document.getElementById('traceModal').classList.add('hidden');
    }
    function copyTraceJson() {
      const txt = document.getElementById('traceJsonViewer').innerText;
      navigator.clipboard.writeText(txt);
      alert('Trace JSON copied to clipboard!');
    }

    function downloadLatestReport() {
      if (currentSessionTraceId) {
        window.open(`/api/v1/report/pdf?trace_id=${currentSessionTraceId}`, '_blank');
      } else {
        alert('Please run an analysis first.');
      }
    }

    async function loadBenchmarkResults() {
      const tableCont = document.getElementById('benchmarkResultsTableCont');
      try {
        const res = await fetch('/api/v1/benchmarks/results');
        if (!res.ok) return;
        const data = await res.json();
        renderBenchmarkTable(data);
      } catch (err) {
        console.error('Failed to load benchmark results:', err);
      }
    }
  </script>
</body>
</html>
"""
