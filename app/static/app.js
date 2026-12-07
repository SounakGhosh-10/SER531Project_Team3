'use strict';
/* Graph browser: choose a graph, inspect it, run SPARQL on it. Plain JavaScript, no build step. */

const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const fmt = n => (n == null ? '' : Number(n).toLocaleString('en-US'));
const local = iri => iri.slice(Math.max(iri.lastIndexOf('#'), iri.lastIndexOf('/')) + 1) || iri;

async function api(path, params) {
  const qs = params ? '?' + new URLSearchParams(params) : '';
  const r = await fetch('/api/' + path + qs);
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || r.statusText);
  return data;
}
async function post(path, body) {
  const r = await fetch('/api/' + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || r.statusText);
  return data;
}

const S = { data: null, byId: {}, gid: null };
const QNUM = { S1: 1, S2: 2, S3: 3, T1: 4, T2: 5, T3: 6, T4: 7, B1: 8, B2: 9, B3: 10, B4: 11, B5: 12 };
const SOURCE_TEXT = { SAWGraph: 'SAWGraph only', TDB: 'TDB only', Both: 'needs both sources' };

/* colours: one per class of the build, in a fixed order. Orange is kept for the substance nodes
   that SAWGraph and the TDB share, grey for everything that belongs to SAWGraph alone. */
const SLOTS = ['#257de0', '#00b894', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647', '#f2a600'];
const ORANGE = '#f47230', GREY = '#dfe2e6', OTHER = '#7b8794';
const DARK_TEXT = new Set(['#f2a600', GREY, '#ffffff']);

function shortIri(iri, gid) {
  if (gid) {
    const ext = S.data.ext_ns.replace('%s', gid), dat = S.data.data_ns.replace('%s', gid);
    if (iri.startsWith(ext)) return 'ext:' + iri.slice(ext.length);
    if (iri.startsWith(dat)) return 'data:' + iri.slice(dat.length);
  }
  for (const [name, ns] of S.data.prefixes) if (iri.startsWith(ns)) return name + ':' + iri.slice(ns.length);
  return iri;
}

/* ---------------------------------------------------------------- routing */
function parseHash() {
  const [path, qs] = location.hash.replace(/^#\/?/, '').split('?');
  const parts = path.split('/').filter(Boolean);
  return { step: parts[0] || 'graphs', gid: parts[1] ? decodeURIComponent(parts[1]) : null, params: new URLSearchParams(qs || '') };
}
function href(step, gid, params) {
  const qs = params ? '?' + new URLSearchParams(params) : '';
  return '#/' + step + (gid ? '/' + encodeURIComponent(gid) : '') + qs;
}
async function route() {
  if (!S.data) {
    S.data = await api('graphs');
    for (const g of S.data.graphs) S.byId[g.id] = g;
  }
  const r = parseHash();
  if (r.gid && !S.byId[r.gid]) { location.hash = '#/graphs'; return; }
  if (r.gid) S.gid = r.gid;
  if (r.step !== 'graphs' && !S.gid) { location.hash = '#/graphs'; return; }
  for (const v of $$('.view')) v.hidden = v.id !== 'view-' + r.step;
  for (const a of $$('.steps a')) {
    const step = a.dataset.step;
    a.classList.toggle('on', step === r.step);
    a.classList.toggle('off', step !== 'graphs' && !S.gid);
    if (step !== 'graphs') S.gid ? a.setAttribute('href', href(step, S.gid)) : a.removeAttribute('href');
  }
  $('#current').innerHTML = S.gid && r.step !== 'graphs'
    ? `Graph: <b>${esc(S.byId[S.gid].title)}</b> · <a href="#/graphs">change</a>` : '';
  if (r.step === 'graphs') renderGraphs();
  else if (r.step === 'explore') await enterExplore(S.gid, r.params);
  else if (r.step === 'query') await enterQuery(S.gid, r.params);
}
window.addEventListener('hashchange', () => route().catch(showError));
function showError(e) { console.error(e); alert(e.message || e); }

/* ---------------------------------------------------------------- step 1: choose a graph */
function cellFor(q) {
  const n = QNUM[q.q];
  let cls = 'zero', glyph = '✕', what = 'no gold row returned';
  if (q.status === 'timeout') what = 'stopped at the time limit, no answer';      // before the score: an empty gold answer scores a timeout as exact
  else if (q.exact) { cls = 'exact'; glyph = '✓'; what = 'exact answer'; }
  else if (q.f1 > 0) { cls = 'partial'; glyph = '≈'; what = 'partly right, F1 ' + q.f1.toFixed(2); }
  else if (q.label === 'not expressible') what = 'not expressible with this ontology';
  return `<span class="cell ${cls}${q.q === 'B5' ? ' gap' : ''}" title="Question ${n}: ${what}">${glyph}</span>`;
}
function joinText(g) {
  const j = g.join || {};
  return j.of ? `${j.linked ? fmt(j.linked) : 'none'} of ${fmt(j.of)}` : 'not recorded';
}
function joinNote(g, sch) {
  const j = g.join || {};
  if (!j.of) return '';
  if (j.linked) return `<b>${fmt(j.linked)} of the ${fmt(j.of)}</b> TDB rows whose compound is in SAWGraph are linked to its substance node there, so a query can go from a well to a treatment study.`;
  return `<b>No TDB row is linked to the SAWGraph substance node of its compound</b>, so a query cannot go from a well to a treatment study.`
    + (sch.substance_links ? ` The ${fmt(sch.substance_links)} links to substance nodes in the diagram do not reach the SAWGraph node of the row's compound.` : '');
}
function card(g) {
  const s = g.stats, human = g.kind === 'human';
  const strip = g.questions.map(cellFor).join('');
  const align = g.alignment
    ? `<div><div class="row"><span class="k">Alignment with the human ontology, F1</span><span class="v">${g.alignment.f1.toFixed(2)}</span></div>
       <div class="meter" title="precision ${g.alignment.precision.toFixed(2)}, recall ${g.alignment.recall.toFixed(2)}"><i style="width:${Math.round(g.alignment.f1 * 100)}%"></i></div></div>`
    : `<div class="row"><span class="k">Alignment score</span><span class="v">this is the reference</span></div>`;
  return `<div class="card ${human ? 'human' : ''}">
    <div class="card-head"><h2>${human ? 'Human build' : `Round ${g.round}, seed ${g.seed}`}</h2>
      ${human ? '<span class="tag truth">ground truth</span>' : `<span class="id">${esc(g.id)}</span>`}</div>
    <div class="card-body">
      <div class="row"><span class="k">Ontology terms</span><span class="v">${s.classes_declared} classes · ${s.object_properties} object · ${s.datatype_properties} datatype</span></div>
      <div class="row"><span class="k">TDB rows as triples</span><span class="v">${fmt(g.triples.tdb)}</span></div>
      <div class="row"><span class="k">TDB rows joined to SAWGraph</span><span class="v">${joinText(g)}</span></div>
      ${align}
      <div><div class="row"><span class="k">Gold queries with the exact answer</span><span class="v">${g.exact} of ${S.data.scored.length}</span></div>
        <div class="strip-row"><span class="strip">${strip}</span></div></div>
    </div>
    <div class="card-foot"><a class="button" href="${href('explore', g.id)}">Inspect the graph</a><a class="button ghost" href="${href('query', g.id)}">Run SPARQL</a></div>
  </div>`;
}
function renderGraphs() {
  const d = S.data;
  $('#graphs-lede').innerHTML = `Every graph here holds the same SAWGraph data for Maine (${fmt(d.shared.base)} triples) and the ContaminOSO ontology
    (${fmt(d.shared.contaminoso)} triples). They differ in one part: the ontology that models the rows of the EPA Treatability Database (TDB),
    and the rows as loaded with that ontology. Choose the graph of the human team or one built by a Qwen model, then inspect it and query it.`;
  $('#graphs-legend').innerHTML = `<span>Gold queries on a graph, questions 4 to 11 and then 12:</span>
    <span><span class="cell exact">✓</span>exact answer</span><span><span class="cell partial">≈</span>partly right</span>
    <span><span class="cell zero">✕</span>no gold row returned (not expressible, timed out or wrong)</span>`;
  const human = d.graphs.filter(g => g.kind === 'human');
  let html = `<div class="cards">${human.map(card).join('')}</div>`;
  for (const model of ['Qwen3.5-27B', 'Qwen3.5-9B', 'Qwen3.5-4B']) {
    const list = d.graphs.filter(g => g.model === model).sort((a, b) => a.round - b.round || a.seed - b.seed);
    if (!list.length) continue;
    html += `<div class="group-title"><h2>${model}</h2><span>${list.length} graphs · round 1 was built from six questions, round 2 from twelve</span></div>
      <div class="cards">${list.map(card).join('')}</div>`;
  }
  $('#graphs-list').innerHTML = html;
  $('#graphs-footnote').textContent = d.not_loaded;
}

/* ---------------------------------------------------------------- step 2: inspect the graph */
const X = { gid: null, mode: 'ontology', net: null, schema: null, classes: null, colors: {}, details: {},
            data: null, onto: null, selected: null };

function classColor(cls, group) {
  if (group === 'bridge') return ORANGE;
  if (group === 'build') return X.colors[cls] || OTHER;
  if (group === 'schema') return '#ffffff';
  return GREY;
}
const textOn = bg => (DARK_TEXT.has(bg) ? '#191919' : '#ffffff');

async function enterExplore(gid, params) {
  if (X.gid !== gid) {
    X.gid = gid; X.details = {}; X.selected = null; X.mode = 'ontology';
    $('#explore-side').innerHTML = '<p class="loading">Reading the graph…</p>';
    [X.schema, X.classes] = await Promise.all([api('schema', { g: gid }), api('classes', { g: gid })]);
    X.colors = {};
    X.schema.nodes.filter(n => n.group === 'build' && n.n > 0).forEach((n, i) => { X.colors[n.id] = i < SLOTS.length ? SLOTS[i] : OTHER; });
    X.data = { nodes: new vis.DataSet(), edges: new vis.DataSet() };
    X.onto = ontologyData(X.schema);
    renderSide();
  }
  $('#btn-to-query').setAttribute('href', href('query', gid));
  if (params.get('view')) X.mode = params.get('view') === 'data' ? 'data' : 'ontology';
  const node = params.get('node');
  if (node) {
    X.mode = 'data';
    setMode('data');
    const d = await addByIri(node);
    if (params.get('expand')) await expand(d.id);
    select(d.id);
  } else setMode(X.mode);
}

function renderSide() {
  const g = S.byId[X.gid], st = X.schema.stats, sch = X.schema;
  const unused = sch.unused.length
    ? `<h3>Declared but not used by the data</h3><ul class="list">${sch.unused.map(u =>
        `<li title="${esc(u.kind)}; domain ${esc(u.domain.join(', ') || 'not given')}; range ${esc(u.range.join(', ') || 'not given')}"><span class="name mono">${esc(u.short)}</span><span class="n">${esc(u.kind)}</span></li>`).join('')}</ul>` : '';
  const picks = [];
  const hub = hubClass();
  if (hub) picks.push(`<button class="ghost" data-pick="row">One ${esc(hub.label)} of the TDB and what it points to</button>`);
  picks.push(`<button class="ghost" data-pick="pfoa">PFOA, a substance found in both sources</button>`);
  picks.push(`<button class="ghost" data-pick="well">A private well with a PFOS result above the limit</button>`);
  $('#explore-side').innerHTML = `
    <h2>${esc(g.title)}</h2>
    <p class="sub">${fmt(g.triples.total)} triples: SAWGraph ${fmt(S.data.shared.base)}, ContaminOSO ${fmt(S.data.shared.contaminoso)},
      this ontology ${fmt(g.triples.ontology)}, TDB rows ${fmt(g.triples.tdb)}</p>
    <div class="note"><b>${st.classes_declared}</b> classes, <b>${st.object_properties}</b> object properties and <b>${st.datatype_properties}</b> datatype
      properties are declared. <b>${st.classes_with_instances}</b> of the classes have instances.
      ${joinNote(g, sch)}</div>
    <h3>Find a node</h3>
    <input type="search" id="search" placeholder="Label or IRI, for example PFOA">
    <ul class="list" id="search-results"></ul>
    <h3>Start in the data</h3>
    <div class="picks">${picks.join('')}</div>
    <h3>Classes of this build</h3>
    <ul class="list">${X.classes.build.map(c => `<li data-class="${esc(c.id)}" title="Show instances of ${esc(c.short)}">
      <span class="name"><i class="sw ${c.n ? '' : 'hollow'}" style="background:${classColor(c.id, c.group)}"></i>${esc(c.label)}</span><span class="n">${c.n ? fmt(c.n) : 'no instances'}</span></li>`).join('')}</ul>
    ${unused}
    <h3>SAWGraph classes, the same in every graph</h3>
    <ul class="list">${X.classes.sawgraph.slice(0, 14).map(c => `<li data-class="${esc(c.id)}" title="Show instances of ${esc(c.short)}">
      <span class="name"><i class="sw" style="background:${GREY}"></i>${esc(c.label)}</span><span class="n">${fmt(c.n)}</span></li>`).join('')}</ul>`;
  let timer = null;
  $('#search').addEventListener('input', e => {
    clearTimeout(timer);
    const text = e.target.value;
    timer = setTimeout(async () => {
      const box = $('#search-results');
      if (text.trim().length < 2) { box.innerHTML = ''; return; }
      const { items } = await api('search', { g: X.gid, q: text });
      box.innerHTML = items.length ? items.slice(0, 15).map(i => `<li data-node="${esc(i.id)}" title="${esc(i.short)}">
        <span class="name"><i class="sw" style="background:${classColor(i.cls, i.group)}"></i>${esc(i.match || i.label)}</span><span class="n">${esc(i.clsLabel)}</span></li>`).join('')
        : '<li class="muted">Nothing found</li>';
    }, 250);
  });
  $('#explore-side').onclick = async e => {
    const li = e.target.closest('[data-class],[data-node],[data-pick]');
    if (!li) return;
    try {
      if (li.dataset.node) { setMode('data'); const d = await addByIri(li.dataset.node); select(d.id); focus(d.id); }
      else if (li.dataset.class) await showInstances(li.dataset.class);
      else if (li.dataset.pick) await pick(li.dataset.pick);
    } catch (err) { showError(err); }
  };
}

function hubClass() {
  const out = {};
  for (const e of X.schema.edges) if (e.kind === 'data') out[e.from] = (out[e.from] || 0) + 1;
  const build = X.schema.nodes.filter(n => n.group === 'build' && n.n > 0);
  build.sort((a, b) => (out[b.id] || 0) - (out[a.id] || 0) || b.n - a.n);
  return build[0];
}
async function pick(which) {
  setMode('data');
  let iri;
  if (which === 'row') iri = (await api('instances', { g: X.gid, class: hubClass().id, limit: 1 })).items[0].id;
  if (which === 'pfoa') iri = 'http://w3id.org/DSSTox/v1/DTXSID8031865';
  if (which === 'well') iri = 'http://w3id.org/sawgraph/v2/me-egad-data#d.egad.samplePoint.102942';
  const d = await addByIri(iri);
  await expand(d.id);
  select(d.id);
  fit();
}
async function showInstances(cls) {
  setMode('data');
  const { items } = await api('instances', { g: X.gid, class: cls, limit: 8 });
  for (const item of items) addNode(item);
  if (items.length) { select(items[0].id); fit(); }
}

/* the ontology view: the build's classes on the left, SAWGraph on the right, in fixed places */
const SAW_POS = {
  'http://w3id.org/coso/v1/contaminoso#ContaminantObservation': [290, 0], 'pseudo:result': [290, -190],
  'http://w3id.org/coso/v1/contaminoso#MaterialSample': [530, -130], 'http://w3id.org/coso/v1/contaminoso#SamplePoint': [530, 130],
  'pseudo:region': [770, 130], 'http://w3id.org/fio/v1/epa-frs#FRS-Facility': [770, -130],
  'http://w3id.org/fio/v1/fio#Industry': [770, -310], 'https://www.opengis.net/def/schema/hy_features/hyf/HY_FlowPath': [770, 340],
};
function ontologyData(sch) {
  const pos = { 'http://w3id.org/coso/v1/contaminoso#Substance': [0, 0] };
  const linked = new Set();
  for (const e of sch.edges) if (e.kind !== 'sawgraph') { linked.add(e.from); linked.add(e.to); }
  const hub = hubClass();
  const cx = -380;
  if (hub) pos[hub.id] = [cx, 0];
  const ring = sch.nodes.filter(n => n.group === 'build' && n.id !== (hub && hub.id) && linked.has(n.id)).sort((a, b) => a.label.localeCompare(b.label));
  const radius = Math.max(240, 50 * ring.length);
  ring.forEach((n, i) => {
    const angle = (55 + (250 * (i + 0.5)) / ring.length) * Math.PI / 180;        // keep the side that faces SAWGraph free
    pos[n.id] = [cx + radius * Math.cos(angle), -radius * Math.sin(angle)];
  });
  const loose = sch.nodes.filter(n => !pos[n.id] && !SAW_POS[n.id] && (n.group === 'build' || n.group === 'pseudo'));
  loose.forEach((n, i) => { pos[n.id] = [cx - 330 + 180 * (i % 5), radius + 110 + 72 * Math.floor(i / 5)]; });
  const external = sch.nodes.filter(n => !pos[n.id] && !SAW_POS[n.id]);
  external.forEach((n, i) => { pos[n.id] = [cx - 260 + 230 * i, -radius - 95]; });

  const nodes = sch.nodes.map(n => {
    const [x, y] = pos[n.id] || SAW_POS[n.id] || [0, 500];
    const empty = n.group === 'build' && !n.n;
    let bg = classColor(n.id, n.group), border = bg, dashes = false, sub = '';
    if (n.group === 'build') sub = n.n ? fmt(n.n) : 'no instances';
    if (n.group === 'bridge') sub = `${fmt(n.n)} in the TDB rows\n${fmt(n.n_sawgraph)} in SAWGraph`;
    if (n.group === 'sawgraph') { sub = n.n_sawgraph ? fmt(n.n_sawgraph) : ''; border = '#aab0b7'; }
    if (n.group === 'external') { bg = '#ffffff'; border = '#8a9097'; dashes = [4, 3]; sub = shortIri(n.id).split(':')[0] + ' vocabulary'; }
    if (n.group === 'pseudo') { bg = '#ffffff'; border = '#8a9097'; dashes = [4, 3]; }
    if (empty) { border = bg; bg = '#ffffff'; dashes = [5, 3]; }
    const text = empty || n.group === 'external' || n.group === 'pseudo' ? '#191919' : textOn(bg);
    return { id: n.id, x, y, label: n.label + (sub ? '\n' + sub : ''), shape: 'box', margin: 9, borderWidth: empty ? 1.6 : 1,
             shapeProperties: { borderDashes: dashes, borderRadius: 7 }, widthConstraint: { maximum: 190 },
             color: { background: bg, border, highlight: { background: bg, border: '#191919' }, hover: { background: bg, border: '#191919' } },
             font: { color: text, size: 16, face: 'system-ui, Segoe UI, sans-serif' }, title: n.short + (n.comment ? '\n' + n.comment : '') };
  });
  const pairCount = {};
  const edges = sch.edges.map((e, i) => {
    const key = e.from + '>' + e.to, both = [e.from, e.to].sort().join('|');
    pairCount[key] = (pairCount[key] || 0) + 1;
    const twin = sch.edges.some((o, j) => j !== i && [o.from, o.to].sort().join('|') === both);
    const style = {
      data: { color: '#1b64be', width: 1.6, dashes: false },
      sawgraph: { color: '#aab0b7', width: 1.2, dashes: false },
      unused: { color: '#8a9097', width: 1.2, dashes: [6, 4] },
      subclass: { color: '#8a9097', width: 1.2, dashes: [2, 4] },
    }[e.kind];
    const label = e.kind === 'subclass' ? 'subClassOf' : e.kind === 'unused' ? e.label + '\n(declared, not used)' : e.label + (e.n != null ? '\n' + fmt(e.n) : '');
    return { id: 'e' + i, from: e.from, to: e.to, label, arrows: { to: { enabled: true, scaleFactor: 0.7 } }, width: style.width, dashes: style.dashes,
             color: { color: style.color, highlight: '#191919', hover: '#191919' },
             font: { size: 13, color: e.kind === 'sawgraph' ? '#7b8794' : '#3d4650', strokeWidth: 5, strokeColor: '#ffffff', face: 'system-ui, Segoe UI, sans-serif' },
             smooth: twin && e.from !== e.to ? { enabled: true, type: 'curvedCW', roundness: 0.2 * pairCount[key] } : false, kind: e.kind };
  });
  return { nodes: new vis.DataSet(nodes), edges: new vis.DataSet(edges) };
}

const BASE_OPTIONS = {
  interaction: { hover: true, tooltipDelay: 250, multiselect: false, navigationButtons: false },
  edges: { selectionWidth: 1.2 },
};
function ensureNetwork() {
  if (X.net) return;
  X.net = new vis.Network($('#canvas'), { nodes: [], edges: [] }, BASE_OPTIONS);
  X.net.on('click', p => { if (p.nodes.length) select(p.nodes[0]); else { X.selected = null; renderDetails(); } });
  X.net.on('doubleClick', async p => {
    if (!p.nodes.length) return;
    try {
      if (X.mode === 'ontology') { const n = X.schema.nodes.find(n => n.id === p.nodes[0]); if (n && n.iri) await showInstances(n.iri); }
      else await expand(p.nodes[0]);
    } catch (err) { showError(err); }
  });
  $('#mode-ontology').onclick = () => setMode('ontology');
  $('#mode-data').onclick = () => setMode('data');
  $('#btn-fit').onclick = fit;
  $('#btn-clear').onclick = () => { X.data.nodes.clear(); X.data.edges.clear(); X.selected = null; renderDetails(); updateStage(); };
  $('#btn-remove').onclick = () => {
    if (X.mode !== 'data' || !X.selected) return;
    X.data.edges.remove(X.data.edges.get({ filter: e => e.from === X.selected || e.to === X.selected }).map(e => e.id));
    X.data.nodes.remove(X.selected);
    X.selected = null; renderDetails(); updateStage();
  };
}
function setMode(mode) {
  ensureNetwork();
  const changed = X.shown !== X.gid + mode;
  X.mode = mode;
  $('#mode-ontology').classList.toggle('on', mode === 'ontology');
  $('#mode-data').classList.toggle('on', mode === 'data');
  if (changed) {
    X.shown = X.gid + mode;
    X.selected = null;
    if (mode === 'ontology') {
      X.net.setOptions({ physics: false, nodes: { shape: 'box' } });
      X.net.setData(X.onto);
      setTimeout(fit, 30);
    } else {
      X.net.setOptions({ physics: { enabled: true, solver: 'barnesHut', stabilization: { iterations: 120 },
        barnesHut: { gravitationalConstant: -9000, centralGravity: 0.22, springLength: 165, springConstant: 0.035, damping: 0.55, avoidOverlap: 0.5 } } });
      X.net.setData(X.data);
    }
    renderDetails();
  }
  updateStage();
}
function fit() { if (X.net) X.net.fit({ animation: false }); }
function focus(id) { if (X.net) X.net.selectNodes([id]); }
function updateStage() {
  const data = X.mode === 'data';
  $('#stage-hint').textContent = data
    ? 'Click a node for its values and links. Double-click it to expand it.'
    : 'How this graph is built: its classes on the left, SAWGraph on the right. Numbers count instances and links. Double-click a class for instances.';
  $('#btn-clear').hidden = !data; $('#btn-remove').hidden = !data;
  const empty = data && X.data.nodes.length === 0;
  $('#canvas-empty').hidden = !empty;
  if (empty) $('#canvas-empty').innerHTML = '<div><b>The data view is empty.</b></div><div>Choose a starting point on the left, search for a node, or pick a class.</div>';
  renderLegend();
}
function renderLegend() {
  let rows = [];
  if (X.mode === 'ontology') {
    rows = [`<div><i class="sw box" style="background:${SLOTS[0]}"></i>Class of this build with instances, one colour each</div>`,
            `<div><i class="sw box hollow"></i>Declared class with no instances</div>`,
            `<div><i class="sw box" style="background:${ORANGE}"></i>Substance, the node type both sources share</div>`,
            `<div><i class="sw box" style="background:${GREY}"></i>SAWGraph class, the same in every graph</div>`,
            `<div>solid arrow: link used by the data, with its count</div>`, `<div>dashed arrow: declared, not used</div>`];
  } else {
    const seen = new Map();
    for (const n of X.data.nodes.get()) {
      const key = n.d.group === 'sawgraph' ? 'saw' : n.d.cls;
      if (!seen.has(key)) seen.set(key, n.d.group === 'sawgraph' ? [GREY, 'SAWGraph data (class is in the label)'] : [classColor(n.d.cls, n.d.group), n.d.clsLabel + (n.d.group === 'bridge' ? ' (shared by both sources)' : '')]);
    }
    rows = Array.from(seen.values()).map(([c, t]) => `<div><i class="sw" style="background:${c}"></i>${esc(t)}</div>`);
  }
  $('#legend').innerHTML = rows.join('');
}

/* the data view */
function nodeLabel(d) {
  const cut = (s, n) => (s.length > n ? s.slice(0, n - 1) + '…' : s);
  if (d.named) return cut(d.label, 36);
  const tail = d.label.length > 14 ? '…' + d.label.slice(-12) : d.label;
  return d.group === 'schema' ? cut(d.short, 30) : d.clsLabel + '\n' + tail;
}
function addNode(d, near) {
  if (X.data.nodes.get(d.id)) return;
  const bg = classColor(d.cls, d.group), isTerm = d.group === 'schema';
  const node = { id: d.id, d, label: nodeLabel(d), shape: isTerm ? 'box' : 'circle', borderWidth: 1.2, margin: isTerm ? 8 : 6,
                 widthConstraint: isTerm ? { maximum: 180 } : { minimum: 66, maximum: 96 },
                 color: { background: bg, border: d.group === 'sawgraph' || isTerm ? '#9aa0a6' : bg, highlight: { background: bg, border: '#191919' }, hover: { background: bg, border: '#191919' } },
                 font: { color: textOn(bg), size: 12, face: 'system-ui, Segoe UI, sans-serif' }, title: d.clsLabel + '\n' + d.short };
  if (near && X.net) {
    const p = X.net.getPositions([near])[near];
    if (p) { node.x = p.x + (Math.random() - 0.5) * 240; node.y = p.y + (Math.random() - 0.5) * 240; }
  }
  X.data.nodes.add(node);
  updateStage();
}
function addEdge(from, to, group) {
  const id = from + ' ' + group.p + ' ' + to;
  if (X.data.edges.get(id)) return;
  X.data.edges.add({ id, from, to, label: local(group.p), arrows: { to: { enabled: true, scaleFactor: 0.6 } },
    color: { color: '#8a9097', highlight: '#191919', hover: '#191919' }, width: 1.1,
    font: { size: 10, color: '#4a535c', strokeWidth: 4, strokeColor: '#ffffff', face: 'system-ui, Segoe UI, sans-serif' } });
}
async function details(iri) {
  if (!X.details[iri]) X.details[iri] = await api('node', { g: X.gid, iri });
  return X.details[iri];
}
async function addByIri(iri) {
  const d = (await details(iri)).node;
  addNode(d);
  return d;
}
async function expand(iri) {
  const det = await details(iri);
  addNode(det.node);
  for (const g of det.out) for (const item of g.items) { addNode(item, iri); addEdge(iri, item.id, g); }
  for (const g of det.in) for (const item of g.items) { addNode(item, iri); addEdge(item.id, iri, g); }
  if (X.selected === iri) renderDetails();
}
function select(id) {
  X.selected = id;
  if (X.net) X.net.selectNodes([id]);
  renderDetails();
}

function linkGroup(g, dir, det) {
  const more = g.n > g.items.length;
  return `<div class="grp"><div class="grp-head"><span class="p" title="${esc(g.p)}">${dir === 'out' ? '→' : '←'} ${esc(g.short)}</span>
      <span class="n">${fmt(g.n)}</span>
      <button class="small ghost" data-add="${esc(g.p)}" data-dir="${dir}">Show ${g.items.length}</button>
      ${more ? `<button class="small ghost" data-more="${esc(g.p)}" data-dir="${dir}">Next 12</button>` : ''}</div>
    <ul>${g.items.map(i => `<li data-goto="${esc(i.id)}" data-p="${esc(g.p)}" data-dir="${dir}" title="${esc(i.short)}">
      <i class="sw" style="background:${classColor(i.cls, i.group)}"></i><span class="t">${esc(i.named ? i.label : i.short)}</span><small>${esc(i.clsLabel)}</small></li>`).join('')}</ul></div>`;
}
const SOURCE_NAME = { tdb: 'TDB rows of this build', ontology: 'ontology of this build', contaminoso: 'ContaminOSO', sawgraph: 'SAWGraph' };
async function renderDetails() {
  const box = $('#details');
  if (!X.selected) {
    box.innerHTML = X.mode === 'ontology'
      ? `<h2>How to read this view</h2><p class="muted">Each box is a class. A blue arrow is a link that the TDB rows of this build really use, with the number of links.
          A dashed arrow is a property the ontology declares and the data never uses. Grey boxes and arrows are the SAWGraph part, which is the same in every graph.
          The orange box is the substance class, where the TDB rows and the SAWGraph observations meet.</p>
         <p class="muted">Click a class for its properties. Double-click it to see some of its instances in the data view.</p>`
      : `<h2>Data view</h2><p class="muted">Each circle is one node of the graph. Colour shows its class. Click a node to read its values and links here, and double-click it to bring its neighbours into the view.</p>`;
    return;
  }
  if (X.mode === 'ontology') return renderClassDetails(X.selected);
  const id = X.selected;
  box.innerHTML = '<p class="loading">Reading…</p>';
  let det;
  try { det = await details(id); } catch (err) { box.innerHTML = `<div class="err">${esc(err.message)}</div>`; return; }
  if (X.selected !== id) return;
  const d = det.node;
  box.innerHTML = `
    <h2><i class="sw" style="background:${classColor(d.cls, d.group)}"></i><span>${esc(d.label)}</span></h2>
    <div class="iri">${esc(d.id)}</div>
    <div class="chips"><span class="tag truth">${esc(d.clsLabel)}</span>${det.sources.map(s => `<span class="tag">in: ${SOURCE_NAME[s]}</span>`).join('')}</div>
    ${det.types.length ? `<h3>Types</h3><div class="chips">${det.types.map(t => `<span class="tag mono" title="${esc(t.id)}">${esc(t.short)}</span>`).join('')}</div>` : ''}
    ${det.literals.length ? `<h3>Values</h3><table class="kv">${det.literals.map(l => `<tr><th class="mono" title="${esc(l.p)}">${esc(l.short)}</th>
        <td>${l.values.map(v => `${esc(v.v)} <span class="dt">${esc(v.dt && v.dt !== 'xsd:string' ? v.dt : '')}${l.values.length > 1 ? ' · ' + SOURCE_NAME[v.src] : ''}</span>`).join('<br>')}</td></tr>`).join('')}</table>` : ''}
    <h3>Links out</h3>${det.out.length ? det.out.map(g => linkGroup(g, 'out', det)).join('') : '<p class="muted">None.</p>'}
    <h3>Links in</h3>${det.in.length ? det.in.map(g => linkGroup(g, 'in', det)).join('') : '<p class="muted">None.</p>'}
    <p><button class="ghost" data-expand="1">Expand this node in the view</button></p>`;
  box.onclick = async e => {
    const t = e.target.closest('[data-goto],[data-add],[data-more],[data-expand]');
    if (!t) return;
    try {
      const group = (p, dir) => det[dir].find(g => g.p === p);
      if (t.dataset.expand) await expand(id);
      else if (t.dataset.goto) {
        const g = group(t.dataset.p, t.dataset.dir), item = g.items.find(i => i.id === t.dataset.goto);
        addNode(item, id);
        t.dataset.dir === 'out' ? addEdge(id, item.id, g) : addEdge(item.id, id, g);
        select(item.id);
      } else if (t.dataset.add) {
        const g = group(t.dataset.add, t.dataset.dir);
        for (const item of g.items) { addNode(item, id); t.dataset.dir === 'out' ? addEdge(id, item.id, g) : addEdge(item.id, id, g); }
      } else if (t.dataset.more) {
        const g = group(t.dataset.more, t.dataset.dir);
        const { items } = await api('expand', { g: X.gid, iri: id, p: g.p, dir: t.dataset.dir, offset: g.items.length, limit: 12 });
        for (const item of items) { g.items.push(item); addNode(item, id); t.dataset.dir === 'out' ? addEdge(id, item.id, g) : addEdge(item.id, id, g); }
        renderDetails();
      }
    } catch (err) { showError(err); }
  };
}
function renderClassDetails(id) {
  const n = X.schema.nodes.find(n => n.id === id), box = $('#details');
  if (!n) { box.innerHTML = ''; return; }
  const out = X.schema.edges.filter(e => e.from === id), inc = X.schema.edges.filter(e => e.to === id);
  const name = cid => (X.schema.nodes.find(n => n.id === cid) || {}).label || cid;
  const what = { build: 'Class of this build', bridge: 'Class shared by SAWGraph and the TDB rows', sawgraph: 'SAWGraph class', external: 'Class of another vocabulary', pseudo: 'Nodes with no class' }[n.group];
  const count = n.group === 'bridge' ? `${fmt(n.n)} substance nodes in the TDB rows of this build, ${fmt(n.n_sawgraph)} in SAWGraph`
    : n.group === 'sawgraph' ? (n.n_sawgraph ? fmt(n.n_sawgraph) + ' instances in SAWGraph' : 'These nodes carry no class in SAWGraph')
    : n.group === 'build' ? (n.n ? fmt(n.n) + ' instances' : 'Declared in the ontology, with no instances in the data') : '';
  const edgeRow = (e, dir) => `<tr><th class="mono">${dir === 'out' ? '→' : '←'} ${esc(e.short)}</th><td>${esc(name(dir === 'out' ? e.to : e.from))}</td>
    <td class="num">${e.kind === 'unused' ? '<span class="dt">not used</span>' : e.n != null ? fmt(e.n) : ''}</td></tr>`;
  box.innerHTML = `
    <h2><i class="sw box" style="background:${classColor(n.id, n.group)}"></i><span>${esc(n.label)}</span></h2>
    <div class="iri">${esc(n.iri || '')}</div>
    <div class="chips"><span class="tag truth">${what}</span>${n.declared ? '<span class="tag">declared in this ontology</span>' : ''}</div>
    <p>${count}</p>${n.comment ? `<p class="muted">${esc(n.comment)}</p>` : ''}
    ${n.attrs.length ? `<h3>Values on its instances</h3><table class="kv"><tr><th>Property</th><th>Datatype</th><th style="text-align:right">Uses</th></tr>${n.attrs.map(a =>
      `<tr><td class="mono" title="${esc(a.p)}">${esc(a.short)}</td><td class="dt">${esc(a.dt || '')}</td><td class="num">${a.n ? fmt(a.n) : '<span class="dt">not used</span>'}</td></tr>`).join('')}</table>` : ''}
    ${out.length || inc.length ? `<h3>Links</h3><table class="kv">${out.map(e => edgeRow(e, 'out')).join('')}${inc.map(e => edgeRow(e, 'in')).join('')}</table>` : ''}
    ${n.iri && (n.n || n.n_sawgraph) ? `<p><button class="ghost" id="show-inst">Show instances in the data view</button></p>` : ''}`;
  const b = $('#show-inst'); if (b) b.onclick = () => showInstances(n.iri).catch(showError);
}

/* ---------------------------------------------------------------- step 3: run SPARQL */
const Q = { gid: null, vs: '', q: null, questions: {}, goldOpen: false };
const NUMERIC = /#(integer|decimal|double|float|int|long|short|nonNegativeInteger|positiveInteger)$/;
const ANSWERER = { 'gemma-4-31b': 'Gemma 4 31B', 'qwen3.5-27b': 'Qwen3.5-27B' };

async function loadQuestions(gid) {
  if (!Q.questions[gid]) Q.questions[gid] = (await api('questions', { g: gid })).questions;
  return Q.questions[gid];
}
function mark(q) {
  if (q.source === 'SAWGraph') return `<span class="status none"><i>=</i>same on all graphs</span>`;
  const s = q.score || {};
  const secondRunCounts = q.second_run && q.second_run.counts && q.second_run.status === 'ok';   // the comparison uses the second run then
  if (q.recorded.status === 'timeout' && !secondRunCounts) return `<span class="status zero"><i>✕</i>timed out</span>`;
  if (s.exact) return `<span class="status exact"><i>✓</i>exact</span>`;
  if (s.f1 > 0) return `<span class="status partial"><i>≈</i>F1 ${s.f1.toFixed(2)}</span>`;
  if (q.label === 'not expressible') return `<span class="status zero"><i>✕</i>not expressible</span>`;
  return `<span class="status zero"><i>✕</i>no gold row</span>`;
}
async function enterQuery(gid, params) {
  Q.gid = gid; Q.vs = params.get('vs') || ''; Q.q = params.get('q') || 'B1';
  if (Q.vs === gid || !S.byId[Q.vs]) Q.vs = '';
  const qs = await loadQuestions(gid);
  if (Q.vs) await loadQuestions(Q.vs);
  const g = S.byId[gid];
  $('#query-side').innerHTML = `<h2>Questions</h2><p class="sub">The marks show how the stored gold query did on ${esc(g.title)} in the evaluation.</p>
    <ul class="qlist">
      <li data-q="own" class="${Q.q === 'own' ? 'on' : ''}"><span class="num">✎</span><span class="txt">Your own query</span><span class="sub2">any SPARQL SELECT, ASK or CONSTRUCT</span></li>
      ${qs.map(q => `<li data-q="${q.q}" class="${Q.q === q.q ? 'on' : ''}"><span class="num">${q.n}</span><span class="txt">${esc(q.text)}</span>
        <span class="sub2"><span class="tag">${SOURCE_TEXT[q.source]}</span>${mark(q)}</span></li>`).join('')}</ul>`;
  $('#query-side').onclick = e => {
    const li = e.target.closest('[data-q]');
    if (li) location.hash = href('query', Q.gid, Object.assign({ q: li.dataset.q }, Q.vs ? { vs: Q.vs } : {}));
  };
  const options = sel => S.data.graphs.map(x => `<option value="${esc(x.id)}" ${x.id === sel ? 'selected' : ''}>${esc(x.title)}</option>`).join('');
  $('#q-graph').innerHTML = options(gid);
  $('#q-vs').innerHTML = `<option value="">no second graph</option>` + S.data.graphs.filter(x => x.id !== gid).map(x => `<option value="${esc(x.id)}" ${x.id === Q.vs ? 'selected' : ''}>${esc(x.title)}</option>`).join('');
  $('#q-graph').onchange = e => { location.hash = href('query', e.target.value, Object.assign({ q: Q.q }, Q.vs && Q.vs !== e.target.value ? { vs: Q.vs } : {})); };
  $('#q-vs').onchange = e => { location.hash = href('query', Q.gid, Object.assign({ q: Q.q }, e.target.value ? { vs: e.target.value } : {})); };
  const question = qs.find(q => q.q === Q.q);
  $('#q-title').innerHTML = question
    ? `<div class="meta">Question ${question.n} · ${SOURCE_TEXT[question.source]}</div><h1>${esc(question.text)}</h1>`
    : `<div class="meta">Your own query</div><h1>Write any query on the chosen graph</h1>`;
  $('#q-gold').hidden = !question;
  $('#q-gold').onclick = () => { Q.goldOpen = !Q.goldOpen; renderGold(); };
  const panes = $('#panes');
  panes.classList.toggle('two', !!Q.vs);
  panes.innerHTML = '';
  for (const id of [gid, Q.vs].filter(Boolean)) panes.appendChild(pane(id, Q.questions[id].find(q => q.q === Q.q)));
  renderGold();
}
async function renderGold() {
  const box = $('#gold');
  $('#q-gold').textContent = Q.goldOpen ? 'Hide the gold answer' : 'Show the gold answer';
  box.hidden = !Q.goldOpen || Q.q === 'own';
  if (box.hidden) return;
  const { result, proposed } = await api('gold', { q: Q.q });
  box.innerHTML = `<div class="pane"><h2>Gold answer</h2><p class="origin">The answer of the human team's gold query on the human graph${proposed ? ', from the corrected query file' : ''}.
    The evaluation compares the answer columns of a build's result with this.</p>${tableHtml(result.variables, result.rows, 'human')}</div>`;
}

function ownTemplate(gid) {
  return `# The TDB rows of this graph are in the named graph urn:g:tdb:${gid}.
# The query below lists the classes those rows use and how many nodes each has.
PREFIX ext:  <${S.data.ext_ns.replace('%s', gid)}>
PREFIX coso: <http://w3id.org/coso/v1/contaminoso#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?class (COUNT(DISTINCT ?node) AS ?nodes)
WHERE { GRAPH <urn:g:tdb:${gid}> { ?node a ?class } }
GROUP BY ?class
ORDER BY DESC(?nodes)`;
}
function recordLine(q) {
  if (!q) return '';
  const r = q.recorded || {}, s = q.score;
  if (q.source === 'SAWGraph') return `Recorded for the gold query: ran ${r.seconds} s, ${fmt(r.rows)} rows.`;
  const parts = [mark(q)];
  if (q.label !== 'not expressible') parts.push(esc(q.label));
  if (r.status === 'ok') parts.push(`ran ${r.seconds} s, ${fmt(r.rows)} rows`);
  if (r.status === 'timeout') parts.push(`stopped at the ${r.seconds} s limit`);
  if (r.status === 'no_query') parts.push(`no query could be written`);
  if (s && r.status === 'ok') parts.push(`${s.n_both} of ${s.n_gold} gold answers found, ${s.n_returned} returned`);
  if (q.second_run) parts.push(`second run: ${esc(q.second_run.status)} after ${q.second_run.seconds} s${q.second_run.counts ? ' (counted)' : ''}`);
  return `Recorded in the evaluation: ` + parts.join(' · ');
}
function pane(gid, q) {
  const g = S.byId[gid], el = document.createElement('div');
  el.className = 'pane';
  const slow = q && q.recorded && q.recorded.status === 'ok' && q.recorded.seconds > 25;
  const missing = q && q.missing && q.missing.length
    ? `<div class="warn"><b>${q.label === 'not expressible' ? 'Not expressible on this graph.' : 'One property short.'}</b> The ontology of this build has no term for: ${esc(q.missing.join(', '))}.</div>` : '';
  const sources = q ? `<option value="gold">${q.source === 'SAWGraph' || gid === 'human' ? 'Gold query of the human team' : 'Gold query rewritten with this build\'s terms (method B)'}</option>` +
    q.answerers.map(a => `<option value="${a.answerer}|${a.seed}">Written by ${ANSWERER[a.answerer] || a.answerer} from the question and this ontology, seed ${a.seed} (method C)</option>`).join('') : '';
  el.innerHTML = `
    <div class="pane-head"><h2><i class="sw" style="background:${g.kind === 'human' ? SLOTS[0] : ORANGE}"></i>${esc(g.title)}</h2>
      <a href="${href('explore', gid)}">Inspect this graph</a></div>
    <div class="record">${recordLine(q)}</div>
    ${missing}
    ${q ? `<div class="runbar"><label>Query text <select class="src">${sources}</select></label><span class="state src-state"></span></div>
      <p class="origin">${esc(q.origin)}</p>` : ''}
    <textarea class="sparql" spellcheck="false"></textarea>
    <div class="runbar">
      <button class="run">Run on this graph</button><button class="ghost stop" disabled>Stop</button>
      <label>Time limit <select class="limit"><option value="30">30 s</option><option value="120">2 min</option><option value="600">10 min</option><option value="1800">30 min</option></select></label>
      ${q && q.stored ? '<button class="ghost stored">Show the stored result</button>' : ''}
      <span class="state run-state"></span>
    </div>
    ${slow ? `<div class="warn">This query took ${q.recorded.seconds} s in the evaluation. Show the stored result, or raise the time limit and run it.</div>` : ''}
    <div class="result"></div>`;
  const area = $('.sparql', el), result = $('.result', el), state = $('.run-state', el);
  const goldText = q ? (q.query || `# No query for this question on ${g.title}.\n# The gold query could not be written with the terms of this ontology.\n# You can write your own query here.\n`) : ownTemplate(gid);
  area.value = goldText;
  if (q) {
    $('.src', el).onchange = async e => {
      const srcState = $('.src-state', el);
      $('.origin', el).hidden = e.target.value !== 'gold';
      if (e.target.value === 'gold') { area.value = goldText; srcState.textContent = ''; return; }
      const [a, s] = e.target.value.split('|');
      const d = await api('answerer', { g: gid, q: q.q, a, s });
      area.value = d.query || '# The answerer wrote no query in this run.';
      srcState.textContent = d.score ? `Recorded for this run: ${d.status || ''}${d.score.exact ? ', exact' : ', F1 ' + Number(d.score.f1).toFixed(2)}` : '';
    };
  }
  let job = null, timer = null;
  const finish = () => { clearInterval(timer); job = null; $('.run', el).disabled = false; $('.stop', el).disabled = true; };
  $('.run', el).onclick = async () => {
    const id = Math.random().toString(36).slice(2), started = Date.now(), limit = Number($('.limit', el).value);
    job = id; $('.run', el).disabled = true; $('.stop', el).disabled = false; result.innerHTML = '';
    const tick = () => { state.textContent = `running, ${Math.round((Date.now() - started) / 1000)} s`; };
    tick(); timer = setInterval(tick, 500);
    try {
      const d = await post('query', { g: gid, id, query: area.value, timeout_s: limit });
      state.textContent = '';
      if (d.status === 'ok') {
        result.innerHTML = `<div class="result-head"><b>${fmt(d.rows.length)} ${d.rows.length === 1 ? 'row' : 'rows'}</b><span>${d.seconds} s</span><span>run now on ${esc(g.title)}</span>
          ${d.truncated ? `<span>only the first ${fmt(d.max_rows)} rows are shown</span>` : ''}</div>` + tableHtml(d.variables, d.rows, gid);
      } else if (d.status === 'timeout') {
        result.innerHTML = `<div class="warn">Stopped at the time limit of ${limit} s. Raise the limit${q && q.stored ? ' or show the stored result' : ''}.</div>`;
      } else if (d.status === 'cancelled') {
        result.innerHTML = `<div class="warn">Stopped after ${d.seconds} s.</div>`;
      } else result.innerHTML = `<div class="err">${esc(d.error || 'The query failed.')}</div>`;
    } catch (err) { state.textContent = ''; result.innerHTML = `<div class="err">${esc(err.message)}</div>`; }
    finish();
  };
  $('.stop', el).onclick = () => { if (job) post('cancel', { id: job }); };
  const stored = $('.stored', el);
  if (stored) stored.onclick = async () => {
    const { result: r } = await api('stored', { g: gid, q: q.q });
    result.innerHTML = `<div class="result-head"><b>${fmt(r.rows.length)} ${r.rows.length === 1 ? 'row' : 'rows'}</b><span>stored result of the evaluation run${q.recorded.seconds != null ? ' (' + q.recorded.seconds + ' s)' : ''}</span></div>` + tableHtml(r.variables, r.rows, gid);
  };
  result.onclick = e => {
    const a = e.target.closest('a[data-iri]');
    if (a) location.hash = href('explore', gid, { view: 'data', node: a.dataset.iri, expand: 1 });
  };
  return el;
}
function cellHtml(c, gid) {
  if (c == null || c === '') return '<td></td>';
  if (typeof c === 'string') c = /^(https?|urn):/.test(c) ? { t: 'iri', v: c } : { t: 'lit', v: c, dt: /^-?\d+(\.\d+)?$/.test(c) ? '#decimal' : null };
  if (c.t === 'iri') return `<td><a data-iri="${esc(c.v)}" title="${esc(c.v)} (open in the data view)">${esc(shortIri(c.v, gid))}</a></td>`;
  if (c.t === 'bnode') return `<td class="mono">_:${esc(c.v)}</td>`;
  return `<td class="${c.dt && NUMERIC.test(c.dt) ? 'num' : ''}">${esc(c.v)}${c.lang ? ` <span class="dt">@${esc(c.lang)}</span>` : ''}</td>`;
}
function tableHtml(variables, rows, gid) {
  if (!rows.length) return `<div class="table-wrap"><table class="res"><tr>${variables.map(v => `<th>${esc(v)}</th>`).join('')}</tr><tr><td colspan="${variables.length || 1}" class="muted">No rows.</td></tr></table></div>`;
  return `<div class="table-wrap"><table class="res"><tr><th class="rn">#</th>${variables.map(v => `<th>${esc(v)}</th>`).join('')}</tr>
    ${rows.map((r, i) => `<tr><td class="rn">${i + 1}</td>${r.map(c => cellHtml(c, gid)).join('')}</tr>`).join('')}</table></div>`;
}

window.app = { S, X, Q, expand, select, setMode, addByIri, fit, pick, showInstances };
route().catch(showError);
