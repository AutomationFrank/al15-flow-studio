"""AL15-Offline-Bundle umbauen: payload nach runtime/ entpacken statt ins Paket selbst.
Grund: npm entfernt bei jeder weiteren Installation node_modules, die es nicht als Abhängigkeit kennt.
Aufruf: python fix_bundle.py quelle.tgz zielordner neue_version"""
import sys, os, io, json, tarfile, gzip
src, out, ver = sys.argv[1:4]
INSTALL = r'''// AL15 offline bundle: unpack the runtime into ./runtime. npm prunes every node_modules folder directly
// below a package that it does not know as dependency - on each later install of any other package.
const { spawnSync } = require("child_process");
const fs = require("fs"), path = require("path");
const root = __dirname, payload = path.join(root, "payload.tar.gz"), rt = path.join(root, "runtime");
function fail(m, e) { console.error(m, e || ""); process.exit(1); }
if (!fs.existsSync(payload)) { fail("AL15 offline payload is missing: " + payload); }
fs.rmSync(rt, { recursive: true, force: true });
fs.mkdirSync(rt);
const r = spawnSync("tar", ["-xzf", payload, "-C", rt], { stdio: "inherit", env: process.env });
if (r.error || r.status !== 0) { fail("Payload extraction failed", r.error || r.status); }
const pkg = path.join(root, "package.json");
if (!fs.existsSync(path.join(rt, "package.json"))) { fs.copyFileSync(pkg, path.join(rt, "package.json")); }
const res = path.join(rt, "resources");              // Node-RED serves <package>/resources
if (fs.existsSync(res)) { fs.rmSync(path.join(root, "resources"), { recursive: true, force: true }); fs.renameSync(res, path.join(root, "resources")); }
const nr = JSON.parse(fs.readFileSync(pkg, "utf8"))["node-red"] || {};
const missing = Object.values(nr.nodes || {}).concat(Object.values(nr.plugins || {})).filter(f => !fs.existsSync(path.join(root, f)));
if (missing.length || !fs.existsSync(path.join(rt, "node_modules"))) { fail("Offline runtime incomplete", missing); }
try { fs.unlinkSync(payload); } catch (e) { console.warn("Payload cleanup failed", e.message); }
console.log("AL15 offline runtime installed successfully.");
'''
t = tarfile.open(src); p = json.load(t.extractfile("package/package.json")); pay = t.extractfile("package/payload.tar.gz").read()
lic = None
for m in tarfile.open(fileobj=io.BytesIO(pay), mode="r:gz"):
    if m.name in ("LICENSE", "./LICENSE"):
        lic = tarfile.open(fileobj=io.BytesIO(pay), mode="r:gz").extractfile(m.name).read(); break
p["version"] = ver
for k in ("nodes", "plugins"):
    if p["node-red"].get(k): p["node-red"][k] = {a: "runtime/" + b for a, b in p["node-red"][k].items()}
if p.get("al15OfflineBundle"): p["al15OfflineBundle"]["artifactVersion"] = ver
name = p["name"].lstrip("@").replace("/", "-") + "-" + ver + ".tgz"
with tarfile.open(os.path.join(out, name), "w:gz", compresslevel=1, format=tarfile.PAX_FORMAT) as o:
    for fn, b in (("package.json", json.dumps(p, indent=2).encode()), ("install.js", INSTALL.encode()), ("LICENSE", lic), ("payload.tar.gz", pay)):
        i = tarfile.TarInfo("package/" + fn); i.size = len(b); i.mode = 0o644; i.mtime = 1797580000; o.addfile(i, io.BytesIO(b))
print(name, os.path.getsize(os.path.join(out, name)))
