// Reads a copy of the GNOME Shell Builder template; it writes nothing. This is the source: agents send read-figma.min.js (see build-reader.sh),
// with one line in front of it: const ASK = {what: 'pages'};
//   {what: 'tokens'}                       colours, sizes, text styles and shadows that differ from Ubuntu's
//   {what: 'changes', page: 'Shell · Panel menus'} what was edited on a page, layer by layer; a page of components works too, and several: page: ['Files', 'Icons']
//   {what: 'pages'}                        the tokens that changed, and which pages were edited, and what on them. When it stops half-way it says how to go on: {what: 'pages', from: 'Files'}
//   {what: 'node', id: '12:34'}            one layer and what is inside it, in the words of CSS
const ASK = {what: 'pages'};

const KEY = 'gnomeshellbuilder', MANY = 14000;
const variables = new Map((await figma.variables.getLocalVariablesAsync()).map(v => [v.id, v]));
const round = n => Math.round(n * 100) / 100;
const hex = ({r, g, b, a = 1}, opacity = 1) => '#' + [r, g, b, a * opacity].map(v => Math.round(v * 255).toString(16).padStart(2, '0')).join('');
const styles = new Map([...await figma.getLocalTextStylesAsync(), ...await figma.getLocalEffectStylesAsync()].map(s => [s.id, s.name]));
const size = (node, what) => variables.get(node.boundVariables?.[what]?.id)?.name ?? round(node[what]);  // the name, so that a new value of a token is not a change of every layer

function paint(p) {
    const name = variables.get(p.boundVariables?.color?.id)?.name;
    const what = p.type === 'SOLID' ? name ?? hex(p.color, p.opacity) : p.type === 'IMAGE' ? `picture ${p.imageHash?.slice(0, 8)}` : 'gradient';
    return p.visible === false ? '' : what + (name && p.opacity < 1 ? ` ${round(p.opacity * 100)}%` : '');
}
const paints = list => list === figma.mixed ? 'mixed' : (list ?? []).map(paint).filter(Boolean).join(' + ');
const effect = e => `${e.type.toLowerCase().replace('_', '-')} ${e.offset ? `${round(e.offset.x)} ${round(e.offset.y)} ` : ''}${round(e.radius)}${e.spread ? ` ${round(e.spread)}` : ''} ${e.color ? variables.get(e.boundVariables?.color?.id)?.name ?? hex(e.color) : ''}`.trim();
const sides = (node, names) => { const all = names.map(n => size(node, n)); return new Set(all).size === 1 ? all[0] : all.join(' '); };

// {property: value}, only what a designer sets by hand: sizes that follow from the content are left out.
async function look(node) {
    const out = {};
    const free = !node.parent || !('layoutMode' in node.parent) || node.parent.layoutMode === 'NONE' || node.layoutPositioning === 'ABSOLUTE';
    if (node.visible === false) out.visible = false;
    if (free && !['PAGE', 'COMPONENT_SET', 'SECTION'].includes(node.parent?.type)) out.at = `${round(node.x)} ${round(node.y)}`;
    if (node.layoutSizingHorizontal === 'FILL') out.width = 'fill'; else if (free || node.layoutSizingHorizontal === 'FIXED') out.width = round(node.width);
    if (node.layoutSizingVertical === 'FILL') out.height = 'fill'; else if (free || node.layoutSizingVertical === 'FIXED') out.height = round(node.height);
    if (node.layoutMode && node.layoutMode !== 'NONE') {
        out.layout = node.layoutMode === 'HORIZONTAL' ? 'row' : node.layoutMode === 'VERTICAL' ? 'column' : 'grid';
        out.gap = node.primaryAxisAlignItems === 'SPACE_BETWEEN' ? 'space-between' : size(node, 'itemSpacing');
        out.padding = sides(node, ['paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft']);
        out.align = `${node.primaryAxisAlignItems} ${node.counterAxisAlignItems}`.toLowerCase();
    }
    if ('topLeftRadius' in node) out.radius = sides(node, ['topLeftRadius', 'topRightRadius', 'bottomRightRadius', 'bottomLeftRadius']);
    if (node.opacity < 1) out.opacity = round(node.opacity);
    if (node.rotation) out.rotation = round(node.rotation);
    if ('fills' in node && paints(node.fills)) out[node.type === 'TEXT' ? 'color' : 'background'] = paints(node.fills);
    if (node.strokes?.length) out.border = `${node.strokeWeight === figma.mixed ? sides(node, ['strokeTopWeight', 'strokeRightWeight', 'strokeBottomWeight', 'strokeLeftWeight']) : round(node.strokeWeight)} ${paints(node.strokes)}`;
    if (node.effects?.some(e => e.visible)) out.effect = styles.get(node.effectStyleId) ?? node.effects.filter(e => e.visible).map(effect).join(', ');
    if (node.type === 'VECTOR') out.shape = digest(node.vectorPaths.map(p => p.data).join());  // a redrawn icon
    if (node.type === 'TEXT') {
        out.text = node.characters.slice(0, 80);
        out.font = styles.has(node.textStyleId) ? styles.get(node.textStyleId) : node.fontName === figma.mixed ? 'mixed' : `${node.fontName.family} ${node.fontName.style} ${node.fontSize === figma.mixed ? 'mixed' : round(node.fontSize)}`;
    }
    if (node.type === 'INSTANCE') {
        const main = await node.getMainComponentAsync();
        out.component = main?.parent?.type === 'COMPONENT_SET' ? main.parent.name : main?.name;
        for (const [name, {value, type}] of Object.entries(node.componentProperties).filter(([, p]) => p.value !== undefined))
            out[name.split('#')[0]] = type === 'INSTANCE_SWAP' ? (await figma.getNodeByIdAsync(value))?.name : value;
        const inside = node.overrides.filter(o => o.id !== node.id).flatMap(o => o.overriddenFields.filter(f => !['characters', 'componentProperties', 'componentPropertyReferences'].includes(f)));
        if (inside.length) out.overrides = [...new Set(inside)].sort().join(' ');
    }
    if (out.radius === 0) delete out.radius;
    for (const k of ['gap', 'padding']) if (out[k] === 0) delete out[k];
    return out;
}

// [[path, look], …] in drawing order. What is inside an instance belongs to its component, except for what fills its slots.
const filled = node => (node.children ?? []).flatMap(n => n.type === 'SLOT' ? n.children : n.type === 'INSTANCE' ? [] : filled(n));
async function layers(node, path = '') {
    const list = [[path || node.name, await look(node)]], seen = {};
    for (const kid of node.type === 'INSTANCE' ? filled(node) : node.children ?? []) {
        seen[kid.name] = (seen[kid.name] ?? 0) + 1;
        list.push(...await layers(kid, `${path || node.name} > ${kid.name}${seen[kid.name] > 1 ? ` (${seen[kid.name]})` : ''}`));
    }
    return list;
}
const digest = text => { let h = 5381; for (let i = 0; i < text.length; i++) h = (h * 33 ^ text.charCodeAt(i)) >>> 0; return h.toString(36); };

// Two lists of the same things in another order: which one passed in front.
function moved(before, after, name = p => p) {
    const old = before.filter(p => after.includes(p)), now = after.filter(p => before.includes(p)), at = now.findIndex((p, i) => p !== old[i]);
    return at < 0 ? {} : {'changed place': `${name(now[at])}, now in front of ${name(old[at])}: look at the screenshot`};
}

function difference(before, after) {
    const old = new Map(before), now = new Map(after), out = {};
    for (const [path, is] of now) {
        const was = old.get(path);
        const props = was ? [...new Set([...Object.keys(was), ...Object.keys(is)])].filter(k => String(was[k]) !== String(is[k])) : null;
        if (!was) out[path] = {new: is};
        else if (props.length) out[path] = Object.fromEntries(props.map(k => [k, `${was[k] ?? 'none'} → ${is[k] ?? 'none'}`]));
    }
    for (const path of old.keys()) if (!now.has(path)) out[path] = 'removed';
    return {...out, ...moved([...old.keys()], [...now.keys()])};
}

async function tokens() {
    const out = {};
    const plain = async (v, mode) => { let value = v.valuesByMode[mode] ?? Object.values(v.valuesByMode)[0]; while (value?.type === 'VARIABLE_ALIAS') { const other = variables.get(value.id) ?? await figma.variables.getVariableByIdAsync(value.id); if (!other) return `library variable ${value.id}`; value = Object.values(other.valuesByMode)[Math.min(Object.keys(v.valuesByMode).indexOf(mode), Object.keys(other.valuesByMode).length - 1)]; } return typeof value === 'object' ? hex(value) : value; };
    for (const c of await figma.variables.getLocalVariableCollectionsAsync())
        for (const id of c.variableIds) { const v = variables.get(id), all = []; for (const m of c.modes) all.push(await plain(v, m.modeId)); out[v.name] = all.length > 1 ? all : all[0]; }
    for (const s of await figma.getLocalTextStylesAsync()) out[`text style: ${s.name}`] = `${s.fontName.family} ${s.fontName.style} ${round(s.fontSize)}`;
    for (const s of await figma.getLocalEffectStylesAsync()) out[`shadow: ${s.name}`] = s.effects.map(effect).join(', ');
    return out;
}

const drawn = page => page.children.filter(n => ['FRAME', 'COMPONENT', 'COMPONENT_SET', 'INSTANCE'].includes(n.type));
// The template keeps Ubuntu's values inside itself: every layer of the components, and a mark of a few letters for each layer of the screens.
const read = (node, key) => { let text = '', part; for (let i = 0; (part = node.getSharedPluginData(KEY, key + i)); i++) text += part; return text ? JSON.parse(text) : null; };
const marks = list => list.map(l => digest(JSON.stringify(l)));
const short = value => { const text = JSON.stringify(value); return text.length < MANY ? value : `${text.slice(0, MANY)} … ${text.length - MANY} more characters: ask for one node at a time`; };

// ---- the answers
if (ASK.what === 'node') {
    const node = await figma.getNodeByIdAsync(ASK.id);
    return node ? short((await layers(node)).map(([path, is]) => `${path}: ${Object.entries(is).map(([k, v]) => `${k} ${v}`).join('; ')}`)) : `There is no layer ${ASK.id}`;
}
async function changedTokens() {
    const was = read(figma.root, 'tokens'), is = await tokens();
    if (!was) return {note: 'This file does not remember the original values: compare with design/ubuntu.json', all: is};
    const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
    return {changed: Object.fromEntries(Object.entries(is).filter(([n, v]) => n in was && !same(v, was[n]))), new: Object.fromEntries(Object.entries(is).filter(([n]) => !(n in was))), removed: Object.keys(was).filter(n => !(n in is))};
}
if (ASK.what === 'tokens') return changedTokens();
const wanted = [].concat(ASK.page ?? []), wrong = [...wanted, ASK.from].find(name => name && !figma.root.children.some(p => p.name === name));
if (wrong || !['pages', 'changes'].includes(ASK.what) || ASK.what === 'changes' && !wanted.length) return {error: wrong ? `There is no page "${wrong}"` : 'ASK is not one of the four questions above', pages: figma.root.children.map(p => p.name)};
const result = {};
if (ASK.what === 'pages' && !ASK.from) {
    const t = await changedTokens();
    if (t.all || [t.changed, t.new].some(o => Object.keys(o).length) || t.removed.length) result.tokens = t;
}
const started = Date.now(), pages = figma.root.children.filter(p => ASK.what === 'pages' ? p.name !== 'Cover' : wanted.includes(p.name));
for (const page of pages.slice(Math.max(0, pages.findIndex(p => p.name === ASK.from)))) {
    if (ASK.what === 'pages' && Date.now() - started > 40000) { result['not read yet'] = `ask again with from: '${page.name}'`; break; }
    await page.loadAsync();
    const was = read(page, 'names') ?? [], out = {};
    for (const node of drawn(page)) {
        const now = await layers(node), is = marks(now), before = read(node, 'marks'), full = read(node, 'layers');
        if (before?.join() === is.join() && was.includes(node.name)) continue;
        const edited = () => ({...Object.fromEntries(now.filter((_, i) => !before.includes(is[i]))), 'layers before and now': `${before.length} → ${is.length}`, ...moved(before, is, mark => now[is.indexOf(mark)][0])});  // new, changed or moved: this is how they look now
        out[node.name] = {id: node.id, ...(ASK.what === 'pages' ? {} : {is: !before ? 'new' : full ? difference(full, now) : edited()})};
    }
    const gone = was.filter(n => !drawn(page).some(d => d.name === n));
    if (ASK.what === 'pages') { if (Object.keys(out).length || gone.length) result[page.name] = {edited: Object.entries(out).map(([n, {id}]) => `${n} (${id})`), removed: gone}; }
    else { const all = {...out, ...(gone.length ? {removed: gone} : {})}; if (wanted.length < 2) Object.assign(result, all); else if (Object.keys(all).length) result[page.name] = all; }
}
return short(Object.keys(result).length ? result : `Nothing changed${wanted.length ? ` on ${wanted.join(', ')}` : ''}`);
