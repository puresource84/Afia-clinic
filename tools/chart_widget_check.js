// Renders the dental chart widget in jsdom as a dentist and as reception, with
// stub services, and prints what each sees. Needs jsdom (npm) and Odoo's owl.js:
//   docker run --rm --entrypoint cat odoo:18.0-20251222 /usr/lib/python3/dist-packages/odoo/addons/web/static/lib/owl/owl.js > /tmp/owl.js
//   OWL_JS=/tmp/owl.js JSDOM_DIR=<path to node_modules/jsdom> node tools/chart_widget_check.js
// Mount the real odontogram widget in jsdom with stub services, for each role.
const fs = require('fs');
const { JSDOM } = require(process.env.JSDOM_DIR || 'jsdom');
const base = require('path').join(__dirname, '../modules/dental_charting/static/src/odontogram/');
async function run(role) {
  const dom = new JSDOM('<!doctype html><html><body><div id="root"></div></body></html>', { runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  w.eval(fs.readFileSync(process.env.OWL_JS, 'utf8'));
  let js = fs.readFileSync(base + 'odontogram.js', 'utf8');
  js = js.replace(/^import .*$/mg, '').replace(/^export /mg, '');
  const rights = role === 'desk' ? { can_chart: false, can_notes: false, can_plan: false }
    : { can_chart: true, can_notes: true, can_plan: true };
  const calls = [];
  w.__services = {
    orm: {
      call: async (model, method, args) => {
        calls.push(method);
        if (method === 'dental_chart_rights') return rights;
        if (method === 'dental_tooth_panel') return { fdi: args[1], can_chart: rights.can_chart, can_notes: rights.can_notes, can_plan: rights.can_plan,
          images: [{ id: 7, name: 'xray.png' }], plan_lines: [{ id: 1, name: 'Tooth 36: Root canal', state: 'pending', state_label: 'Pending', cost: 150000, cost_label: '150,000 IQD' }],
          history: [{ id: 3, condition: 'root_canal', status: 'planned', surfaces: [], whole: true, date: '2027-01-02', treatment: 'Root canal', current: true, dentist: 'Dr A', notes: rights.can_notes ? 'deep' : '' },
                    { id: 2, condition: 'caries', status: 'existing', surfaces: ['D'], whole: false, date: '2026-12-01', treatment: '', current: true, dentist: 'Dr A', notes: '' },
                    { id: 1, condition: 'filled', status: 'done', surfaces: ['O'], whole: false, date: '2026-06-01', treatment: '', current: false, dentist: 'Dr B', notes: '' }] };
        if (method === 'dental_chart_on') return { '36': { condition: 'caries', surfaces: ['D'], findings: [{ id: 2, condition: 'caries', status: 'existing', surfaces: ['D'], whole: false }] } };
        if (method === 'action_dental_book_visit') return { type: 'ir.actions.act_window' };
        return {};
      },
      searchRead: async (model) => model === 'dental.chart.quick.button'
        ? [{ id: 1, name: 'Root canal', condition: 'root_canal', status: 'planned', treatment_id: false, surface_mesial: false, surface_occlusal: false, surface_distal: false, surface_buccal: false, surface_lingual: false }]
        : [{ id: 5, name: 'Root canal', cost: 150000 }],
      create: async () => { calls.push('create'); return [1]; },
    },
    action: { doAction: async () => calls.push('doAction') },
    notification: { add: (m) => calls.push('notify:' + m) },
  };
  const prelude = `const { Component, onWillStart, useState, mount } = owl;
    const registry = { category: () => ({ add: () => {} }) };
    const standardFieldProps = { record: { optional: true }, name: { optional: true }, readonly: { optional: true } };
    const useService = (n) => window.__services[n];
    const _t = (s, vals) => vals ? s.replace(/%\\((\\w+)\\)s/g, (m, k) => vals[k]) : s;`;
  w.eval(prelude + js + `; window.__Odo = OdontogramField;`);
  const Odo = w.__Odo;
  const record = { resId: 9, context: {}, data: { odontogram_data: {
    '36': { condition: 'caries', surfaces: ['D'], findings: [
      { id: 2, condition: 'caries', status: 'existing', surfaces: ['D'], whole: false, date: '2026-12-01' },
      { id: 3, condition: 'root_canal', status: 'planned', surfaces: [], whole: true, date: '2027-01-02' }] },
    '16': { condition: 'missing', surfaces: [], findings: [{ id: 4, condition: 'missing', status: 'existing', surfaces: [], whole: true, date: '2026-01-01' }] },
    '11': 'caries' } }, load: async () => calls.push('load') };
  const xml = fs.readFileSync(base + 'odontogram.xml', 'utf8');
  const tick = () => new Promise((r) => setTimeout(r, 20));
  const root = w.document.getElementById('root');
  const Parent = class extends w.owl.Component {};
  const app = await w.owl.mount(Odo, root, { templates: xml, props: { record, name: 'odontogram_data', readonly: false }, test: true });
  await tick();
  const out = [];
  const text = () => root.textContent.replace(/\s+/g, ' ');
  out.push(['teeth drawn', root.querySelectorAll('g[transform]').length]);
  out.push(['quick buttons shown', text().includes('Q1')]);
  out.push(['symbols at start', root.querySelectorAll('svg g[stroke] path, svg g[stroke] circle').length]);
  // open tooth 36
  const tooth = [...root.querySelectorAll('g[transform]')].find((g) => g.querySelector('text') && g.querySelector('text').textContent === '36');
  tooth.dispatchEvent(new w.MouseEvent('click', { bubbles: true }));
  await tick(); await tick();
  out.push(['panel open', text().includes('lower left first molar')]);
  out.push(['history shown', text().includes('History')]);
  out.push(['plan line shown', text().includes('150,000 IQD')]);
  out.push(['notes shown', text().includes('deep')]);
  out.push(['add finding button', text().includes('Add finding')]);
  out.push(['mark done button', text().includes('Mark done')]);
  out.push(['book visit button', text().includes('Book visit')]);
  out.push(['image', root.querySelectorAll('img').length]);
  const btn = (label) => [...root.querySelectorAll('button')].find((b) => b.textContent.trim() === label);
  if (btn('Add finding')) {
    btn('Add finding').click(); await tick(); out.push(['entry form', text().includes('Surfaces:')]);
    const surf = root.querySelectorAll('svg[width="90"] path'); surf[0].dispatchEvent(new w.MouseEvent('click', { bubbles: true })); await tick();
    out.push(['surface picked', text().includes('Surfaces: L') || text().includes('Surfaces: B')]);
    btn('Save').click(); await tick(); await tick();
    const rc = [...root.querySelectorAll('button')].find((b) => b.textContent.trim() === 'Root canal'); rc.click(); await tick(); await tick();
    btn('Q3').click(); await tick(); await tick();
    out.push(['q3 selected', text().includes('8 teeth selected')]);
    btn('Add to treatment plan').click(); await tick(); await tick();
  }
  if (btn('Book visit')) { btn('Book visit').click(); await tick(); }
  if (btn('Mixed')) { btn('Mixed').click(); await tick(); out.push(['mixed teeth', root.querySelectorAll('g[transform]').length]); }
  if (btn('Planned')) { btn('Planned').click(); await tick(); }
  const sel = root.querySelector('select[aria-label="Colour by"]');
  if (sel) { sel.value = 'condition'; sel.dispatchEvent(new w.Event('change', { bubbles: true })); await tick(); }
  const date = root.querySelector('input[type=date]');
  date.value = '2026-12-15'; date.dispatchEvent(new w.Event('change', { bubbles: true })); await tick(); await tick();
  out.push(['past date banner', text().includes('Read only')]);
  out.push(['symbols drawn', root.querySelectorAll('svg path[stroke-width="2"], svg path[stroke-width="3"]').length]);
  console.log(role, JSON.stringify(out), 'calls:', calls.join(','));
}
(async () => { for (const r of ['dentist', 'desk']) { try { await run(r); } catch (e) { console.log(r, 'ERROR', e && (e.stack || e.message)); } } })();
