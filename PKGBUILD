# Maintainer: alex3236 <me@alex3236.moe>
# Contributor: Ding <michael19950415@outlook.com>
# Contributor: YuanJie <wangjh2001@qq.com>
#
# === Manual downloads (place in same directory as PKGBUILD) ===
# Both files must be renamed to the fixed names below (the filenames are
# version-independent, so only pkgver and the checksums change on upgrade).
# build.sh also accepts Huawei's original versioned filenames (e.g.
# commandline-tools-linux-arm64-26.0.0.851.zip); makepkg needs the rename.
# If you use a different version, update pkgver and the SHA256 checksums
# (or set them to "SKIP" to skip verification).
#
# 1. devecostudio-mac.zip — Mac (X86 or ARM, either works)
#    Download from: https://developer.huawei.com/consumer/cn/deveco-studio/
#    Only platform-independent files are taken from it, so either Mac build
#    works for either target architecture. The pinned checksum is the build
#    tested for that architecture (x86_64 → Mac x64, aarch64 → Mac ARM);
#    using the other one needs updpkgsums or SKIP.
#
# 2. Command Line Tools for Linux, matching the target architecture:
#      x86_64  → commandline-tools-linux-x64.zip
#      aarch64 → commandline-tools-linux-arm64.zip
#    Download from same page

pkgname=devecostudio
pkgdesc='Huawei DevEco Studio repackaged for Arch Linux'
pkgver=26.0.1.450

# DevEco's product-info.json buildNumber is 261.23567.138.36.2601450 — the
# same IDEA platform base (261.23567) as 26.0.0.851, so the proven 2026.1.3
# tarball (build 261.25134.95, same 261 branch) stays; only Huawei's own
# suffix moved. Do not downgrade this without a buildNumber change.
_ideaver=2026.1.3
_cpythonver=3.12.10
_cpythonrel=20250409
pkgrel=1

# ── Target architecture ──
# makepkg sets CARCH; build.sh exports it (defaults to the host, --arch to
# override). Every native component comes from the target-arch archive (IDEA
# JBR, launcher and native libs, node, Emulator, SDK host toolchains), so the
# build host has to match — this is not a cross build.
CARCH=${CARCH:-$(uname -m)}
case "$CARCH" in
  x86_64)
    _cliarch=x64
    _cjarch=x64                  # cangjie-sdk-linux-x64-*.zip (x86_64 only)
    _cj_triple=linux_x86_64_cjnative
    _cj_emachine=62              # ELF e_machine
    _idea_file=idea-${_ideaver}.tar.gz
    _native_dir=linux-x86_64     # IDEA lib/native/<dir>
    _jna_dir=amd64               # IDEA lib/jna/<dir>/libjnidispatch.so
    _pinfo_arch=amd64            # product-info.json launch[].arch
    _deb_arch=amd64
    _rpm_arch=x86_64
    _py_triple=x86_64-unknown-linux-gnu
    _sha_idea=a6f049716da1d09d9e0ec1500c60bf01a5ff8a0fe2419178dd1ff2fdb2b77563
    _sha_python=e9cf6f7da499a4400ba30ae1da8f7ef25ce97827bd8c1084717aa05438035186
    ;;
  aarch64)
    _cliarch=arm64
    _cjarch=""                   # Huawei ships no Linux aarch64 Cangjie SDK
    _idea_file=idea-${_ideaver}-aarch64.tar.gz
    _native_dir=linux-aarch64
    _jna_dir=aarch64
    _pinfo_arch=aarch64
    _deb_arch=arm64
    _rpm_arch=aarch64
    _py_triple=aarch64-unknown-linux-gnu
    _sha_idea=7659e791609233c3e6bf67c1bfcc86f5fa1176477ca5815ae6125b0eae84a88b
    _sha_python=91557c4bc1f65c65c2bf1d0fc7a2816d21b1128f11d2d421af7bd5f6ce07232a
    ;;
  *)
    error "unsupported CARCH: $CARCH (x86_64 or aarch64)"
    exit 1
    ;;
esac

# CI can pin the two user-supplied zips through MAC_ZIP_SHA256 /
# CLI_ZIP_SHA256; by default they are 'SKIP' (see sha256sums below)
_idea_url=https://download.jetbrains.com/idea/$_idea_file
_py_file=cpython-${_cpythonver}+${_cpythonrel}-${_py_triple}-install_only.tar.gz
_py_url=https://github.com/astral-sh/python-build-standalone/releases/download/${_cpythonrel}/${_py_file}

# ── Optional Cangjie (仓颉) plugin + SDK, x86_64 only ──
# Off by default. Set WITH_CANGJIE=true (or ./build.sh --with-cangjie, or the
# CI input make_cangjie) and place both zips next to devecostudio-mac.zip /
# commandline-tools-linux-*.zip (repository root):
#   devecostudio-cangjie-plugin-{mac,windows}-<ver>.zip
#   cangjie-sdk-linux-x64-<ver>.zip
# Huawei publishes no Linux aarch64 Cangjie SDK, so an aarch64 build skips the
# request with a warning (_cjarch is empty there). The plugin's jars are
# host-independent; the SDK is Huawei's published Linux zip with api/modules
# grafted in. See DETAILS.md, "Cangjie plugin (仓颉)".
_with_cangjie=${WITH_CANGJIE:-false}
_pkgbuild_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
_cangjie_plugin_zip=""
_cangjie_sdk_zip=""

# Plain [[ -f ]] loops, not `ls glob1 glob2 | head -1`: ls exits 2 when any
# operand is missing (e.g. only the mac plugin zip is supplied), and build.sh
# sources this file under `set -euo pipefail`, so that would abort before any
# output. makepkg has no -e and hid it.
if [[ "$_with_cangjie" == "true" && -n "$_cjarch" ]]; then
  for _p in "$_pkgbuild_dir"/devecostudio-cangjie-plugin-mac-*.zip \
            "$_pkgbuild_dir"/devecostudio-cangjie-plugin-windows-*.zip; do
    if [[ -f "$_p" ]]; then _cangjie_plugin_zip="$_p"; break; fi
  done
  for _p in "$_pkgbuild_dir"/cangjie-sdk-linux-"$_cjarch"-*.zip; do
    if [[ -f "$_p" ]]; then _cangjie_sdk_zip="$_p"; break; fi
  done
fi

# ── CLI tool exposure ──
# The bundled Huawei CLI tools (hvigorw, ohpm, hstack, codelinter, Emulator)
# live under /opt/devecostudio/tools/bin/. Set _expose_cli_tools=false to
# keep them out of /usr/bin entirely (use full paths instead).
_expose_cli_tools=true

# codelinter and Emulator are generic names that may collide with other
# packages; prefix them with "h" unless you opt out.
_hprefix_generic_tools=true

# Shared scripts (single source of truth under scripts/); checked at the
# start of prepare() so a missing file fails before any extraction.
_shared_scripts=(
  'devecostudio.sh'
  'clangd-lsp-wrapper'
  'patch-cpp-lsp.py'
  'install-extra-sdk.sh'
  'patch-extra-sdk.sh'
  'patch-previewer.py'
  'patch-emulator-list.py'
  'emulator-wrapper-patch.sh'
  'python3-wrapper'
  'append.vmoptions'
)

# Re-applies the extra-SDK patches after an install/upgrade (an upgrade
# restores the pristine hvigor/IDE files); a no-op without an extra SDK.
install=devecostudio.install
arch=('x86_64' 'aarch64')
url='https://developer.huawei.com/consumer/cn/deveco-studio/'
license=('custom:Commercial')
depends=(
  'libxss'
  'libxtst'
  'nss'
  'alsa-lib'
  'libxcrypt-compat'
  'freetype2'
  'libpulse'  # Emulator links system libpulse.so.0
  'bzip2'     # Emulator links libbz2.so.1 (retargeted in package(), see below)
)
optdepends=(
  'fcitx5: Chinese input method support for JBR JCEF'
)
makedepends=('jq' 'p7zip' 'python' 'patchelf' 'unzip')
options=('!strip')
source=(
  "devecostudio-mac.zip"
  "commandline-tools-linux-${_cliarch}.zip"
  "${_idea_file}::${_idea_url}"
  "devecostudio.desktop"
  "${_py_file}::${_py_url}"
)

# The two Huawei zips default to 'SKIP': their download URLs are
# signature-bearing and short-lived, and Huawei republishes the same version
# with different bytes, so a pinned sum only ever breaks the build. Set
# MAC_ZIP_SHA256 / CLI_ZIP_SHA256 to pin them for a reproducible build.
sha256sums=(
  "${MAC_ZIP_SHA256:-SKIP}"
  "${CLI_ZIP_SHA256:-SKIP}"
  "$_sha_idea"
  '4d0817365b232d6623973d6567beb4430f984606cad43dcc3d231a33984cddd5'
  "$_sha_python"
)


# ── prepare(): extract the sources, assemble the optional bundles ──

_prepare_check_inputs() {
  # Shared scripts (single source of truth under scripts/); fail early —
  # before any extraction — rather than producing a broken package.
  for _s in "${_shared_scripts[@]}"; do
    if [[ ! -f "$startdir/scripts/$_s" ]]; then
      error "missing shared script: scripts/$_s (edit/commit scripts/ and rebuild)"
      exit 1
    fi
  done

  # Optional Cangjie bundles. x86_64 only: on aarch64 the request is skipped
  # with a warning (Huawei publishes no Linux aarch64 SDK — there is nothing to
  # assemble). On x86_64, WITH_CANGJIE=true requires both zips; a plugin
  # without its SDK only ships something that cannot work, so fail naming the
  # missing file. Off by default — but say so when the zips are lying around,
  # so a forgotten flag is visible instead of silently ignored.
  if [[ "$_with_cangjie" == "true" && -n "$_cjarch" ]]; then
    if [[ -z "$_cangjie_plugin_zip" ]]; then
      error "Cangjie: WITH_CANGJIE=true but no devecostudio-cangjie-plugin-{mac,windows}-*.zip in the repository root"
      exit 1
    fi
    if [[ -z "$_cangjie_sdk_zip" ]]; then
      error "Cangjie: WITH_CANGJIE=true but no cangjie-sdk-linux-$_cjarch-*.zip in the repository root"
      exit 1
    fi
  elif [[ "$_with_cangjie" == "true" ]]; then
    warning "Cangjie: only x86_64 has a Linux Cangjie SDK; skipping on $CARCH"
  elif compgen -G "$_pkgbuild_dir/devecostudio-cangjie-plugin-*.zip" >/dev/null; then
    warning "Cangjie zips present but WITH_CANGJIE is not true — building without Cangjie"
  fi
}

_prepare_extract_mac() {
  # ── Extract Mac DMG ──
  msg2 "Extracting Mac DMG..."
  _dmg=$(find "$srcdir" -name '*.dmg' -type f | head -1)
  if [[ -z "$_dmg" ]]; then
    error "deveco-studio-*.dmg not found (was the zip corrupted?)"
    exit 1
  fi
  7z x -y -o"$srcdir/mac_dmg" "$_dmg" \
    "DevEco-Studio/DevEco-Studio.app/Contents" \
    -x!'DevEco-Studio/DevEco-Studio.app/Contents/sdk/default' \
    -x!'DevEco-Studio/DevEco-Studio.app/Contents/jbr' \
    -x!'DevEco-Studio/DevEco-Studio.app/Contents/tools/emulator' \
    -x!'DevEco-Studio/DevEco-Studio.app/Contents/tools/dumpParser' \
    -x!'DevEco-Studio/DevEco-Studio.app/Contents/tools/llvm' \
    -x!'DevEco-Studio/DevEco-Studio.app/Contents/tools/profiler' \
    -x!'DevEco-Studio/DevEco-Studio.app/Contents/tools/node' \
    -x!'DevEco-Studio/DevEco-Studio.app/Contents/tools/arktsdoc' \
    2>&1 | grep -v "^\s*$" | grep -v "Sub items Errors" | tail -3
  _mac="$srcdir/mac_dmg/DevEco-Studio/DevEco-Studio.app/Contents"
  if [[ ! -d "$_mac/plugins" || ! -f "$_mac/Resources/product-info.json" ]]; then
    error "Mac DMG extraction failed — could not find Contents/plugins or product-info.json"
    ls -la "$srcdir/mac_dmg/"
    exit 1
  fi
}

_prepare_locate_sources() {
  # ── Locate auto-extracted sources ──
  _idea=$(find "$srcdir" -mindepth 1 -maxdepth 1 -type d -name 'idea-IU-*' | head -1)
  if [[ ! -d "$_idea" ]]; then
    error "IntelliJ IDEA not found (macro error)"
    ls "$srcdir/"
    exit 1
  fi

  _cli="$srcdir/command-line-tools"
  if [[ ! -d "$_cli" ]]; then
    error "CLI tools not found (macro error)"
    ls "$srcdir/"
    exit 1
  fi
}

_prepare_cangjie() {
  # ── Optional Cangjie plugin + SDK (x86_64 only) ──
  # The plugin's jars are host-independent (the mac and windows zips carry the
  # same bytes); only the nested SDK zip and bin/dap_server-* are per-platform.
  # Reuse the plugin as-is (minus those), substitute Huawei's published Linux
  # SDK, and graft api/modules: the *.cj.d declarations exist in the host
  # bundles but not in the published Linux zip, and are target-side, so the
  # copies are identical between the mac and windows bundles.
  if [[ "$_with_cangjie" == "true" && -n "$_cangjie_plugin_zip" ]]; then
    msg2 "Assembling the Linux Cangjie plugin + SDK..."
    _cj="$srcdir/cangjie"
    rm -rf "$_cj"
    mkdir -p "$_cj"

    # unzip, not 7z: the SDK carries symlinks (cjc-frontend -> cjc,
    # cjdb -> ../../third_party/llvm/bin/lldb) that 7z drops (issue #10).
    unzip -q "$_cangjie_plugin_zip" -d "$_cj/plugin"
    _cjinner=$(unzip -Z1 "$_cangjie_plugin_zip" | grep -E 'harmonyos-cangjie-sdk-[^/]+\.zip$' | head -1)
    if [[ -z "$_cjinner" ]]; then
      error "Cangjie: no nested harmonyos-cangjie-sdk-*.zip inside $(basename "$_cangjie_plugin_zip")"
      exit 1
    fi
    unzip -q "$_cangjie_plugin_zip" "$_cjinner" -d "$_cj/inner"
    unzip -q "$_cj/inner/$_cjinner" -d "$_cj/hostsdk"
    unzip -q "$_cangjie_sdk_zip" -d "$_cj/sdk"
    _cjsdk="$_cj/sdk/cangjie"
    if [[ -d "$_cjsdk/api/modules" ]]; then
      msg2 "Cangjie: api/modules already present in the Linux SDK"
    elif [[ -d "$_cj/hostsdk/cangjie/api/modules" ]]; then
      cp -a "$_cj/hostsdk/cangjie/api/modules" "$_cjsdk/api/"
    else
      error "Cangjie: api/modules missing from both the Linux SDK and the host bundle"
      exit 1
    fi

    # Verify the assembled tree actually runs here (wrong-arch zip, broken
    # download, missing api/modules): fail before packaging, not at runtime.
    _cjn=$(find "$_cjsdk/api/modules" -type f -name '*.cj*' | wc -l)
    _cjmachine() { od -An -tu2 -j18 -N2 "$1" 2>/dev/null | tr -d ' '; }
    _cjelf=$(printf '\177ELF')
    for _b in "$_cjsdk/build-tools/bin/cjc" "$_cjsdk/build-tools/tools/bin/LSPServer"; do
      if [[ ! -f "$_b" ]]; then error "Cangjie: $_b missing from the SDK"; exit 1; fi
      if [[ $(head -c4 "$_b") != "$_cjelf" || "$(_cjmachine "$_b")" != "$_cj_emachine" ]]; then
        error "Cangjie: $(basename "$_b") is not a $_cjarch ELF binary"
        exit 1
      fi
    done
    if ! _cjv=$(LD_LIBRARY_PATH="$_cjsdk/build-tools/tools/lib:$_cjsdk/build-tools/runtime/lib/$_cj_triple" \
                  "$_cjsdk/build-tools/bin/cjc" -v 2>&1) || [[ -z "$_cjv" ]]; then
      error "Cangjie: cjc from the assembled SDK does not run"
      exit 1
    fi
    _cjv=$(printf '%s\n' "$_cjv" | head -1)
    msg2 "Cangjie: $_cjn api/modules files; $_cjv"

    # Drop the per-platform bits from the plugin and give it the name it will
    # carry under plugins/ (the IDE does not care, the path just stays stable).
    _cjplugdir=$(find "$_cj/plugin" -mindepth 1 -maxdepth 1 -type d | head -1)
    if [[ -z "$_cjplugdir" ]]; then error "Cangjie: unexpected plugin zip layout"; exit 1; fi
    rm -f "$_cjplugdir"/harmonyos-cangjie-sdk-*.zip "$_cjplugdir"/bin/dap_server*
    rmdir "$_cjplugdir/bin" 2>/dev/null || true
    mv "$_cjplugdir" "$_cj/plugin-Cangjie"
  else
    msg2 "Cangjie skipped (disabled, or no Linux Cangjie SDK for $CARCH)"
  fi
}

prepare() {
  _prepare_check_inputs
  _prepare_extract_mac
  _prepare_locate_sources
  _prepare_cangjie
}

# ── package(): stage, transform and patch the tree ──

_pkg_base() {
  local _mac="$1" _cli="$2" _pkg="$3"
  msg2 "Creating directory skeleton..."
  mkdir -p "$_pkg"/{bin,jbr,lib,plugins,modules,tools,license,sdk}

  msg2 "Copying cross-platform files from Mac DMG..."

  # lib/*.jar (26.0.0+ flattens all platform jars into lib/)
  cp -a "$_mac/lib/"*.jar "$_pkg/lib/"

  # plugins (minus ohos-trace which has the lemon bug)
  # Use * glob to avoid nested plugins/plugins/ directory
  cp -a "$_mac/plugins/"* "$_pkg/plugins/"
  rm -rf "$_pkg/plugins/ohos-trace"

  # modules
  cp -a "$_mac/modules/"* "$_pkg/modules/"

  # hvigor/ohpm/hstack/codelinter/emulator/node from CLI tools
  cp -a "$_cli/hvigor/" "$_pkg/tools/hvigor"
  cp -a "$_cli/ohpm/" "$_pkg/tools/ohpm"
  cp -a "$_cli/hstack/" "$_pkg/tools/hstack"
  cp -a "$_cli/codelinter/" "$_pkg/tools/codelinter"
  cp -a "$_cli/emulator/" "$_pkg/tools/emulator"

  msg2 "Making the staged tree writable..."

  # The DMG and the CLI zip ship read-only modes (the x64 Emulator is 0540),
  # and everything below rewrites files in place: patchelf on the emulator
  # binaries, patch-previewer.py on hvigor, patch-emulator-list.py inside the
  # sdk-core jar. makepkg runs package() under fakeroot, where those checks
  # are bypassed; the standalone build.sh runs as the calling user, so without
  # this pass every one of those writes dies with EACCES. The "Fixing
  # permissions" pass near the end sets the final 644/755 anyway.
  find "$_pkg" -type f ! -perm -u=w -exec chmod u+w {} +

  # arktsdoc (new in 26.0.0.821): ArkTS doc generator, Linux node wrapper.
  # arktsdoc-deveco resolves ARKTSDOC_HOME/../.. = /opt/devecostudio, so its
  # tools/node + sdk paths are already correct; arktsdoc (main wrapper)
  # resolves SHELLDIR/../.. = /opt/devecostudio/tools and references
  # tool/node + sdk relative to that, so rewrite them like codelinter's.
  cp -a "$_cli/arktsdoc/" "$_pkg/tools/arktsdoc"
  sed -i 's|\$ROOT_DIR/tool/node|\$ROOT_DIR/node|; s|\$ROOT_DIR/sdk|\$ROOT_DIR/../sdk|' "$_pkg/tools/arktsdoc/bin/arktsdoc"

  # Huawei's code only distinguishes Mac vs non-Mac; the non-Mac branch
  # hardcodes the "Emulator.exe" name. Symlink it to the real binary so
  # Device Manager and debugging work on Linux.
  ln -sf Emulator "$_pkg/tools/emulator/Emulator.exe"

  # The x86_64 emulator and its libavformat.so ask for the Debian bzip2
  # soname libbz2.so.1.0; Fedora/RHEL/openEuler ship libbz2.so.1 only, so
  # the emulator dies there and the IDE's device list stays empty.
  # libbz2.so.1 exists on Debian, Fedora and Arch alike, so retarget it at
  # build time — an install hook could not cover the tarball. See DETAILS.md.
  # The arm64 Emulator has no libbz2 dependency at all, and replace-needed
  # is a silent no-op when the old soname is absent, so only rewrite (and
  # assert) the objects that actually reference it.
  for _e in Emulator libavformat.so; do
    _emu_bin="$_pkg/tools/emulator/$_e"
    [[ -f "$_emu_bin" ]] || continue
    patchelf --print-needed "$_emu_bin" 2>/dev/null | grep -qx 'libbz2\.so\.1\.0' || continue
    patchelf --replace-needed libbz2.so.1.0 libbz2.so.1 "$_emu_bin"
    patchelf --print-needed "$_emu_bin" | grep -qx 'libbz2\.so\.1' \
      || { error "patchelf did not retarget libbz2 in $_e"; exit 1; }
  done
  cp -a "$_cli/tool/node/" "$_pkg/tools/node/"

  # node symlinks (IDE expects node/npm/npx/corepack alongside bin/)
  (cd "$_pkg/tools/node" && ln -sf bin/* .)

  # The IDE's node version check (getNpmVersionFast) looks for npm's
  # package.json at <parentDir>/lib/node_modules/npm/package.json where
  # parentDir = <nodeDir>/.. — i.e. tools/lib/node_modules — but the CLI
  # ships npm under <nodeDir>/lib/node_modules (upstream node layout).
  # Without these symlinks, project sync reports "Invalid project Node.js
  # path" even though node itself is fine.
  ln -sfn lib/node_modules "$_pkg/tools/node/node_modules"
  mkdir -p "$_pkg/tools/lib"
  ln -sfn ../node/lib/node_modules "$_pkg/tools/lib/node_modules"

  # UxTestService from Mac DMG (Python, cross-platform)
  mkdir -p "$_pkg/tools/UxTestService"
  cp -a "$_mac/tools/UxTestService/"* "$_pkg/tools/UxTestService/"

  # license
  cp -a "$_mac/license/"* "$_pkg/license/"

  # build.txt
  cp -a "$_mac/Resources/build.txt" "$_pkg/"

  # svg icon
  cp -a "$_mac/bin/devecostudio.svg" "$_pkg/bin/"

  # idea.properties (cross-platform, use as-is)
  cp -a "$_mac/bin/idea.properties" "$_pkg/bin/"
}

_pkg_scripts() {
  local _pkg="$1"
  msg2 "Writing install-extra-sdk.sh (SDK switcher, not on PATH)..."

  # Installs an additional HarmonyOS SDK (e.g. 6.1.1 Release) from a Huawei
  # commandline-tools zip into sdk/<path>, alongside the bundled 26.0.0
  # SDK. hvigor picks the SDK by the project's compileSdkVersion, so projects
  # can build against either. Installing an *older* SDK also patches hvigor
  # and the IDE sync check, because both are hardwired to the bundled SDK
  # version (patch-extra-sdk.sh does the work; devecostudio.install re-runs
  # it automatically after an upgrade). Not symlinked into /usr/bin.
  cat "$startdir/scripts/install-extra-sdk.sh" > "$_pkg/bin/install-extra-sdk.sh"
  chmod +x "$_pkg/bin/install-extra-sdk.sh"
  cat "$startdir/scripts/patch-extra-sdk.sh" > "$_pkg/bin/patch-extra-sdk.sh"
  chmod +x "$_pkg/bin/patch-extra-sdk.sh"

  msg2 "Patching the local unit-test driver (fail fast instead of hanging)..."

  # Huawei's driver resolves the test task only on a stdout completion
  # marker: the child's exit code and stderr are ignored and there is no
  # timeout. On Linux the SDK Previewer can never complete a run (its -d
  # entry point is a compile-time stub that reports "Linux is not
  # supported"), so `hvigorw test` hung forever with no output at all.
  # The success path is left untouched.
  python3 "$startdir/scripts/patch-previewer.py" \
    "$_pkg/tools/hvigor/hvigor-ohos-plugin/node_modules/@ohos/coverage/lib/src/commandLine/localTest/previewer.js"

  msg2 "Making the IDE report osType windows (cloud emulator images)..."

  # Huawei's remote SDK manager returns no emulator images for osType
  # "linux"; their own Linux CLI emulator hardcodes "windows" for exactly
  # that reason. Only the sdk-core copy of OsTypeUtil is patched - the
  # hwlib copy is used by the update checker and the template renderer
  # and must keep reporting the truth. Skipped unless the emulator binary
  # is x86_64, since the listed images could never boot elsewhere.
  python3 "$startdir/scripts/patch-emulator-list.py" "$_pkg"
}

_pkg_ide_components() {
  local _mac="$1" _idea="$2" _pkg="$3"
  msg2 "Transforming vmoptions (macOS → Linux)..."
  sed \
    -e 's/-Dsun.java2d.metal=true/-Dsun.java2d.opengl=true/' \
    -e '/^-Djava.security.manager/d' \
    -e '/^-Dwsl/d' \
    "$_mac/bin/devecostudio.vmoptions" > "$_pkg/bin/devecostudio64-lin.vmoptions"
  cat "$startdir/scripts/append.vmoptions" >> "$_pkg/bin/devecostudio64-lin.vmoptions"

  msg2 "Replacing platform-specific components from IntelliJ IDEA (JBR, launcher, native libs)..."

  # JBR
  rm -rf "$_pkg/jbr"
  cp -a "$_idea/jbr/" "$_pkg/jbr/"

  # launcher
  cp -a "$_idea/bin/idea" "$_pkg/bin/devecostudio"
  chmod +x "$_pkg/bin/devecostudio"

  # fsnotifier
  cp -a "$_idea/bin/fsnotifier" "$_pkg/bin/"

  # native libs (per-architecture directories inside the IDEA tarball;
  # lib/pty4j/linux and lib/skiko-awt-runtime-all are arch-neutral names and
  # carry the matching arch subdir/file for the tarball we downloaded)
  rm -rf "$_pkg/lib/native" "$_pkg/lib/pty4j" "$_pkg/lib/jna" "$_pkg/lib/skiko-awt-runtime-all"
  mkdir -p "$_pkg/lib/native/$_native_dir" "$_pkg/lib/pty4j/linux" "$_pkg/lib/jna/$_jna_dir" "$_pkg/lib/skiko-awt-runtime-all"
  cp -a "$_idea/lib/native/$_native_dir/"* "$_pkg/lib/native/$_native_dir/"
  cp -a "$_idea/lib/pty4j/linux/"* "$_pkg/lib/pty4j/linux/"
  cp -a "$_idea/lib/jna/$_jna_dir/libjnidispatch.so" "$_pkg/lib/jna/$_jna_dir/"
  cp -a "$_idea/lib/skiko-awt-runtime-all/"* "$_pkg/lib/skiko-awt-runtime-all/"
}

_pkg_sdk_and_cli() {
  local _cli="$1" _pkg="$2"
  msg2 "Replacing platform-specific components from CLI tools (SDK, wrappers)..."

  # SDK
  rm -rf "$_pkg/sdk"
  cp -a "$_cli/sdk/" "$_pkg/sdk/"

  # Optional Cangjie component + plugin (assembled in prepare()). The plugin
  # resolves the SDK as <sdk root>/cangjie (the dir next to openharmony/, see
  # CangjieIdeaSdkInfoHandler), and a bundled plugin is just
  # plugins/<dir>/lib/*.jar — the shape prepare() left in plugin-Cangjie.
  if [[ "$_with_cangjie" == "true" && -d "$srcdir/cangjie/plugin-Cangjie" ]]; then
    msg2 "Installing the optional Cangjie SDK + plugin..."
    cp -a "$srcdir/cangjie/sdk/cangjie" "$_pkg/sdk/default/"
    cp -a "$srcdir/cangjie/plugin-Cangjie" "$_pkg/plugins/Cangjie"

    # CangjieSdkSync skips its own bundled-SDK install only when
    # <plugin dir>/finish exists AND the SDK is already installed. Without the
    # marker every project sync tries to rename our (root-owned) SDK directory
    # out of the way and fails with "The Folder ... is opened by another
    # program." A bundled SDK plus this marker is the vendor's "installed"
    # state (getSdkZipFileName() returns "" on Linux, so the sync would
    # otherwise try to unzip the plugin folder itself).
    : > "$_pkg/plugins/Cangjie/finish"
  fi

  # CLI terminal wrappers (bin/hvigorw, bin/ohpm, bin/hstack, bin/codelinter, bin/Emulator)
  # stay under tools/bin/ for the IDE; optionally expose them via /usr/bin
  # (sed-fix their relative ../tool/node and ../sdk references first)
  mkdir -p "$_pkg/tools/bin"
  cp -a "$_cli/bin/"* "$_pkg/tools/bin/"

  # Resolve $0 through readlink so the wrappers also work when invoked via
  # the /usr/bin symlinks (dirname "$0" would resolve to /usr/bin)
  sed -i 's|cd "$(dirname "$0")"|cd "$(dirname "$(readlink -f "$0")")"|' "$_pkg/tools/bin/"*
  sed -i 's|\$all_tool_dir/tool/node|\$all_tool_dir/node|g; s|\$all_tool_dir/sdk|\$all_tool_dir/../sdk|g' "$_pkg/tools/bin/"*
  chmod +x "$_pkg/tools/bin/"*

  # codelinter's launcher hardcodes <tools>/tool/node and <tools>/sdk;
  # rewrite them to our actual layout instead of adding symlinks that
  # could confuse the IDE's node discovery.
  sed -i 's|\$ROOT_PATH/tool/node|\$ROOT_PATH/node|; s|\$ROOT_PATH/sdk|\$ROOT_PATH/../sdk|' "$_pkg/tools/codelinter/bin/codelinter"

  # Emulator wrapper additions: bridge the macOS-style image path symlink,
  # and auto-accept the software agreements on first use so the IDE never
  # hangs silently waiting for a 'y' (the IDE launches the emulator binary
  # directly, bypassing this wrapper, so the agreements must already be
  # accepted). When .emu_config is missing we run `-license accept` only
  # (the requested command is not forwarded) and print how to opt out.
  sed -i '/"$all_tool_dir\/emulator\/Emulator" "\$@"/r '"$startdir/scripts/emulator-wrapper-patch.sh" "$_pkg/tools/bin/Emulator"

  if [[ "$_expose_cli_tools" == "true" ]]; then
    mkdir -p "$pkgdir/usr/bin"

    # Huawei-specific names: expose as-is
    for _w in hvigorw ohpm hstack; do
      ln -sf /opt/devecostudio/tools/bin/$_w "$pkgdir/usr/bin/$_w"
    done

    # Generic names: prefix with "h" by default to avoid collisions
    if [[ "$_hprefix_generic_tools" == "true" ]]; then
      ln -sf /opt/devecostudio/tools/bin/codelinter "$pkgdir/usr/bin/hcodelinter"
      ln -sf /opt/devecostudio/tools/bin/Emulator "$pkgdir/usr/bin/hemulator"
      ln -sf /opt/devecostudio/tools/bin/arktsdoc "$pkgdir/usr/bin/harktsdoc"
    else
      ln -sf /opt/devecostudio/tools/bin/codelinter "$pkgdir/usr/bin/codelinter"
      ln -sf /opt/devecostudio/tools/bin/Emulator "$pkgdir/usr/bin/Emulator"
      ln -sf /opt/devecostudio/tools/bin/arktsdoc "$pkgdir/usr/bin/arktsdoc"
    fi
  fi

  # hdc (device debug tool) lives in the SDK toolchains; expose it as-is
  mkdir -p "$pkgdir/usr/bin"
  ln -sf /opt/devecostudio/sdk/default/openharmony/toolchains/hdc "$pkgdir/usr/bin/hdc"
}

_pkg_launcher() {
  local _mac="$1" _pkg="$2"

  # ── Sign path fix (some Huawei plugins expect the macOS-style JDK path) ──
  # AutoGenerateKeyCSRUtil.getToolPath() uses `isMac || isLinux` and builds
  # <IDE home>/jbr/Contents/Home/bin, then requires keytool inside it (the CSR
  # step resolves java there too). Automatic signing fails with "No available
  # JDK is found." / "生成私钥时发生错误。" when that path is not a populated
  # JDK bin directory. Per-file symlinks, not one link for the directory: a
  # directory symlink round-tripped through the deb came out as an empty real
  # directory, and `ln -sf` into an existing directory silently creates
  # bin/bin instead of replacing it.
  rm -rf "$_pkg/jbr/Contents"
  mkdir -p "$_pkg/jbr/Contents/Home/bin"
  for _jbt in "$_pkg/jbr/bin/"*; do
    [[ -f "$_jbt" ]] && ln -s "../../../bin/$(basename "$_jbt")" "$_pkg/jbr/Contents/Home/bin/$(basename "$_jbt")"
  done

  # ── Wrapper script ──
  cat "$startdir/scripts/devecostudio.sh" > "$_pkg/bin/devecostudio.sh"

  # ── product-info.json (extracted from Mac DMG, transformed for Linux via jq) ──
  jq \
    --arg os "Linux" \
    --arg arch "$_pinfo_arch" \
    --arg launcher "bin/devecostudio" \
    --arg java "jbr/bin/java" \
    --arg vmopts "bin/devecostudio64-lin.vmoptions" \
    --arg wmclass "jetbrains-deveco-studio" \
    --arg svg "bin/devecostudio.svg" \
    '.svgIconPath = $svg |
     .launch[0].os = $os |
     .launch[0].launcherPath = $launcher |
     .launch[0].javaExecutablePath = $java |
     .launch[0].arch = $arch |
     .launch[0].vmOptionsFilePath = $vmopts |
     .launch[0].startupWmClass = $wmclass |
     del(.launch[0].svgIconPath) |
     .launch[0].additionalJvmArguments |= (
       map(gsub("\\$APP_PACKAGE/Contents/"; "$IDE_HOME/")) |
       map(select(test("com\\.apple\\.eawt|com\\.apple\\.laf|sun\\.lwawt") | not)) |
       . + [
         "--enable-native-access=ALL-UNNAMED",
         "-Dawt.lock.fair=true",
         "-Dsun.tools.attach.tmp.only=true",
         "-Dglfw.im.module=fcitx",
         "--add-opens=java.desktop/com.sun.java.swing.plaf.gtk=ALL-UNNAMED",
         "--add-opens=java.desktop/javax.swing.text.html.parser=ALL-UNNAMED",
         "--add-opens=java.desktop/sun.awt.X11=ALL-UNNAMED"
       ]
     )' \
    "$_mac/Resources/product-info.json" > "$_pkg/product-info.json"
}

_pkg_strip_and_perms() {
  local _pkg="$1"
  msg2 "Stripping Linux binaries..."

  # Strip JBR, launcher, native .so; the SDK is left alone (its host
  # toolchains ship with debug info, and it carries other-arch binaries)
  find "$_pkg/jbr" -type f -executable -exec strip --strip-all {} \; 2>/dev/null || true
  strip --strip-all "$_pkg/bin/devecostudio" 2>/dev/null || true
  find "$_pkg/lib" -name '*.so' -exec strip --strip-unneeded {} \; 2>/dev/null || true
  strip --strip-all "$_pkg/bin/fsnotifier" 2>/dev/null || true

  msg2 "Fixing permissions (Mac DMG files have 700)..."

  # Mac DMG preserves 700 permissions via cp -a; fix for world-readability
  # (-exec ... {} + batches files per chmod call; the per-file {} \; form
  # forks a process per file and is the slowest part of the build)
  find "$_pkg" -type d -exec chmod 755 {} +
  find "$_pkg" -type f -exec chmod 644 {} +

  # Restore executability for all ELF binaries and shebang scripts.
  # Use Python (not `file`) to avoid crashes on the huge file tree.
  python3 - "$_pkg" << 'PYEOF'
import os, sys
root = sys.argv[1]
for dirpath, dirnames, filenames in os.walk(root):
    for fn in filenames:
        p = os.path.join(dirpath, fn)
        try:
            with open(p, 'rb') as f:
                head = f.read(256)
            # ELF magic, or a shebang anywhere in the first 256 bytes
            # (some CLI scripts put a copyright comment before #!)
            if head[:4] == b'\x7fELF' or b'#!' in head:
                st = os.stat(p)
                if not st.st_mode & 0o111:
                    os.chmod(p, st.st_mode | 0o111)
        except OSError:
            pass
PYEOF
}

_pkg_cpp_lsp() {
  local _pkg="$1"
  msg2 "Installing the C/C++ language server (clangd) shim..."

  # The cpp-lsp plugin does not search PATH: it hardcodes
  #   tools/llvm/server/lsp/linux/clangd
  # (DevEcoStudioLspConfiguration#getCertainPath). Huawei's tools/llvm is
  # Mac/Windows-only and excluded above, so install a wrapper around the SDK
  # clangd; it drops the two Huawei-private options (--sdk-cache-path/
  # --sdk-default-path) that stock clangd rejects.
  mkdir -p "$_pkg/tools/llvm/server/lsp/linux"
  cat "$startdir/scripts/clangd-lsp-wrapper" > "$_pkg/tools/llvm/server/lsp/linux/clangd"
  chmod +x "$_pkg/tools/llvm/server/lsp/linux/clangd"
  [[ -x "$_pkg/sdk/default/openharmony/native/llvm/bin/clangd" ]] \
    || { error "SDK clangd missing; the C/C++ language server wrapper would be dead"; exit 1; }

  msg2 "Dropping the cpp-lsp setExecutable gate..."

  # The plugin chmods that file before checking it exists, and java.io.File's
  # chmod fails for every non-owner even when the file is already executable —
  # so it reports "clangd setExecutable failed" and disables C/C++ support. The
  # chmod is pointless; the patch turns its failure branch into dead code. See
  # scripts/patch-cpp-lsp.py.
  python3 "$startdir/scripts/patch-cpp-lsp.py" "$_pkg" \
    || { error "patch-cpp-lsp.py failed (the cpp-lsp jar shape changed?)"; exit 1; }
}

_pkg_cleanup() {
  local _pkg="$1"
  msg2 "Cleaning platform cruft..."
  find "$_pkg" -name '*.exe' -not -name 'Emulator.exe' -delete
  find "$_pkg" -name '*.dll' -delete
  find "$_pkg" -name '*.dylib' -delete
  find "$_pkg" -name '*.jnilib' -delete
  find "$_pkg" -name '*.bat' -delete
  find "$_pkg" -name '*.ps1' -delete

  # The Cangjie plugin assumes Windows unless it is macOS:
  # CangjieLspConfiguration picks "LSPServer.exe" and only isMac() strips the
  # suffix (the formatter, linter and test runner do the same for
  # cjfmt/cjlint/hle/llvm-profdata). Provide the Windows names as symlinks to
  # the real binaries — the same trick as the emulator's Emulator.exe. This has
  # to come after every delete above: run earlier, the *.exe rule deletes the
  # links and the *.dll rule leaves dangling "<name>.dll.exe" behind.
  if [[ -d "$_pkg/sdk/default/cangjie/build-tools" ]]; then
    for _cjbin in bin tools/bin third_party/llvm/bin; do
      for _cjf in "$_pkg/sdk/default/cangjie/build-tools/$_cjbin/"*; do
        [[ -f "$_cjf" && "$_cjf" != *.dll && "$_cjf" != *.exe ]] \
          && ln -sf "$(basename "$_cjf")" "$_cjf.exe"
      done
    done
  fi

  # The Mac DMG ships a Mach-O python under plugins/app-analyzer/lib/python
  # (appanalyzer uses it for venv/pip). It cannot run on Linux. Replace it
  # with a real Linux Python 3.12.10 (python-build-standalone): Huawei's
  # appanalyzer only ships requirements resources for 3.11/3.12, and its
  # venv dir name falls back to a hardcoded 3.12.10, so the version must
  # match exactly or the requirements path lookup misses.
  _pybase="$_pkg/plugins/app-analyzer/lib/python"
  rm -rf "$_pybase/bin" "$_pybase/include" "$_pybase/lib" "$_pybase/share"
  cp -a "$srcdir/python/bin" "$_pybase/bin"
  cp -a "$srcdir/python/lib" "$_pybase/lib"
  cp -a "$srcdir/python/include" "$_pybase/include"

  # Wrap the bundled python3 (the venv symlinks inherit it): Huawei's pip
  # flow runs `pip wheel <lib> --no-deps` then `pip install <lib>
  # --no-index`, so torch's Linux-only nvidia deps are never fetched. Strip
  # both flags so pip resolves deps from the network on demand. python3 is a
  # symlink to the real python3.12 ELF, so rm it first — `cat >` through
  # the symlink would overwrite the ELF and create a wrapper→wrapper
  # recursion loop.
  rm -f "$_pybase/bin/python3"
  cat "$startdir/scripts/python3-wrapper" > "$_pybase/bin/python3"
  chmod +x "$_pybase/bin/python3"

  # codelinter (and the IDE's appanalyzer) writes logs and temp files
  # under tools/codelinter/linter/result/ — make it world-writable so
  # running without sudo works. The x64 CLI zip ships the (empty) directory,
  # the arm64 one does not, so create it instead of assuming it.
  mkdir -p "$_pkg/tools/codelinter/linter/result"
  chmod 777 "$_pkg/tools/codelinter/linter/result"

  # macOS code-signature xattr sidecar files ("<file>:com.apple.cs.*") ship
  # in plugins' node_modules etc.; they are useless on Linux
  find "$_pkg" -name '*:com.apple.cs.*' -delete 2>/dev/null || true

  # Remove Windows/macOS wrapper scripts, but keep real .sh files inside the
  # SDK (lldb launchers, cmake modules, build helpers)
  find "$_pkg/bin" "$_pkg/tools/bin" -name '*.sh' \
    -not -path '*/bin/devecostudio.sh' \
    -not -path '*/bin/install-extra-sdk.sh' \
    -not -path '*/bin/patch-extra-sdk.sh' -delete 2>/dev/null || true
  find "$_pkg/plugins" -name '*.sh' -delete 2>/dev/null || true

  # Guard: the cleanup above matches by name and has silently eaten our own
  # bin/*.sh scripts twice — fail the build instead of shipping them missing.
  for _s in devecostudio.sh install-extra-sdk.sh patch-extra-sdk.sh; do
    [[ -f "$_pkg/bin/$_s" ]] || { error "$_pkg/bin/$_s was deleted by the cleanup pass"; exit 1; }
  done
}

_pkg_desktop() {
  local _pkg="$1"

  # ── Desktop entry & symlink ──
  install -Dm644 "$srcdir/devecostudio.desktop" "$pkgdir/usr/share/applications/devecostudio.desktop"
  mkdir -p "$pkgdir/usr/bin"
  ln -sf /opt/devecostudio/bin/devecostudio.sh "$pkgdir/usr/bin/devecostudio"
}

package() {
  local _mac="$srcdir/mac_dmg/DevEco-Studio/DevEco-Studio.app/Contents"
  local _idea=$(find "$srcdir" -mindepth 1 -maxdepth 1 -type d -name 'idea-IU-*' | head -1)
  local _cli="$srcdir/command-line-tools"
  local _pkg="$pkgdir/opt/devecostudio"
  local _scripts=(devecostudio.sh install-extra-sdk.sh patch-extra-sdk.sh patch-previewer.py
    patch-emulator-list.py emulator-wrapper-patch.sh python3-wrapper append.vmoptions)
  for _s in "${_scripts[@]}"; do
    if [[ ! -f "$startdir/scripts/$_s" ]]; then
      error "missing shared script: scripts/$_s (edit/commit scripts/ and rebuild)"
      exit 1
    fi
  done

  _pkg_base "$_mac" "$_cli" "$_pkg"
  _pkg_scripts "$_pkg"
  _pkg_ide_components "$_mac" "$_idea" "$_pkg"
  _pkg_sdk_and_cli "$_cli" "$_pkg"
  _pkg_launcher "$_mac" "$_pkg"
  _pkg_strip_and_perms "$_pkg"
  _pkg_cpp_lsp "$_pkg"
  _pkg_cleanup "$_pkg"
  _pkg_desktop "$_pkg"
}
