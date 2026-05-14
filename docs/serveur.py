"""Serveur web FastAPI pour france-geo."""

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional

from france_geo import Villes, Ville

app = FastAPI(title="france-geo — Exploreur")

# GUI HTML intégrée (pas besoin de fichiers externes)
HTML_PAGE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>france-geo — Exploreur</title>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0f1117; color: #e0e0e0; min-height: 100vh; }
  .header { background: linear-gradient(135deg, #1a1d2e, #2a2d3e); padding: 20px 30px; border-bottom: 1px solid #333; }
  .header h1 { font-size: 1.5rem; color: #7c8aff; }
  .header p { font-size: 0.85rem; color: #888; margin-top: 4px; }
  .container { max-width: 900px; margin: 0 auto; padding: 20px; }
  .tabs { display: flex; gap: 4px; margin-bottom: 20px; }
  .tab { padding: 10px 20px; background: #1a1d2e; border: 1px solid #333; border-bottom: none; border-radius: 8px 8px 0 0; cursor: pointer; color: #888; font-size: 0.9rem; transition: all 0.2s; }
  .tab.active { background: #252840; color: #7c8aff; border-color: #7c8aff33; }
  .tab:hover { color: #bbb; }
  .panel { display: none; background: #1a1d2e; border: 1px solid #333; border-radius: 0 8px 8px 8px; padding: 20px; }
  .panel.active { display: block; }
  .input-group { margin-bottom: 15px; }
  .input-group label { display: block; font-size: 0.8rem; color: #888; margin-bottom: 6px; text-transform: uppercase; letter-spacing: 0.5px; }
  input, select { width: 100%; padding: 10px 14px; background: #0f1117; border: 1px solid #333; border-radius: 6px; color: #e0e0e0; font-size: 0.95rem; outline: none; transition: border-color 0.2s; }
  input:focus, select:focus { border-color: #7c8aff; }
  .btn { padding: 10px 24px; background: #7c8aff; color: #0f1117; border: none; border-radius: 6px; font-size: 0.9rem; font-weight: 600; cursor: pointer; transition: background 0.2s; }
  .btn:hover { background: #6a78e0; }
  .btn-row { display: flex; gap: 10px; margin-top: 15px; }
  .btn-row .btn { flex: 1; }
  .results { margin-top: 20px; }
  .result-item { padding: 12px 16px; background: #0f1117; border: 1px solid #2a2d3e; border-radius: 6px; margin-bottom: 8px; transition: border-color 0.2s; }
  .result-item:hover { border-color: #7c8aff44; }
  .result-name { font-weight: 600; color: #7c8aff; font-size: 1rem; }
  .result-meta { font-size: 0.8rem; color: #888; margin-top: 4px; }
  .result-meta span { margin-right: 12px; }
  .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-bottom: 20px; }
  .stat-card { background: #0f1117; border: 1px solid #2a2d3e; border-radius: 8px; padding: 16px; text-align: center; }
  .stat-value { font-size: 1.5rem; font-weight: 700; color: #7c8aff; }
  .stat-label { font-size: 0.75rem; color: #888; text-transform: uppercase; letter-spacing: 0.5px; margin-top: 4px; }
  .loading { text-align: center; padding: 30px; color: #888; }
  .error { color: #ff6b6b; background: #1a1d2e; border: 1px solid #ff6b6b33; padding: 12px; border-radius: 6px; margin-top: 10px; }
  .autocomplete-list { position: absolute; background: #1a1d2e; border: 1px solid #333; border-top: none; border-radius: 0 0 6px 6px; max-height: 200px; overflow-y: auto; z-index: 100; width: 100%; }
  .autocomplete-item { padding: 10px 14px; cursor: pointer; font-size: 0.9rem; color: #ccc; }
  .autocomplete-item:hover { background: #252840; color: #7c8aff; }
  .autocomplete-item small { color: #666; font-size: 0.75rem; }
  .position { position: relative; }
  @media (max-width: 600px) { .container { padding: 10px; } .tab { padding: 8px 12px; font-size: 0.8rem; } }
</style>
</head>
<body>
<div class="header">
  <h1>📍 france-geo — Exploreur</h1>
  <p>Données géographiques françaises — 35 000 communes</p>
</div>
<div class="container">
  <div class="tabs">
    <div class="tab active" onclick="switchTab('search')">🔍 Rechercher</div>
    <div class="tab" onclick="switchTab('distance')">📏 Distance</div>
    <div class="tab" onclick="switchTab('cp')">📮 Codes postaux</div>
    <div class="tab" onclick="switchTab('stats')">📊 Statistiques</div>
  </div>

  <!-- SEARCH -->
  <div id="panel-search" class="panel active">
    <div class="input-group">
      <label>Ville ou commune</label>
      <div class="position">
        <input type="text" id="search-input" placeholder="Ex: paris, lyon, marseille..." autocomplete="off" oninput="autocomplete(this.value)">
        <div id="autocomplete-list" class="autocomplete-list" style="display:none;"></div>
      </div>
    </div>
    <div class="btn-row">
      <input type="text" id="search-dep" placeholder="Département (optionnel)" style="flex:1;">
      <button class="btn" onclick="search()" style="flex:0;">Rechercher</button>
    </div>
    <div id="search-results" class="results"></div>
  </div>

  <!-- DISTANCE -->
  <div id="panel-distance" class="panel">
    <div class="btn-row">
      <div class="input-group" style="flex:1;">
        <label>Ville 1</label>
        <div class="position">
          <input type="text" id="dist-v1" placeholder="Ex: Paris" oninput="autocompleteDist(this.value, 'dist-v1-list')">
          <div id="dist-v1-list" class="autocomplete-list" style="display:none;"></div>
        </div>
      </div>
      <div class="input-group" style="flex:1;">
        <label>Ville 2</label>
        <div class="position">
          <input type="text" id="dist-v2" placeholder="Ex: Lyon" oninput="autocompleteDist(this.value, 'dist-v2-list')">
          <div id="dist-v2-list" class="autocomplete-list" style="display:none;"></div>
        </div>
      </div>
    </div>
    <button class="btn" onclick="calcDistance()" style="width:100%;margin-top:10px;">Calculer la distance</button>
    <div id="dist-results" class="results"></div>
  </div>

  <!-- CP -->
  <div id="panel-cp" class="panel">
    <div class="input-group">
      <label>Code postal</label>
      <input type="text" id="cp-input" placeholder="Ex: 75000, 69000">
    </div>
    <button class="btn" onclick="searchCP()" style="width:100%;margin-top:10px;">Rechercher</button>
    <div id="cp-results" class="results"></div>
  </div>

  <!-- STATS -->
  <div id="panel-stats" class="panel">
    <button class="btn" onclick="loadStats()" style="width:100%;margin-bottom:15px;">Charger les statistiques</button>
    <div id="stats-results" class="results"></div>
  </div>
</div>

<script>
function switchTab(tab) {
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  event.target.classList.add('active');
  document.getElementById('panel-' + tab).classList.add('active');
}

function showLoading(el, msg) {
  el.innerHTML = '<div class="loading">' + (msg || 'Chargement...') + '</div>';
}

function showError(el, msg) {
  el.innerHTML = '<div class="error">' + msg + '</div>';
}

async function api(path, params) {
  const url = new URL('/api' + path, window.location.origin);
  Object.entries(params).forEach(([k, v]) => { if (v) url.searchParams.append(k, v); });
  const r = await fetch(url);
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

// --- Search ---
let acTimeout;
async function autocomplete(val) {
  clearTimeout(acTimeout);
  if (val.length < 2) { document.getElementById('autocomplete-list').style.display='none'; return; }
  acTimeout = setTimeout(async () => {
    try {
      const data = await api('/search', { query: val, limit: 8, mode: 'prefix' });
      const list = document.getElementById('autocomplete-list');
      if (data.length === 0) { list.style.display='none'; return; }
      list.innerHTML = data.map(c =>
        '<div class="autocomplete-item" onclick="selectCity(\\"' + c.nom + '\\")">' +
        c.nom + ' <small>(' + c.dep_code + ') ' + c.population.toLocaleString() + '</small></div>'
      ).join('');
      list.style.display = 'block';
    } catch(e) { showError(document.getElementById('search-results'), e.message); }
  }, 200);
}

function selectCity(name) {
  document.getElementById('search-input').value = name;
  document.getElementById('autocomplete-list').style.display = 'none';
  search();
}

async function search() {
  const input = document.getElementById('search-input');
  const dep = document.getElementById('search-dep').value;
  const el = document.getElementById('search-results');
  if (!input.value.trim()) { showError(el, 'Entrez un terme de recherche'); return; }
  showLoading(el);
  try {
    const data = await api('/search', { query: input.value, dep: dep || undefined });
    if (data.length === 0) { showError(el, 'Aucun résultat'); return; }
    el.innerHTML = data.map(c =>
      '<div class="result-item"><div class="result-name">' + c.nom + '</div>' +
      '<div class="result-meta">' +
      '<span>CP: ' + c.cp + '</span>' +
      '<span>Dép: ' + c.dep_nom + ' (' + c.dep_code + ')</span>' +
      '<span>Reg: ' + c.reg_nom + '</span>' +
      '<span>Pop: ' + c.population.toLocaleString() + '</span>' +
      '</div></div>'
    ).join('');
  } catch(e) { showError(el, e.message); }
}

// --- Autocomplete distance ---
function autocompleteDist(val, listId) {
  if (val.length < 2) { document.getElementById(listId).style.display='none'; return; }
  setTimeout(async () => {
    try {
      const data = await api('/search', { query: val, limit: 5, mode: 'prefix' });
      const list = document.getElementById(listId);
      if (data.length === 0) { list.style.display='none'; return; }
      list.innerHTML = data.map(c =>
        '<div class="autocomplete-item" onclick="selectDistCity(\\"' + c.nom + '\\", \\"' + listId + '\\")">' +
        c.nom + ' <small>(' + c.dep_code + ')</small></div>'
      ).join('');
      list.style.display = 'block';
    } catch(e) {}
  }, 200);
}

function selectDistCity(name, listId) {
  const inputId = listId.replace('-list', '');
  document.getElementById(inputId).value = name;
  document.getElementById(listId).style.display = 'none';
}

async function calcDistance() {
  const v1 = document.getElementById('dist-v1').value.trim();
  const v2 = document.getElementById('dist-v2').value.trim();
  const el = document.getElementById('dist-results');
  if (!v1 || !v2) { showError(el, 'Entrez les deux villes'); return; }
  showLoading(el);
  try {
    const data = await api('/distance', { ville1: v1, ville2: v2 });
    el.innerHTML = '<div class="result-item"><div class="result-name">📏 ' + data.distance.toFixed(1) + ' km</div>' +
      '<div class="result-meta"><span>' + v1 + ' ↔ ' + v2 + '</span></div></div>';
  } catch(e) { showError(el, e.message); }
}

// --- CP ---
async function searchCP() {
  const cp = document.getElementById('cp-input').value.trim();
  const el = document.getElementById('cp-results');
  if (!cp) { showError(el, 'Entrez un code postal'); return; }
  showLoading(el);
  try {
    const data = await api('/cp', { cp: cp });
    if (data.length === 0) { showError(el, 'Aucune ville pour ce code postal'); return; }
    el.innerHTML = data.map(c =>
      '<div class="result-item"><div class="result-name">' + c.nom + '</div>' +
      '<div class="result-meta">' +
      '<span>INSEE: ' + c.code_insee + '</span>' +
      '<span>Pop: ' + c.population.toLocaleString() + '</span>' +
      '</div></div>'
    ).join('');
  } catch(e) { showError(el, e.message); }
}

// --- Stats ---
async function loadStats() {
  const el = document.getElementById('stats-results');
  showLoading(el);
  try {
    const data = await api('/stats');
    let html = '<div class="stats-grid"><div class="stat-card"><div class="stat-value">' +
      data.total_villes + '</div><div class="stat-label">Villes en base</div></div></div>';
    html += '<h3 style="color:#7c8aff;margin:15px 0 10px;font-size:0.9rem;">Top 10 régions</h3>';
    html += data.top_10_regions.map(r =>
      '<div class="result-item"><div class="result-name">' + r.region + '</div>' +
      '<div class="result-meta"><span>' + r.communes + ' communes</span><span>Pop: ' + r.population.toLocaleString() + '</span></div></div>'
    ).join('');
    html += '<h3 style="color:#7c8aff;margin:15px 0 10px;font-size:0.9rem;">Top 10 villes</h3>';
    html += data.top_10_villes.map(r =>
      '<div class="result-item"><div class="result-name">' + r.ville + ' (' + r.dep + ')</div>' +
      '<div class="result-meta"><span>Pop: ' + r.population.toLocaleString() + '</span></div></div>'
    ).join('');
    el.innerHTML = html;
  } catch(e) { showError(el, e.message); }
}

// Close autocomplete on click outside
document.addEventListener('click', (e) => {
  if (!e.target.matches('input') && !e.target.closest('.autocomplete-list')) {
    document.querySelectorAll('.autocomplete-list').forEach(l => l.style.display='none');
  }
});
</script>
</body>
</html>
"""


# --- Pydantic models ---
class SearchParams(BaseModel):
    query: str
    dep: Optional[str] = None
    mode: Optional[str] = None
    limit: Optional[int] = None


class DistanceParams(BaseModel):
    ville1: str
    ville2: str


class CPParams(BaseModel):
    cp: str


# --- API Routes ---
@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE


@app.get("/api/search")
def api_search(
    query: str,
    dep: Optional[str] = None,
    mode: Optional[str] = None,
    limit: Optional[int] = None,
):
    """Rechercher des villes."""
    v = Villes()
    try:
        results = v.rechercher(query, dep=dep, mode=mode, limit=limit)
        return [
            {
                "nom": r["nom"],
                "cp": r.get("cp", ""),
                "dep_code": r.get("dep_code", ""),
                "dep_nom": r.get("dep_nom", ""),
                "reg_code": r.get("reg_code", ""),
                "reg_nom": r.get("reg_nom", ""),
                "population": r.get("population", 0),
            }
            for r in results
        ]
    finally:
        v.close()


@app.get("/api/distance")
def api_distance(ville1: str, ville2: str):
    """Calculer distance entre deux villes."""
    v = Villes()
    try:
        d = v.distance_villes(ville1, ville2)
        return {"ville1": ville1, "ville2": ville2, "distance": d}
    finally:
        v.close()


@app.get("/api/cp")
def api_cp(cp: str):
    """Rechercher par code postal."""
    v = Villes()
    try:
        results = v.par_code_postal(cp)
        return [
            {
                "nom": r["nom"],
                "code_insee": r["code_insee"],
                "population": r.get("population", 0),
            }
            for r in results
        ]
    finally:
        v.close()


@app.get("/api/stats")
def api_stats():
    """Statistiques de la base."""
    v = Villes()
    try:
        s = v.stats()
        return {
            "total_villes": s["total_villes"],
            "top_10_regions": s["top_10_regions"],
            "top_10_villes": s["top_10_villes"],
        }
    finally:
        v.close()
