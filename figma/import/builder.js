// Runs inside Figma (see bootstrap.js). Builds what spec.py describes: G.set() makes component sets, G.screen() makes screens.
(function () {
const G = {made: [], notes: []};
const WEIGHT = {300: 'Light', 400: 'Regular', 500: 'Medium', 600: 'SemiBold', 700: 'Bold', 800: 'ExtraBold'};
const fonts = new Set(), nodes = {}, images = {};

G.start = async job => {
    G.pictures = job.pictures || {}; G.ledger = {type: job.typeNames || {}, icons: {}, components: {}, ...(job.scan ? await G.scan(job.scan, job.needs) : {})};
    G.vars = {}; G.radii = {}; G.twins = {};
    for (const v of await figma.variables.getLocalVariablesAsync()) {
        if (v.resolvedType === 'COLOR') G.vars[v.name] = v;
        if (v.name.startsWith('radius/')) G.radii[Object.values(v.valuesByMode)[0]] = G.radii[Object.values(v.valuesByMode)[0]] || v;
    }
    G.derived = (await figma.variables.getLocalVariableCollectionsAsync()).find(c => c.name === 'Derived colors');
    if (!G.derived) { G.derived = figma.variables.createVariableCollection('Derived colors'); G.derived.renameMode(G.derived.modes[0].modeId, 'Light'); G.derived.addMode('Dark'); }
    G.styles = {}; for (const s of await figma.getLocalTextStylesAsync()) G.styles[s.name] = s;
    G.effects = {}; for (const s of await figma.getLocalEffectStylesAsync()) G.effects[s.name] = s;
    for (const s of Object.values(G.styles)) { await figma.loadFontAsync(s.fontName); fonts.add(s.fontName.family + '|' + s.fontName.style); }
};
const font = async (family, weight, italic) => {
    const style = ((WEIGHT[weight] || 'Regular') + (italic ? ' Italic' : '')).replace('Regular Italic', 'Italic'), key = family + '|' + style;
    if (!fonts.has(key)) { await figma.loadFontAsync({family, style}); fonts.add(key); }
    return {family, style};
};
const rgba = c => ({r: parseInt(c.slice(1, 3), 16) / 255, g: parseInt(c.slice(3, 5), 16) / 255, b: parseInt(c.slice(5, 7), 16) / 255, a: c.length > 7 ? parseInt(c.slice(7, 9), 16) / 255 : 1});
const paint = name => {
    if (typeof name === 'object') {  // {g: [[offset, colour]…], at: [x1, y1, x2, y2]} as shares of the box
        if (name.at === 'radial') return {type: 'GRADIENT_RADIAL', gradientStops: name.g.map(([position, c]) => ({position, color: rgba(c)})), gradientTransform: [[.7071, 0, .1464], [0, .7071, .1464]]};  // from the middle to the corners
        const [x1, y1, x2, y2] = name.at, dx = x2 - x1, dy = y2 - y1, l = dx * dx + dy * dy || 1;
        return {type: 'GRADIENT_LINEAR', gradientStops: name.g.map(([position, c]) => ({position, color: rgba(c)})), gradientTransform: [[dx / l, dy / l, -(x1 * dx + y1 * dy) / l], [-dy / l, dx / l, .5]]};
    }
    let v = G.vars[name];
    if (!v && typeof name === 'string' && name.includes('|')) {  // a colour that Ubuntu mixes itself: it has no name, but it changes in the dark
        const [light, dark] = name.split('|'), short = c => c.slice(1).replace(/ff$/, ''), id = `derived/${short(light)}-${short(dark)}`;
        v = G.vars[id];
        if (!v) {
            v = G.vars[id] = figma.variables.createVariable(id, G.derived, 'COLOR');
            G.derived.modes.forEach((m, i) => v.setValueForMode(m.modeId, rgba([light, dark][i])));
            v.scopes = [];
        }
    }
    if (v) return figma.variables.setBoundVariableForPaint({type: 'SOLID', color: {r: 0, g: 0, b: 0}}, 'color', v);
    if (name[0] !== '#') { G.notes.push('no variable ' + name); return {type: 'SOLID', color: {r: 1, g: 0, b: 1}}; }
    const {a, ...color} = rgba(name.split('|')[0]);
    return {type: 'SOLID', color, opacity: a};
};
G.paint = paint;
const byId = async id => nodes[id] || (nodes[id] = await figma.getNodeByIdAsync(id));
const bytesOf = base64 => { const b = atob(base64), bytes = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) bytes[i] = b.charCodeAt(i); return bytes; };
const image = id => images[id] || (images[id] = figma.createImage(bytesOf(G.pictures[id])).hash);
const round = (node, r) => {
    if (!r) return;
    const list = Array.isArray(r) ? r : [r, r, r, r];
    ['topLeftRadius', 'topRightRadius', 'bottomRightRadius', 'bottomLeftRadius'].forEach((k, i) => { node[k] = list[i]; if (G.radii[list[i]]) node.setBoundVariable(k, G.radii[list[i]]); });
};
const dress = async (node, s) => {
    node.fills = (s.f || []).map(paint);
    if (s.k_) {
        node.strokes = [paint(s.k_[0])]; node.strokeAlign = s.k_[2] || 'INSIDE';
        if (Array.isArray(s.k_[1])) ['strokeTopWeight', 'strokeRightWeight', 'strokeBottomWeight', 'strokeLeftWeight'].forEach((k, i) => node[k] = s.k_[1][i]);
        else node.strokeWeight = s.k_[1];
    }
    round(node, s.r);
    if (s.o) node.opacity = s.o;
    if (s.style && G.effects[s.style]) await node.setEffectStyleIdAsync(G.effects[s.style].id);
    else if (s.e) node.effects = s.e.filter(e => e[0]).map(([c, x, y, blur, spread, inner]) => ({type: inner ? 'INNER_SHADOW' : 'DROP_SHADOW', visible: true, blendMode: 'NORMAL', offset: {x, y}, radius: blur, spread, color: G.vars[c] ? Object.values(G.vars[c].valuesByMode)[0] : rgba(c.split('|')[0])}));
    if ('clipsContent' in node && node.fills.length && node.effects.some(e => e.spread)) node.clipsContent = true;  // Figma leaves the spread of a shadow out otherwise
};
const size = (node, [, , w, h]) => node.resize(Math.max(w, .01), Math.max(h, .01));

const lettering = async (node, s) => {
    const style = G.styles[G.ledger.type[s.join('|')]];
    if (node.fontName !== figma.mixed) await figma.loadFontAsync(node.fontName);
    if (style) await node.setTextStyleIdAsync(style.id); else { node.fontName = await font(s[0], s[2]); node.fontSize = s[1]; }
};
const text = async s => {
    const node = figma.createText(), [family, , weight] = s.s, style = G.styles[G.ledger.type[s.s.join('|')]];
    node.fontName = await font(family, weight, s.i);
    node.characters = s.v;
    if (style && !s.i) await node.setTextStyleIdAsync(style.id);
    else node.fontSize = s.s[1];
    if (!style || s.i || s.lead) node.lineHeight = {unit: 'PIXELS', value: s.lh};
    node.fills = s.f ? [paint(s.f)] : [];
    if (s.u) node.textDecoration = 'UNDERLINE';
    let at = 0;
    for (const [n, w, c, u, z] of s.runs || []) {
        if (w !== weight) node.setRangeFontName(at, at + n, await font(family, w, s.i));
        if (c) node.setRangeFills(at, at + n, [paint(c)]);
        if (z !== s.s[1]) node.setRangeFontSize(at, at + n, z);
        if (u) node.setRangeTextDecoration(at, at + n, 'UNDERLINE');
        at += n;
    }
    node.textAlignHorizontal = {L: 'LEFT', C: 'CENTER', R: 'RIGHT'}[s.al];
    if (!s.hug) {
        node.textAutoResize = 'HEIGHT'; node.resize(Math.max(s.b[2], 1), Math.max(s.b[3], 1));
        if (!s.wrap) { node.textTruncation = 'ENDING'; node.maxLines = 1; }
    }
    return node;
};
const ink = (n, colour) => { if (n.strokes.length) n.strokes = [paint(colour)]; if (n.fills.length || !n.strokes.length) n.fills = [paint(colour)]; };  // some icons are lines only
const icon = async s => {
    const main = G.ledger.icons[s.i.replace(':', '-')];
    if (!main) { G.notes.push('no icon ' + s.i); const r = figma.createRectangle(); size(r, s.b); r.fills = [{type: 'SOLID', color: {r: 1, g: 0, b: 1}, opacity: .3}]; return r; }
    const node = (await byId(main)).createInstance();
    if (Math.abs(node.width - s.b[2]) > .5 || Math.abs(node.height - s.b[3]) > .5) node.rescale(s.b[2] / node.width);
    if (s.f && s.f !== 'text/primary') node.findAll(n => n.type === 'VECTOR' || n.type === 'BOOLEAN_OPERATION').forEach(n => ink(n, s.f));
    return node;
};
const keyOf = v => Object.entries(v).map(([k, x]) => k + '=' + x).join(', ');
const instance = async s => {
    const entry = G.ledger.components[s.c];
    if (!entry) { G.notes.push('no component ' + s.c); return null; }
    const id = entry.variants[keyOf(s.v)] || entry.variants[''];
    if (!id) { G.notes.push(`no variant ${s.c} ${keyOf(s.v)}`); return null; }
    const node = (await byId(id)).createInstance(), props = {};
    for (const [name, value] of Object.entries(s.p || {})) {
        const key = entry.props[name];
        if (!key) {  // the text of a component inside this one, which carries the name of the property
            const inner = node.findOne(n => n.type === 'INSTANCE' && n.name === name), label = inner && Object.keys(inner.componentProperties).find(k => inner.componentProperties[k].type === 'TEXT');
            if (label) inner.setProperties({[label]: value}); else if (value) G.notes.push(`no property ${s.c} ${name}`);
            continue;
        }
        if (value && typeof value === 'object') { if (G.ledger.icons[value.icon.replace(':', '-')]) props[key] = G.ledger.icons[value.icon.replace(':', '-')]; else G.notes.push('no icon ' + value.icon); }
        else props[key] = value;
        if (node.componentProperties[key] && node.componentProperties[key].value === props[key]) delete props[key];  // setting it again would drop the colour
    }
    const inks = node.findAll(n => n.type === 'INSTANCE' && n.componentPropertyReferences && props[n.componentPropertyReferences.mainComponent])  // a new icon comes with its own colour
        .map(n => [n.componentPropertyReferences.mainComponent, n.findOne(v => v.type === 'VECTOR' || v.type === 'BOOLEAN_OPERATION')]).filter(([, v]) => v && v.fills.length).map(([key, v]) => [key, v.fills]);
    if (Object.keys(props).length) try { node.setProperties(props); } catch (e) { G.notes.push(`${s.c}: ${e.message}`); }
    for (const [key, fills] of inks) {
        const icon = node.findOne(n => n.type === 'INSTANCE' && n.componentPropertyReferences && n.componentPropertyReferences.mainComponent === key);
        if (icon) for (const v of icon.findAll(v => (v.type === 'VECTOR' || v.type === 'BOOLEAN_OPERATION') && v.fills.length)) v.fills = fills;
    }
    if (s.tint) {
        const label = JSON.stringify((node.findOne(n => n.type === 'TEXT') || node).fills);  // the text beside it, such as a shortcut, keeps its own colour
        for (const n of node.findAll(n => n.type === 'TEXT' || n.type === 'VECTOR' || n.type === 'BOOLEAN_OPERATION')) {
            const c = n.type === 'TEXT' ? JSON.stringify(n.fills) === label && s.tint.T : s.tint.V;
            if (c) ink(n, c);
            if (s.tint.s && n.type === 'TEXT') await lettering(n, s.tint.s);
        }
        if (s.tint.f !== undefined) node.fills = s.tint.f ? s.tint.f.map(paint) : [];
        const first = node.findOne(n => n.type === 'TEXT');
        if (s.tint.a) { node.primaryAxisAlignItems = s.tint.a; first.textAlignHorizontal = 'LEFT'; }
        if (s.tint.r !== undefined) round(node, s.tint.r || [0, 0, 0, 0]);
    }
    for (const [name, letters] of Object.entries(s.wraps || {})) {
        const n = node.findOne(n => n.type === 'TEXT' && n.componentPropertyReferences && n.componentPropertyReferences.characters === entry.props[name]);
        if (n) { n.textTruncation = 'DISABLED'; n.maxLines = null; if (letters.length > 3) await lettering(n, letters); }
    }
    for (const [name, kids] of Object.entries(s.slots || {})) {
        const slot = node.findOne(n => n.type === 'SLOT' && n.name === name);
        if (!slot) continue;
        for (const old of [...slot.children]) old.remove();
        if (!kids.length) slot.visible = false;
        for (const kid of kids) { const made = await G.build(kid); if (made) { slot.appendChild(made); settle(made, kid); } }
    }
    return node;
};
const settle = (node, s) => {
    const parent = node.parent;
    if (parent && parent.layoutMode && parent.layoutMode !== 'NONE') {
        if (s.abs) {
            node.layoutPositioning = 'ABSOLUTE'; node.x = s.b[0]; node.y = s.b[1];
            const end = (at, size, all) => size >= all - 2 ? 'STRETCH' : at > all / 2 ? 'MAX' : 'MIN';
            node.constraints = {horizontal: end(s.b[0], s.b[2], parent.width), vertical: end(s.b[1], s.b[3], parent.height)};
            return;
        }
        const [h, v] = s.z || ['FIXED', 'FIXED'];
        if (s.max) node.maxWidth = s.max;
        for (const [k, want] of [['layoutSizingHorizontal', h], ['layoutSizingVertical', v]]) {
            if (node.type === 'TEXT' && want === 'FILL') { node.textAutoResize = 'HEIGHT'; if (!s.wrap) { node.textTruncation = 'ENDING'; node.maxLines = 1; } }
            if (want === 'FIXED' || (node.type === 'TEXT' && k === 'layoutSizingVertical') || (node.type === 'TEXT' && want === 'HUG')) continue;
            const natural = node.width;
            try { node[k] = want; } catch (e) { /* not possible here: keeps its measured size */ }
            if (s.hug && want === 'FILL' && node.width < natural && node.width > natural - 8) { node.textAutoResize = 'WIDTH_AND_HEIGHT'; node[k] = 'HUG'; }  // Figma measures words a little wider: better out than cut
        }
    } else { node.x = s.b[0]; node.y = s.b[1]; }
};
G.build = async (s, as) => {
    if (s.t === 'T') return text(s);
    if (s.t === 'V') return icon(s);
    if (s.t === 'I') { const n = await instance(s); if (n) { if (Math.abs(n.width - s.b[2]) > 1.6 || Math.abs(n.height - s.b[3]) > 1.6) size(n, s.b); n.name = s.n; if (s.inner) G.exposed.push(n); if (s.blur) n.effects = [{type: 'LAYER_BLUR', blurType: 'NORMAL', radius: s.blur, visible: true}]; } return n; }
    if (s.t === 'R') { const n = figma.createRectangle(); n.name = s.n; size(n, s.b); await dress(n, s); return n; }
    if (s.t === 'P') { const n = figma.createRectangle(); n.name = s.n; size(n, s.b); round(n, s.r); n.fills = G.pictures[s.pic] ? [{type: 'IMAGE', imageHash: image(s.pic), scaleMode: 'FILL'}] : [paint('fill/10-control')]; if (s.dark) G.twins[image(s.pic)] = image(s.dark); return n; }
    const node = as || figma.createFrame();
    node.name = s.n; size(node, s.b); node.clipsContent = !!s.clip;
    await dress(node, s);
    if (s.l) {
        node.layoutMode = s.l.d === 'H' ? 'HORIZONTAL' : 'VERTICAL';
        node.primaryAxisSizingMode = node.counterAxisSizingMode = 'FIXED';
        node.strokesIncludedInLayout = false;  // the padding was measured from the outer edge
        size(node, s.b);
        [node.paddingTop, node.paddingRight, node.paddingBottom, node.paddingLeft] = s.l.p;
        node.itemSpacing = s.l.g; node.primaryAxisAlignItems = s.l.a; node.counterAxisAlignItems = s.l.c;
    }
    for (const kid of s.kids || []) {
        const made = kid.slot && G.master ? await slotted(kid, node) : await G.build(kid);
        if (!made) continue;
        if (made.parent !== node) node.appendChild(made);
        settle(made, kid);
        if (kid.prop) G.refs.push([made, 'characters', kid.prop, 'TEXT', kid.v]);
        if (kid.swap) G.refs.push([made, 'mainComponent', kid.swap, 'INSTANCE_SWAP', G.ledger.icons[kid.i.replace(':', '-')]]);
        if (kid.show) G.refs.push([made, 'visible', kid.show, 'BOOLEAN', true]);
    }
    if (s.hugs) for (const [k, on] of [['layoutSizingHorizontal', s.hugs[0]], ['layoutSizingVertical', s.hugs[1]]]) if (on) try { node[k] = 'HUG'; } catch (e) { /* a child fills it */ }
    return node;
};
const slotted = async (s, parent) => {  // a slot must be created by the component itself, then moved where it belongs
    const slot = G.master.createSlot();
    parent.appendChild(slot);
    await G.build({...s, n: s.slot, slot: null}, slot);
    G.slots.push([slot, s.slot]);
    return slot;
};
G.set = async (job, page) => {
    const variants = [], refs = []; G.slots = []; G.exposed = [];
    for (const v of job.variants) {
        const c = figma.createComponent(); G.master = c; G.refs = [];
        await G.build(v.spec, c); c.name = keyOf(v.v) || job.name;
        variants.push(c); refs.push(...G.refs);
    }
    G.master = null;
    let owner = variants[0];
    if (variants.length > 1 || keyOf(job.variants[0].v)) {
        owner = figma.combineAsVariants(variants, page); owner.name = job.name;
        const last = Object.keys(job.variants[0].v).pop(), rows = {};
        variants.forEach((c, i) => { const {[last]: _, ...rest} = job.variants[i].v; (rows[keyOf(rest)] = rows[keyOf(rest)] || []).push(c); });
        const widths = []; Object.values(rows).forEach(r => r.forEach((c, i) => widths[i] = Math.max(widths[i] || 0, c.width)));
        let y = 24; for (const r of Object.values(rows)) { let x = 24; r.forEach((c, i) => { c.x = x; c.y = y; x += widths[i] + 24; }); y += Math.max(...r.map(c => c.height)) + 24; }
        owner.resize(widths.reduce((a, b) => a + b + 24, 24), y);
        owner.fills = [paint(job.surface || 'app/window')]; owner.cornerRadius = 12; owner.strokes = [paint(job.surface ? 'shell/separator' : 'border/subtle')];
    }
    owner.description = job.description || '';
    for (const n of G.exposed) n.isExposedInstance = true;
    for (const [slot, name] of G.slots) {  // a slot is named by its property
        const key = slot.componentPropertyReferences.slotContentId;
        if (key.split('#')[0] !== name) owner.editComponentProperty(key, {name});
    }
    const keys = {};
    for (const [node, field, prop, type, value] of refs) if (!keys[prop]) keys[prop] = owner.addComponentProperty(prop, type, value === undefined ? '' : value);
    for (const [node, field, prop] of refs) node.componentPropertyReferences = {...(node.componentPropertyReferences || {}), [field]: keys[prop]};
    const props = {}; for (const k of Object.keys(owner.componentPropertyDefinitions)) props[k.split('#')[0]] = k;
    const ids = {}; variants.forEach((c, i) => ids[keyOf(job.variants[i].v)] = c.id);
    return {owner, entry: {id: owner.id, variants: ids, props}};
};
/*FOUNDATIONS*/
return G;
})()
