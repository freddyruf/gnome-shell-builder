// Added to the builder: variables, styles, icons and the pages they live on.
G.page = async name => {
    let page = figma.root.children.find(p => p.name === name);
    if (!page) { page = figma.createPage(); page.name = name; }
    await figma.setCurrentPageAsync(page);
    return page;
};
G.pages = names => {  // creates and orders all the pages
    const made = names.map(name => { let p = figma.root.children.find(p => p.name === name); if (!p) { p = figma.createPage(); p.name = name; } return p; });
    made.forEach((p, i) => figma.root.insertChild(i, p));
    return made.map(p => [p.name, p.id]);
};
G.variables = async job => {
    const collections = await figma.variables.getLocalVariableCollectionsAsync(), all = await figma.variables.getLocalVariablesAsync();
    const collection = (name, modes) => {
        let c = collections.find(c => c.name === name);
        if (!c) { c = figma.variables.createVariableCollection(name); collections.push(c); c.renameMode(c.modes[0].modeId, modes[0]); modes.slice(1).forEach(m => c.addMode(m)); }
        return c;
    };
    const put = (c, name, type, values, scopes) => {
        const v = all.find(v => v.name === name && v.variableCollectionId === c.id) || figma.variables.createVariable(name, c, type);
        values.forEach((x, i) => v.setValueForMode(c.modes[Math.min(i, c.modes.length - 1)].modeId, x));
        v.scopes = scopes; v.setVariableCodeSyntax('WEB', `var(--${name.replaceAll('/', '-')})`);
        return v;
    };
    const made = {};
    let n = 0;
    for (const [collectionName, colors] of Object.entries(job.colors)) {
        const c = collection(collectionName, ['Light', 'Dark']);
        for (const [name, [light, dark]] of Object.entries(colors)) {
            const group = name.split('/')[0];
            made[name] = put(c, name, 'COLOR', [rgba(light), rgba(dark)], group === 'text' ? ['TEXT_FILL', 'SHAPE_FILL'] : group === 'border' ? ['STROKE_COLOR', 'SHAPE_FILL', 'FRAME_FILL'] : ['FRAME_FILL', 'SHAPE_FILL', 'TEXT_FILL', 'STROKE_COLOR']); n++;
        }
    }
    // Days and flat buttons have the colour of the menu they lie on: they follow it until someone draws them another one.
    if (made['shell/calendar']) collection('Shell colors', ['Light', 'Dark']).modes.forEach(m => made['shell/calendar'].setValueForMode(m.modeId, figma.variables.createVariableAlias(made['shell/menu'])));
    const shape = collection('Shape', ['Default']);
    for (const [name, value] of Object.entries(job.radii)) { put(shape, name, 'FLOAT', [value], ['CORNER_RADIUS']); n++; }
    return n;
};
G.textStyles = async job => {
    const have = await figma.getLocalTextStylesAsync(), effects = await figma.getLocalEffectStylesAsync();
    for (const [key, {name, line}] of Object.entries(job.type)) {
        const [family, px, weight] = key.split('|'), s = have.find(s => s.name === name) || figma.createTextStyle();
        s.name = name; s.fontName = await font(family, +weight); s.fontSize = +px; s.lineHeight = {unit: 'PIXELS', value: line};
        s.description = `CSS: font: ${weight} ${+(px * .75).toFixed(1)}pt "${family}"` + (key.endsWith('lines') ? '; line-height: 140%' : '');
    }
    for (const [name, list] of Object.entries(job.effects)) {
        const s = effects.find(s => s.name === name) || figma.createEffectStyle();
        s.name = name; s.effects = list.map(([c, x, y, blur, spread, inner]) => ({type: inner ? 'INNER_SHADOW' : 'DROP_SHADOW', visible: true, blendMode: 'NORMAL', offset: {x, y}, radius: blur, spread, color: rgba(c), ...(inner ? {} : {showShadowBehindNode: false})}));
    }
    return [Object.keys(job.type).length, Object.keys(job.effects).length];
};
G.iconSet = async (icons, columns = 24) => {  // {name: [svg, symbolic]} on the current page
    const page = figma.currentPage, have = new Set(page.children.map(c => c.name)), bad = [];
    let n = page.children.filter(c => c.type === 'COMPONENT').length;
    for (const [name, [svg, symbolic]] of Object.entries(icons)) {
        const old = page.children.find(c => c.name === 'icon/' + name);
        if (old && symbolic === 'png') {  // the new picture goes in the old component: the instances keep it
            for (const k of [...old.children]) k.remove();
            old.fills = [{type: 'IMAGE', imageHash: figma.createImage(bytesOf(svg)).hash, scaleMode: 'FIT'}];
        }
        if (old) continue;
        try {
            if (symbolic === 'png') {
                const c = figma.createComponent(), hash = figma.createImage(bytesOf(svg)).hash;
                c.name = 'icon/' + name; c.resize(32, 32); c.fills = [{type: 'IMAGE', imageHash: hash, scaleMode: 'FIT'}];
                c.x = (n % columns) * 72; c.y = Math.floor(n / columns) * 72; n++;
                continue;
            }
            const drawing = figma.createNodeFromSvg(svg), c = figma.createComponent();
            c.name = 'icon/' + name; c.resize(drawing.width, drawing.height); c.fills = []; c.clipsContent = true;
            for (const k of [...drawing.children]) { const {x, y} = k; c.appendChild(k); k.x = x; k.y = y; }
            drawing.remove();
            for (const g of c.findAll(n => n.type === 'GROUP' || n.type === 'FRAME')) if (g.opacity === 1 && g.parent) figma.ungroup(g);
            const shapes = c.findAll(n => n.type === 'VECTOR');
            if (symbolic && shapes.length > 1 && shapes.length === c.children.length && shapes.every(v => v.opacity === 1 && !v.strokes.length && v.fills.length === 1 && v.fills[0].opacity === 1)) figma.flatten(shapes, c);
            for (const k of c.findAll(() => true)) {
                if ('constraints' in k) k.constraints = {horizontal: 'SCALE', vertical: 'SCALE'};
                if (symbolic && 'fills' in k && k.fills.length && k.type !== 'FRAME') { const o = k.fills[0].opacity; k.fills = [paint('text/primary')]; if (o < 1) k.opacity *= o; }
                if (symbolic && 'strokes' in k && k.strokes.length) k.strokes = [paint('text/primary')];
            }
            c.x = (n % columns) * 72; c.y = Math.floor(n / columns) * 72; n++;
        } catch (e) { bad.push(name + ': ' + e.message); }
    }
    return {total: n, bad};
};
G.scan = async (pages, wanted) => {  // finds what is already in the file
    const ledger = {icons: {}, components: {}}, want = wanted && new Set(wanted);
    for (const p of figma.root.children) {
        if (!pages.some(name => p.name.startsWith(name))) continue;
        await p.loadAsync();
        for (const n of p.children) {
            if (n.type === 'COMPONENT' && n.name.startsWith('icon/')) ledger.icons[n.name.slice(5)] = n.id;
            else if ((n.type === 'COMPONENT' || n.type === 'COMPONENT_SET') && (!want || want.has(n.name))) {
                const props = {}, variants = {};
                for (const k of Object.keys(n.componentPropertyDefinitions)) props[k.split('#')[0]] = k;
                if (n.type === 'COMPONENT') variants[''] = n.id; else for (const v of n.children) variants[v.name] = v.id;
                ledger.components[n.name] = {id: n.id, props, variants};
            }
        }
    }
    return ledger;
};
G.sets = async job => {  // builds component sets on the current page and stacks them in columns
    const page = figma.currentPage, made = [], t = Date.now();
    for (const each of job.sets) {
        const old = page.children.find(n => n.name === each.name && n.type.startsWith('COMPONENT'));
        if (old) { made.push([each.name, 'kept']); continue; }
        const {owner, entry} = await G.set(each, page);
        G.ledger.components[each.name] = entry;
        made.push([each.name, owner.id, entry.variants ? Object.keys(entry.variants).length : 1]);
    }
    G.stack(page);
    return {made, notes: [...new Set(G.notes)], ms: Date.now() - t};
};
G.clear = names => names.forEach(name => { const old = figma.currentPage.children.filter(n => n.name === name && n.type.startsWith('COMPONENT')); old.forEach(n => n.remove()); });
G.stack = (page, width = 4200, gap = 96) => {  // rows of sets, like words on lines
    let x = 0, y = 0, tall = 0;
    for (const n of page.children) {
        if (!n.type.startsWith('COMPONENT') || n.name.startsWith('icon/')) continue;
        if (x && x + n.width > width) { x = 0; y += tall + gap; tall = 0; }
        n.x = x; n.y = y; x += n.width + gap; tall = Math.max(tall, n.height);
    }
};
G.sheets = async () => {  // the page that shows every variable and style
    await G.page('Foundations');
    const page = figma.currentPage, col = (way, gap, props = {}) => { const f = figma.createAutoLayout(way, {itemSpacing: gap}); f.fills = []; Object.assign(f, props); return f; };
    for (const n of [...page.children]) n.remove();
    const styles = await figma.getLocalTextStylesAsync(), byName = Object.fromEntries(styles.map(s => [s.name, s]));
    const words = async (parent, text, style, colour = 'text/primary') => { const n = figma.createText(); await n.setTextStyleIdAsync(byName[style].id); n.characters = text; n.fills = [paint(colour)]; parent.appendChild(n); return n; };
    const sheet = async (name, wide) => {
        const f = col('VERTICAL', 28, {name, cornerRadius: 12}); f.paddingLeft = f.paddingRight = f.paddingTop = f.paddingBottom = 48; f.resize(wide, 100); f.primaryAxisSizingMode = 'AUTO'; f.fills = [paint('app/window')];
        page.appendChild(f); await words(f, name, 'large-title'); return f;
    };
    const grid = (parent, gap, below) => { const f = col('HORIZONTAL', gap, {name: 'Samples', layoutWrap: 'WRAP'}); f.counterAxisSpacing = below; parent.appendChild(f); f.layoutSizingHorizontal = 'FILL'; return f; };
    const all = await figma.variables.getLocalVariablesAsync(), colours = all.filter(v => v.resolvedType === 'COLOR'), collections = await figma.variables.getLocalVariableCollectionsAsync();
    const light = await sheet('Colors', 1376);
    for (const c of collections) for (const group of [...new Set(colours.filter(v => v.variableCollectionId === c.id).map(v => v.name.split('/')[0]))]) {
        const box = col('VERTICAL', 12, {name: group}); light.appendChild(box); box.layoutSizingHorizontal = 'FILL';
        await words(box, group === 'derived' ? 'derived: the results of transparent colors, one per pair' : group, 'title-4');
        const samples = grid(box, 16, 16);
        for (const v of colours.filter(v => v.variableCollectionId === c.id && v.name.split('/')[0] === group)) {
            const one = col('VERTICAL', 4, {name: v.name}), r = figma.createRectangle(); r.name = 'Sample'; r.resize(200, 48); r.cornerRadius = 6; r.fills = [figma.variables.setBoundVariableForPaint({type: 'SOLID', color: {r: 0, g: 0, b: 0}}, 'color', v)]; r.strokes = [paint('border/control')];
            one.appendChild(r); await words(one, v.name, 'caption-heading'); if (group !== 'derived') await words(one, v.codeSyntax.WEB || '', 'caption', 'text/dimmed'); samples.appendChild(one);
        }
    }
    const dark = light.clone(); page.appendChild(dark); dark.x = light.width + 64; dark.name = 'Colors · Dark'; dark.children[0].characters = 'Colors, dark'; light.name = 'Colors · Light'; light.children[0].characters = 'Colors, light'; await G.dark(dark);
    const type = await sheet('Type', 1500); type.x = dark.x + dark.width + 64;
    for (const s of styles) { const row = col('HORIZONTAL', 24, {name: s.name, counterAxisAlignItems: 'BASELINE'}); type.appendChild(row); await words(row, s.name, s.name); await words(row, `${s.fontName.family} ${s.fontName.style} · ${+s.fontSize.toFixed(1)} / ${Math.round(s.lineHeight.value * 10) / 10}`, 'caption', 'text/dimmed'); }
    const radius = await sheet('Radius', 1200); radius.x = type.x + type.width + 64; const corners = grid(radius, 24, 24);
    for (const v of all.filter(v => v.resolvedType === 'FLOAT').sort((a, b) => Object.values(a.valuesByMode)[0] - Object.values(b.valuesByMode)[0])) {
        const one = col('VERTICAL', 8, {name: v.name}), r = figma.createRectangle(); r.name = 'Sample'; r.resize(144, 144); r.fills = [paint('fill/25-track-pressed')];
        for (const k of ['topLeftRadius', 'topRightRadius', 'bottomRightRadius', 'bottomLeftRadius']) r.setBoundVariable(k, v);
        one.appendChild(r); await words(one, v.name, 'caption-heading'); corners.appendChild(one);
    }
    const shadows = await sheet('Shadows', 1200); shadows.x = radius.x; shadows.y = radius.height + 64; const cast = grid(shadows, 40, 48);
    for (const s of await figma.getLocalEffectStylesAsync()) {
        const one = col('VERTICAL', 24, {name: s.name, clipsContent: false}), r = figma.createFrame(); r.name = 'Sample'; r.resize(240, 104); r.cornerRadius = 12; r.fills = [paint('app/window')]; r.clipsContent = true; await r.setEffectStyleIdAsync(s.id);
        one.appendChild(r); await words(one, s.name, 'caption-heading'); cast.appendChild(one);
    }
    cast.clipsContent = false;
    return page.children.map(n => [n.name, n.id, Math.round(n.width), Math.round(n.height)]);
};
G.dark = async node => {
    for (const c of await figma.variables.getLocalVariableCollectionsAsync()) { const mode = c.modes.find(m => m.name === 'Dark'); if (mode) node.setExplicitVariableModeForCollection(c, mode.modeId); }
    for (const n of node.findAll(n => n.type === 'INSTANCE' && n.name === 'Wallpaper')) n.setProperties({Scheme: 'Dark'});
    for (const n of node.findAll(n => n.type === 'RECTANGLE' && n.fills.length && G.twins[n.fills[0].imageHash])) n.fills = [{type: 'IMAGE', imageHash: G.twins[n.fills[0].imageHash], scaleMode: 'FILL'}];
};
G.wallpaper = async job => {  // the two pictures behind everything, as one component
    const made = Object.entries(job.pictures).map(([scheme, data]) => {
        const c = figma.createComponent(); c.name = 'Scheme=' + scheme; c.resize(1920, 1080);
        c.fills = [{type: 'IMAGE', imageHash: figma.createImage(bytesOf(data)).hash, scaleMode: 'FILL'}]; return c;
    });
    const set = figma.combineAsVariants(made, figma.currentPage); set.name = 'Wallpaper'; set.description = job.description;
    made.forEach((c, i) => { c.x = 24 + i * 1944; c.y = 24; }); set.resize(24 + made.length * 1944, 1128); set.fills = []; set.cornerRadius = 12;
    G.stack(figma.currentPage);
    return [set.id];
};
G.screens = async job => {  // the windows of one app, in rows under a title
    const page = figma.currentPage, t = Date.now(), made = [], ROW = job.row || 4600, GAP = 120;
    if (!job.part) for (const n of [...page.children]) n.remove();
    let y = page.children.reduce((m, n) => Math.max(m, n.y + n.height), 0) + (page.children.length ? GAP : 0), x = 0, tall = 0;
    const words = async (v, px, weight, color) => { const n = figma.createText(); n.fontName = await font('Ubuntu Sans', weight); n.characters = v; n.fontSize = px; n.fills = [paint(color)]; page.appendChild(n); return n; };
    if (!job.part) { const n = await words(job.title, 64, 700, 'text/primary'); n.x = 0; n.y = 0; n.name = 'Page title'; y = n.height + 72; }
    const place = async (node, s) => {
        if (x && x + node.width > ROW) { x = 0; y += tall + GAP; tall = 0; }
        const tag = await words(s.name + (s.how && s.how !== 'step' && s.how !== s.name ? '   ' + s.how : ''), 16, 500, 'text/dimmed'); tag.name = 'Caption'; tag.x = x; tag.y = y; if (tag.width > 700) { tag.textAutoResize = 'HEIGHT'; tag.resize(700, tag.height); }
        node.x = x; node.y = y + 36; x += Math.max(node.width, tag.width) + GAP; tall = Math.max(tall, node.height + 36);
        made.push([s.name, node.id, node.x, node.y, Math.round(node.width), Math.round(node.height)]);
    };
    for (const s of job.screens) {
        const node = await G.build(s.spec);
        if (!node) { G.notes.push('nothing in ' + s.name); continue; }
        page.appendChild(node); node.name = s.name;
        await place(node, s);
        if (s.dark) { const twin = node.clone(); await G.dark(twin); twin.name = s.name + ' · Dark'; await place(twin, {...s, name: twin.name}); }
    }
    return {made, notes: [...new Set(G.notes)], ms: Date.now() - t};
};
