#!/usr/bin/env python3
"""Drop the clangd "setExecutable" gate in DevEco's cpp-lsp plugin jar.

DevEcoStudioLspConfiguration.getClangdFile() runs

    File f = new File(getClangdPath());
    boolean ok = f.setExecutable(true);
    if (!ok) { LOGGER.info("clangd setExecutable failed"); ... return empty; }

before it even checks whether the file exists. java.io.File.setExecutable is a
plain chmod: it does not notice that the file is already 0755, and chmod by a
non-owner always fails with EPERM, so every user but root gets "clangd
setExecutable failed" and no C/C++ support — even though the language server
we install there is executable.

The chmod is pointless (the file only has to be executable, and it already
is), so this turns the `ifne` that guards the failure branch into a `goto`:
both are two-byte instructions, the branch offset stays as it was, and the
failure branch (log + notification + Optional.empty()) becomes dead code.

The class is located by byte pattern, not by name in the pool, and the build
fails when the shape is not the expected one instead of silently shipping an
unpatched plugin. Idempotent.
"""

import glob
import os
import re
import shutil
import sys
import zipfile

TARGET_CLASS = "com/huawei/histudio/cpp/lsp/DevEcoStudioLspConfiguration.class"
# iconst_1 (0x04); invokevirtual File.setExecutable (0xB6 + pool index);
# istore_3 (0x3E); iload_3 (0x1D); ifne (0x9A + branch offset)
PATTERN = re.compile(rb"\x04\xB6(..)\x3E\x1D\x9A(..)", re.DOTALL)
# ... the same sequence with the ifne already replaced by goto (0xA7)
PATCHED = re.compile(rb"\x04\xB6(..)\x3E\x1D\xA7(..)", re.DOTALL)
IFNE, GOTO = 0x9A, 0xA7


def patch_class(data):
    """Returns (patched data, status); status is patched/already/unrecognised."""
    hits = list(PATTERN.finditer(data))
    if not hits:
        return data, "already" if PATCHED.search(data) else "unrecognised"
    if len(hits) > 1:
        raise ValueError("%d candidate branches, refusing to guess" % len(hits))
    start = hits[0].start()
    out = bytearray(data)
    out[start + 6] = GOTO
    return bytes(out), "patched"


def patch_jar(jar):
    tmp = jar + ".tmp"
    try:
        with zipfile.ZipFile(jar) as zin:
            if TARGET_CLASS not in zin.namelist():
                return "no-class"
            out, status = [], "no-class"
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == TARGET_CLASS:
                    data, status = patch_class(data)
                out.append((item, data))
        if status != "patched":
            return status
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            for item, data in out:
                zout.writestr(item, data)
        shutil.copymode(jar, tmp)
        shutil.move(tmp, jar)
        return status
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def main(argv):
    if len(argv) < 2:
        print(__doc__.strip().splitlines()[0], file=sys.stderr)
        print("usage: %s <jar|root-dir> ..." % argv[0], file=sys.stderr)
        return 2

    jars, failed = [], False
    for arg in argv[1:]:
        if os.path.isdir(arg):
            found = sorted(glob.glob(os.path.join(
                arg, "plugins", "openharmony", "lib", "cpp-lsp-devecostudio-*.jar")))
            if not found:
                print("error: no cpp-lsp-devecostudio-*.jar under %s" % arg, file=sys.stderr)
                failed = True
            jars += found
        elif os.path.isfile(arg):
            jars.append(arg)
        else:
            print("error: %s does not exist" % arg, file=sys.stderr)
            failed = True

    for jar in jars:
        try:
            status = patch_jar(jar)
        except (ValueError, zipfile.BadZipFile) as exc:
            print("error: %s: %s" % (os.path.basename(jar), exc), file=sys.stderr)
            failed = True
            continue
        if status == "patched":
            print("patched %s" % os.path.basename(jar))
        elif status == "already":
            print("already patched %s" % os.path.basename(jar))
        else:
            print("error: %s: %s not found or the setExecutable branch is not the "
                  "expected shape" % (os.path.basename(jar), TARGET_CLASS), file=sys.stderr)
            failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
