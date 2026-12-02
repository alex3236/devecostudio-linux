# DevEco Studio Linux Package — Implementation Details

This file documents **why** the PKGBUILD does what it does — every piece of
"magic", the upstream quirk it works around, and the details that matter
when maintaining or forking this package. The README is the user-facing
view; this is the developer-facing view.

## Architecture: three sources, one package

| Source | What it provides | Why |
|---|---|---|
| **Mac DMG** (`devecostudio-mac.zip`) | `lib/*.jar`, `plugins/`, `modules/`, `license/`, `build.txt`, `bin/devecostudio.svg`, `bin/idea.properties`, `bin/devecostudio.vmoptions`, `Resources/product-info.json`, `tools/UxTestService` | Huawei ships DevEco Studio for Windows, macOS, and Linux. The Windows installer is an `.exe` that is painful to extract and lags in version; the Mac DMG extracts trivially with `7z x` and all of these files are platform-independent (Java bytecode, resources, templates). |
| **JetBrains IDEA tarball** (`idea-${_ideaver}.tar.gz`, `idea-${_ideaver}-aarch64.tar.gz`) | `jbr/`, `bin/idea` launcher, `bin/fsnotifier`, `lib/native/<linux-arch>/`, `lib/pty4j/linux/`, `lib/jna/<arch>/`, `lib/skiko-awt-runtime-all/` | The macOS-specific bits (JBR, launcher, native `.so`s) are replaced with Linux ones. DevEco pins an IDEA baseline (`_ideaver`); JetBrains publishes that release per architecture and both archives carry the same build number (`idea-2026.1.3` and `idea-2026.1.3-aarch64` are both `IU-261.25134.95`). |
| **Command Line Tools for Linux** (`commandline-tools-linux-x64.zip`, `commandline-tools-linux-arm64.zip`) | `sdk/`, `tool/node/`, `hvigor/`, `ohpm/`, `hstack/`, `codelinter/`, `emulator/`, `arktsdoc/`, `bin/` wrappers | The CLI zip already contains Linux-native versions of every tool, and its SDK is the one the IDE needs. |

Everything from the Mac DMG that is not on the list above is either
platform-native (and unusable on Linux) or duplicated by the CLI: `jbr`,
`sdk/default`, `tools/emulator`, `tools/llvm`, `tools/profiler`,
`tools/node`, `tools/dumpParser` are all excluded during DMG extraction
(`prepare()`).

The two Huawei zips are **user-supplied** (Huawei's download links are
signed and expire), renamed to version-independent filenames
(`devecostudio-mac.zip`, `commandline-tools-linux-{x64,arm64}.zip`);
`build.sh` also accepts Huawei's own versioned filenames. Only the IDEA and
CPython tarballs are auto-downloaded. The two Huawei zips are `'SKIP'` in
`sha256sums` by default (signed, expiring links; Huawei also re-issues the
same version with different bytes), so a new version only needs `pkgver`;
set `MAC_ZIP_SHA256`/`CLI_ZIP_SHA256` to pin them. The IDEA and CPython
tarballs keep real sums.

### Target architectures: x86_64 and aarch64

`CARCH` (makepkg sets it; `build.sh` exports it from `--arch`, defaulting to
`uname -m`) selects everything architecture-specific in one case block at the
top of the PKGBUILD: the CLI zip name, the IDEA tarball name/URL, the CPython
build triple, the IDEA `lib/native/<dir>` + `lib/jna/<dir>` sources, the
`product-info.json` `launch[].arch` token, and the deb/rpm arch spellings. Per
architecture the IDEA and CPython checksums are pinned; the two Huawei zips
stay `SKIP` (see above). `source`/`sha256sums` keep the same positions so the
two arrays stay parallel.

Trap: because `sha256sums` holds variables rather than literals, `updpkgsums`
replaces the whole array with the hashes of the files present locally — fine
for a one-off build, but that edit drops the arch switch and must not be
committed.

This is **not** a cross build: JBR, the launcher, `fsnotifier`, node, the
Emulator and the SDK host toolchains are target-arch binaries, so the build
host has to match. `build.sh` refuses a mismatch (with `--stage` it only warns,
since there the arch only renames the outputs).

What was verified against the 26.0.0.851 archives (not inherited from x86_64):

- The **Mac ARM DMG** (`deveco-studio-26.0.0.851-aarch64.dmg`) has the same
  volume name and `DevEco-Studio.app/Contents` tree as the x64 one, and every
  path `prepare()`/`package()` reads exists — including the `7z` exclusion list.
  Its `lib/` carries `native/mac-aarch64`, `jna/aarch64`, `skiko-awt-runtime-all/
  libskiko-macos-arm64.dylib`, all of which are dropped or replaced anyway, so
  either Mac build works for either target.
- The **arm64 CLI zip** has the identical `command-line-tools/` layout. Its
  `node`, `Emulator`, `emulator-crash-service` and `hdc` are ELF `EM_AARCH64`
  (`e_machine` `0xb7`), and `ohpm`'s `@ohos/tar_rs` ships `.node` binaries for
  every platform including `linux-arm64-gnu`.
- One real gap: the **arm64 CLI zip contains no Previewer binary** —
  `sdk/default/openharmony/previewer/` holds only `NOTICE.txt` and
  `oh-uni-package.json`, where x64 also ships `common/bin/Previewer`. The
  previewer never worked on Linux (see above); on aarch64 `hvigorw test` now
  fails at spawn instead of at the "Linux is not supported" line, and
  `scripts/patch-previewer.py` (which patches *hvigor*, not the SDK) rejects
  immediately either way.
- The IDEA archives differ in one layout detail: `lib/pty4j/linux/` holds
  `x86-64/` on x64 but `aarch64/` on aarch64. The PKGBUILD copies the whole
  `lib/pty4j/linux/` tree, so it never names that subdir. `lib/native/` and
  `lib/jna/` *are* named, because the package must not ship the other arch.

## The magic, by area

### Emulator (`Emulator.exe` symlink)

Huawei's code (`LocalDeviceConnection.getEmulatorPathName`) only
distinguishes **Mac vs non-Mac**; the non-Mac branch hardcodes
`Emulator.exe`. On Linux the binary is named `Emulator`, so without a
symlink the Device Manager fails every operation ("get emulator status
failed") and debugging fails ("The emulator file ... is missing"). The
package ships `tools/emulator/Emulator.exe -> Emulator`.

Two consequences of the symlink:
- The `.exe` cleanup pass must keep it: `find "$_pkg" -name '*.exe' -not -name 'Emulator.exe' -delete`. (A past bug deleted it; it only existed locally because it had been created by hand.)
- The emulator binary itself comes from the **CLI** zip (Linux ELF), not the Mac DMG (Mach-O).

### Emulator bzip2 soname (`libbz2.so.1.0` -> `libbz2.so.1`)

The x86_64 emulator binary and its bundled `libavformat.so` were linked
against the Debian-style bzip2 soname `libbz2.so.1.0` (the arm64 `Emulator`
does not link libbz2 at all). Fedora, RHEL and openEuler ship
`bzip2-libs` whose soname is `libbz2.so.1`, so there the emulator dies with
`error while loading shared libraries: libbz2.so.1.0` — and because the IDE
queries the emulator every second for the device list and the Device Manager,
the device list stays empty instead of showing an error.

`libbz2.so.1` exists on Debian (`libbz2-1.0`), Fedora (`bzip2-libs`) and Arch
(`bzip2`) alike, so `package()` retargets the objects that still ask for the
old soname with `patchelf --replace-needed libbz2.so.1.0 libbz2.so.1` and then
asserts the new name with `patchelf --print-needed`. `--replace-needed` is a
silent no-op when the name is absent, so the loop checks `--print-needed`
first and skips objects without the dependency; the assertion only runs after
an actual replacement. The retarget is done at build time rather
than by an install hook for two reasons: the distro-agnostic tarball has no
install hooks at all, and a symlink created inside `/opt/devecostudio` by a
postinstall script is unowned by the package and would also run on removal
(the same script is wired to both `postinstall` and `postremove` in
`nfpm.yaml`). `patchelf` is therefore a build dependency, and `bzip2` is a
runtime dependency of the Arch package (the deb/rpm equivalents are
`libbz2-1.0` / `bzip2-libs` in `nfpm.yaml`).

Unrelated but adjacent fragility: the package ships `libavformat.so` without a
versioned name while its SONAME is `libavformat.so.61`, so `libavdevice.so` and
`libavfilter.so` can only resolve it from the host's ffmpeg. The normal emulator
start path does not load them, but a host whose ffmpeg major differs would
break the media pipeline.

### Emulator system images

The IDE's "install emulator" wizard only appears when the emulator binary
is missing, and downloads binary **and** system image together. Because we
bundle the binary, the wizard never triggers. The images themselves are listed
in the Device Manager (see the next section for why that works on Linux);
without touching the IDE they can be fetched anonymously with
`Emulator -install -deviceType phone -osVersion "<version>"`, or copied from
another platform's install into `~/.Huawei/Sdk/system-image/`.

### Emulator cloud image list (`osType` bent to `windows`)

Huawei's remote SDK manager (`POST .../sdkmanager/v9/hos/getSdkList`) returns
an empty list for `osType: "linux"` and the full image set for `"windows"`.
The IDE builds that parameter through `SdkSettings.getOsType()`, whose default
method body is literally `invokestatic OsTypeUtil.getOsType()`, on the class in
`plugins/openharmony/lib/sdk-core-*.jar`. That method maps `os.name` to
`mac` / `windows` / `linux` / `other` through constant-pool strings.
`scripts/patch-emulator-list.py` rewrites its Linux branch (`ldc #31`,
"linux", followed by `areturn`) to return the "windows" constant instead. That
is exactly what Huawei's own Linux CLI emulator does: the binary carries
`windows` immediately before the `osType` request field.

Three constraints the patcher is built around:

- **Only the sdk-core copy is patched.** `lib/hwlib.jar` ships a second
  `OsTypeUtil.getOsType()` whose callers are `DevEcoUpdateCheckerService` (the
  update checker) and `projectmgmt`'s `RenderHashMap`, which does
  `putIfAbsent("osType", ...)` and so feeds `windows` into the project-template
  renderer. Bending that copy would make the IDE pretend to be Windows to the
  update server and inject `windows` into generated project files, for no
  benefit: the whole SDK-manager chain (`SdkSettings`,
  `AbstractRemoteComponentLoader`, `InstallTaskImpl`,
  `OhRemoteComponentLoader`, `ARKUIXRemoteComponentLoader`) resolves to the
  sdk-core class.
- **Constant-pool indices are resolved, not hardcoded.** `#31`/`#27` are
  incidental to the class layout, so the patcher parses the pool, finds the
  `String` entries for "linux" and "windows", and handles both `ldc` and
  `ldc_w`. It exits non-zero when the expected shape is absent, so an upstream
  reshuffle fails the build instead of shipping a silent no-op.
- **x86_64 only.** The images are x86_64 QEMU guests, so the patcher skips any
  tree whose `tools/emulator/Emulator` is not `EM_X86_64` - a non-x86_64 IDE
  would otherwise list images it cannot boot.

One side effect is worth knowing: the same utility serves every SDK-manager
request, so with the patch in place the **SDK Manager sees the Windows
component list**. Install additional SDKs the way `install-extra-sdk.sh` does
(from Huawei's commandline-tools zip) rather than through the IDE's SDK
Manager.

Verified on 26.0.0.851: `getOsType()` returns `windows` from the patched jar
(`linux` from the pristine one), and the Device Manager lists the cloud
images.

### Emulator paths (`~/Library/Huawei/Sdk`)

The emulator binary hardcodes the macOS-style user path
`~/Library/Huawei/Sdk` for system images. The launcher wrapper bridges it:
`ln -sfn "$HOME/.Huawei/Sdk" "$HOME/Library/Huawei/Sdk"` on every start.
The same bridge is added to the `Emulator` CLI wrapper (in
`tools/bin/Emulator`) so CLI-only users who never launch the IDE still get
working image paths.
The emulator also needs `QT_QPA_PLATFORM=xcb` (it ships only the xcb Qt
platform plugin — no Wayland build), set by the wrapper.

### Emulator software agreements (auto-accept)

The IDE launches the emulator **binary directly**, bypassing the CLI
wrapper. If the HarmonyOS software agreements were never accepted, the
emulator silently waits for a `y` on stdin and the IDE appears hung — the
classic "starts only after you've run the CLI once" trap.

The agreement state lives in `~/Library/Caches/Huawei/Emulator26.0/.emu_config`
(written by `Emulator -license accept`). The `Emulator` wrapper therefore
does:

```bash
_emu_config="$HOME/Library/Caches/Huawei/Emulator26.0/.emu_config"
if [[ ! -f "$_emu_config" ]]; then
    "$all_tool_dir/emulator/Emulator" -license accept
    exit 0   # original command not forwarded; re-run it
fi
```

Only **existence** is checked, not content — so users can opt out of the
auto-accept by truncating the file (`> .emu_config`), which makes the
wrapper pass through and let the emulator handle agreements itself. Note
`-license` itself always prompts regardless of state (it is not a status
query), and `-license accept` prints every agreement before finishing, so
it takes a while.

### Previewer: unavailable on Linux (how we know)

The previewer (on-device preview) is the one major feature that cannot
work on Linux. The reasons were found by disassembling the CLI's
`Previewer` ELF (`sdk/default/openharmony/previewer/common/bin/Previewer`),
not by guessing:

1. `strings` shows the smoking gun: `JsApp::Run ability start
   failed.Linux is not supported.`, and `objdump -d` reveals the failure
   is **compiled in**, not a runtime check — `RunDebugAbility` is a
   45-byte stub that only calls `PrintLog` with that message, while
   `RunNormalAbility` next to it is a full 1302-byte implementation.
   The debug path (which the IDE always uses, passing `-d`)
   was `#ifdef`-ed out of the Linux build.
2. The branch is chosen at runtime: `RunJsApp` reads a debug flag
   (`cmpb 0xaa(%r14)`), set from the command line via
   `CommandParser::IsSet("d")` → `JsApp::SetIsDebug(true)`.
3. Removing `-d` from the command line (so `RunNormalAbility` runs)
   makes it crash instead: SIGSEGV inside `RSUIContextManager`'s
   constructor, reached via `Window::Create → RSUIDirector::Init`.
   That is the Rosen **render-service client** — a system service that
   only exists on HarmonyOS devices, not on desktop Linux.

So the previewer is doubly blocked upstream: debug preview is compiled
out, and the non-debug path dies in the render-service client. Neither
can be fixed by packaging. (A red herring first: the previewer also
fails to load `libshared_libz.so` / `libhilog.so` — the CLI ships
`libhilog_linux.so` and no zlib shim — but adding those only gets the
engine to the point where it prints "Linux is not supported".)

On aarch64 there is nothing to analyse: Huawei's arm64 CLI zip ships **no
Previewer binary at all** (`sdk/default/openharmony/previewer/` holds only
`NOTICE.txt` and `oh-uni-package.json`), so the same code paths fail at
process spawn instead of inside the engine.

### `hvigorw test` hung forever (fixed in the package)

`hvigorw test` (local unit tests) never finished: it printed
`Finished :entry:default@UnitTestArkTS` and then nothing, forever. The
cause is hvigor's test driver, not our packaging —
`tools/hvigor/hvigor-ohos-plugin/node_modules/@ohos/coverage/lib/src/commandLine/localTest/previewer.js`,
`executeCoverageTest()`:

- it resolves its promise **only** when the Previewer prints a completion
  marker on stdout (`OHOS_REPORT_STATUS: taskconsuming`,
  `The AbilityDelegator.finishTest`, …) —
  `isShouldKillPreviewer()`'s first check is the constant
  `'[Engine Log]Error message:'`, which the stub's line does not match;
- `child.on('close')` only deletes the port — it never rejects;
- `stderr` is never read and there is no timeout.

On Linux the Previewer can never produce a marker (it dies on the missing
`libshared_libz.so`, or, with the libraries supplied, prints
`Linux is not supported` and returns **without exiting**), so the promise
never settles and hvigor waits silently.

`scripts/patch-previewer.py` (run from `package()`, so every build since
26.0.0.851-2 carries it) leaves the success path untouched and adds only
failure paths: child exit → reject, spawn failure → reject, stderr
forwarded to the logger, the `Linux is not supported` line → reject with an
actionable message, plus a `DEVECO_PREVIEWER_TIMEOUT_MS` backstop
(default 120 s). The `error`/`close`-only fix would still wait for the
timeout; the marker check is what makes it instant.

Measured by calling `executeCoverageTest()` directly with the real `.test`
artifacts of a project:

| scenario | result |
|---|---|
| Previewer missing a shared library (exit 127) | **0.24 s**, rejects; the loader error is now visible (it used to be swallowed) |
| libraries supplied → `Linux is not supported` | **0.69 s**, rejects with the "run instrumented tests instead" hint |

Trap found while verifying: the first version of the patch rejected
without `child.kill()`/`unref()`. The marker fired immediately, but the
orphaned Previewer kept Node's event loop alive, so the run still took the
full 120 s. `_prevFail()` now kills and unrefs the child.

A pattern miss only warns (upstream may reshape the file) — re-verify on
every new hvigor.

### Node.js layout (three symlinks, no real-file copy)

The CLI's `tool/node/` is the upstream node tarball layout: real binaries
in `bin/`, npm under `lib/node_modules/npm`. Three things are needed on top:

1. **Top-level tool symlinks**: `node`, `npm`, `npx`, `corepack` →
   `bin/*`. The IDE's File Watcher and various tools call
   `<nodeDir>/npm` etc. (This predates 26.0.0; it was the original 6.1.1
   fix.)
2. **`tools/node/node_modules -> lib/node_modules`** — satisfies the
   Windows branch of the IDE's npm check.
3. **`tools/lib/node_modules -> ../node/lib/node_modules`** — the actual
   Linux fix. The IDE's `getNpmVersionFast`
   (`project-mgmt-*.jar`, class `NodeConfigUtil`) reads npm's
   `package.json` **only** at `<nodeDir>/../lib/node_modules/npm/package.json`
   on Linux, i.e. `tools/lib/node_modules/...`, which upstream node layout
   never satisfies. Without it, every project sync reports *"Invalid
   project Node.js path ... Node.js 24.x is recommended"* and sync is
   interrupted (`SyncInterruptException`).

   The version check (`AbstractNodejsChecker.checkIsValidVersions`) needs
   **both** node and npm versions valid, or it notifies + throws. A
   "diagnostic" where renaming `tools/node/node` to `node.bak` makes the
   warning disappear is explained by `findRealNodeDir()` falling back to
   `tools/node/bin` when the top-level `node` is absent — and the npm
   check path then happens to resolve to the real npm location.

### CLI tool wrappers (three sed rewrites)

The CLI zip's `bin/` wrappers (`hvigorw`, `ohpm`, `hstack`, `codelinter`,
`Emulator`) are bash scripts that resolve their own location via
`cd "$(dirname "$0")"` and then walk up to find tools. Three fixes:

1. **`dirname "$0"` → `dirname "$(readlink -f "$0")"`**: when invoked
   through the `/usr/bin` symlinks, `$0` is `/usr/bin/<tool>` and
   `dirname` resolves to `/usr/bin` — every tool would look in the wrong
   place. (Same bug class as the old `/usr/bin/devecostudio` wrapper
   recursion.)
2. **`$all_tool_dir/tool/node` → `$all_tool_dir/node`** and
   **`$all_tool_dir/sdk` → `$all_tool_dir/../sdk`**: the wrappers assume
   the CLI's `bin/` sits next to `tool/` and `sdk/`; we copy them to
   `tools/bin/` where node is `tools/node` and sdk is `/opt/.../sdk`
   (parent of `tools/`).
3. **codelinter's inner launcher** (`tools/codelinter/bin/codelinter`)
   hardcodes `$ROOT_PATH/tool/node` and `$ROOT_PATH/sdk` (ROOT_PATH =
   `tools/`). Rather than creating `tools/tool/node` symlinks — which look
   like a second node install and can confuse IDE node discovery — the
   script itself is rewritten to `$ROOT_PATH/node` / `$ROOT_PATH/../sdk`.

### /usr/bin exposure

`devecostudio` always links to the wrapper. `hdc` is also always linked
(from the SDK toolchains; it is a plain ELF, not a wrapper). The five CLI
tools are exposed only if `_expose_cli_tools=true`; `hvigorw`/`ohpm`/`hstack`
use their original names (Huawei-specific, unlikely to collide), while
`codelinter`/`Emulator` get an `h` prefix (`hcodelinter`, `hemulator`)
unless `_hprefix_generic_tools=false`. Toggle both at the top of the
PKGBUILD.

### Desktop entry & taskbar icon

The dock/taskbar does **not** draw the window's own icon: GNOME (and Zorin's
taskbar) resolves the window's WM_CLASS to a `.desktop` file and shows that
file's `Icon`. Only a window that resolves to *no* app falls back to
`_NET_WM_ICON` — which is exactly the "stuck with the default icon" symptom,
and it also leaves a second, duplicate launcher tile next to the window.

The value that resolves is `jetbrains-deveco-studio`. It is **not** taken
from the `startupWmClass` the build writes into `product-info.json`:

- the Linux launcher never reads that key — `strings bin/devecostudio` has no
  `wmclass` in it, and the splash/utility windows keep the argv[0]-derived
  `"devecostudio", "Devecostudio"` class instead. The PKGBUILD still writes
  the key, with the same string as the desktop entry, so the two copies
  cannot drift apart if a future launcher starts honouring it;
- the main project frame and IDEA's "Content window" get their class from the
  JVM: `ApplicationNamesSettings.getWMClass()` = `"jetbrains-"` + the `name`
  field of `product-info.json`, lowercased with spaces → dashes.
  "DevEco Studio" → `jetbrains-deveco-studio`. Both halves of WM_CLASS are
  that one string, so a single `StartupWMClass` covers res_name and res_class
  matching.

`StartupNotify=true` keeps one launcher tile while the JVM boots: the IDE
never sends the notification itself, the shell ends it when the first
matching window maps — which only happens once `StartupWMClass` matches.

`Icon` points at Huawei's SVG by absolute path (librsvg resolves it; a
hicolor theme install would need an icon-cache refresh in every packaging
format, so the path is kept).

Maintenance consequence: `StartupWMClass` tracks Huawei's product *name*, so
verify it after a version bump with the IDE running —

```sh
xlsclients            # find the window, then:
xprop -id <id> WM_CLASS
```

### vmoptions transformation

`bin/devecostudio64-lin.vmoptions` is the Mac `devecostudio.vmoptions`
sed-converted:
- `-Dsun.java2d.metal=true` → `-Dsun.java2d.opengl=true`
- drops `-Djava.security.manager` and the `-Dwsl` line
- appends `-Dawt.lock.fair=true`, `-Dsun.tools.attach.tmp.only=true`,
  `-Dglfw.im.module=fcitx` (GLFW IME module for JBR 25)
- appends `-Dide.browser.jcef.log.path=/tmp`: JCEF's `SettingsHelper`
  writes `jcef_<pid>.log` to `user.home` unless this property overrides
  the directory

`product-info.json` is not a static file — it is extracted from the DMG
and transformed with `jq` at build time: OS/arch/launcher/java/vmoptions
paths rewritten (`$APP_PACKAGE/Contents/` → `$IDE_HOME/`), macOS-only
`--add-opens` (com.apple.*, sun.lwawt) filtered out, Linux add-opens
(sun.awt.X11, com.sun.java.swing.plaf.gtk) and the native-access
flag appended, `startupWmClass=jetbrains-deveco-studio` (the same string as
`StartupWMClass` in the desktop entry — the Linux launcher ignores the key,
see "Desktop entry & taskbar icon"). `launch[].arch` is set from
`$_pinfo_arch` — `amd64` on x86_64, `aarch64` on aarch64, the same spelling
the matching IDEA `product-info.json` uses. The 202-entry
`bootClassPathJarNames` comes straight from the DMG — the jq filter never
hardcodes it. (A stale `product-info.json` in the repo was deleted for
this reason: it isn't read by the build.)

### JBR and native libs

JBR is wholesale replaced by the IDEA Linux JBR (`jbr/`). Native libs are
replaced per-directory: `lib/native/$_native_dir` (`linux-x86_64` /
`linux-aarch64`), `lib/pty4j/linux` (whole tree — its `x86-64`/`aarch64`
subdirectory is never named), `lib/jna/$_jna_dir/libjnidispatch.so` (`amd64` /
`aarch64`), and `lib/skiko-awt-runtime-all` (26.0.0 added this dir; the Mac DMG
ships a `.dylib`, replaced by the Linux version — the archive already holds
only the matching arch, `libskiko-linux-x64.so` vs `libskiko-linux-arm64.so`).
A mac-style `jbr/Contents/Home/bin` exists because some Huawei plugins hardcode
that path — `AutoGenerateKeyCSRUtil.getToolPath()` uses `isMac || isLinux` and
then requires `keytool` inside it (the CSR step resolves `java` there too), so
automatic signing fails with "No available JDK is found." /
"生成私钥时发生错误。" when the directory is empty. It is filled with one symlink
per JDK tool (`keytool -> ../../../bin/keytool`, …) instead of a single link for
the directory: the directory symlink round-tripped through the deb arrived as an
empty real directory, and `ln -sf` into an existing directory silently creates
`bin/bin` rather than replacing it.

### JCEF / CEF UI under Wayland

CEF-based UI (project structure dialog, markdown preview) crashes its GPU
process under Wayland: `eglCreateWindowSurface` segfault in the
`jcef_helper` GPU process, detected by the IDE as repeated GPU-process
restarts. The wrapper forces the X11 backend by default (`unset
WAYLAND_DISPLAY`, `GDK_BACKEND=x11`), which routes Chromium through
XWayland/GLX and works. Opt out with `DEVECO_DISABLE_X11_WORKAROUND=1`
(CEF pages then break). The IDE may also have persisted
`ide.browser.jcef.gpu.disable=true` in its registry from a crash episode.

### X11 / XWayland HiDPI

XWayland reports monitor scale 1.0 to JBR (per-monitor RANDR info is
missing), so with JRE-managed HiDPI the IDE locks its UI scale to 1.0 —
too small on HiDPI screens. Two things matter:

- `-Dide.ui.scale` (an IntelliJ property) forces the IDE scale; JBR's
  `sun.java2d.uiScale` alone does not work because per-monitor mode
  overrides it.
- The JCEF browser scale follows the IDE scale via
  `JBCefApp.getForceDeviceScaleFactor()`: with JRE HiDPI enabled it
  returns -1 (Chromium auto-detects — good), otherwise it returns
  `ScaleContext.PIX_SCALE` (the IDE scale — correct only if the IDE scale
  is right). Disabling JRE HiDPI (`uiScale.enabled=false` +
  `hidpi.mode=off`) therefore fixes the Swing UI but makes JCEF huge.

The wrapper reads the compositor scale (`wlr-randr`; needs
`WAYLAND_DISPLAY`, so it runs before the X11 workaround unsets it),
rounds to the nearest quarter step, and writes a one-line user vmoptions
overlay injected via `DEVECOSTUDIO_VM_OPTIONS`. That env var is read by
the native launcher and merged with the system vmoptions (verified: the
launcher reads both the main vmoptions file and the user overlay; a
user-level `devecostudio64.vmoptions` in the config dir works the same
way). `DEVECO_UI_SCALE` overrides the value (any number, as-is); `off`
skips the injection and leaves scaling to the JVM.

### C/C++ language server (clangd)

The cpp-lsp plugin does not look for clangd on `PATH`. Its decompiled
`DevEcoStudioLspConfiguration#getCertainPath` hardcodes one path per
platform below `<IDE home>`:

| platform | path |
|---|---|
| Windows | `tools/llvm/server/lsp/win/clangd.exe` |
| Linux | `tools/llvm/server/lsp/linux/clangd` |
| macOS arm64 | `tools/llvm/server/lsp/mac-aarch64/clangd` |
| macOS x64 | `tools/llvm/server/lsp/mac-x64/clangd` |

Huawei's `tools/llvm` is Mac/Windows-only and excluded in `prepare()`, so in
this port the file does not exist. The plugin then calls
`File#setExecutable(true)`; when that returns `false` it shows the notification
**"clangd setExecutable failed"** and returns `Optional.empty()` — C/C++
completion, navigation and diagnostics stay off for the whole session.

Two details break the obvious fixes:

- **The SDK clangd cannot simply be linked there.** The IDE passes two
  Huawei-private options to its own clangd build, `--sdk-cache-path=` and
  `--sdk-default-path=`; `sdk/default/openharmony/native/llvm/bin/clangd`
  (15.0.4, the same toolchain projects compile with) exits with
  `Unknown command line argument` on them. `scripts/clangd-lsp-wrapper`
  strips exactly those two and `exec`s the SDK binary. The other options the
  IDE passes are standard and accepted (`--compile-commands-dir=`,
  `--completion-style=detailed`, `--log=error`, `--use-dirty-headers`).
  Header resolution works through the CMake `compile_commands.json` the
  IDE writes during project sync; only Huawei's SDK index cache is lost.
- **Ownership, not the mode, is what matters.** `File#setExecutable(true)`
  is a `chmod`, so Java returns `false` for a root-owned file *even when it
  is already executable* (verified with the bundled JBR against a root-owned
  `/bin/ls`). The package therefore ships the wrapper `0755` and the install
  hooks (`devecostudio.install`, `scripts/postinstall.sh`) `chown` it to
  `$SUDO_USER`, falling back to the first `loginctl` user. An upgrade
  reinstalls the file root-owned, so the `post_install`/`post_upgrade` hooks
  repeat the `chown`.

Limits: on a machine with several desktop users only the hook's user gets
working C/C++ support; the distro-agnostic tarball has no hooks, and an image
build has no user yet. In those cases run

```sh
sudo chown "$USER": /opt/devecostudio/tools/llvm/server/lsp/linux/clangd
```

once as the user who will run the IDE.

### Permissions and executability

Mac DMG files ship 700; `cp -a` preserves that, so the package does a
global `chmod 755` on dirs and `644` on files, then restores exec bits.
The chmods use `find -exec chmod {} +` (batched), not the per-file `{} \;`
form — with ~130k files the per-file form forks a process per file and is
the slowest part of the build.
The exec-bit restore uses **Python reading the first 256 bytes** (ELF
magic `\x7fELF`, or a shebang `#!` anywhere in the head — some CLI scripts
put a copyright comment before the shebang, notably `hstack`). The `file`
utility was tried first and crashed with SIGSYS on the huge tree, silently
leaving helpers (e.g. `jbr/lib/jspawnhelper`, `emulator/Emulator`,
`tools/node/bin/node`) without +x, which broke child-process spawning
(`posix_spawn: EACCES`) — one of the classic "works until you run
something" bugs.

### Strip

`options=('!strip')` at the package level; stripping is done manually and
selectively (JBR binaries, launcher, native `.so`s, fsnotifier). The SDK
is deliberately **not** stripped (contains cross-compiled ARM binaries).

### Cleanup pass

`*.exe` (except `Emulator.exe`), `*.dll`, `*.dylib`, `*.jnilib`, `*.bat`,
`*.ps1` are deleted. `*.sh` cleanup is scoped to `bin/`, `tools/bin/`, and
`plugins/` — a blanket delete previously removed real SDK content
(`llvm/bin/lldb.sh`, cmake `Squish*.sh`).

### Bundled python is macOS-only (appanalyzer)

The Mac DMG ships a full python under `plugins/app-analyzer/lib/python/`
(Mach-O
binaries plus `com.apple.cs.CodeSignature` xattr sidecar files — proof it
was never meant for Linux). The IDE's appanalyzer (`hos-app-analyzer` jar)
uses it for venv/pip:

- `PathUtil.getInnerPythonHome()` → `<IDE>/plugins/app-analyzer/lib/python/bin`
- `PythonConfigUtil.PYTHON_COMMAND` → `python3`
- `createVenv` runs `<bin>/python3 -m venv --clear <venv>` — execve
  refuses Mach-O, so venv creation always failed with Huawei's misleading
  "check the venv directory permissions / is it locked" message. The venv
  parent dir is actually user-writable
  (`PathManager.getSystemPath()/caches/appanalyzer/pythonconfig`).
- `AllowedPython.VERSION_NUMBER` is parsed dynamically from
  `python3 --version`, but falls back to a hardcoded `3.12.10` when the
  probe fails — which it always does, because `getRealPythonPath()` returns
  a **file** path while `findRealPythonDir()` expects a directory. So the
  venv dir name is effectively pinned to `python_3.12.10`.

The fix replaces the whole `bin/ lib/ include/ share/` tree with a real
Linux CPython **3.12.10** from python-build-standalone
(astral-sh, MIT; `cpython-3.12.10+20250409-<triple>-install_only.tar.gz`,
where `<triple>` is `x86_64-unknown-linux-gnu` or
`aarch64-unknown-linux-gnu` per CARCH — an automatic source with a pinned
checksum for each). The version must stay exactly
3.12.10: the appanalyzer jar only ships requirements resources for
`python/3.11/` and `python/3.12/`, and `getLocalRequirements` reads
`/python/<minor>/requirements_internal.json` — a 3.14 interpreter produced
`/python/3.14/...` → resource missing → `localRequirements == null` → NPE
in `PipLibraryDownloadUtil.getPipLibraryDownloaded`. `python` sits in
`makedepends` (the exec-bit restore script needs a system interpreter), not
`depends` (the IDE never runs the system python).

### appanalyzer requirements path case mismatch

`initRequirements()` writes `requirements/python_3.12.10/requirements.json`
(`AllowedPython.getFileName()` = `python_%s`), but `getPipLibraryDownloaded`
reads `requirements/Python_3.12.10/requirements.json` — the version string
comes from `python3 --version` output (`"Python 3.12.10"`) with spaces
replaced by `_`. Case-insensitive filesystems (macOS/Windows, where Huawei
tests) treat these as the same file; Linux does not, so the read fails,
`parseProcess(null)` returns null, and every appanalyzer run dies with the
`localRequirements is null` NPE. The launcher bridges the two names with a
symlink (`Python_<ver> → python_<ver>`) and seeds `requirements.json` from
the jar's `python/3.12/requirements_external.json` when missing.

The seeding jar's filename carries the DevEco version
(`hos-app-analyzer-<pkgver>.jar`), so the launcher **globs** it
(`hos-app-analyzer-[0-9]*.jar`) rather than naming it — a hardcoded
`…-26.0.0.821.jar` silently seeded a **0-byte** file on 26.0.0.851 (the
rename to `-26.0.0.851.jar`), and because the check is `[[ ! -s ]]` it then
retried and failed on every launch. The seed now also writes to a temp file
and only `mv`s on success, so a failed extraction leaves nothing behind,
and it creates the `python_<ver>/` directory itself (Huawei normally does,
but the wrapper runs before appanalyzer's first launch too, and a missing
directory used to spam a redirect error on every start).

### appanalyzer torch scenario

Torch-related analysis works, with two upstream bugs worked around: (1) the
requirements pin `torchvision==0.21.0` which requires torch 2.6 (the pin is
torch 2.2.2) — a conflict that only resolves on non-Linux because the cuda
deps are `platform_system == "Linux"`-gated; (2) the pip flow runs
`pip wheel <lib> --no-deps` then `pip install <lib> --no-index
--find-links <cache>`, so torch's 11 Linux-only nvidia wheels
(nvrtc/cudnn/cublas/…) are never downloaded.

Fix, both in the package:

- **torchvision 0.21.0 → 0.17.2** in `requirements.json` (runtime, in the
  launcher, when the seed file still has the upstream version).
- **wrap the bundled `bin/python3`** at build time: a bash shim that strips
  `--no-deps`/`--no-index` from argv and `exec -a "$0"` the real ELF. The
  appanalyzer venv's `bin/python3` is a symlink to the bundled one, so the
  venv inherits the wrapper on creation — no timing gap on first use. Only
  Huawei's two pip invocations carry those flags, so every other call
  (version probes, `-m venv`, user pip) passes through untouched.

  Two traps: the shim must exec the **absolute** path to the real
  `python3.12` — `dirname $0` resolves to the venv's `bin/` where
  `python3.12 → python3` is a symlink loop (venv creation hangs); and it
  must keep `exec -a "$0"` so Python still finds the venv's `pyvenv.cfg`
  (otherwise pip installs into the bundled interpreter, which is
  root-owned and unwritable).

### codelinter needs a writable result dir

`tools/codelinter/linter/result/` holds `codelinter.log`, `arkPerfCheck.log`,
`hpauditTmp/`. The wrapper creates it and the linter writes into it on every
run; with the dir at root:755 and stale root-owned 600 logs from a previous
`sudo` run, a non-root user gets "failed to execute" with no log written.
The package chmods the dir to 777; a fresh install starts empty so no stale
files remain. (Root-owned 600 leftovers from manual sudo runs must be
deleted locally.)

The x64 CLI zip ships that (empty) directory; the arm64 zip does not, which
broke the first aarch64 CI run at the plain `chmod` (`No such file or
directory`, the last step of `package()`). The package now `mkdir -p`s it
first — same result on x64, and the world-writable dir exists on aarch64 too.

### `ohos-trace` plugin removal

`plugins/ohos-trace` is deleted; it carries the "lemon" plugin bug (exit hang).

### UxTestService

Mac-only tool in the DMG (Python, cross-platform). Comes from the DMG, not
the CLI. (The 26.0.0.821 Mac app still ships it under
`Contents/tools/UxTestService`.)

### app-analyzer moved to its own plugin (26.0.0.821)

The apptest/appanalyzer jar set and its bundled Mach-O python moved from
`plugins/harmony/lib/` to a dedicated `plugins/app-analyzer/` plugin. The
PKGBUILD's python replacement and the wrapper's venv workaround now target
`plugins/app-analyzer/lib/python`. Everything else (the case-symlink bridge,
the venv-name 3.12.10 fallback, the pip wrapper) is unchanged.

### arktsdoc (new in 26.0.0.821)

An ArkTS documentation generator shipped in the CLI tools. `arktsdoc-deveco`
resolves its root as `ARKTSDOC_HOME/../..` = `/opt/devecostudio`, so its
`tools/node` + `sdk` paths are already correct. The main `arktsdoc` wrapper
resolves `SHELLDIR/../..` = `/opt/devecostudio/tools` and references
`tool/node` + `sdk` relative to that — the PKGBUILD rewrites them like
codelinter's (`$ROOT_DIR/tool/node` → `$ROOT_DIR/node`, `$ROOT_DIR/sdk` →
`$ROOT_DIR/../sdk`). Both are exposed via `tools/bin/arktsdoc`.

### Cangjie plugin (仓颉): Linux build

Huawei publishes the DevEco Cangjie plugin only for Windows and macOS
(`devecostudio-cangjie-plugin-{windows,mac}-<ver>.zip`, gated behind an early
access signup), but it is almost entirely host-independent: the two zips hold
the same 1173 files and **not one byte differs**. The per-platform payload is
just the nested SDK zip plus three `bin/dap_server*` binaries. A Linux build
is therefore assembly, not porting, and `prepare()` does it inline when
`WITH_CANGJIE=true` (no separate script; see the packaging section below).

What `prepare()` does:

1. Takes the plugin zip as-is (all jars/templates/docs reused untouched; the
   plugin's `plugin.xml` wants build 261 — the IDE is `DS-261.*` — and its
   dependencies `com.huawei.ohos` / `com.huawei.deveco.insight` ship in this
   package).
2. Substitutes the nested `harmonyos-cangjie-sdk-<host>.zip` with Huawei's
   published **`cangjie-sdk-linux-x64-*.zip`**: same `cangjie/` tree, same
   `oh-uni-package.json` (26.0.1.130), `build-tools/bin/cjc` +
   `tools/bin/{LSPServer,LSPMacroServer,cjpm,cjlint,cjfmt,cjdb}` are Linux
   ELF x86-64, `third_party/llvm` carries `liblldb.so.15.0.4` + Linux
   `lldb-server`, and the host triple is `linux_x86_64_cjnative`.
3. **Grafts `cangjie/api/modules/` (206 `*.cj.d`) from the host bundle** —
   the published Linux zip omits it, but `cangjie-sdk-path.properties` points
   `sdk.build.cjdeclPath` at it and the plugin registers `.cj.d` as a
   declaration file type. The files are target-side (`linux_ohos_aarch64_*`)
   and byte-identical between the mac and windows bundles, so copying them
   from either is safe.
4. Drops the macOS/Windows `dap_server` binaries and the nested SDK zip from
   the repacked plugin, and smoke-tests `cjc -v` from the merged tree.

**Packaging (opt-in: `WITH_CANGJIE=true`, x86_64 only).** The feature is off
unless `WITH_CANGJIE=true` (PKGBUILD env, `build.sh --with-cangjie`, or the CI
input `make_cangjie`). On aarch64 the request is **skipped with a warning**
instead of failing (`_cjarch` is empty there): Huawei publishes no Linux
aarch64 Cangjie SDK, and failing the whole build for an impossible optional
feature helps nobody. CI follows the same rules: aarch64 + `make_cangjie` →
warning and skip; x86_64 + `make_cangjie` without both URLs → abort; URLs
given with `make_cangjie` off → warning, ignored. When on, the PKGBUILD resolves
both zips at the repository root, next to the other user-supplied Huawei
archives (`devecostudio-cangjie-plugin-{mac,windows}-*.zip` and
`cangjie-sdk-linux-x64-*.zip`) and fails naming the missing file if either is
absent. With the flag off, leftover zips are ignored with a `warning` so a
forgotten flag is visible. `prepare()` extracts and assembles the tree under
`$srcdir/cangjie/` — including the `cjc -v` smoke test, so a wrong-arch or
truncated zip fails the build — and `package()` copies it to
`sdk/default/cangjie/` plus `plugins/Cangjie/`, the exact formats DevEco
expects, so `pacman -U` is the whole install. CI feeds the zips from
`cangjie_plugin_zip_url` / `cangjie_sdk_zip_url`, which download under their
original names (the name is the discovery key) and are only fetched when
`make_cangjie` is on. The global cleanup leaves the payload alone except for
its 53 `*.dll` (Windows-host libraries, deleted like every other non-Linux
file) and the exec-bit pass restores `cjc`/`LSPServer` from the ELF magic.
`makedepends` gains `unzip`.

Verification traps worth re-checking on a new release:

- `unzip`/`bsdtar` only — both SDK zips carry symlinks (`cjc-frontend ->
  cjc`, `cjdb -> ../../third_party/llvm/bin/lldb`, 24 of them on the Linux
  build) and 7z drops chained links (issue #10).
- The Linux SDK binaries embed **Mach-O rpaths** (`LSPServer`:
  `@loader_path/../lib`, `cjpm`: `@loader_path/../../runtime/lib/
  linux_x86_64_cjnative`), which the ELF loader ignores — only `cjfmt` has
  the correct `$ORIGIN/../lib`. Without `LD_LIBRARY_PATH` they die with
  `libcangjie-lsp.so: cannot open shared object file`. The wrapper therefore
  exports `LD_LIBRARY_PATH` (host `tools/lib` + `runtime/lib/<host triple>`)
  and `DEVECO_CANGJIE_PATH`; `third_party/llvm/lib` is deliberately left out
  because it ships `libxml2.so.16`/`libLLVM.so` that would shadow system
  libraries for every IDE child.
- SDK discovery: `CangjieIdeaSdkInfoHandler.addExtendComponents` resolves
  `toolchains`' parent + `cangjie`, i.e. **`<sdk root>/default/cangjie/`** —
  a plain directory check, no `sdk-pkg.json` entry. `CangjieSdkUtil`
  (`DEVECO_CANGJIE_PATH`, `~/.cangjie-sdk`, `uni-package.json` /
  `oh-uni-package.json`, no version gate) is the SDK-manager side only.
- `CangjieSdkSync.getSdkZipFileName()` returns `""` on Linux (only
  `isWindows`/`isMac` branches exist), so the plugin's own bundled-SDK
  install is a silent no-op there; installing the SDK by hand is the
  supported path. The SDK-manager jar also has its own `OsTypeUtil` — the
  same class the `osType` cloud-list patch bends in `sdk-core`, so the Cangjie
  component's online SDK list would hit the same empty-list problem.
- `CangjieCompileArg` / `CangjieFormatCodeHandler` inject **DYLD_*** only
  and, on the non-Win/non-Mac branch, point at
  `runtime/lib/linux_ohos_aarch64_cjnative` (the OHOS *target* runtime, not
  the host one) — harmless once `LD_LIBRARY_PATH` names the host triple
  first, but do not "fix" it by symlinking target dirs.
- **Windows-first binary names.** `CangjieLspConfiguration` defaults to
  `LSPServer.exe` and only `isMac()` strips the suffix (the formatter, linter
  and test runner do the same for `cjfmt.exe`/`cjlint.exe`/`hle.exe`/...), so
  on Linux the IDE asks for a file that does not exist: "Cannot run program
  .../LSPServer.exe". `package()` installs `<tool>.exe -> <tool>` symlinks in
  `build-tools/{bin,tools/bin,third_party/llvm/bin}` — the same trick as the
  emulator's `Emulator.exe`.
- **`finish` marker, or the plugin reinstalls itself every sync.**
  `CangjieSdkSync` skips its bundled-SDK install only when `<plugin dir>/finish`
  exists *and* the SDK is already installed; otherwise it renames the SDK
  directory aside and unzips the "bundled" zip over it. On Linux
  `getSdkZipFileName()` returns `""`, so that "zip" is the plugin directory
  itself, and the rename of our root-owned `/opt/.../cangjie` fails with
  "The Folder ... is opened by another program." `package()` ships
  `plugins/Cangjie/finish` (empty) to record the vendor's "already installed"
  state.
- **Debugger stays unavailable on Linux**: no `dap_server` Linux binary
  exists in any of the three archives, and `OhFilePathUtils` only maps
  `dap_server.exe` / `dap_server-macos_{x64,aarch64}` (the mac binary is a
  Huawei CI build linking `liblldb.15.0.4` + libuv + libssh2). Same posture
  as the Previewer — document, don't fake it.

### Dual SDK: 26.0.0 vs older (6.1.1 etc.)

DevEco 26.0.0 shipped SDK components as Beta2 (`releaseType: Beta2`,
26.0.0.32), so built artifacts declared `Beta2`. From 26.0.0.821 on, the
bundled SDK is a **Release** one (26.0.0.105) — the default install
produces `Release` artifacts and needs no patches. The extra-SDK machinery
remains for older SDKs (e.g. 6.1.1 Release), switchable per project via
`compileSdkVersion`.

**Why the metadata edits failed (don't try again):**

- Editing only `releaseType` in the component metadata has no effect because
  hvigor's daemon caches component data, and the value is read from several
  places (`sdk-pkg.json`, `openharmony/*/oh-uni-package.json`,
  `hms/*/uni-package.json`).
- Editing the version numbers too (`26.0.0.32` → `6.1.1.125`) breaks
  version matching: `HosSdkInfoHandler.getLocalSdks()` filters local
  components by `HosSdkVersion.equals(compileSdkVersion-derived)`; a
  mismatch yields `SDK component missing`.

**The blockers and where their patches live:**

1. hvigor 26.0.0 validates the project's `compileSdkVersion` against
   `VersionConst.SUPPORT_COMPILE_VERSION` (= `"26.0.0"`) in
   `ValidateUtil.integrationVersionCheck()` (`validate-util.js`), rejecting
   anything else with `UNSUPPORTED_COMPILESDKVERSION`.
2. hvigor 6.26.4 (26.0.0.821) added `HmosSdkLoader.checkSdkVersionMatch`
   (`hmos-sdk-loader.js`) which rejects any `compileSdkVersion` whose API
   level differs from the latest support version with
   `COMPILE_SDK_VERSION_MISMATCH` (00303313) — surfaced as "configured
   version: 24, DevEco Studio version: 26.0.0"
   (https://developer.huawei.com/.../ide-hvigor-errorcode-00303-1).
3. The IDE's project sync (`HosIntegrationChecker.checkSameCompileSdkIfConfig`
   in `plugins/harmony/lib/hos-project-mgmt-*.jar`) requires every product's
   `compileSdkVersion` to equal the embedded SDK version (the max of
   `sdk-hos-core-osVersionMapperV2.properties` = `"26.0.0"`) and aborts sync
   with `SyncInterruptException` otherwise.

All three checks are hardwired to the bundled SDK version, so **no patch is
applied by default**. They live in `bin/patch-extra-sdk.sh` (idempotent,
self-elevating via `sudo`), which is invoked from two places:

- `bin/install-extra-sdk.sh`, right after it installs an older SDK;
- `devecostudio.install` (`post_install`/`post_upgrade`) with `--auto`, and
  the nfpm `scripts/postinstall.sh` for the deb/rpm builds. An upgrade
  restores the pristine hvigor/IDE files, so without this a user's older-SDK
  projects would silently stop syncing until they re-ran the installer by
  hand.

`--auto` no-ops unless an extra SDK is really installed: a directory under
`/opt/devecostudio/sdk/` other than `default/` that contains both
`sdk-pkg.json` **and** `openharmony/` (that predicate ignores leftover
metadata-only backup dirs).

The Python in both scripts is the one **inside the package**
(`plugins/app-analyzer/lib/python/bin/python3.12`) — `python` is only a
`makedepends`, and `.install` hooks run in a minimal environment where
`python3` may not even be on `PATH`.

The patches:

- hvigor (`validate-util.js`): Python string replacement turning the
  `printErrorExit` into `||void 0`
  (pattern `...isEqualApiVersion)(r,s)&&...||void 0`);
- hvigor (`hmos-sdk-loader.js`): same trick on
  `o.fullVersion!==e&&_log.printErrorExit(...)` → `o.fullVersion!==e||void 0`;
- IDE jar: single-byte patch in `HosIntegrationChecker.class` — the `ifne`
  after `StringUtil.equals()` becomes `goto` (byte sequence
  `b8 00 ad 9a 00 0b` → `b8 00 ad a7 00 0b`, verified identical in
  26.0.0.621, 26.0.0.821 and 26.0.0.851), so the error notification is
  never reached.

All patches are idempotent and pattern-matched, so they keep no backup
files — an earlier pair of `.orig` dumps under `hvigor-patch-backup/`
(workspace root, never committed) has been dropped. The string patterns
and the jar byte sequence were re-verified on 26.0.0.851 (hvigor 6.26.8) —
unchanged from 6.26.4. A miss only warns; if you need the pristine file
again, take it from the CLI zip
(`command-line-tools/hvigor/hvigor-ohos-plugin/src/...`).

The extra SDK is extracted with **bsdtar/unzip, not 7z**: 7z refuses the
SDK's symlink chains (`libunwind.so → libunwind.so.1`, `clang →
bisheng-clang`, `clang-cl → clang`, node's `bin/npm → ../lib/...`) as
"Dangerous link via another link was ignored" and silently drops them,
breaking the native toolchains (issue #10). The PKGBUILD's own DMG
extraction still uses 7z — that path only feeds `.dmg` → `Contents` and has
no such links.

With the checks gone, hvigor scans the whole SDK root
(`/opt/devecostudio/sdk/`) for components of any version and selects the
set whose `HosSdkVersion` matches the project's `compileSdkVersion`. The
artifact's `releaseType` follows the *selected SDK's own* metadata
(6.1.1 → `Release`, 26.0.0 → `Release`) — no `getReleaseType` patch needed.

**Installing the extra SDK** — `bin/install-extra-sdk.sh` (bundled, not on
PATH): extracts `sdk/default/{openharmony,hms,sdk-pkg.json}` from a Huawei
commandline-tools zip (in the build matching **your** architecture — the SDK
carries host binaries such as BiSheng clang and `hdc`, so the other arch's zip
installs toolchains this machine cannot execute), reads the SDK's `data.path`
(e.g. `HarmonyOS-6.1.1`)
from `sdk-pkg.json` to name the destination directory, copies it under
`/opt/devecostudio/sdk/<path>` with sudo, then calls
`bin/patch-extra-sdk.sh`. The directory name comes from the zip, so the
same script works for any version. If the target directory already exists
it skips the copy and still runs the patches — that is the intended way to
re-apply them after an upgrade (it used to `exit 1` there, so the old
"re-run this script after a package upgrade" note was wrong).

**Verified behavior** (26.0.0.621-9 and 26.0.0.821-1):

| project compileSdkVersion | SDK used | artifact |
|---|---|---|
| `'6.1.1(24)'` | HarmonyOS-6.1.1 | `Release`, compileSdkVersion 6.1.1.125 |
| `'26.0.0'` (or unset) | default | `Release`, compileSdkVersion 26.0.0.105 |

**Caveats:**

- After the patches are applied, restart any running hvigor daemon
  (`pkill -f daemon-process-boot-script`) so the new code is loaded.
- Code using API 26-only interfaces (e.g. `@ohos.multimedia.camera`
  `VideoSession`/`PhotoSession` — 26.0.0 made `VideoSession` a superset of
  `PhotoSession`; 6.1.1's `VideoSession` lacks the 5 manual-control mixins)
  won't compile against 6.1.1; widen the declared type (e.g. `PhotoSession`
  → `VideoSession`) or guard the calls.

## Runtime layout (installed)

```
/opt/devecostudio/
├── bin/
│   ├── devecostudio            ← IDEA launcher (stripped)
│   ├── devecostudio.sh         ← wrapper (env setup + path bridges)
│   ├── devecostudio.svg
│   ├── devecostudio64-lin.vmoptions
│   ├── idea.properties
│   └── fsnotifier
├── jbr/                        ← IDEA Linux JBR (+ Contents/Home/bin tool links)
├── lib/                        ← DMG jars + native/<linux-arch> + pty4j + jna + skiko
├── modules/
├── plugins/
├── sdk/                        ← CLI SDK (hdc at sdk/default/openharmony/toolchains/hdc)
├── license/
├── build.txt
├── product-info.json           ← jq-transformed from DMG
└── tools/
    ├── bin/                    ← CLI wrappers (readlink-fixed) + arktsdoc
    ├── node/ + lib/node_modules (2 symlinks above)
    ├── hvigor/ ohpm/ hstack/ codelinter/ emulator/ arktsdoc/ UxTestService/
/usr/bin/devecostudio → /opt/devecostudio/bin/devecostudio.sh
/usr/bin/hdc → /opt/devecostudio/sdk/default/openharmony/toolchains/hdc (always)
/usr/bin/{hvigorw,ohpm,hstack,hcodelinter,hemulator} (configurable)
```

The wrapper (devecostudio.sh) responsibilities, in order:
1. `_JAVA_AWT_WM_NONREPARENTING=1`
2. `QT_QPA_PLATFORM=xcb` (emulator Qt)
3. X11 backend for JCEF unless `DEVECO_DISABLE_X11_WORKAROUND=1`
4. `-Dskiko.renderApi=SOFTWARE -Dsun.java2d.opengl=false` when Mesa reports
   llvmpipe, otherwise the window turns black on every repaint;
   `DEVECO_RENDER_MODE` (auto/software/gl) overrides the detection
5. `~/Library/Huawei/Sdk` → `~/.Huawei/Sdk` bridge (emulator images)
6. exec the real launcher via `readlink -f` on `$0` (works through the
   `/usr/bin` symlink)

## Maintenance checklist

### Shared build scripts (`scripts/`)

The files that end up verbatim inside the package live in `scripts/` and
are the single source of truth — the PKGBUILD references them via
`$startdir/scripts/...` (makepkg cannot take subdirectory local sources):

- `scripts/devecostudio.sh` — the launcher wrapper (HiDPI injection, X11
  JCEF workaround, headless JCEF args, software-GL fallback,
  `~/Library/Huawei/Sdk` bridge, appanalyzer requirements case-bridge +
  torchvision seed)
- `scripts/clangd-lsp-wrapper` — the C/C++ language-server shim installed as
  `tools/llvm/server/lsp/linux/clangd`; strips Huawei-private clangd options
  (see "C/C++ language server (clangd)")
- `scripts/install-extra-sdk.sh` — the extra-SDK installer (bsdtar/unzip
  extraction, then calls `patch-extra-sdk.sh`); installed to
  `bin/install-extra-sdk.sh`
- `scripts/patch-extra-sdk.sh` — the three compileSdkVersion patches +
  the `--auto` detection used by the upgrade hooks; installed to
  `bin/patch-extra-sdk.sh`
- `scripts/patch-previewer.py` — build-time patcher for hvigor's local
  unit-test driver (fail fast instead of hanging); **not** shipped inside
  the package, it runs from `package()`
- `scripts/emulator-wrapper-patch.sh` — the license auto-accept block
  `sed`-inserted into the Emulator wrapper
- `scripts/python3-wrapper` — the pip `--no-deps`/`--no-index` stripping
  shim installed as the bundled python3
- `scripts/append.vmoptions` — the Linux-specific vmoptions lines appended
  after the DMG's macOS vmoptions conversion

They are NOT in `source=()` (no checksums): they are repo files like
`devecostudio.desktop`, so edit + commit + rebuild. The standalone
`build.sh` must reference the same files — never re-embed them.

### Standalone build (`build.sh`) + nfpm packaging

`build.sh` runs the PKGBUILD on any distribution without Arch/makepkg: it
`source`s the PKGBUILD, stubs the makepkg macros (`msg2`/`error`/`warning`),
sets `$srcdir`/`$pkgdir`/`$startdir` to `build/src`/`build/pkg`/the repo
root, and calls `prepare` + `package`. This is the answer to the
standalone build.sh from PR #11 — no 700-line port, the PKGBUILD stays
the single source of truth. **Rule: the PKGBUILD must only use the
`msg2`/`error`/`warning` macros and the `srcdir`/`pkgdir`/`startdir`
variables** — introducing another makepkg-only macro breaks standalone
builds. The same rule is why the *architecture* is read from `CARCH`
(a plain variable makepkg also sets) and why every URL and checksum the
script downloads comes from a PKGBUILD variable (`_idea_url`, `_idea_file`,
`_py_url`, `_py_file`, `_sha_idea`, `_sha_python`) instead of being
restated or parsed out of the file by line number.

Second trap, found the hard way in CI: build.sh sources the PKGBUILD under
`set -euo pipefail`, while makepkg has neither, so **any command that runs at
source time must not fail**. `_cangjie_plugin_zip=$(ls mac-glob windows-glob
| head -1)` looked fine — makepkg turned the `ls`-exits-2 into an empty
variable — but for build.sh (which runs after makepkg in the same CI step)
the failed command substitution aborted the script with `exit 2` and **no
output at all**. Use `for ... if [[ -f ]]` loops for optional inputs, and
remember `[[ -f x ]] && {...}` is not safe there either (the false test is a
status-1 command); write it as an `if`.

`--arch=x86_64|aarch64` sets `CARCH` before the PKGBUILD is sourced
(default: `uname -m`), and a target that differs from the host is refused
before anything is extracted.

Two modes:

- **Full build** (default): extracts the sources, downloads IDEA + CPython
  (cached under `build/downloads/`, verified against the PKGBUILD's
  checksums), then runs `prepare` + `package`. `--clean` forces
  re-extraction.
- **`--stage=DIR`**: package an existing staging tree (e.g. makepkg's
  `pkg/`) without building. This is what the GitHub Actions workflow uses
  after `makepkg` — no duplicated build.

Both modes produce the distro-agnostic tarball
(`devecostudio-<ver>-linux-<arch>.tar.gz`, `gzip -1` for speed — the same
compression the workflow uses) unless `--no-tarball` is given, plus
optionally `.deb`/`.rpm` with **nfpm** (`--deb`/`--rpm`), named with the
format's own arch spelling (`_deb_arch`/`_rpm_arch`, both derived from
`CARCH`). `-h`/`--help` prints usage.

What build.sh does beyond makepkg:

- Finds the user-supplied Huawei zips: the fixed `makepkg` name first, then
  Huawei's own versioned filename (`devecostudio-mac*.zip`,
  `commandline-tools-linux-<x64|arm64>*.zip` — the arch part is what the
  chosen `CARCH` needs).
- Extracts the sources itself (bsdtar/unzip for zips — 7z would drop the
  SDK symlinks — and tar for the IDEA/CPython tarballs).
- Copies `devecostudio.desktop` into `$srcdir` (makepkg does that for
  local sources).
- nfpm packaging: `nfpm.yaml` maps dependencies per format
  (`overrides: deb/rpm` — Debian names vs Fedora names like
  `libXScrnSaver`, `pulseaudio-libs`, `libxcrypt-compat`), `type: tree`
  pulls in the whole `/opt/devecostudio` tree, and the `/usr/bin`
  symlinks are declared individually. `scripts/postinstall.sh` runs
  `update-desktop-database` for both deb and rpm scriptlets **and**
  `patch-extra-sdk.sh --auto`, so deb/rpm get the same
  re-apply-the-patches-on-upgrade behaviour as pacman's `devecostudio.install`.

Pitfalls learned:

- nfpm 2.47 does **not** expand `{{ .Env.X }}` templates in the config
  (version ends up literal in metadata) — `build.sh` pre-renders with
  `envsubst` (`version: "${PKGVER}"`), which requires gettext.
- `.deb` and `.rpm` spell the same architecture differently (`arm64` vs
  `aarch64`), and nfpm has one `arch:` field, so the config is rendered
  **once per format** with `PKG_ARCH` set to that format's spelling.
- The staging tree is templated too (`STAGE`, an absolute path): `nfpm.yaml`
  used to hardcode makepkg's `pkg/devecostudio`, which only existed in
  `--stage` mode — a full `./build.sh --rpm` pointed at a non-existent
  directory.
- The staging tree from build.sh differs from makepkg's only by the SDK's
  static libraries (`*.a`): makepkg's fakeroot tidy removes 177 of them
  (SDK BiSheng `libc++.a` etc.), build.sh keeps them. No functional impact
  (static libs are link-time only).

### CI artifacts (GitHub Actions)

The workflow does **not** use a `container:` block: GitHub's
non-privileged containers lack `CAP_SYS_ADMIN`, so `swapon` fails with
`Operation not permitted`, and the runner's own swap is only 3 GB — while
the nfpm rpm packager builds the whole cpio payload in memory and peaks at
~16 GB RSS (measured). Instead:

- the job runs on the host and adds a 14 GB swapfile with sudo
  (`/ci.swap`; `fallocate` — the kernel rejects *sparse* swap files with
  "contains holes"); the host has 15 GB RAM, so the build has ~29 GB.
  Verified: a `docker run` container inherits the host's swap.
- `target_arch` picks the runner and the build path. `x86_64` keeps the
  Arch container: `docker run --rm -v $GITHUB_WORKSPACE:/work archlinux:base-devel`,
  `makepkg -sf` (**no `-c`** — `--clean` removes `pkg/`, which the packaging
  step needs) as a non-root `builder` user, then `/work/build.sh
  --stage=pkg/devecostudio ...` (tarball + nfpm deb/rpm from the same
  tree). nfpm is not in the Arch repos, so it is downloaded from the GitHub
  release (`nfpm_2.47.0_Linux_x86_64.tar.gz`, version pinned — update
  deliberately).
- `aarch64` runs on `ubuntu-24.04-arm`, where there is no makepkg (and no
  official Arch arm64 container image): the dependencies are installed with
  apt (`jq python3 p7zip-full libarchive-tools unzip binutils gettext-base
  patchelf`) and `./build.sh --arch=aarch64 ...` builds the tree itself. No
  Arch package is produced for aarch64 — Arch Linux ARM users run `makepkg -si`.
- nfpm on the ARM runner comes from the matching static release
  (`nfpm_2.47.0_Linux_arm64.tar.gz`).
- The two Huawei zips are **not** checksum-verified in CI (the PKGBUILD's
  `SKIP` stands): Huawei re-issues the same version with different bytes and
  the links expire, so a pinned sum only ever breaks the run. CI used to
  expose `MAC_ZIP_SHA256`/`CLI_ZIP_SHA256` inputs — removed. The PKGBUILD
  still honours those environment variables for a local reproducible build.

The run is trimmed by four boolean inputs — `make_arch`, `make_deb`,
`make_rpm`, `make_tarball` (all on by default):

- `make_arch=false` adds `makepkg --noarchive`: the Arch package is not
  needed, only the staging tree the other formats are made from, so the
  zstd step is skipped.
- `make_deb`/`make_rpm=false` skips the nfpm download and that format;
  `make_rpm=false` also skips the 14 GB swapfile step, since nothing else
  peaks near the runner's RAM.
- `make_tarball=false` passes `--no-tarball`, dropping the 4 GB gzip.

Artifacts are uploaded **separately** (not one giant bundle) so users
only download what they need, with the target architecture in the name;
each is ~3–4 GB:

- `devecostudio-arch-x86_64` — `.pkg.tar.zst`
- `devecostudio-deb-<arch>` — `.deb`
- `devecostudio-rpm-<arch>` — `.rpm`
- `devecostudio-tarball-<arch>` — `.tar.gz`

### New DevEco Studio release

1. Get the new `devecostudio-mac-<v>.zip` + `commandline-tools-linux-x64-<v>.zip`
   **and** `commandline-tools-linux-arm64-<v>.zip` from Huawei (signed,
   expiring links). The Mac zip may be either the x64 or the ARM build.
2. **Analyze the actual layouts first** (rule: never trust paths inherited
   from the previous release): `7z l`/`7z x` the DMG, diff `lib/`,
   `plugins/`, `tools/`, and read the new `Resources/product-info.json`
   (buildNumber → baseline IDEA version → `_ideaver`). Upstream moves
   things between versions — e.g. 26.0.0 flattened all jars into `lib/`
   and removed `lib/modules` + `lib/cds`, and added
   `lib/skiko-awt-runtime-all` and `tools/dumpParser` (Mach-O, excluded).
   Diff the **arm64** CLI zip against the x64 one as well: 26.0.0.851's
   arm64 build already differs by shipping no Previewer binary.
3. Update `pkgver`, `_ideaver`, and **both** branches of the `CARCH` case
   block: the two Huawei zip checksums per architecture, plus the IDEA and
   CPython checksums of the aarch64 archives when `_ideaver` moves (JetBrains
   publishes `idea-<ver>-aarch64.tar.gz` with a `.sha256` sidecar;
   python-build-standalone has no per-file checksum asset, so hash the
   download once).
4. Confirm the four patch patterns still match — hvigor
   `validate-util.js`, hvigor `hmos-sdk-loader.js`, the
   `hos-project-mgmt-*.jar` byte sequence (via
   `bin/patch-extra-sdk.sh`) and the previewer driver (via
   `scripts/patch-previewer.py`). All of them warn rather than fail, so
   read the build output: a silent "pattern not found" means the older-SDK
   or fail-fast behaviour is gone.
5. `makepkg -f` on each architecture, install, and run the test checklist below.

### Test checklist (after build)

- [ ] `devecostudio --version` prints the right build
- [ ] Taskbar: the running window shows the DevEco icon in one tile (no
      duplicate launcher) — `xprop -id <window> WM_CLASS` equals the
      `StartupWMClass` in `devecostudio.desktop`
- [ ] Project opens; hvigor **sync** succeeds (no Node.js path warning)
- [ ] C/C++ support: open a file under a module's `src/main/cpp` — completion
      works, no "clangd setExecutable failed" notification
      (`ls -l /opt/devecostudio/tools/llvm/server/lsp/linux/clangd` is owned
      by the desktop user)
- [ ] Cangjie (optional, user-assembled): open a `.cj` file — completion and
      navigation work, `cjfmt` runs, `cjlint` reports; debugging is expected
      to fail (no Linux `dap_server`)
- [ ] CEF UI works: project structure dialog, markdown preview
- [ ] Device Manager: emulator list loads; create/start/stop/edit/delete
- [ ] Debugging from the run panel (emulator started via CLI or IDE)
- [ ] All five CLI tools: `hvigorw --version`, `ohpm --version`,
      `hstack --version`, `hcodelinter --version`, `hemulator --version`
- [ ] `hdc list targets` sees a running emulator
- [ ] `hvigorw test` **fails fast** (seconds, with the "cannot run ArkTS
      tests on Linux" hint) instead of hanging silently
- [ ] With an extra SDK present, upgrading re-applies the patches — pacman
      prints `Extra SDK detected (<name>) — re-applying hvigor/IDE patches`

### Release

- Bump `pkgrel` for packaging changes, commit, GPG-sign, push
- Tag `v?`-style like `26.0.0.621-2` (annotated + signed) after local
  verification; README tells users to build from the tag.

## Known upstream quirks / traps

- **Huawei zips inside a zip**: `devecostudio-mac-*.zip` contains a `.dmg`.
  `prepare()` finds the `.dmg` with `find`.
- **`makepkg` auto-extracts** the two zips and the tarball into `$srcdir`
  before `prepare()` — do not re-extract them; `prepare()` only handles the
  DMG (with `7z x` include paths limited to `DevEco-Studio.app/Contents`
  and `-x!` exclusions).
- **pacman file conflicts on upgrade**: manually created symlinks on a
  previously-installed system (e.g. `tools/lib/node_modules`,
  `tools/node/node_modules`, `tools/emulator/Emulator.exe`) conflict with
  the package versions — remove them before `pacman -U`.
- **`7z x` "Dangerous link path" warning** for DMG extraction disappears
  once `Contents/jbr` is excluded.
- **`file` crashes** (SIGSYS) on the large tree — use the Python head-byte
  scan for exec-bit detection.
- **`ln -sf bin/*` from the wrong cwd** silently creates a broken
  `bin/*` symlink — always `(cd dir && ln -sf ...)`.
- The `find "$_pkg/bin" ... -name '*.sh' -delete` cleanup rule is a footgun:
  it has silently eaten our own `bin/*.sh` twice (`install-extra-sdk.sh`,
  then `patch-extra-sdk.sh`). Each of our scripts needs an explicit
  `-not -path`, and `package()` now asserts all three still exist.
- Wayland: JCEF GPU process crashes; use the X11 workaround.
