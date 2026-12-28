/* SNAP retailer map, December 2026 site design.
 *
 * One row per store carrying a 21-bit snapshot mask, so the year slider and
 * every filter run client-side over typed arrays. No server.
 *
 * Any two dots can be neighbors, so the map colors at most three things at once
 * (series colors 1 to 3) and leaves the rest in the context gray.
 */
const framed = (() => { try { return window.self !== window.top; } catch (e) { return true; } })();
if (framed) document.documentElement.classList.add('embed');

// CARTO began enforcing API keys on basemaps.cartocdn.com in Aug 2026; keyless
// tiles come back with an "API KEY REQUIRED" watermark burned into the pixels.
// The key lives in the gitignored .env, never here: serve.py injects it into
// index.html and build_standalone.py writes it into the bundle. See web/README.
// Empty is a working state — a watermarked map beats a broken one.
const CARTO_KEY = window.CARTO_KEY || '';

const TILES = 'light_all';
const SLOTS = [[11, 92, 171], [230, 159, 0], [0, 0, 0]];   // --d4-s1 to --d4-s3
const SLOT_TEXT = ['var(--d4-s1-text)', 'var(--d4-s2-text)', 'var(--d4-s3-text)'];
const OTHER = [138, 147, 157];                              // --d4-context
const GROUND = [185, 191, 198];                             // lighter gray under the picked stores
const OTHER_TEXT = 'var(--d4-text-muted)';

const fmtNum = (n) => n.toLocaleString('en-US');

const state = {
  yearIndex: 0,         // set to the newest snapshot once meta loads
  colorMode: 'ownership',
  highlight: [null, null, null], // format index per color slot
  formatOn: null,      // Uint8Array
  brandOn: null,       // Uint8Array, index 0 unused
  unbranded: [0, 1, 1], // by ownership id: [chain(unused), independent, unknown]
  slots: [null, null, null], // each: {type:'group'|'brand', id} or null
  onlySlots: false,
  dotSize: 0.6,   // smallest on the scale; matches index.html
  region: 'conus',
  userMoved: false,
  view: null,
  visible: 0,
};

/** Which color slot (0-2) this store occupies, or -1. First match wins. */
function slotOf(i) {
  const y = state.yearIndex;
  for (let s = 0; s < 3; s++) {
    const ref = state.slots[s];
    if (!ref) continue;
    if (ref.type === 'brand') {
      if (brandId[i] === ref.id) return s;
    } else if (groupId[i] === ref.id && y >= groupFrom[i] && y <= groupUntil[i]) {
      return s;
    }
  }
  return -1;
}

let meta, N, position, formatId, ownershipId, brandId, yearMask, filterValue, colors, deckgl;
let groupId, groupFrom, groupUntil;

// ---------------------------------------------------------------- load

/** Inflate the gzip+base64 payload the standalone build embeds. */
async function inflate(b64) {
  if (typeof DecompressionStream === 'undefined') {
    throw new Error('This browser has no DecompressionStream; run the served version instead.');
  }
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream).arrayBuffer();
}

/** Embedded payload when running as a single file, fetched otherwise. */
async function loadPayload() {
  if (window.__SNAP__) {
    return [window.__SNAP__.meta, await inflate(window.__SNAP__.points)];
  }
  return Promise.all([
    fetch('data/meta.json').then((r) => r.json()),
    fetch('data/points.bin').then((r) => r.arrayBuffer()),
  ]);
}

async function load() {
  const [m, buf] = await loadPayload();
  meta = m;
  N = meta.count;

  // Section order guarantees alignment for any N: 10N is always even (Uint16)
  // and 12N always divisible by 4 (Uint32).
  position = new Float32Array(buf, 0, N * 2);
  formatId = new Uint8Array(buf, N * 8, N);
  ownershipId = new Uint8Array(buf, N * 9, N);
  brandId = new Uint16Array(buf, N * 10, N);
  yearMask = new Uint32Array(buf, N * 12, N);
  // Group membership is year-bounded: Harris Teeter is Kroger only from 2014,
  // and Kroger's convenience banners only through 2017.
  groupId = new Uint8Array(buf, N * 16, N);
  groupFrom = new Uint8Array(buf, N * 17, N);
  groupUntil = new Uint8Array(buf, N * 18, N);

  filterValue = new Float32Array(N);
  colors = new Uint8Array(N * 3);

  // The slider's range and starting point come from the payload, so adding a
  // snapshot never needs an HTML edit. It opens on the newest one.
  state.yearIndex = meta.years.length - 1;
  const slider = document.getElementById('year');
  slider.max = String(meta.years.length - 1);
  slider.value = String(state.yearIndex);
  document.querySelector('[data-live="label"]').textContent = meta.live.label;
  document.querySelector('[data-live="only"]').textContent = fmtNum(meta.live.only_in_live);
  document.getElementById('through').textContent = `Data through ${meta.live.label}.`;

  state.formatOn = new Uint8Array(meta.formats.length).fill(1);
  state.brandOn = new Uint8Array(meta.brands.length + 1).fill(1);
  document.getElementById('brandSearch').placeholder =
    `Search ${meta.brands.length} retailers…`;
  document.getElementById('nShort').textContent = fmtNum(meta.excluded_shortlived_count);
  document.getElementById('pctShort').textContent = `${meta.excluded_shortlived_pct}%`;

  selfCheck();
  buildFormatList();
  renderBrandList();
  wireBrandList();
  buildSlotPickers();
  wireControls();
  readAddress();
  initDeck();
  refresh(true);
  if (!framed) buildTable();
  document.getElementById('loading').remove();
}

/** Verify the decoded binary reproduces the counts the exporter asserted. */
function selfCheck() {
  for (const [year, expected] of Object.entries(meta.per_year_totals)) {
    const bit = 1 << (Number(year) - meta.years[0]);
    let n = 0;
    for (let i = 0; i < N; i++) if (yearMask[i] & bit) n++;
    if (n !== expected) {
      console.error(`Year ${year}: decoded ${n} but meta says ${expected}`);
      return;
    }
  }
  console.info(`Self-check OK — all ${meta.years.length} years match meta.per_year_totals.`);
}

// ---------------------------------------------------------------- filtering

/** Color slot of each format, or -1 when it stays gray. */
function formatSlots() {
  const slot = new Int8Array(meta.formats.length).fill(-1);
  if (state.colorMode === 'format') {
    state.highlight.forEach((fi, k) => { if (fi !== null) slot[fi] = k; });
  }
  return slot;
}

/** 0 hides a store, 1 draws it, 2 draws it on top (the ones picked for a color). */
function recompute() {
  const bit = 1 << state.yearIndex;
  const { formatOn, brandOn, unbranded } = state;
  let visible = 0;
  const fmtSlot = formatSlots();
  const byFormat = state.colorMode === 'format', byGroup = state.colorMode === 'group';
  for (let i = 0; i < N; i++) {
    let v = 0;
    if ((yearMask[i] & bit) !== 0 && formatOn[formatId[i]]) {
      const b = brandId[i];
      v = b === 0 ? unbranded[ownershipId[i]] : brandOn[b];
      if (v && byFormat && fmtSlot[formatId[i]] >= 0) v = 2;
      if (v && byGroup) v = slotOf(i) >= 0 ? 2 : state.onlySlots ? 0 : 1;
    }
    filterValue[i] = v;
    if (v) visible++;
  }
  state.visible = visible;
}

function recolor() {
  const other = state.colorMode === 'ownership' ? OTHER : GROUND;
  const fmtSlot = formatSlots();
  for (let i = 0; i < N; i++) {
    let c;
    if (state.colorMode === 'ownership') {
      const o = ownershipId[i];
      c = o === 0 ? SLOTS[0] : o === 1 ? SLOTS[1] : other;
    } else if (state.colorMode === 'format') {
      const s = fmtSlot[formatId[i]];
      c = s >= 0 ? SLOTS[s] : other;
    } else if (state.colorMode === 'group') {
      const s = slotOf(i);
      c = s >= 0 ? SLOTS[s] : other;
    } else {
      c = SLOTS[0];
    }
    colors[i * 3] = c[0];
    colors[i * 3 + 1] = c[1];
    colors[i * 3 + 2] = c[2];
  }
}

// ---------------------------------------------------------------- deck

// Alaska, Hawaii and the territories are all in the data and on the basemap —
// they just sit outside a lower-48 viewport, so they need a way to be reached.
// Stored as bounds, not a fixed center and zoom: the map sits between two
// panels, so its aspect ratio depends on the window and a hardcoded zoom either
// clips the coasts or strands the country in empty ocean.
const REGIONS = {
  conus: [[-124.8, 24.4], [-66.9, 49.4]],
  ak: [[-172.5, 51.0], [-129.5, 71.5]],
  hi: [[-160.3, 18.8], [-154.7, 22.3]],
  vi: [[-65.15, 17.6], [-64.5, 18.5]],
  pac: [[144.55, 13.2], [145.05, 13.7]],
};

function viewFor(key) {
  const el = document.getElementById('map');
  const width = Math.max(el.clientWidth || 800, 120);
  const height = Math.max(el.clientHeight || 600, 120);
  const padding = Math.max(12, Math.min(40, Math.min(width, height) * 0.05));
  const { longitude, latitude, zoom } =
    new deck.WebMercatorViewport({ width, height }).fitBounds(REGIONS[key], { padding });
  return { longitude, latitude, zoom, minZoom: 1, maxZoom: 16 };
}

const MIN_ZOOM = 1;
const MAX_ZOOM = 16;

/** Move the camera, keeping whatever the reader has not changed. */
function setView(patch, moved = true) {
  state.view = { ...state.view, ...patch };
  state.userMoved = moved;
  // A new object each time, or deck.gl ignores a repeat of the same view.
  deckgl.setProps({ initialViewState: { ...state.view, minZoom: MIN_ZOOM, maxZoom: MAX_ZOOM } });
}

function zoomBy(delta) {
  const zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, (state.view.zoom || 3) + delta));
  setView({ zoom });
}

/** Frame whatever is currently on screen — the payoff of filtering hard. */
function fitToSelection() {
  let minX = 181, minY = 91, maxX = -181, maxY = -91, n = 0;
  for (let i = 0; i < N; i++) {
    if (!filterValue[i]) continue;
    const x = position[i * 2], y = position[i * 2 + 1];
    if (x < minX) minX = x;
    if (x > maxX) maxX = x;
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;
    n++;
  }
  if (!n) return;
  // fitBounds cannot solve a zero-area box, which one store or a single town is.
  if (maxX - minX < 0.05) { minX -= 0.025; maxX += 0.025; }
  if (maxY - minY < 0.05) { minY -= 0.025; maxY += 0.025; }
  const el = document.getElementById('map');
  const width = Math.max(el.clientWidth, 120);
  const height = Math.max(el.clientHeight, 120);
  const { longitude, latitude, zoom } = new deck.WebMercatorViewport({ width, height })
    .fitBounds([[minX, minY], [maxX, maxY]], { padding: 40 });
  setView({ longitude, latitude, zoom: Math.min(zoom, MAX_ZOOM), bearing: 0, pitch: 0 });
}

function resetView() {
  // Also clears any rotation or tilt picked up from a right-drag.
  state.view = { ...viewFor(state.region), bearing: 0, pitch: 0 };
  setView({}, false);
}

function initDeck() {
  state.view = viewFor(state.region);
  deckgl = new deck.Deck({
    parent: document.getElementById('map'),
    initialViewState: state.view,
    controller: true,
    layers: [],
    onHover: showTooltip,
    onClick: showTooltip,   // a tap on a touch screen
    pickingRadius: 6,
    // Once the user pans or zooms, stop refitting on resize — their view wins.
    onViewStateChange: ({ viewState, interactionState }) => {
      state.view = viewState;
      if (interactionState && (interactionState.isDragging || interactionState.isZooming)) {
        state.userMoved = true;
      }
    },
  });

  const box = document.getElementById('map');
  let t = null;
  const refit = () => {
    // Size first, and unconditionally. deck.gl only tracks the window, but this
    // box changes size without the window doing anything: the legend strip is
    // empty on first paint and grows once renderLegend runs, and the container
    // queries re-lay the shell out at a fixed iframe size. Both left the canvas
    // short of its parent with a band of panel colour under the map.
    deckgl.setProps({ width: box.clientWidth, height: box.clientHeight });
    clearTimeout(t);
    t = setTimeout(() => {
      // The view is only re-fitted while the reader has not taken over.
      if (state.userMoved) return;
      state.view = { ...viewFor(state.region), bearing: 0, pitch: 0 };
      deckgl.setProps({ initialViewState: state.view });
    }, 150);
  };
  addEventListener('resize', refit);
  if (window.ResizeObserver) new ResizeObserver(refit).observe(box);
  refit();
}

function goTo(key) {
  state.region = key;
  setView({ ...viewFor(key), bearing: 0, pitch: 0 }, false);
}

function basemapLayer() {
  const style = TILES;
  const hi = devicePixelRatio > 1 ? '@2x' : '';
  const key = CARTO_KEY ? `?key=${encodeURIComponent(CARTO_KEY)}` : '';
  if (!CARTO_KEY && !basemapLayer.warned) {
    basemapLayer.warned = true;
    console.warn('No CARTO_KEY set — basemap tiles will carry an "API KEY REQUIRED" watermark. Free key: https://carto.com/basemaps/apikey/');
  }
  return new deck.TileLayer({
    id: `base-${style}`,
    data: `https://basemaps.cartocdn.com/rastertiles/${style}/{z}/{x}/{y}${hi}.png${key}`,
    minZoom: 0,
    maxZoom: 19,
    tileSize: 256,
    renderSubLayers: (props) => {
      // deck.gl v9 renamed tile.bbox -> tile.boundingBox ([[w,s],[e,n]]);
      // accept either so a minor version bump doesn't blank the basemap.
      const t = props.tile;
      const bounds = t.boundingBox
        ? [t.boundingBox[0][0], t.boundingBox[0][1], t.boundingBox[1][0], t.boundingBox[1][1]]
        : [t.bbox.west, t.bbox.south, t.bbox.east, t.bbox.north];
      return new deck.BitmapLayer(props, { data: null, image: props.data, bounds });
    },
  });
}

let dataVersion = 0;
function pointLayer(id, value) {
  // A fresh data object each refresh so deck re-uploads the mutated buffers.
  return new deck.ScatterplotLayer({
    id,
    data: {
      length: N,
      attributes: {
        getPosition: { value: position, size: 2 },
        getFillColor: { value: colors, size: 3, normalized: true },
        getFilterValue: { value: filterValue, size: 1 },
      },
    },
    dataComparator: () => false,
    _dataDiff: () => [{ startRow: 0, endRow: N }],
    radiusUnits: 'meters',
    getRadius: 110,
    radiusScale: state.dotSize,
    radiusMinPixels: 1.5 * state.dotSize,
    // Capped low, dots stayed pinpricks however far you zoomed in.
    radiusMaxPixels: 44,
    opacity: 0.85,
    pickable: true,
    extensions: [new deck.DataFilterExtension({ filterSize: 1 })],
    filterRange: [value - 0.5, value + 0.5],
    updateTriggers: { getFillColor: dataVersion, getFilterValue: dataVersion },
  });
}

function refresh(recolorToo) {
  recompute();
  if (recolorToo) recolor();
  dataVersion++;
  deckgl.setProps({ layers: [basemapLayer(), pointLayer('stores', 1), pointLayer('picked', 2)] });
  renderCount();
  renderPanelCounts();
}

// ---------------------------------------------------------------- tooltip

function showTooltip({ index, x, y }) {
  const el = document.getElementById('tooltip');
  if (index < 0 || filterValue[index] === 0) { el.classList.remove('on'); return; }
  const b = brandId[index];
  el.innerHTML =
    `<b>${b === 0 ? 'Independent / unbranded' : meta.brands[b - 1].name}</b>` +
    `<div>${meta.formats[formatId[index]]}</div>` +
    `<div class="d4-note">Owner: ${meta.ownership[ownershipId[index]]}</div>`;
  const box = document.getElementById('map');
  const w = el.offsetWidth, h = el.offsetHeight;
  const left = x + 14 + w > box.clientWidth ? x - 14 - w : x + 14;
  const top = y + 14 + h > box.clientHeight ? y - 14 - h : y + 14;
  el.style.left = Math.max(0, left) + 'px';
  el.style.top = Math.max(0, top) + 'px';
  el.classList.add('on');
}

// ---------------------------------------------------------------- UI

function renderCount() {
  const year = meta.years[state.yearIndex];
  const total = meta.per_year_totals[year];
  document.getElementById('yearOut').textContent =
    meta.labels ? meta.labels[state.yearIndex] : year;
  document.getElementById('count').innerHTML =
    `Showing <strong>${fmtNum(state.visible)}</strong> of ${fmtNum(total)} stores`;
  document.getElementById('year').setAttribute('aria-valuetext',
    document.getElementById('yearOut').textContent);
  const canvas = document.querySelector('#map canvas');
  if (canvas) {
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label',
      `Map of SNAP stores, ${meta.labels[state.yearIndex]}: ${fmtNum(state.visible)} of ` +
      `${fmtNum(total)} stores shown. ${legendItems().map((i) => i[0]).join(', ')}. ` +
      'Arrow keys move the map; plus and minus zoom.');
  }
}

function legendItems() {
  let items = [];
  if (state.colorMode === 'ownership') {
    items = [['Chain', SLOT_TEXT[0]], ['Independent', SLOT_TEXT[1]], ['Unknown', OTHER_TEXT]];
  } else if (state.colorMode === 'format') {
    items = state.highlight.map((fi, k) => (fi === null ? null : [meta.formats[fi], SLOT_TEXT[k]]))
      .filter(Boolean);
    items.push(['Other formats', OTHER_TEXT]);
  } else if (state.colorMode === 'group') {
    items = state.slots.map((ref, k) => (ref ? [labelOf(ref), SLOT_TEXT[k]] : null)).filter(Boolean);
    if (!state.onlySlots) items.push(['Everything else', OTHER_TEXT]);
  } else items = [['All stores', SLOT_TEXT[0]]];
  return items;
}

function renderLegend() {
  document.getElementById('fmtSlots').hidden = state.colorMode !== 'format';
  document.getElementById('slots').hidden = state.colorMode !== 'group';
  document.getElementById('legend').innerHTML = legendItems()
    .map(([label, c]) => `<li style="color:${c}">${label}</li>`).join('');
  document.querySelectorAll('[data-fslot]').forEach((sel) => {
    const v = state.highlight[+sel.dataset.fslot];
    sel.value = v === null ? '' : String(v);
    sel.classList.toggle('set' + sel.dataset.fslot, v !== null);
  });
  document.querySelectorAll('[data-slot]').forEach((sel) => {
    const ref = state.slots[+sel.dataset.slot];
    sel.value = ref ? `${ref.type}:${ref.id}` : '';
    sel.classList.toggle('set' + sel.dataset.slot, !!ref);
  });
}

function labelOf(ref) {
  return ref.type === 'group' ? meta.groups[ref.id - 1].name : meta.brands[ref.id - 1].name;
}

function buildSlotPickers() {
  const opts =
    '<option value="">None</option>' +
    '<optgroup label="Parent companies">' +
    meta.groups.map((g, i) =>
      `<option value="group:${i + 1}">${g.name} (${fmtNum(g.total)})</option>`).join('') +
    '</optgroup><optgroup label="Individual retailers">' +
    meta.brands.map((b, i) =>
      `<option value="brand:${i + 1}">${b.name} (${fmtNum(b.total)})</option>`).join('') +
    '</optgroup>';

  document.querySelectorAll('#slots select').forEach((sel) => {
    sel.innerHTML = opts;
    sel.addEventListener('change', () => {
      const k = +sel.dataset.slot;
      const v = sel.value;
      state.slots[k] = v ? { type: v.split(':')[0], id: +v.split(':')[1] } : null;
      renderLegend();
      refresh(true);
    });
  });

  document.querySelectorAll('[data-fslot]').forEach((sel) => {
    sel.innerHTML = '<option value="">None</option>' +
      meta.formats.map((f, i) => `<option value="${i}">${f}</option>`).join('');
    sel.addEventListener('change', () => {
      const k = +sel.dataset.fslot, v = sel.value === '' ? null : +sel.value;
      // One color per format: picking it here clears it elsewhere.
      state.highlight = state.highlight.map((h) => (h !== null && h === v ? null : h));
      state.highlight[k] = v;
      renderLegend();
      refresh(true);
    });
  });

  document.getElementById('onlySlots').addEventListener('change', (e) => {
    state.onlySlots = e.target.checked;
    renderLegend();
    refresh(true);
  });
}

function buildFormatList() {
  const box = document.getElementById('formats');
  box.innerHTML = meta.formats.map((f, i) => `
    <label class="item d4-check">
      <input type="checkbox" data-fmt="${i}" checked>
      <span class="nm">${f}</span>
      <span class="n" data-count="format:${i}"></span>
    </label>`).join('');
  box.addEventListener('change', (e) => {
    const i = e.target.dataset.fmt;
    if (i === undefined) return;
    state.formatOn[i] = e.target.checked ? 1 : 0;
    refresh(false);
  });
}

const CATEGORY_LABEL = {
  grocery: 'Supermarkets & grocery', mass: 'Mass merchants', club: 'Warehouse clubs',
  dollar: 'Dollar stores', drug: 'Drug stores', convenience: 'Convenience chains',
  variety: 'Variety & closeout', specialty: 'Specialty & delivery',
};

/** Rewrite every count in the retailer panel for the selected year.
 *
 * These used to be all-time totals sitting next to a year-filtered map, which
 * read as a mismatch: 311,131 independents beside 88,229 shown on screen.
 */
function renderPanelCounts() {
  const y = state.yearIndex;
  document.querySelectorAll('[data-count]').forEach((el) => {
    const [kind, key] = el.dataset.count.split(':');
    let n;
    if (kind === 'brand') n = meta.brands[+key - 1].by_year[y];
    else if (kind === 'group') n = meta.groups[+key].by_year[y];
    else if (kind === 'format') n = meta.format_by_year[+key][y];
    else n = meta.unbranded[`${key}_by_year`][y];
    el.textContent = fmtNum(n);
    el.classList.toggle('zero', n === 0);
  });
}

/** Recompute each parent row's checkbox from its members: on / off / mixed. */
function syncParents() {
  document.querySelectorAll('[data-parent]').forEach((cb) => {
    const ids = cb.dataset.parent.split(',').map(Number);
    const on = ids.filter((id) => state.brandOn[id]).length;
    cb.checked = on > 0;
    cb.indeterminate = on > 0 && on < ids.length;
  });
}

/** Render the retailer list for the selected year.
 *
 * Grouping is year-aware: a banner sits under a parent only in the years that
 * parent owned it. Turkey Hill is under Kroger through 2017 and moves to the
 * convenience section afterwards. It is never hidden — those 255 stores still
 * exist in 2025, just under different ownership — so the map keeps showing them
 * while the Kroger checkbox stops claiming them.
 */
function renderBrandList() {
  const box = document.getElementById('brands');
  const scroll = box.scrollTop;
  const byName = new Map(meta.brands.map((b, i) => [b.name, { ...b, id: i + 1 }]));
  const y0 = meta.years[0];
  const yLast = meta.years[meta.years.length - 1];
  const yr = meta.years[state.yearIndex];

  const label = (r) => (r.from > y0 && r.until < yLast ? `${r.from}\u2013${r.until}`
    : r.from > y0 ? `from ${r.from}` : `to ${r.until}`);
  const bounded = (r) => r.from > y0 || r.until < yLast;

  // A brand can sit under two parents — Tom Thumb is Kroger in FL/AL and
  // Albertsons in TX — but it is one filterable brand, so it is listed once
  // under the first parent that owns it this year, and marked.
  const parentsOf = new Map();
  meta.groups.forEach((g) => g.members.forEach((m) => {
    if (!parentsOf.has(m.brand)) parentsOf.set(m.brand, []);
    if (!parentsOf.get(m.brand).includes(g.name)) parentsOf.get(m.brand).push(g.name);
  }));

  let html = `
    <div class="group">Unbranded</div>
    <label class="item d4-check" data-name="independent unbranded"><input type="checkbox" data-unb="1">
      <span class="nm">Independent (unbranded)</span>
      <span class="n" data-count="unb:independent"></span></label>
    <label class="item d4-check" data-name="unknown"><input type="checkbox" data-unb="2">
      <span class="nm">Unknown</span>
      <span class="n" data-count="unb:unknown"></span></label>
    <div class="group">Parent companies</div>`;

  const claimed = new Set();
  const former = new Map();   // brand id -> "Kroger to 2017", for the rest list
  for (const g of [...meta.groups].sort((a, b) => b.total - a.total)) {
    const ruleOf = (name) => g.members.find((x) => x.brand === name) || {};
    const all = [...new Map(
      g.members.map((m) => byName.get(m.brand)).filter(Boolean).map((m) => [m.id, m])
    ).values()].filter((m) => !claimed.has(m.id));

    const members = [];
    for (const m of all) {
      const r = ruleOf(m.name);
      if (r.from <= yr && yr <= r.until) members.push(m);
      else if (!former.has(m.id)) former.set(m.id, `${g.name} ${label(r)}`);
    }
    if (!members.length) continue;
    members.sort((a, b) => b.total - a.total);

    const ids = members.map((m) => m.id);
    const names = [g.name, ...members.map((m) => m.name)].join(' ').toLowerCase();
    html += `
      <label class="item parent d4-check" data-name="${names}">
        <input type="checkbox" data-parent="${ids}">
        <span class="nm">${g.name}</span>
        <span class="n" data-count="group:${meta.groups.indexOf(g)}"></span>
      </label>`;
    for (const m of members) {
      claimed.add(m.id);
      const r = ruleOf(m.name);
      const also = (parentsOf.get(m.name) || []).filter((p) => p !== g.name);
      html += `
        <label class="item child d4-check" data-name="${m.name.toLowerCase()}"
               ${also.length ? `title="Also part of ${also.join(', ')}"` : ''}>
          <input type="checkbox" data-brand="${m.id}">
          <span class="nm">${m.name}${also.length ? ' \u2020' : ''}</span>
          ${bounded(r) ? `<span class="yr">${label(r)}</span>` : ''}
          <span class="n" data-count="brand:${m.id}"></span>
        </label>`;
    }
  }

  // Everything not under a parent this year, grouped by what kind of store it is.
  const rest = {};
  meta.brands.forEach((b, i) => {
    if (!claimed.has(i + 1)) (rest[b.category] ||= []).push({ ...b, id: i + 1 });
  });
  for (const cat of Object.keys(CATEGORY_LABEL)) {
    const list = rest[cat];
    if (!list) continue;
    list.sort((a, b) => b.total - a.total);
    html += `<div class="group">${CATEGORY_LABEL[cat]}</div>` + list.map((b) => `
      <label class="item d4-check" data-name="${b.name.toLowerCase()}">
        <input type="checkbox" data-brand="${b.id}">
        <span class="nm">${b.name}</span>
        ${former.has(b.id) ? `<span class="yr was">${former.get(b.id)}</span>` : ''}
        <span class="n" data-count="brand:${b.id}"></span>
      </label>`).join('');
  }
  box.innerHTML = html;

  // state is the source of truth across rebuilds, not the DOM.
  box.querySelectorAll('[data-brand]').forEach((cb) => {
    cb.checked = !!state.brandOn[cb.dataset.brand];
  });
  box.querySelectorAll('[data-unb]').forEach((cb) => {
    cb.checked = !!state.unbranded[cb.dataset.unb];
  });
  syncParents();
  box.scrollTop = scroll;
}

function wireBrandList() {
  const box = document.getElementById('brands');
  box.addEventListener('change', (e) => {
    const { brand, unb, parent } = e.target.dataset;
    if (parent !== undefined) {
      const on = e.target.checked ? 1 : 0;
      // data-parent only lists the banners this parent owned in this year.
      parent.split(',').forEach((id) => {
        state.brandOn[id] = on;
        const cb = box.querySelector(`[data-brand="${id}"]`);
        if (cb) cb.checked = !!on;
      });
    } else if (brand !== undefined) {
      state.brandOn[brand] = e.target.checked ? 1 : 0;
      syncParents();
    } else if (unb !== undefined) {
      state.unbranded[unb] = e.target.checked ? 1 : 0;
    } else return;
    refresh(false);
  });

  document.getElementById('brandSearch').addEventListener('input', filterBrandList);
}

function filterBrandList() {
    const box = document.getElementById('brands');
    const q = document.getElementById('brandSearch').value.trim().toLowerCase();
    // A parent row's data-name includes its members, so searching "kroger"
    // matches the parent; its children are then revealed with it.
    let parentShown = false;
    box.querySelectorAll('.item[data-name]').forEach((el) => {
      let show;
      if (!q) show = true;
      else if (el.classList.contains('parent')) {
        show = el.dataset.name.includes(q);
        parentShown = show;
      } else if (el.classList.contains('child')) {
        show = parentShown || el.dataset.name.includes(q);
      } else show = el.dataset.name.includes(q);
      el.style.display = show ? '' : 'none';
    });
    box.querySelectorAll('.group').forEach((g) => { g.style.display = q ? 'none' : ''; });
}

function setAll(kind, on) {
  if (kind === 'format') {
    state.formatOn.fill(on);
    document.querySelectorAll('[data-fmt]').forEach((c) => (c.checked = !!on));
  } else {
    state.brandOn.fill(on);
    state.unbranded[1] = state.unbranded[2] = on;
    document.querySelectorAll('[data-brand],[data-unb]').forEach((c) => (c.checked = !!on));
    document.querySelectorAll('[data-parent]').forEach((c) => {
      c.checked = !!on;
      c.indeterminate = false;
    });
  }
  refresh(false);
}

function showTab(tab) {
  document.getElementById('lists').dataset.tab = tab;
  document.querySelector(`#tabs input[value="${tab}"]`).checked = true;
}

function setColorMode(mode) {
  state.colorMode = mode;
  document.querySelector(`#colorMode input[value="${mode}"]`).checked = true;
  if (mode === 'group') {
    showTab('brand');
    if (!state.slots.some(Boolean)) {
      ['Kroger', 'Giant Eagle'].forEach((name, k) => { state.slots[k] = refFor(name); });
    }
  }
  if (mode === 'format') {
    showTab('format');
    if (state.highlight.every((h) => h === null)) {
      ['Supermarket', 'Grocery (Large)', 'Dollar Store'].map((f) => meta.formats.indexOf(f))
        .filter((i) => i >= 0).sort((a, b) => a - b)
        .forEach((i, k) => { state.highlight[k] = i; });
    }
  }
  renderLegend();
}

/** A parent company or a retailer by name, parent first. */
function refFor(name) {
  const at = (list) => list.findIndex((x) => x.name.toLowerCase() === name.toLowerCase()) + 1;
  const g = at(meta.groups), b = at(meta.brands);
  return g ? { type: 'group', id: g } : b ? { type: 'brand', id: b } : null;
}

/** Every control can be set in the address, so a post can link to a view:
 *  ?year=2012&color=format&region=ak&dots=2&formats=Dollar Store|Supermarket
 *  &retailers=Kroger|Aldi (show only these) &pick=Kroger|Aldi&only=1 (color these)
 */
function readAddress() {
  const q = new URLSearchParams(location.search);
  const list = (k) => (q.get(k) || '').split('|').map((x) => x.trim()).filter(Boolean);
  const fmtIndex = (n) => meta.formats.findIndex((f) => f.toLowerCase() === n.toLowerCase());
  const y = meta.years.indexOf(+q.get('year'));
  if (y >= 0) { state.yearIndex = y; document.getElementById('year').value = y; }
  if (REGIONS[q.get('region')]) {
    state.region = q.get('region');
    document.querySelector(`#regions input[value="${state.region}"]`).checked = true;
  }
  const dots = +q.get('dots');
  if (dots >= 0.6 && dots <= 6) { state.dotSize = dots; document.getElementById('dotSize').value = dots; }
  const color = { owner: 'ownership', format: 'format', retailer: 'group', none: 'single' }[q.get('color')];
  const picks = list('pick').slice(0, 3);
  if (picks.length && color === 'format') {
    picks.forEach((n, k) => { const i = fmtIndex(n); state.highlight[k] = i < 0 ? null : i; });
  } else if (picks.length) picks.forEach((n, k) => { state.slots[k] = refFor(n); });
  if (q.get('only') === '1') { state.onlySlots = true; document.getElementById('onlySlots').checked = true; }
  if (color) setColorMode(color);

  const formats = list('formats').map(fmtIndex).filter((i) => i >= 0);
  if (formats.length) {
    state.formatOn.fill(0);
    formats.forEach((i) => { state.formatOn[i] = 1; });
    document.querySelectorAll('[data-fmt]').forEach((c) => { c.checked = !!state.formatOn[c.dataset.fmt]; });
  }
  const refs = list('retailers').map(refFor).filter(Boolean);
  if (refs.length) {
    state.brandOn.fill(0);
    state.unbranded[1] = state.unbranded[2] = 0;
    const yr = meta.years[state.yearIndex];
    refs.forEach((ref) => {
      if (ref.type === 'brand') state.brandOn[ref.id] = 1;
      else meta.groups[ref.id - 1].members.filter((m) => m.from <= yr && yr <= m.until)
        .forEach((m) => { state.brandOn[meta.brands.findIndex((b) => b.name === m.brand) + 1] = 1; });
    });
  }
  renderBrandList();
}

/** The numbers behind the map, for its own page. */
function buildTable() {
  const rows = meta.years.map((_, y) => {
    const n = [0, 0, 0];
    for (let i = 0; i < N; i++) if ((yearMask[i] >>> y) & 1) n[ownershipId[i]]++;
    return [y < meta.years.length - 1 ? `Dec 31, ${meta.years[y]}` : meta.labels[y], n[0] + n[1] + n[2], ...n];
  });
  document.getElementById('table').innerHTML =
    '<thead><tr><th>Date</th><th>Stores</th><th>Chain</th><th>Independent</th><th>Unknown</th></tr></thead><tbody>' +
    rows.map((r) => `<tr><td>${r[0]}</td>${r.slice(1).map((v) => `<td>${fmtNum(v)}</td>`).join('')}</tr>`).join('') +
    '</tbody>';
}

function wireControls() {
  document.getElementById('year').addEventListener('input', (e) => {
    state.yearIndex = +e.target.value;
    // Ownership changes hands across the timeline, so the grouping is rebuilt.
    renderBrandList();
    filterBrandList();
    // Group membership is year-dependent, so colors move with the slider.
    refresh(state.colorMode === 'group');
  });

  document.getElementById('mapctl').addEventListener('click', (e) => {
    const ctl = e.target.dataset.ctl;
    if (!ctl) return;
    if (ctl === 'in') zoomBy(1);
    else if (ctl === 'out') zoomBy(-1);
    else if (ctl === 'fit') fitToSelection();
    else if (ctl === 'home') resetView();
    else if (ctl === 'full') {
      if (document.fullscreenElement) document.exitFullscreen();
      else document.documentElement.requestFullscreen?.();
    }
  });

  // A click, not a change: choosing the same place again brings the map back to it.
  document.getElementById('regions').addEventListener('click', (e) => {
    if (e.target.name === 'region') goTo(e.target.value);
  });

  document.getElementById('dotSize').addEventListener('input', (e) => {
    state.dotSize = +e.target.value;
    dataVersion++;
    deckgl.setProps({ layers: [basemapLayer(), pointLayer('stores', 1), pointLayer('picked', 2)] });
  });

  document.getElementById('colorMode').addEventListener('change', (e) => {
    setColorMode(e.target.value);
    refresh(true);
  });

  document.querySelectorAll('[data-all]').forEach((b) =>
    b.addEventListener('click', () => setAll(b.dataset.all, 1)));
  document.querySelectorAll('[data-none]').forEach((b) =>
    b.addEventListener('click', () => setAll(b.dataset.none, 0)));

  let timer = null;
  const play = document.getElementById('play');
  play.addEventListener('click', () => {
    if (timer) { clearInterval(timer); timer = null; }
    else timer = setInterval(() => {
      state.yearIndex = (state.yearIndex + 1) % meta.years.length;
      document.getElementById('year').value = state.yearIndex;
      renderBrandList();
      filterBrandList();
      refresh(state.colorMode === 'group');
    }, 750);
    play.textContent = timer ? 'Pause' : 'Play years';
    play.setAttribute('aria-pressed', String(!!timer));
  });

  document.getElementById('tabs').addEventListener('change', (e) => showTab(e.target.value));
  document.getElementById('map').addEventListener('pointerleave', () =>
    document.getElementById('tooltip').classList.remove('on'));

  const btn = document.getElementById('notes-btn'), notes = document.getElementById('notes');
  const toggle = (open) => {
    document.getElementById('wrap').style.setProperty('--d4-notes-bottom',
      `${document.getElementById('footer').offsetHeight + 16}px`);
    notes.hidden = !open;
    btn.setAttribute('aria-expanded', String(open));
  };
  btn.addEventListener('click', () => toggle(notes.hidden));
  addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    document.getElementById('tooltip').classList.remove('on');
    if (!notes.hidden) { toggle(false); btn.focus(); }
  });

  renderLegend();
}

load().catch((err) => {
  document.getElementById('loading').textContent = 'Failed to load: ' + err.message;
  console.error(err);
});

