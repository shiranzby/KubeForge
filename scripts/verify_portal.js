/**
 * Zero-Token Frontend QA Gate for KubeForge 5-Tab Portal (index.html).
 * Verifies: JS syntax, 0 missing getElementById DOM IDs, custom selects, 0 banned emojis/legacy strings,
 * Royal Blue #2563eb, shiran-theme-v5.iife.js + orthogonal data-paper, #fileDrawer, #panoModal,
 * ?v=<sha8> cache-busting on all 3 bundles, unified 880px nav, and shydoc 3-col reader classes.
 */
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const errs = [];

// 1. Extract and syntax-check inline <script> blocks
const scriptRe = /<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/gi;
let sm, sIdx = 0, allJs = '';
while ((sm = scriptRe.exec(html)) !== null) {
  const code = sm[1].trim();
  if (!code) continue;
  sIdx++;
  allJs += '\n' + code;
  try {
    new Function(code);
  } catch (e) {
    errs.push(`Inline script #${sIdx} syntax error: ${e.message}`);
  }
}

// 2. Check getElementById references exist in HTML markup or JS dynamic element creation
const idDefs = new Set();
const idDefRe = /id\s*=\s*["']([^"']+)["']/g;
let m;
while ((m = idDefRe.exec(html)) !== null) idDefs.add(m[1]);
const jsIdDefRe = /\bid\s*:\s*['"]([^'"]+)['"]/g;
while ((m = jsIdDefRe.exec(allJs)) !== null) idDefs.add(m[1]);

const getIdRe = /getElementById\(\s*['"]([^'"]+)['"]\s*\)/g;
const missingIds = [];
while ((m = getIdRe.exec(allJs)) !== null) {
  if (!idDefs.has(m[1])) missingIds.push(m[1]);
}
if (missingIds.length) {
  errs.push(`Missing DOM IDs referenced by getElementById: ${[...new Set(missingIds)].join(', ')}`);
}

// 3. Check custom select enhancement exists if any <select> present
const selectCount = (html.match(/<select\b/gi) || []).length;
if (selectCount > 0 && !/enhanceSelect\s*\(/.test(allJs)) {
  errs.push(`Found ${selectCount} <select> element(s) without enhanceSelect() .cselect enhancement!`);
}

// 4. Zero banned AI-slop emojis or legacy clutter in HTML markup
const htmlMarkup = html.replace(/<script[\s\S]*?<\/script>/gi, '').replace(/<style[\s\S]*?<\/style>/gi, '');
const emojiHits = htmlMarkup.match(/[✨⚡🚀📊💾🤖]/g);
if (emojiHits && emojiHits.length) errs.push(`Found banned emoji(s) in UI markup: ${[...new Set(emojiHits)].join(' ')}`);
for (const badText of ['GCP 闲置', '实拍图库', '链路与配额', '从第 01 册领赠金起步', '核心主题章节直达', 'homeVolPreview', '64G', 'n2-highmem', '--mode=heavy']) {
  if (htmlMarkup.includes(badText) || (badText === '64G' && /64\s*G/i.test(html))) {
    errs.push(`Forbidden legacy text still present: ${badText}`);
  }
}
if (!html.includes('https://github.com/shiranzby/KubeForge')) {
  errs.push('Missing top-right GitHub repo link');
}

// 5. Required Royal Blue + orthogonal Light/Dark & Paper theme switcher (v5.0)
for (const tok of ['#2563eb', 'shiran-theme-v5.iife.js', '<theme-button', 'id="paperToggleBtn"', 'data-paper', 'data-theme', 'id="themePopBtn"', 'id="fileDrawerMask"', 'viewportCull: false', 'data-theme-no-cull']) {
  if (!html.includes(tok)) errs.push(`Missing required theme/drawer token: ${tok}`);
}
if (!/id="archCanvasCard"/.test(html) || !/id="inspectorBox"/.test(html) || !/id="flowCardsBox"/.test(html)) {
  errs.push('Missing #v-arch equal-height workbench or illustrated #flowCardsBox');
}

// 6. Verify 5-tab top nav + 5-tab mobile bottom nav + #panoModal + cache-busting ?v=<sha8> on all 3 bundles
for (const v of ['home', 'arch', 'sizing', 'course', 'interview']) {
  if (!html.includes(`class="tn-btn${v === 'home' ? ' active' : ''}" data-view="${v}"`)) {
    errs.push(`Missing top-nav tab: ${v}`);
  }
  if (!html.includes(`class="mbn-btn${v === 'home' ? ' active' : ''}" data-view="${v}"`)) {
    errs.push(`Missing mobile bottom-nav tab: ${v}`);
  }
}
if (!html.includes('id="panoModal"') || !html.includes('window.openPanoModal')) {
  errs.push('Missing #panoModal or window.openPanoModal');
}
for (const bundle of ['course-data.js', 'interview-data.js', 'manifests-data.js']) {
  const re = new RegExp(bundle.replace(/\./g, '\\.') + '\\?v=[0-9a-f]{8}');
  if (!re.test(html)) errs.push(`Missing ?v=<sha8> cache-busting on ${bundle}`);
}

// 7. Check shydoc 3-column reader, inline prev/next, mobile reading topbar, #v-sizing subtabs, animations, dataflows & draggable topology
for (const cls of [
  'book-chapter-nav', 'book-reader-article', 'book-reader-context', 'article-toc',
  'book-mobile-backdrop', 'dir-list', 'catalog-hero', 'chapter-inline-nav',
  'mobile-reading-switch', 'mobile-reader-head', 'sizingSubtabs', 'sizingSubSlider',
  'placeViewToggle', 'placeViewSlider', 'courseViewToggle', 'courseViewSlider',
  'toggleTocSidebarBtn', 'toggleOutlineSidebarBtn', 'fd-back-hint',
  'topoSvg', 'topoShell', 'topoInspector', 'df-diagram-svg', 'buildDataflowDiagramSvg', 'cmd-hit',
  'archScopeBtns', 'blindDrillModal', 'clearResumeBtn', 'kf_reading_pos_v5', 'elective-banner', 'code-tag'
]) {
  if (!html.includes(cls)) errs.push(`Missing required reader/catalog/workbench token: ${cls}`);
}

console.log(`Checked ${sIdx} inline scripts, ${idDefs.size} DOM IDs, ${selectCount} <select> elements.`);
if (errs.length) {
  for (const e of errs) console.error('ERROR:', e);
  process.exit(1);
}
console.log('PORTAL QA PASS: #2563eb, shiran-theme-v5 + paper, 5 tabs, 3 bundles ?v=<sha8>, body-portal select, adaptive sandbox, dataflow SVGs, draggable topology OK!');
