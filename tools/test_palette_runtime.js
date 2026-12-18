#!/usr/bin/env node
"use strict";
/**
 * AL15 Hybrid (Prototyp) - Ende-zu-Ende-Test ohne Geraet und ohne Node-RED-Installation
 *
 *   node test_hybrid.js <flows_hybrid.json> <pfad/zu/node-red-contrib-al15>
 *
 * - startet ein IoT-Core-Mock (getdatamulti fuer jede angefragte Adresse)
 * - laedt die ECHTEN Nodes der Palette (al15-config, al15-input, al15-get-data)
 * - fuehrt den Flow "Poll-Klassen" und die Port-Flows ab "<- Poll-Klassen" mit einer
 *   kleinen Node-RED-Laufzeit aus (inject, function, link out/in, catch, debug)
 * - prueft global.AL15.Port<n>.in: Startwerte, konstante Werte, Aenderungen,
 *   quality 'bad' bei Ausfall, Erholung, Anfragen pro Sekunde am Master
 */
const fs = require("fs");
const path = require("path");
const http = require("http");
const vm = require("vm");
const EventEmitter = require("events");

const [flowsFile, paletteDir] = process.argv.slice(2);
if (!flowsFile || !paletteDir) { console.error("Aufruf: node test_hybrid.js <flows_hybrid.json> <palette-dir>"); process.exit(2); }
const flows = JSON.parse(fs.readFileSync(flowsFile, "utf8"));

// ------------------------------------------------------------------ IoT-Core mock
const T0 = Date.now();
const mock = { offline: false, getdatamulti: 0, paths: 0 };
// first data point of every AL15 in (and every *Temperature) changes, all others stay constant
const CHANGING = new Set(flows.filter(n => n.type === "al15-input" && n.points && n.points.length).map(n => n.points[0].path));
function mockValue(p) {
    if (CHANGING.has(p) || /Temperature$/.test(p)) return 20 + (Math.floor((Date.now() - T0) / 300) % 5);  // changes every 300 ms
    if (/pdin$/.test(p)) return "00FA0102";                                                // constant string
    if (/iqin$/.test(p)) return 0;                                                         // constant 0
    return 1.5;                                                                            // constant number
}
const server = http.createServer((req, res) => {
    let body = "";
    req.on("data", c => { body += c; });
    req.on("end", () => {
        if (mock.offline) { req.socket.destroy(); return; }
        const r = JSON.parse(body || "{}");
        let out = { code: 400 };
        if (r.adr === "/getdatamulti") {
            mock.getdatamulti++;
            const d = {};
            for (const p of (r.data && r.data.datatosend) || []) { mock.paths++; d[p] = { code: 200, data: mockValue(p) }; }
            out = { code: 200, data: d };
        } else if (r.adr === "/gettree") {
            out = { code: 200, data: { identifier: "mock", subs: [] } };
        }
        res.writeHead(200, { "content-type": "application/json" });
        res.end(JSON.stringify(Object.assign({ cid: r.cid }, out)));
    });
});

// ------------------------------------------------------------------ mini Node-RED runtime
const GLOBAL = {};
const instances = new Map();
const types = new Map();
const debugMsgs = [];
const errors = [];
const timers = [];
const clone = m => (typeof structuredClone === "function" ? structuredClone(m) : JSON.parse(JSON.stringify(m)));

function deliver(id, msg) {
    const n = instances.get(id);
    if (!n) return;
    setImmediate(() => {
        const done = err => { if (err) reportError(n, err, msg); };
        const send = m => n.send(m);
        try { n.emit("input", msg, send, done); } catch (e) { reportError(n, e, msg); }
    });
}
function reportError(node, err, msg) {
    const m = clone(msg || {});
    m.error = { message: String((err && err.message) || err), source: { id: node.id, type: node.type, name: node.name } };
    errors.push(`${node.type}${node.name ? " '" + node.name + "'" : ""}: ${m.error.message}`);
    for (const c of instances.values()) {
        if (c.type === "catch" && (c.config.scope || []).includes(node.id)) c.send(m);
    }
}
function createNode(node, config) {
    EventEmitter.call(node);
    for (const k of Object.getOwnPropertyNames(EventEmitter.prototype)) if (k !== "constructor") node[k] = EventEmitter.prototype[k];
    Object.assign(node, { id: config.id, type: config.type, name: config.name, z: config.z, config, wires: config.wires || [], credentials: {} });
    node.status = s => { node._status = s; };
    node.warn = t => console.log(`  [warn] ${node.type} ${node.name || ""}: ${t}`);
    node.log = () => {};
    node.error = (t, msg) => reportError(node, t, msg);
    node.send = msg => {
        const outs = Array.isArray(msg) ? msg : [msg];
        outs.forEach((m, i) => {
            if (m === null || m === undefined) return;
            for (const w of node.wires[i] || []) (Array.isArray(m) ? m : [m]).forEach(x => deliver(w, clone(x)));
        });
    };
}
const RED = {
    nodes: {
        createNode,
        registerType: (t, ctor) => types.set(t, ctor),
        getNode: id => instances.get(id),
        getCredentials: () => ({})
    },
    httpAdmin: { get() {}, post() {} },
    auth: { needsPermission: () => (req, res, next) => next() }
};
for (const f of ["al15-config", "al15-input", "al15-get-data"]) require(path.resolve(paletteDir, "nodes", f + ".js"))(RED);

function Builtin(config) {
    RED.nodes.createNode(this, config);
    const node = this, c = config;
    if (c.type === "inject") {
        const fire = () => node.send({ payload: Date.now(), topic: c.topic || "" });
        if (c.once) timers.push(setTimeout(fire, Number(c.onceDelay || 0.1) * 1000));
        if (c.repeat) timers.push(setInterval(fire, Number(c.repeat) * 1000));
    } else if (c.type === "function") {
        const ctx = {};
        const fn = new vm.Script(`(function(msg, node, context, flow, global, env){\n${c.func}\n})`, { filename: c.name });
        const run = fn.runInNewContext({ Date, Math, JSON, Object, Array, String, Number, Set, Map, isNaN, console });
        const api = {
            node: { status: node.status, warn: node.warn, error: node.error, log: () => {}, id: node.id, name: node.name },
            context: { get: k => ctx[k], set: (k, v) => { ctx[k] = v; } },
            global: { get: k => GLOBAL[k], set: (k, v) => { GLOBAL[k] = v; } }
        };
        node.on("input", (msg, send, done) => {
            const r = run(msg, api.node, api.context, api.context, api.global, { get: () => undefined });
            if (r !== null && r !== undefined) send(r);
            done();
        });
    } else if (c.type === "link out") {
        node.on("input", msg => (c.links || []).forEach(l => deliver(l, clone(msg))));
    } else if (c.type === "link in" || c.type === "catch") {
        node.on("input", msg => node.send(msg));
    } else if (c.type === "debug") {
        node.on("input", msg => debugMsgs.push(msg));
    }
}
["inject", "function", "link out", "link in", "catch", "debug"].forEach(t => types.set(t, Builtin));

// which nodes: config nodes, the whole poll tab, port flows from "<- Poll-Klassen" on
const byId = new Map(flows.map(n => [n.id, n]));
const pollTab = flows.find(n => n.type === "tab" && /poll/i.test(n.label));
const pick = new Set(flows.filter(n => n.type === "al15-config" || (pollTab && n.z === pollTab.id)).map(n => n.id));
const stack = flows.filter(n => n.type === "link in" && /poll/i.test(n.name || "")).map(n => n.id);
while (stack.length) {
    const id = stack.pop();
    if (pick.has(id) && byId.get(id).type !== "link in") continue;
    pick.add(id);
    for (const o of byId.get(id).wires || []) for (const w of o) if (!pick.has(w)) stack.push(w);
}

// ------------------------------------------------------------------ scenario
const wait = ms => new Promise(r => setTimeout(r, ms));
let failed = 0;
const check = (ok, text) => { console.log(`  ${ok ? "OK  " : "FAIL"} ${text}`); if (!ok) failed++; };
function portValues() {
    const all = GLOBAL.AL15 || {};
    const out = {};
    for (const [k, v] of Object.entries(all)) if (/^Port\d+$/.test(k) && v.in) for (const [n, e] of Object.entries(v.in)) out[k + "." + n] = e;
    return out;
}

(async () => {
    await new Promise(r => server.listen(0, "127.0.0.1", r));
    const url = `http://127.0.0.1:${server.address().port}`;
    const urlsExpected = new Set();
    for (const n of flows) {
        if (n.type === "al15-config") n.baseUrl = url;
        if (n.type === "al15-input") n.points.forEach(p => urlsExpected.add(p.path));
    }
    const snapMs = Math.max(...flows.filter(n => n.type === "inject" && /Snapshot/.test(n.name || "")).map(n => Number(n.repeat) * 1000));
    // config nodes first (like Node-RED)
    const order = [...pick].map(id => byId.get(id)).sort((a, b) => (a.type === "al15-config" ? -1 : 0) - (b.type === "al15-config" ? -1 : 0));
    let skipped = 0;
    for (const c of order) {
        const T = types.get(c.type);
        if (!T) { skipped++; continue; }
        const n = new T(c);
        if (!n.id) RED.nodes.createNode(n, c);
        instances.set(c.id, n);
    }
    console.log(`Mock ${url} | ${instances.size} Nodes geladen, ${skipped} ignoriert (tab/comment) | ${urlsExpected.size} Adressen | Snapshot ${snapMs} ms`);

    console.log("Phase 1: online");
    await wait(snapMs + 1500);
    let v = portValues();
    const names = Object.keys(v);
    // 2.4+: Poll-Klassen liefern auch DIO und pdout-Istwerte (nicht unter .in) -> Adresse irgendwo in global.AL15
    const seen = new Set();
    (function walk(o, d) { if (!o || typeof o !== "object" || d > 8) return;
        for (const [k, x] of Object.entries(o)) { if (k.startsWith("/")) seen.add(k); if (typeof x === "string" && x.startsWith("/")) seen.add(x); walk(x, d + 1); } })(GLOBAL.AL15, 0);
    // 2.4: Abnehmer "poll class -> read DIO / read pdout actual values" legen Werte unter Namen ab (pdout erst nach Init)
    const piggy = new Set();
    for (const n of flows) if (n.type === "function" && /^poll class -> |^Poll-Klasse -> /.test(n.name || ""))
        for (const m of (n.func || "").matchAll(/"(\/iolinkmaster\/[^"]+)"/g)) piggy.add(m[1]);
    const dio = Object.entries(GLOBAL.AL15 || {}).filter(([k, x]) => /^Port\d+$/.test(k) && x && (x.dio || x.mode !== undefined || x.dioTs)).length;
    if (piggy.size) check(dio > 0, `2.4-Abnehmer Digital I/O versorgt (${dio} Port(s) mit DIO-Daten, ${piggy.size} Adressen ueber Abnehmer)`);
    const missing = [...urlsExpected].filter(u => !piggy.has(u) && !seen.has(u) && !names.some(k => v[k].adr === u));
    check(missing.length === 0, `alle Adressen in global.AL15 angekommen (${urlsExpected.size - missing.length}/${urlsExpected.size}, davon ${names.length} unter Port<n>.in)` + (missing.length ? " fehlt: " + missing.slice(0, 4).join(", ") : ""));
    check(names.every(k => v[k].quality === "good"), "alle quality 'good'");
    const isChanging = k => CHANGING.has(v[k].adr) || /Temperature$/.test(v[k].adr || "");
    const constKey = names.find(k => !isChanging(k));
    if (constKey) check(v[constKey].value !== null && v[constKey].value !== undefined, `konstanter Wert vorhanden (${constKey} = ${JSON.stringify(v[constKey].value)}) - kommt nur ueber den Snapshot`);
    else console.log("  --   kein konstanter Wert im Flow (nur sich aendernde Werte)");
    const tempKey = names.find(isChanging);
    const ev = Object.values((GLOBAL.AL15 || {}).poll || {}).map(s => s.events || {});
    check(ev.some(e => e.change > 0), `Aenderungen ueber AL15 in (${ev.map(e => e.change).join("/")})`);
    const g0 = mock.getdatamulti, t0 = Date.now();
    await wait(2000);
    const rate = (mock.getdatamulti - g0) / ((Date.now() - t0) / 1000);
    const expect = flows.filter(n => n.type === "al15-input").reduce((s, n) => s + 1000 / n.points[0].interval, 0);
    check(rate <= expect * 1.15 + 0.6, `Anfragen am Master: ${rate.toFixed(1)} getdatamulti/s (Takte allein: ${expect.toFixed(1)}/s) - Snapshot ohne Zusatzlast`);
    v = portValues();
    check(tempKey && v[tempKey].quality === "good", `${tempKey} = ${tempKey && v[tempKey].value}`);

    console.log("Phase 2: Master nicht erreichbar");
    mock.offline = true;
    await wait(snapMs + 2500);
    v = portValues();
    check(Object.values(v).every(e => e.quality === "bad"), `alle quality 'bad' (${Object.values(v).filter(e => e.quality === "bad").length}/${names.length})`);

    console.log("Phase 3: wieder online");
    mock.offline = false;
    await wait(snapMs + 1500);
    v = portValues();
    check(Object.values(v).every(e => e.quality === "good"), `alle wieder 'good' (${Object.values(v).filter(e => e.quality === "good").length}/${names.length})`);
    const poll = (GLOBAL.AL15 || {}).poll || {};
    for (const [cls, s] of Object.entries(poll)) console.log(`  poll.${cls}: transport=${s.transport} period=${s.period} ok=${s.ok} err=${s.err} events=${JSON.stringify(s.events)}`);
    console.log(`  Fehlermeldungen der Nodes (erwartet in Phase 2): ${errors.length}`);

    timers.forEach(t => { clearTimeout(t); clearInterval(t); });
    for (const n of instances.values()) n.emit("close", () => {});
    server.close();
    console.log(failed ? `${failed} Pruefung(en) fehlgeschlagen` : "Alle Pruefungen bestanden");
    process.exit(failed ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
