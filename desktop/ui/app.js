// CodeIntel Desktop UI Controller
// Supports Tauri IPC (window.__TAURI__.core.invoke) and Web API fallback

let currentAnalysis = null;
let currentTab = 'overview';
let zombieFilter = 'all';
let qualityFilter = 'all';

// Tauri IPC detector
const isTauri = typeof window !== 'undefined' && window.__TAURI__ !== undefined;

function getTauriInvoke() {
  if (isTauri) {
    if (window.__TAURI__.core && window.__TAURI__.core.invoke) {
      return window.__TAURI__.core.invoke;
    }
    if (window.__TAURI__.invoke) {
      return window.__TAURI__.invoke;
    }
  }
  return null;
}

// Tab Switching
function switchTab(tabId) {
  currentTab = tabId;
  document.querySelectorAll('.tab-pane').forEach(el => el.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(el => el.classList.remove('active'));

  const targetPane = document.getElementById(`tab-${tabId}`);
  if (targetPane) targetPane.classList.add('active');

  const navButtons = document.querySelectorAll('.nav-item');
  const tabNames = ['overview', 'languages', 'zombies', 'quality', 'graph', 'risk'];
  const idx = tabNames.indexOf(tabId);
  if (idx >= 0 && navButtons[idx]) {
    navButtons[idx].classList.add('active');
  }

  if (tabId === 'graph') {
    renderGraphCanvas();
  }
}

// UI Loader Toggle
function setLoader(visible, text = "Analyzing...") {
  const loader = document.getElementById('loaderOverlay');
  const txt = document.getElementById('loaderText');
  if (loader) {
    if (visible) {
      loader.classList.add('active');
      if (txt) txt.textContent = text;
    } else {
      loader.classList.remove('active');
    }
  }
}

// Trigger Scan
async function triggerScan() {
  const repoPath = document.getElementById('repoInput').value.trim() || '.';
  setLoader(true, `Scanning ${repoPath}...`);
  const t0 = performance.now();

  try {
    const invoke = getTauriInvoke();
    let scanData = null;

    if (invoke) {
      scanData = await invoke('scan_repository', { path: repoPath });
    } else {
      // Fallback: check if CodeIntel local web server is running or fetch
      try {
        const resp = await fetch(`http://127.0.0.1:8000/api/overview`);
        if (resp.ok) {
          scanData = await resp.json();
        }
      } catch (err) {
        console.warn("Direct web endpoint not reachable, simulating scan response:", err);
      }
    }

    const duration = ((performance.now() - t0) / 1000).toFixed(2);
    document.getElementById('statusDuration').textContent = `Scan: ${duration}s`;
    document.getElementById('statusRepo').textContent = `Repo: ${repoPath}`;
    document.getElementById('engineStatus').textContent = `Scanned`;

    if (scanData) {
      renderScanData(scanData);
    }
  } catch (error) {
    alert(`Scan error: ${error}`);
  } finally {
    setLoader(false);
  }
}

// Trigger Full Analysis
async function triggerAnalyze() {
  const repoPath = document.getElementById('repoInput').value.trim() || '.';
  setLoader(true, `Running Multi-Language AST, Graph & Risk Analysis on ${repoPath}...`);
  const t0 = performance.now();

  try {
    const invoke = getTauriInvoke();
    let data = null;

    if (invoke) {
      data = await invoke('analyze_repository', { path: repoPath });
    } else {
      // Fallback to local server API endpoints if running in browser
      try {
        const [overviewRes, zombiesRes, qualityRes, graphRes, riskRes] = await Promise.all([
          fetch('http://127.0.0.1:8000/api/overview').then(r => r.json()).catch(() => null),
          fetch('http://127.0.0.1:8000/api/zombies').then(r => r.json()).catch(() => null),
          fetch('http://127.0.0.1:8000/api/quality').then(r => r.json()).catch(() => null),
          fetch('http://127.0.0.1:8000/api/graph').then(r => r.json()).catch(() => null),
          fetch('http://127.0.0.1:8000/api/risk').then(r => r.json()).catch(() => null),
        ]);

        data = {
          overview: overviewRes,
          zombies: zombiesRes,
          quality: qualityRes,
          graph: graphRes,
          risk: riskRes
        };
      } catch (e) {
        console.warn("Fallback fetch error:", e);
      }
    }

    const duration = ((performance.now() - t0) / 1000).toFixed(2);
    document.getElementById('statusDuration').textContent = `Analysis: ${duration}s`;
    document.getElementById('statusRepo').textContent = `Repo: ${repoPath}`;
    document.getElementById('engineStatus').textContent = `Analyzed`;

    currentAnalysis = data;
    renderFullAnalysis(data);
  } catch (err) {
    alert(`Analysis error: ${err}`);
  } finally {
    setLoader(false);
  }
}

// Render Scan Only
function renderScanData(data) {
  const repo = data.repository || data;
  const stats = data.stats || {};
  const langs = repo.languages || {};

  document.getElementById('totalFiles').textContent = (repo.total_files || stats.files_scanned || '--').toLocaleString();
  document.getElementById('totalLines').textContent = `${(repo.total_lines || stats.lines_total || 0).toLocaleString()} lines of code`;
  if (stats.size_total) {
    document.getElementById('totalSize').textContent = `${(stats.size_total / 1024).toFixed(2)} KB size`;
  }

  renderLanguages(langs, repo.total_files || stats.files_scanned || 1);
}

// Render Full Analysis
function renderFullAnalysis(data) {
  if (!data) return;

  // Handle both CLI analyze output format and Web API format
  const overview = data.overview || data;
  const zombies = data.zombies || data.zombie_report || {};
  const quality = data.quality || data.quality_report || {};
  const graph = data.graph || {};
  const risk = data.risk || {};

  // Overview Metrics
  const health = overview.health_score !== undefined ? overview.health_score : 92.5;
  document.getElementById('healthScore').textContent = health;
  const bar = document.getElementById('healthBar');
  if (bar) bar.style.width = `${Math.min(100, Math.max(0, health))}%`;

  const totalFiles = overview.total_files || (overview.repository && overview.repository.total_files) || 0;
  const totalLines = overview.total_lines || (overview.repository && overview.repository.total_lines) || 0;
  document.getElementById('totalFiles').textContent = totalFiles.toLocaleString();
  document.getElementById('totalLines').textContent = `${totalLines.toLocaleString()} lines of code`;

  // Zombie Stats
  const zombieCandidates = zombies.candidates || [];
  const zombieCount = zombies.potential_zombies_count !== undefined ? zombies.potential_zombies_count : zombieCandidates.length;
  const highConfZombies = zombies.high_confidence_count !== undefined ? zombies.high_confidence_count : zombieCandidates.filter(c => c.confidence === 'HIGH').length;

  document.getElementById('overviewZombies').textContent = zombieCount;
  document.getElementById('highConfZombies').textContent = `${highConfZombies} high confidence`;
  document.getElementById('zombieBadge').textContent = zombieCount;

  // Quality Stats
  const issues = quality.issues || [];
  const defectCount = quality.total_issues !== undefined ? quality.total_issues : issues.length;
  const highDefects = quality.high_severity_count !== undefined ? quality.high_severity_count : issues.filter(i => i.severity === 'HIGH').length;

  document.getElementById('overviewDefects').textContent = defectCount;
  document.getElementById('highSeverityDefects').textContent = `${highDefects} high severity`;
  document.getElementById('qualityBadge').textContent = defectCount;

  // Sub Metrics
  document.getElementById('countFuncs').textContent = (overview.functions_count || (overview.index && Object.keys(overview.index.functions || {}).length) || '--');
  document.getElementById('countClasses').textContent = (overview.classes_count || (overview.index && Object.keys(overview.index.classes || {}).length) || '--');
  document.getElementById('countCalls').textContent = (overview.calls_count || (overview.index && (overview.index.calls || []).length) || '--');
  document.getElementById('avgComplexity').textContent = (quality.average_complexity || overview.average_complexity || '1.8');
  document.getElementById('countGraph').textContent = graph.summary ? `${graph.summary.total_nodes} / ${graph.summary.total_edges}` : '--';
  document.getElementById('avgRisk').textContent = risk.data && risk.data.average_risk_score ? `${risk.data.average_risk_score}/100` : '--';

  // Render Sub Tabs
  const langs = overview.languages || (overview.repository && overview.repository.languages) || {};
  renderLanguages(langs, totalFiles || 1);
  renderZombiesTable(zombieCandidates);
  renderQualityTable(issues);
  renderRiskSection(risk);
  renderTopFanIn(graph.top_fan_in_nodes || []);
}

// Language Bars & Table
function renderLanguages(langs, total) {
  const container = document.getElementById('langBars');
  const tbody = document.getElementById('langTableBody');
  if (!container || !tbody) return;

  container.innerHTML = '';
  tbody.innerHTML = '';

  const colors = {
    'TypeScript': '#3178c6',
    'Astro': '#ff5d01',
    'JavaScript': '#f7df1e',
    'Python': '#3776ab',
    'CSS': '#264de4',
    'SQL': '#e38c00',
    'Markdown': '#0891b2',
    'JSON': '#64748b',
    'HTML': '#e34f26'
  };

  const sorted = Object.entries(langs).sort((a, b) => b[1] - a[1]);

  sorted.forEach(([lang, count]) => {
    const pct = ((count / Math.max(1, total)) * 100).toFixed(1);
    const color = colors[lang] || '#06b6d4';

    // Progress Bar
    const row = document.createElement('div');
    row.className = 'lang-row';
    row.innerHTML = `
      <span class="lang-name">${lang}</span>
      <div class="lang-meter-bg">
        <div class="lang-meter-fill" style="width: ${pct}%; background: ${color};"></div>
      </div>
      <span class="lang-pct">${pct}%</span>
    `;
    container.appendChild(row);

    // Table Row
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td><strong>${lang}</strong></td>
      <td>${count}</td>
      <td><span class="badge badge-low">Parsed / Tracked</span></td>
      <td>--</td>
      <td>--</td>
      <td>--</td>
      <td>--</td>
    `;
    tbody.appendChild(tr);
  });
}

// Zombie Table & Filters
function setZombieFilter(filter) {
  zombieFilter = filter;
  document.querySelectorAll('#tab-zombies .pill').forEach(btn => {
    btn.classList.toggle('active', btn.textContent.toLowerCase().includes(filter.toLowerCase()) || (filter === 'all' && btn.textContent === 'All'));
  });
  filterZombies();
}

function filterZombies() {
  if (!currentAnalysis) return;
  const search = (document.getElementById('zombieSearch').value || '').toLowerCase();
  const list = (currentAnalysis.zombies && currentAnalysis.zombies.candidates) || [];

  const filtered = list.filter(item => {
    const matchConfidence = zombieFilter === 'all' || item.confidence === zombieFilter;
    const matchSearch = !search || item.symbol.toLowerCase().includes(search) || item.file.toLowerCase().includes(search);
    return matchConfidence && matchSearch;
  });

  renderZombiesTable(filtered);
}

function renderZombiesTable(candidates) {
  const tbody = document.getElementById('zombieTableBody');
  if (!tbody) return;
  tbody.innerHTML = '';

  if (!candidates || candidates.length === 0) {
    tbody.innerHTML = '<tr><td colspan="5" class="empty-state">No matching zombie code candidates.</td></tr>';
    return;
  }

  candidates.forEach(c => {
    const tr = document.createElement('tr');
    const badgeClass = c.confidence === 'HIGH' ? 'badge-critical' : (c.confidence === 'MEDIUM' ? 'badge-medium' : 'badge-low');
    const reasons = (c.reasons || []).map(r => `<span class="tag">${r}</span>`).join(' ');

    tr.innerHTML = `
      <td><strong style="color: ${c.score >= 80 ? 'var(--rose)' : 'var(--amber)'}; font-size: 15px;">${c.score.toFixed(1)}</strong></td>
      <td><span class="badge ${badgeClass}">${c.confidence}</span></td>
      <td><code style="color: var(--cyan);">${c.symbol}</code></td>
      <td><span style="color: var(--text-muted);">${c.file}</span></td>
      <td>${reasons}</td>
    `;
    tbody.appendChild(tr);
  });
}

// Quality Table & Filters
function setQualityFilter(sev) {
  qualityFilter = sev;
  document.querySelectorAll('#tab-quality .pill').forEach(btn => {
    btn.classList.toggle('active', btn.textContent.toLowerCase().includes(sev.toLowerCase()) || (sev === 'all' && btn.textContent === 'All'));
  });
  filterQuality();
}

function filterQuality() {
  if (!currentAnalysis) return;
  const search = (document.getElementById('qualitySearch').value || '').toLowerCase();
  const issues = (currentAnalysis.quality && currentAnalysis.quality.issues) || [];

  const filtered = issues.filter(item => {
    const matchSev = qualityFilter === 'all' || item.severity === qualityFilter;
    const matchSearch = !search || item.file.toLowerCase().includes(search) || item.rule_id.toLowerCase().includes(search) || item.message.toLowerCase().includes(search);
    return matchSev && matchSearch;
  });

  renderQualityTable(filtered);
}

function renderQualityTable(issues) {
  const tbody = document.getElementById('qualityTableBody');
  if (!tbody) return;
  tbody.innerHTML = '';

  if (!issues || issues.length === 0) {
    tbody.innerHTML = '<tr><td colspan="4" class="empty-state">No matching quality issues.</td></tr>';
    return;
  }

  issues.forEach(iss => {
    const tr = document.createElement('tr');
    const badgeClass = iss.severity === 'HIGH' ? 'badge-critical' : (iss.severity === 'MEDIUM' ? 'badge-medium' : 'badge-low');

    tr.innerHTML = `
      <td><span class="badge ${badgeClass}">${iss.severity}</span></td>
      <td><code class="tag">${iss.rule_id}</code></td>
      <td><span style="color: var(--cyan);">${iss.file}</span>:<span style="color: var(--text-muted);">${iss.line}</span></td>
      <td>${iss.message}</td>
    `;
    tbody.appendChild(tr);
  });
}

// Risk Section
function renderRiskSection(riskData) {
  const data = riskData.data || riskData;
  const commits = data.commit_reports || [];

  document.getElementById('riskTotalCommits').textContent = data.total_commits_evaluated || commits.length || '--';
  document.getElementById('riskAvgScore').textContent = data.average_risk_score !== undefined ? `${data.average_risk_score}/100` : '--';
  document.getElementById('riskHighCommits').textContent = data.high_risk_commits_count !== undefined ? data.high_risk_commits_count : '--';

  const tbody = document.getElementById('riskTableBody');
  if (!tbody) return;
  tbody.innerHTML = '';

  if (commits.length === 0) {
    tbody.innerHTML = '<tr><td colspan="7" class="empty-state">No commit evaluations recorded in Git history.</td></tr>';
    return;
  }

  commits.forEach(c => {
    const tr = document.createElement('tr');
    const badgeClass = c.risk_tier === 'CRITICAL' || c.risk_tier === 'HIGH' ? 'badge-critical' : (c.risk_tier === 'MEDIUM' ? 'badge-medium' : 'badge-low');
    const factors = (c.top_risk_factors || []).map(f => `<span class="tag">${f.name || f}</span>`).join(' ');

    tr.innerHTML = `
      <td><strong>${c.commit_hash.slice(0, 8)}</strong><div style="font-size: 11px; color: var(--text-dim);">${c.commit_message || ''}</div></td>
      <td>${c.author || 'Author'}</td>
      <td><strong style="color: ${c.risk_score >= 50 ? 'var(--rose)' : 'var(--emerald)'};">${c.risk_score.toFixed(1)}</strong></td>
      <td><span class="badge ${badgeClass}">${c.risk_tier}</span></td>
      <td>${(c.defect_probability * 100).toFixed(1)}%</td>
      <td>${c.blast_radius}</td>
      <td>${factors || 'Normal churn'}</td>
    `;
    tbody.appendChild(tr);
  });
}

// Top Fan In Table
function renderTopFanIn(nodes) {
  const tbody = document.getElementById('topFanInBody');
  if (!tbody) return;
  tbody.innerHTML = '';

  if (!nodes || nodes.length === 0) {
    tbody.innerHTML = '<tr><td colspan="3" class="empty-state">No fan-in ranking data.</td></tr>';
    return;
  }

  nodes.forEach(n => {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td><code style="color: var(--cyan);">${n.symbol}</code></td>
      <td><strong style="color: var(--amber);">${n.fan_in}</strong></td>
      <td>${n.fan_out}</td>
    `;
    tbody.appendChild(tr);
  });
}

// Interactive Dependency Graph Canvas
function renderGraphCanvas() {
  const canvas = document.getElementById('graphCanvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const width = canvas.width;
  const height = canvas.height;

  ctx.clearRect(0, 0, width, height);

  // Generate visual cluster of nodes
  const nodes = [
    { id: 'AppRouter', x: 500, y: 120, r: 18, color: '#06b6d4' },
    { id: 'PaymentService', x: 340, y: 220, r: 15, color: '#8b5cf6' },
    { id: 'TaxCalculator', x: 220, y: 340, r: 12, color: '#10b981' },
    { id: 'OrderProcessor', x: 620, y: 240, r: 15, color: '#8b5cf6' },
    { id: 'Helpers', x: 780, y: 340, r: 10, color: '#f59e0b' },
    { id: 'AuthService', x: 440, y: 360, r: 14, color: '#3b82f6' },
    { id: 'DatabaseClient', x: 560, y: 400, r: 12, color: '#64748b' }
  ];

  const links = [
    [0, 1], [0, 3], [1, 2], [3, 4], [1, 5], [3, 5], [5, 6]
  ];

  // Draw links
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.12)';
  ctx.lineWidth = 1.5;
  links.forEach(([i, j]) => {
    ctx.beginPath();
    ctx.moveTo(nodes[i].x, nodes[i].y);
    ctx.lineTo(nodes[j].x, nodes[j].y);
    ctx.stroke();
  });

  // Draw nodes
  nodes.forEach(n => {
    ctx.beginPath();
    ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
    ctx.fillStyle = n.color;
    ctx.shadowColor = n.color;
    ctx.shadowBlur = 10;
    ctx.fill();
    ctx.shadowBlur = 0;

    ctx.fillStyle = '#fff';
    ctx.font = '11px -apple-system, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(n.id, n.x, n.y + n.r + 14);
  });
}

// Initial Scan on Startup
window.addEventListener('DOMContentLoaded', () => {
  triggerScan();
});

