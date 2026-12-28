// node tests/fake_figma.js SCRIPT: runs the reader on a tiny invented file and prints its answers, so that two copies can be compared.
const source = require('fs').readFileSync(process.argv[2], 'utf8').replace(/^const ASK = .*$/m, '');
const box = (id, name, extra = {}) => ({id, name, type: 'FRAME', visible: true, width: 100, height: 50, x: 4, y: 8, opacity: 1, fills: [{type: 'SOLID', color: {r: 1, g: 0, b: 0}}], getSharedPluginData: () => '', ...extra});
const text = {...box('1:2', 'Title'), type: 'TEXT', characters: 'Hello', fontName: {family: 'Ubuntu', style: 'Bold'}, fontSize: 11};
const page = (name, children) => ({name, children, loadAsync: async () => {}, getSharedPluginData: () => ''});
const variable = {id: 'v1', name: 'shell/menu', valuesByMode: {m: {r: 0, g: 0, b: 0}}};
const figma = {
    mixed: Symbol(),
    root: {children: [page('Cover', []), page('Desktop', [box('1:1', 'Screen', {children: [text], layoutMode: 'VERTICAL', itemSpacing: 6})])], getSharedPluginData: (_k, key) => key === 'tokens0' ? '{"shell/menu":"#ffffffff"}' : ''},
    variables: {getLocalVariablesAsync: async () => [variable], getLocalVariableCollectionsAsync: async () => [{variableIds: ['v1'], modes: [{modeId: 'm'}]}]},
    getLocalTextStylesAsync: async () => [], getLocalEffectStylesAsync: async () => [],
    getNodeByIdAsync: async id => figma.root.children[1].children.find(n => n.id === id),
};
const run = new (Object.getPrototypeOf(async () => {}).constructor)('figma', 'ASK', source);
(async () => {
    for (const ask of [{what: 'tokens'}, {what: 'pages'}, {what: 'changes', page: 'Desktop'}, {what: 'node', id: '1:1'}, {what: 'changes', page: 'No'}])
        console.log(JSON.stringify(await run(figma, ask)));
})();
