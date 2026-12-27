// Goes after the functions of read-figma.js: stores Ubuntu's own values in the template, so that the skill can tell what a designer changed. Run it last, a few pages at a time.
const keep = (node, key, value) => { const text = JSON.stringify(value); for (let i = 0; i * 25000 < text.length || i < 9 && node.getSharedPluginData(KEY, key + i); i++) node.setSharedPluginData(KEY, key + i, text.slice(i * 25000, (i + 1) * 25000)); return text.length; };
if (!PAGES.length) return keep(figma.root, 'tokens', await tokens());
const out = {};
for (const page of figma.root.children.filter(p => PAGES.includes(p.name))) {
    await page.loadAsync();
    let size = keep(page, 'names', drawn(page).map(n => n.name));
    for (const node of drawn(page)) {
        const now = await layers(node);
        size += keep(node, 'marks', marks(now));
        if (page.name.startsWith('Components')) size += keep(node, 'layers', now);
    }
    out[page.name] = size;
}
return out;
