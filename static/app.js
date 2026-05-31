/**
 * FruitGuard AI — Frontend Application Logic
 * Sima Arome · CyberHack 2026 · Theme 02
 */

// ══════════════════════════════════════════════════════════
// STATE
// ══════════════════════════════════════════════════════════
let currentTab = 'live';
let pollInterval = null;
let lastUploadResult = null;

// ══════════════════════════════════════════════════════════
// HELPERS
// ══════════════════════════════════════════════════════════
const $ = (id) => document.getElementById(id);
const setText = (id, val) => { const el = $(id); if (el) el.textContent = val; };
const setAttr = (id, attr, val) => { const el = $(id); if (el) el.setAttribute(attr, val); };

function gradeDesc(grade) {
    return {
        'A': 'LOLOS — Bahan baku memenuhi standar premium Sima Arome. Lanjutkan ke produksi.',
        'B': 'LOLOS — Kualitas standar. Cocok untuk produksi reguler.',
        'C': 'PERLU REVIEW — Kualitas di bawah standar. Minta persetujuan supervisor.',
        'REJECT': 'DITOLAK — Bahan baku tidak memenuhi standar QC. Karantina & audit lot.',
        '—': 'Menunggu data inspeksi...'
    }[grade] || 'Menunggu data inspeksi...';
}

function metricTag(name, val) {
    if (name === 'defects' || name === 'foreign') {
        if (val <= 5)  return 'CLEAR';
        if (val <= 15) return 'MINOR';
        if (val <= 25) return 'MODERATE';
        return '⚠ HIGH';
    }
    if (val >= 85) return 'OPTIMAL';
    if (val >= 70) return 'GOOD';
    if (val >= 50) return 'FAIR';
    return '⚠ LOW';
}

// ══════════════════════════════════════════════════════════
// TAB NAVIGATION
// ══════════════════════════════════════════════════════════
function switchTab(tab) {
    currentTab = tab;

    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.toggle('active', btn.id === `tab-${tab}`);
        btn.setAttribute('aria-selected', btn.id === `tab-${tab}`);
    });

    document.querySelectorAll('.tab-view').forEach(view => {
        view.classList.toggle('active', view.id === `view-${tab}`);
    });

    // Load data for the tab
    if (tab === 'dashboard') loadDashboard();
    if (tab === 'history')   loadHistory();
}

document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        const tab = btn.id.replace('tab-', '');
        switchTab(tab);
    });
});

// ══════════════════════════════════════════════════════════
// ENGINE BADGE
// ══════════════════════════════════════════════════════════
async function loadEngine() {
    try {
        const r = await fetch('/api/engine');
        const d = await r.json();
        setText('engine-label', d.engine || '—');
    } catch (e) {
        setText('engine-label', 'OpenCV Heuristic');
    }
}

// ══════════════════════════════════════════════════════════
// LOT NUMBER
// ══════════════════════════════════════════════════════════
$('btn-set-lot').addEventListener('click', async () => {
    const lot = $('input-lot').value.trim();
    if (!lot) return;
    try {
        await fetch('/api/set_lot', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ lot_number: lot })
        });
        $('lot-status').innerHTML = `Lot aktif: <strong>${lot}</strong>`;
        $('cam-lot-overlay').textContent = lot;
    } catch(e) {
        console.error('Set lot failed', e);
    }
});

$('input-lot').addEventListener('keydown', e => {
    if (e.key === 'Enter') $('btn-set-lot').click();
});

// ══════════════════════════════════════════════════════════
// SIMULATOR CALIBRATION
// ══════════════════════════════════════════════════════════
$('select-fruit').addEventListener('change', async () => {
    const fruit = $('select-fruit').value;
    try {
        await fetch('/api/select_fruit', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ fruit })
        });
    } catch(e) {}
});

$('select-condition').addEventListener('change', async () => {
    const condition = $('select-condition').value;
    try {
        await fetch('/api/select_condition', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ condition })
        });
    } catch(e) {}
});

$('toggle-simulation').addEventListener('change', async () => {
    const sim = $('toggle-simulation').checked;
    try {
        await fetch('/api/toggle_mode', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ simulation: sim })
        });
    } catch(e) {}
});

// ══════════════════════════════════════════════════════════
// LIVE SCANNER POLLING
// ══════════════════════════════════════════════════════════
function updateLiveUI(det) {
    if (!det || !det.name) return;

    const grade = det.grade || '—';

    // Sidebar card
    setText('side-fruit-name', det.name || '—');
    setText('side-conf', `${det.confidence ?? 0}% akurasi`);
    setText('side-tip', det.tip || '—');
    const sideBadge = $('side-grade');
    sideBadge.textContent = grade === '—' ? '—' : `GRADE ${grade}`;
    sideBadge.setAttribute('data-grade', grade);

    // Telemetry
    setText('tel-fruit-name', det.name || '—');

    // Metrics
    const metrics = [
        { id: 'ripeness', val: det.ripeness ?? 0,       inverted: false },
        { id: 'colour',   val: det.colour ?? 0,         inverted: false },
        { id: 'defects',  val: det.defects ?? 0,        inverted: true  },
        { id: 'foreign',  val: det.foreign_matter ?? 0, inverted: true  },
    ];

    metrics.forEach(({ id, val, inverted }) => {
        const barId = id === 'foreign' ? 'bar-foreign' : `bar-${id}`;
        const valId = id === 'foreign' ? 'val-foreign' : `val-${id}`;
        const tagId = id === 'foreign' ? 'tag-foreign' : `tag-${id}`;

        setText(valId, `${val}%`);
        const bar = $(barId);
        if (bar) bar.style.width = `${val}%`;
        setText(tagId, metricTag(id, val));
    });

    // QC Decision
    const gradeEl = $('tel-grade');
    gradeEl.textContent = grade;
    gradeEl.setAttribute('data-grade', grade);
    setText('tel-grade-desc', gradeDesc(grade));
}

async function pollCurrent() {
    try {
        const r = await fetch('/api/current');
        const det = await r.json();
        if (currentTab === 'live') updateLiveUI(det);
    } catch (e) {}
}

function startPolling() {
    if (pollInterval) clearInterval(pollInterval);
    pollInterval = setInterval(pollCurrent, 800);
}

// ══════════════════════════════════════════════════════════
// LOG SCAN
// ══════════════════════════════════════════════════════════
$('btn-log-scan').addEventListener('click', async () => {
    const btn = $('btn-log-scan');
    btn.disabled = true;
    btn.innerHTML = '<span class="loading-spinner"></span> Menyimpan...';
    try {
        const r = await fetch('/api/history', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        const d = await r.json();
        if (d.status === 'success') {
            btn.innerHTML = '✓ Tersimpan!';
            setTimeout(() => { btn.innerHTML = '💾 &nbsp; Log Hasil Inspeksi'; btn.disabled = false; }, 1500);
        } else {
            btn.innerHTML = '✗ Gagal Simpan';
            setTimeout(() => { btn.innerHTML = '💾 &nbsp; Log Hasil Inspeksi'; btn.disabled = false; }, 2000);
        }
    } catch(e) {
        btn.innerHTML = '✗ Error';
        setTimeout(() => { btn.innerHTML = '💾 &nbsp; Log Hasil Inspeksi'; btn.disabled = false; }, 2000);
    }
});

// ══════════════════════════════════════════════════════════
// UPLOAD FOTO TAB
// ══════════════════════════════════════════════════════════
const dropZone   = $('drop-zone');
const fileInput  = $('file-input');
const previewWrap = $('upload-preview-wrapper');
const previewImg = $('upload-preview');
let uploadedFile = null;

function showPreview(file) {
    uploadedFile = file;
    const url = URL.createObjectURL(file);
    previewImg.src = url;
    dropZone.hidden = true;
    previewWrap.hidden = false;
    $('result-placeholder').hidden = false;
    $('result-content').hidden = true;
}

dropZone.addEventListener('click', () => fileInput.click());
dropZone.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') fileInput.click(); });

dropZone.addEventListener('dragover', e => {
    e.preventDefault();
    dropZone.classList.add('drag-over');
});
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag-over'));
dropZone.addEventListener('drop', e => {
    e.preventDefault();
    dropZone.classList.remove('drag-over');
    const file = e.dataTransfer.files[0];
    if (file && file.type.startsWith('image/')) showPreview(file);
});

fileInput.addEventListener('change', () => {
    if (fileInput.files[0]) showPreview(fileInput.files[0]);
});

$('btn-clear-upload').addEventListener('click', () => {
    uploadedFile = null;
    fileInput.value = '';
    previewImg.src = '';
    previewWrap.hidden = true;
    dropZone.hidden = false;
    $('result-placeholder').hidden = false;
    $('result-content').hidden = true;
});

$('btn-analyze').addEventListener('click', async () => {
    if (!uploadedFile) return;
    const btn = $('btn-analyze');
    btn.disabled = true;
    btn.innerHTML = '<span class="loading-spinner"></span> &nbsp; Menganalisis AI...';

    const formData = new FormData();
    formData.append('image', uploadedFile);

    try {
        const r = await fetch('/api/upload', { method: 'POST', body: formData });
        const d = await r.json();

        if (d.status === 'success') {
            showUploadResult(d.result);
            lastUploadResult = d.result;
        } else {
            alert('Analisis gagal: ' + (d.message || 'Unknown error'));
        }
    } catch(e) {
        alert('Terjadi kesalahan: ' + e.message);
    } finally {
        btn.disabled = false;
        btn.innerHTML = '🔍 &nbsp; Analisis dengan AI';
    }
});

function showUploadResult(res) {
    $('result-placeholder').hidden = true;
    $('result-content').hidden = false;

    const grade = res.grade || '—';

    setText('res-name', res.name || '—');
    const gradeBadge = $('res-grade');
    gradeBadge.textContent = grade === '—' ? '—' : `GRADE ${grade}`;
    gradeBadge.setAttribute('data-grade', grade);

    setText('res-conf', `${res.confidence ?? 0}% akurasi AI`);
    setText('res-engine', `⚡ ${res.ai_engine || '—'}`);
    setText('res-ripeness', `${res.ripeness ?? 0}%`);
    setText('res-colour',   `${res.colour ?? 0}%`);
    setText('res-defects',  `${res.defects ?? 0}%`);
    setText('res-foreign',  `${res.foreign_matter ?? 0}%`);
    setText('res-tip', res.tip || '—');
}

$('btn-log-upload').addEventListener('click', async () => {
    if (!lastUploadResult) return;
    try {
        const r = await fetch('/api/history', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        const d = await r.json();
        if (d.status === 'success') {
            $('btn-log-upload').textContent = '✓ Tersimpan ke Log!';
            setTimeout(() => { $('btn-log-upload').innerHTML = '💾 &nbsp; Simpan ke Log Inspeksi'; }, 1800);
        }
    } catch(e) {}
});

// ══════════════════════════════════════════════════════════
// DASHBOARD
// ══════════════════════════════════════════════════════════
async function loadDashboard() {
    try {
        const r = await fetch('/api/stats');
        const d = await r.json();

        setText('kpi-total', d.total_inspections ?? 0);
        setText('kpi-pass',  `${d.pass_rate ?? 0}%`);
        setText('kpi-reject',`${d.reject_rate ?? 0}%`);
        setText('kpi-top-fruit', d.top_fruit || '—');
        setText('kpi-engine', d.active_engine || '—');

        const total = d.total_inspections || 1;
        const grades = d.grade_counts || {};

        ['A','B','C','REJECT'].forEach(g => {
            const key  = g === 'REJECT' ? 'r' : g.toLowerCase();
            const cnt  = grades[g] || 0;
            const pct  = Math.round((cnt / total) * 100);
            setText(`count-${key}`, cnt);
            const fill = $(`fill-${key}`);
            if (fill) setTimeout(() => fill.style.width = `${pct}%`, 50);
        });

        // Fruit distribution chips
        const container = $('fruit-dist');
        const fc = d.fruit_counts || {};
        const keys = Object.keys(fc).sort((a,b) => fc[b]-fc[a]);

        if (keys.length === 0) {
            container.innerHTML = '<div class="no-data-msg">Belum ada data inspeksi. Mulai inspeksi di tab Live Scanner.</div>';
        } else {
            container.innerHTML = keys.map(k =>
                `<div class="fruit-chip">
                    ${k}
                    <span class="fruit-chip-count">${fc[k]}</span>
                </div>`
            ).join('');
        }
    } catch(e) {
        console.error('Dashboard load failed:', e);
    }
}

$('btn-refresh-stats').addEventListener('click', loadDashboard);

// ══════════════════════════════════════════════════════════
// HISTORY / LOG INSPEKSI
// ══════════════════════════════════════════════════════════
async function loadHistory() {
    try {
        const r = await fetch('/api/history');
        const history = await r.json();
        renderHistory(history);
    } catch(e) {
        $('history-grid').innerHTML = '<div class="no-data-msg">Gagal memuat log inspeksi.</div>';
    }
}

function renderHistory(history) {
    const grid = $('history-grid');
    setText('history-count', `${history.length} entri`);

    if (!history.length) {
        grid.innerHTML = '<div class="no-data-msg">Belum ada log inspeksi.</div>';
        return;
    }

    grid.innerHTML = history.map(e => {
        const grade = e.grade || '—';
        return `
            <div class="history-card" data-grade="${grade}" data-id="${e.id}">
                <button class="btn-del-card" aria-label="Hapus entri" onclick="deleteEntry(${e.id})">✕</button>
                <div class="hist-top">
                    <div class="hist-name">${e.name || '—'}</div>
                    <div class="hist-grade" data-grade="${grade}">${grade === '—' ? '—' : `GRADE ${grade}`}</div>
                </div>
                <div class="hist-meta-grid">
                    <div class="hist-meta"><span>Ripeness</span><span>${e.ripeness ?? 0}%</span></div>
                    <div class="hist-meta"><span>Colour</span><span>${e.colour ?? 0}%</span></div>
                    <div class="hist-meta"><span>Defects</span><span>${e.defects ?? 0}%</span></div>
                    <div class="hist-meta"><span>Foreign</span><span>${e.foreign_matter ?? 0}%</span></div>
                </div>
                <div class="hist-bottom">
                    <span class="hist-time">${e.timestamp || '—'}</span>
                    <span class="hist-lot">${e.lot_number || '—'}</span>
                </div>
            </div>
        `;
    }).join('');
}

async function deleteEntry(id) {
    try {
        await fetch(`/api/history/${id}`, { method: 'DELETE' });
        loadHistory();
    } catch(e) {}
}

$('btn-clear-history').addEventListener('click', async () => {
    if (!confirm('Hapus semua log inspeksi? Tindakan ini tidak dapat dibatalkan.')) return;
    try {
        await fetch('/api/history/clear', { method: 'POST' });
        loadHistory();
    } catch(e) {}
});

// Make deleteEntry global for onclick in HTML
window.deleteEntry = deleteEntry;

// ══════════════════════════════════════════════════════════
// INIT
// ══════════════════════════════════════════════════════════
(async () => {
    await loadEngine();
    startPolling();
})();
