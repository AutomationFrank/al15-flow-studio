"""Release bauen: Handbuch-PDFs (DE/EN), EXE (PyInstaller, eine Datei, ohne Konsole) und ZIP.

Aufruf aus dem Repository-Ordner:  python tools/make_release.py
Ergebnis:  dist/AL15-Flow-Studio-v<Version>.zip  (EXE, Handbuch DE/EN, LIESMICH.txt, Paletten/)

Offline-Paletten (2.4): alle *.tgz aus paletten/ (nicht im Repository, siehe paletten/LIESMICH.md) kommen mit
ihrer .sha256 und der Lizenz des Pakets in den Ordner Paletten/ des ZIP.
"""
import glob
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
PALETTES = os.path.join(ROOT, "paletten")
BUILD = os.path.join(ROOT, "build")


def main_script():
    found = sorted(glob.glob(os.path.join(ROOT, "AL15FlowStudio_*.py")))
    if len(found) != 1:
        sys.exit("Genau eine Datei AL15FlowStudio_*.py erwartet, gefunden: %s" % [os.path.basename(f) for f in found])
    return found[0]


def load(path):
    spec = importlib.util.spec_from_file_location("al15fb", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["al15fb"] = mod
    spec.loader.exec_module(mod)
    return mod


def manuals(mod, out):
    """Handbuch DE/EN als PDF – ohne die lokalen Einstellungen des Erstellers."""
    tmp = tempfile.mkdtemp(prefix="al15hb_")
    mod.config_path = lambda: os.path.join(tmp, "keine_einstellungen.json")
    names = {}
    for lang, pattern in (("de", "AL15_Flow_Studio_Handbuch_%s_de.pdf"), ("en", "AL15_Flow_Studio_Manual_%s_en.pdf")):
        mod.LANG = lang
        pdf, html = mod.handbook_export_pdf(lang, tmp)
        if not pdf:
            sys.exit("Kein PDF erzeugt (Edge oder Chrome nötig). HTML liegt hier: %s" % html)
        names[lang] = pattern % mod.VERSION_FILE
        shutil.copyfile(pdf, os.path.join(out, names[lang]))
        print("Handbuch:", names[lang])
    shutil.rmtree(tmp, ignore_errors=True)
    return names


def exe(script, name):
    os.makedirs(BUILD, exist_ok=True)
    ico = os.path.abspath(os.path.join(BUILD, "al15studio.ico"))
    with open(ico, "wb") as fh:
        fh.write(load(script).v3_icon_ico())
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed", "--icon", ico,
           "--name", name, "--distpath", DIST, "--workpath", BUILD, "--specpath", BUILD, script]
    subprocess.check_call(cmd)
    path = os.path.join(DIST, name + ".exe")
    if not os.path.isfile(path):
        sys.exit("EXE fehlt: %s" % path)
    print("EXE:", os.path.basename(path))
    return path


def pal_license(path):
    """Lizenztext aus dem Paket; bei AL15-Bundles (install.js + payload.tar.gz) aus dem inneren Archiv."""
    import tarfile
    names = ("LICENSE", "LICENSE.md", "LICENSE.txt")
    with tarfile.open(path, "r:gz") as tf:
        for m in tf:
            if m.isfile() and m.name in ["package/" + n for n in names]:
                return tf.extractfile(m).read()
            if m.isfile() and m.name == "package/payload.tar.gz":
                with tarfile.open(fileobj=tf.extractfile(m), mode="r:gz") as inner:
                    for i in inner:
                        if i.isfile() and (i.name[2:] if i.name.startswith("./") else i.name) in names:
                            return inner.extractfile(i).read()
    return None


def bundle_ok(path):
    """AL15-Bundles mit payload.tar.gz müssen ihre Nodes in runtime/ ablegen (siehe tools/fix_bundle.py)."""
    import json
    import tarfile
    with tarfile.open(path, "r:gz") as tf:
        names, pkg = tf.getnames(), json.load(tf.extractfile("package/package.json"))
    if "package/payload.tar.gz" not in names:
        return True
    nodes = (pkg.get("node-red") or {}).get("nodes") or {}
    return bool(nodes) and all(v.startswith("runtime/") for v in nodes.values())


def palettes(mod):
    """Offline-Paletten prüfen: Paketname bekannt, Prüfsumme stimmt (falls .sha256 daneben)."""
    known = dict((p[1], p[2]) for p in mod.V24_PALS)
    known[mod.V3_PAL["module"]] = mod.V3_PAL["label"]   # 3.0: auch eingebettet, hier fuer Handinstallation
    out = []
    for f in sorted(glob.glob(os.path.join(PALETTES, "*.tgz"))):
        info = mod.v24_pal_info(f)
        if info["name"] not in known:
            sys.exit("Unbekannte Palette %s: %s" % (os.path.basename(f), info["name"]))
        if info["sha_ok"] is False:
            sys.exit("Prüfsumme stimmt nicht: %s" % f)
        if info["name"] in [i["name"] for _f, i, _l in out]:
            sys.exit("Palette doppelt: %s – ältere Version löschen" % info["name"])
        if not bundle_ok(f):
            sys.exit("Palette %s entpackt node_modules in den Paketordner – npm löscht sie bei der nächsten "
                     "Installation. Umbauen: python tools/fix_bundle.py <tgz> paletten <neue Version>"
                     % os.path.basename(f))
        lic = pal_license(f)
        if not lic:
            sys.exit("Keine Lizenzdatei in %s" % f)
        out.append((f, info, lic))
        print("Palette: %s %s (%s, %.1f MB, sha256 %s)" % (info["name"], info["version"], known[info["name"]],
                                                           info["size"] / 1048576.0,
                                                           "geprüft" if info["sha_ok"] else "ohne .sha256"))
    if not out:
        print("Hinweis: keine Offline-Palette in %s – ZIP ohne Ordner Paletten/" % PALETTES)
    return out


def main():
    script = main_script()
    mod = load(script)
    os.makedirs(DIST, exist_ok=True)
    name = os.path.splitext(os.path.basename(script))[0]
    pals = palettes(mod)                           # 2.4: vor dem langen Bauen prüfen
    pdfs = manuals(mod, DIST)
    exe_path = exe(script, name)
    with open(os.path.join(ROOT, "release", "LIESMICH.txt"), encoding="utf-8") as fh:
        readme = fh.read().format(version=mod.VERSION, exe=os.path.basename(exe_path),
                                  pdf_de=pdfs["de"], pdf_en=pdfs["en"])
    zpath = os.path.join(DIST, "AL15-Flow-Studio-v%s.zip" % mod.VERSION)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(exe_path, os.path.basename(exe_path))
        for f in pdfs.values():
            z.write(os.path.join(DIST, f), f)
        z.writestr("LIESMICH.txt", "﻿" + readme.replace("\n", "\r\n"))
        for f, info, lic in pals:                  # tgz ist schon gepackt: nur speichern
            base = os.path.basename(f)
            z.write(f, "Paletten/" + base, compress_type=zipfile.ZIP_STORED)
            z.writestr("Paletten/%s.sha256" % base, "%s  %s\n" % (info["sha256"], base))
            z.writestr("Paletten/%s-LICENSE.txt" % base[:-4], lic)
    print("ZIP:", zpath)


if __name__ == "__main__":
    main()
