// node tests/fake_figma.js SCRIPT: runs the reader on a tiny invented file and prints its answers, so that two copies can be compared.
const source = require('fs').readFileSync(process.argv[2], 'utf8').replace(/^const ASK = .*$/m, '');
const box = (id, name, extra = {}) => ({id, name, type: 'FRAME', visible: true, width: 100, height: 50, x: 4, y: 8, opacity: 1, fills: [{type: 'SOLID', color: {r: 1, g: 0, b: 0}}], getSharedPluginData: () => '', ...extra});
const text = {...box('1:2', 'Title'), type: 'TEXT', characters: 'Hello', fontName: {family: 'Ubuntu', style: 'Bold'}, fontSize: 11};
const page = (name, children) => ({name, children, loadAsync: async () => {}, getSharedPluginData: () => ''});
// A screen that remembers its layers; then someone put the side bar after the content.
const digest = t => { let h = 5381; for (let i = 0; i < t.length; i++) h = (h * 33 ^ t.charCodeAt(i)) >>> 0; return h.toString(36); };
const kid = name => box(`2:${name}`, name), screen = box('2:1', 'Window', {children: [kid('Content'), kid('Sidebar')]});
const look = name => digest(JSON.stringify([name, {at: '4 8', width: 100, height: 50, background: '#ff0000ff'}]));
screen.getSharedPluginData = (_k, key) => key === 'marks0' ? JSON.stringify([digest(JSON.stringify(['Window', {width: 100, height: 50, background: '#ff0000ff'}])), look('Window > Sidebar'), look('Window > Content')]) : '';
const files = {...page('Files', [screen]), getSharedPluginData: (_k, key) => key === 'names0' ? '["Window"]' : ''};
screen.parent = {type: 'PAGE'};
const variable = {id: 'v1', name: 'shell/menu', valuesByMode: {m: {r: 0, g: 0, b: 0}}};
const linked = {id: 'v2', name: 'text/main', valuesByMode: {m: {type: 'VARIABLE_ALIAS', id: 'elsewhere'}}};  // follows a variable of another library
const figma = {
    mixed: Symbol(),
    root: {children: [page('Cover', []), page('Desktop', [box('1:1', 'Screen', {children: [text], layoutMode: 'VERTICAL', itemSpacing: 6})]), files], getSharedPluginData: (_k, key) => key === 'tokens0' ? '{"shell/menu":"#ffffffff","text/main":"library variable elsewhere"}' : ''},
    variables: {getLocalVariablesAsync: async () => [variable, linked], getVariableByIdAsync: async () => null, getLocalVariableCollectionsAsync: async () => [{variableIds: ['v1', 'v2'], modes: [{modeId: 'm'}]}]},
    getLocalTextStylesAsync: async () => [], getLocalEffectStylesAsync: async () => [],
    getNodeByIdAsync: async id => figma.root.children[1].children.find(n => n.id === id),
};
const run = new (Object.getPrototypeOf(async () => {}).constructor)('figma', 'ASK', source);
(async () => {
    for (const ask of [{what: 'tokens'}, {what: 'pages'}, {what: 'changes', page: 'Desktop'}, {what: 'node', id: '1:1'}, {what: 'changes', page: 'No'}, {what: 'changes', page: 'Files'}, {what: 'changes', page: ['Files', 'Desktop']}])
        console.log(JSON.stringify(await run(figma, ask)));
})();
