// Fluid Icons · build icon sets from cleaned Myicons SVG data (step 3 of the icon picker plan).
// ICONS: [{name, source, els:["s<d>"|"f<d>"|"b<d>", ...]}] — els are the picker's cleaned paths on a 24 box.
// TARGET: 'scratch' builds on a new page "Scratch · SVG build test" with the existing sets beside it for comparison;
//         'grid' appends the sets to the "Icon grid" frame on the Icons page (real build, needs Nino's go).
const ICONS = __ICONS__;
const TARGET = '__TARGET__';
const SW = {24: 1.5, 20: 1.3, 16: 1.2};
const REF_SHAPE = '6:175';          // arrow-left · Size=24 · Shape: its stroke paint carries the neutral950 binding
const NEUTRAL950 = 'VariableID:6:157';

const ref = await figma.getNodeByIdAsync(REF_SHAPE);
const strokePaint = ref.strokes[0];
const v950 = await figma.variables.getVariableByIdAsync(NEUTRAL950);
const fillPaint = figma.variables.setBoundVariableForPaint({type: 'SOLID', color: {r: 0, g: 0, b: 0}}, 'color', v950);

function svgFor(els, size) {
  let body = '';
  for (const e of els) {
    const k = e[0], d = e.slice(1).replace(/l0,0(?![\d.])/g, '');   // drop zero-length segments
    if (k === 's') body += `<path d="${d}" stroke="#000" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>`;
    else if (k === 'f') body += `<path d="${d}" fill="#000"/>`;
    else body += `<path d="${d}" fill="#000" stroke="#000" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>`;
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none">${body}</svg>`;
}
function styleStroke(v, size) {
  v.strokes = [strokePaint]; v.strokeWeight = SW[size]; v.strokeCap = 'ROUND'; v.strokeJoin = 'ROUND'; v.strokeAlign = 'CENTER';
}
function buildSize(icon, size) {
  const frame = figma.createNodeFromSvg(svgFor(icon.els, size));
  const kids = [...frame.children];
  // which svg paths are strokes, fills or both, in order
  const kinds = icon.els.map(e => e[0]);
  const strokeKids = kids.filter((n, i) => kinds[i] === 's');
  const fillKids = kids.filter((n, i) => kinds[i] !== 's');
  const parts = [];
  if (strokeKids.length) {
    const v = strokeKids.length > 1 ? figma.flatten(strokeKids, frame) : strokeKids[0];
    v.name = 'Shape'; v.fills = []; styleStroke(v, size); parts.push(v);
  }
  if (fillKids.length) {
    const v = fillKids.length > 1 ? figma.flatten(fillKids, frame) : fillKids[0];
    const both = kinds.includes('b');
    v.name = strokeKids.length ? 'Fill' : 'Shape';
    v.fills = [fillPaint];
    if (both) styleStroke(v, size); else v.strokes = [];
    parts.push(v);
  }
  for (const p of parts) p.constraints = {horizontal: 'SCALE', vertical: 'SCALE'};
  const comp = figma.createComponentFromNode(frame);
  comp.name = 'Size=' + size; comp.fills = []; comp.clipsContent = false;
  return comp;
}
function buildSet(icon, parent) {
  const comps = [24, 20, 16].map(s => buildSize(icon, s));
  const set = figma.combineAsVariants(comps, parent);
  set.name = icon.name;
  set.layoutMode = 'HORIZONTAL'; set.primaryAxisSizingMode = 'AUTO'; set.counterAxisSizingMode = 'AUTO';
  set.paddingTop = set.paddingBottom = set.paddingLeft = set.paddingRight = 12; set.itemSpacing = 16;
  set.counterAxisAlignItems = 'CENTER'; set.fills = []; set.strokes = [];
  const filled = icon.els.some(e => e[0] !== 's');
  set.description = `Fluid icon "${icon.name}" from Myicons v1.35 (${icon.source}), built from its SVG. Sizes 24/20/16 with strokes 1.5/1.3/1.2. ` +
    (filled ? 'Colour: override the fill and stroke (default neutral950).' : 'Colour: override the stroke (default neutral950).');
  return set;
}

const created = [];
if (TARGET === 'grid') {
  const page = figma.root.children.find(p => p.name === 'Icons');
  await figma.setCurrentPageAsync(page);
  const grid = await figma.getNodeByIdAsync('6:158');
  for (const icon of ICONS) { const s = buildSet(icon, grid); created.push({name: icon.name, id: s.id, key: s.key}); }
  return {created};
}

// scratch: one row per icon — new set, then instances of the existing 24/20/16 for comparison
const scratch = figma.createPage(); scratch.name = 'Scratch · SVG build test';
await figma.setCurrentPageAsync(scratch);
await figma.loadFontAsync({family: 'Inter', style: 'Regular'});
const board = figma.createAutoLayout('VERTICAL', {name: 'SVG build test', itemSpacing: 24, paddingTop: 32, paddingBottom: 32, paddingLeft: 32, paddingRight: 32});
board.fills = [{type: 'SOLID', color: {r: 1, g: 1, b: 1}}];
const PUBLISHED = {'arrow-left': '6:180', 'lock': '146:584', 'luggage': '146:682'};   // existing sets to compare with
const label = (t) => { const x = figma.createText(); x.characters = t; x.fontSize = 12; x.fills = [{type: 'SOLID', color: {r: .32, g: .32, b: .32}}]; return x; };
for (const icon of ICONS) {
  const row = figma.createAutoLayout('HORIZONTAL', {name: icon.name, itemSpacing: 32, counterAxisAlignItems: 'CENTER'});
  board.appendChild(row);
  const l = label(icon.name); l.resize(90, l.height); l.textAutoResize = 'HEIGHT'; row.appendChild(l);
  const newCol = figma.createAutoLayout('VERTICAL', {name: 'New', itemSpacing: 4}); row.appendChild(newCol);
  newCol.appendChild(label('New, from SVG'));
  const set = buildSet(icon, newCol); created.push({name: icon.name, id: set.id});
  const oldCol = figma.createAutoLayout('VERTICAL', {name: 'Published', itemSpacing: 4}); row.appendChild(oldCol);
  oldCol.appendChild(label('Published, from paste'));
  const oldRow = figma.createAutoLayout('HORIZONTAL', {name: 'Published sizes', itemSpacing: 16, paddingTop: 12, paddingBottom: 12, paddingLeft: 12, paddingRight: 12, counterAxisAlignItems: 'CENTER'});
  oldCol.appendChild(oldRow);
  const oldSet = PUBLISHED[icon.name] ? await figma.getNodeByIdAsync(PUBLISHED[icon.name]) : null;
  if (oldSet) for (const c of oldSet.children) oldRow.appendChild(c.createInstance());
}
board.x = 0; board.y = 0;
return {page: scratch.id, board: board.id, created};
