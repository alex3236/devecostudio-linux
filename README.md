# DevEco Studio — Linux PKGBUILD

**English** | [`中文`](README_CN.md)

<p align="center">
  <img src=".github/images/poster.png" alt="poster" width="80%" />
</p>

Thanks to [Cris.Q's porting notes](https://crisq.top/blog/deveco_linux_porting_notes), which inspired this project.

This is an Arch Linux PKGBUILD that packages DevEco Studio (Huawei's IDE for HarmonyOS development) from its Mac DMG distribution, bringing it to Linux with the help of JetBrains' IntelliJ IDEA native launcher and JBR.

It is not an official package. It is not endorsed by Huawei or JetBrains.

## Status

Everything works except the previewer. If you find any problems, file an issue.

If Huawei ships a native Linux build, this project will be archived.

> [!NOTE]  
> If you plan to use this project, reading the full README is strongly recommended; the collapsed sections are optional reading as needed.

## Building

Always check `PKGBUILD` yourself before using.

<details>
<summary><b>Build locally (any distro)</b></summary>
<br><table><thead><tr><td>

First, download two files from Huawei's website:

1. **DevEco Studio ${pkgver} for Mac**
2. The **Command Line Tools for Linux** matching the target architecture

Place both `.zip` files next to the PKGBUILD, **renamed** to `devecostudio-mac.zip`
and `commandline-tools-linux-x64.zip` (or `commandline-tools-linux-arm64.zip`).

Both `x86_64` and `aarch64` are supported; the build host has to match the
target architecture.

    # Clone the repo
    git clone https://github.com/alex3236/devecostudio-linux.git
    cd devecostudio-linux

    # Checkout latest tag (skip if you accept untested changes)
    git fetch --tags
    git checkout $(git describe --tags $(git rev-list --tags --max-count=1))

What to do next depends on your distro:

<details>
<summary><b>I'm on Arch Linux</b></summary>
<br><ul>

    makepkg -si

makepkg builds the package for the machine's own architecture.

Note: the zips from Huawei are not checksum-verified.
</ul>
</details>

<details>
<summary><b>I'm on another distro</b></summary>
<br><ul>

You will need these dependencies:

    bsdtar or unzip, jq, python3, curl, binutils, patchelf

To also build .deb/.rpm packages:

    nfpm, gettext

Then:

    # Show the build script's help
    ./build.sh -h

    # Example: build the tarball
    ./build.sh

    # Example: build the tarball and an rpm package
    ./build.sh --rpm

    # The target architecture
    ./build.sh --arch=aarch64

Note: the zips from Huawei are not checksum-verified.

</ul>
</details>

</td></tr></thead></table>
</details>


<details>
<summary><b>Build online (GitHub Actions)</b></summary>
<br><table><thead><tr><td>

1. **Fork** this repository.
2. Open the **Actions** tab, select **Build DevEco Studio PKGBUILD** and click **Run workflow**.
3. Optionally, "Use workflow from" a tagged release.
4. Pick `target_arch` — `x86_64` (default) or `aarch64`.
5. Fill in the two download URLs:
   - `mac_zip_url` — URL of the Mac zip (Intel or ARM, either works)
   - `cli_zip_url` — URL of the Command Line Tools zip for `target_arch`
6. Optionally override `pkgver` (leave empty to keep the value in `PKGBUILD`).
7. Choose which artifacts to build — selecting only what you need shortens the run
   - `make_arch`, `make_deb`, `make_rpm`, `make_tarball` (all on by default)
8. When the run finishes, download the artifacts for your architecture:
   - `devecostudio-arch-<arch>` — Arch package (x86_64 only: the aarch64 job
     runs on GitHub's ARM runner, which has no makepkg)
   - `devecostudio-deb-<arch>` — Debian/Ubuntu package
   - `devecostudio-rpm-<arch>` — Fedora/RHEL package
   - `devecostudio-tarball-<arch>` — for any other distro

</td></tr></thead></table>
</details>

<details>
<summary><b>Enabling the Cangjie plugin (optional)</b></summary>
<br><table><thead><tr><td>

The Cangjie plugin is not bundled by default.

To enable it (x86_64 only):

1. Prepare the files:
   - Local build: download them next to the PKGBUILD
     - `devecostudio-cangjie-plugin-{mac,windows}-<ver>.zip`
     - `cangjie-sdk-linux-x64-<ver>.zip`
   - Online build: fill in these fields
     - `cangjie_plugin_zip_url`
     - `cangjie_sdk_zip_url`

2. Enable the build flag
   - Local build (makepkg): `WITH_CANGJIE=true`
   - Local build (other distros): `./build.sh --with-cangjie`
   - Online build: the two URLs above plus `make_cangjie`

Note: debugging is unavailable, because Linux has no `dap_server`.

</td></tr></thead></table>
</details>

## Installing

    # Arch
    sudo pacman -U devecostudio-*.pkg.tar.zst

    # Debian / Ubuntu
    sudo apt install ./devecostudio_*.deb

    # Fedora / RHEL
    sudo dnf install ./devecostudio-*.rpm

<details>
<summary><b>Other distros (via tarball)</b></summary>
<br><table><thead><tr><td>

Extract the tarball and set up the launcher manually:

    sudo tar -xzf devecostudio-<ver>-linux-<arch>.tar.gz -C /opt
    sudo ln -s /opt/devecostudio/bin/devecostudio.sh /usr/local/bin/devecostudio
    sudo desktop-file-install /opt/devecostudio.desktop

You also need the runtime dependencies (package names vary by distro):
`libxss`, `libxtst`, `nss`, `alsa-lib`, `libxcrypt-compat`, `freetype2`,
`libpulse`, `bzip2`. Chinese input support needs `fcitx5`. Unlike the Arch
package, the bundled CLI tools are not linked into `/usr/bin` — call them
by full path under `/opt/devecostudio/tools/bin/`.

</td></tr></thead></table>
</details>

## Usage

Launch DevEco Studio with whatever you are familiar with (start menu / dock / command line).

### CLI tools on PATH

The IDE needs the bundled Huawei command-line tools at runtime, and they
also work standalone from a terminal. By default the package symlinks them
into `/usr/bin`:

- Always exposed: `devecostudio`, `hdc`
- Exposed by default: `hvigorw`, `ohpm`, `hstack`, `hcodelinter`, `hemulator`, `harktsdoc`;

`Emulator`, `codelinter` and `arktsdoc` are prefixed to avoid possible
collisions.

<details>
<summary><b>Adjusting the symlink behavior</b></summary>
<br><table><thead><tr><td>

Both behaviors are controlled by variables at the top of the PKGBUILD:

- `_expose_cli_tools=true`
    - If set to `false`, the by-default exposed commands are not symlinked into `/usr/bin`
    - They are still callable by full path under `/opt/devecostudio/tools/bin/`
- `_hprefix_generic_tools=true`
    - If set to `false`, no `h` prefix is added; `codelinter` and `Emulator` are exposed under their original names

Both only apply to the Arch package. The `/usr/bin` links in the `.deb` and
`.rpm` are declared statically in `nfpm.yaml` — always the `h`-prefixed
names — and the tarball ships no `/usr/bin` links at all.

</td></tr></thead></table>
</details>

### Installing an older SDK

The bundled SDK is HarmonyOS 26.0.0 (Release).
An older SDK (e.g. 6.1.1 Release) can be installed alongside and used per
project — useful for reproducing issues or building against an older API level.

<details>
<summary><b>How?</b></summary>
<br><table><thead><tr><td>

1. Download the corresponding CLI tools package;
2. Install the SDK into the IDE directory with the following command:
    ```shell
    # Install SDK from a Huawei CLI zip (needs sudo)
    sudo /opt/devecostudio/bin/install-extra-sdk.sh /commandline-tools-linux-x64-6.1.1.280.zip
    ```

3. Set the compile SDK in your project:
    ```json5
    "compileSdkVersion": "6.1.1(24)",
    "targetSdkVersion": "6.1.1(24)"
    ```

</td></tr></thead></table>

Installing an older SDK applies the patches that make it usable. A default
install stays pristine; the patches are applied by `install-extra-sdk.sh` and
re-applied automatically when the package is upgraded while another SDK is
present.

Note: source code using API 26-only interfaces (e.g. newer camera APIs)
will not compile against 6.1.1 — adjust or guard the code accordingly.
</details>

### Emulator

The emulator works, but before first use you must accept the software
agreements and download a system image. The IDE's Device Manager lists the
cloud images (non-public HarmonyOS images need a Huawei account signed in);
the command line downloads them anonymously.

<details>
<summary><b>How?</b></summary>
<br><table><thead><tr><td>

    # List available images
    hemulator -imageList

    # Phone images only
    hemulator -imageList -deviceType phone

    # Use jq for a concise list
    hemulator -imageList -deviceType phone | jq '.[].osVersion'

    # Install an image
    hemulator -install -deviceType phone -osVersion "HarmonyOS 6.1.1(24)"

Once installed, you can create, manage and start emulators from the
IDE's Device Manager.

</td></tr></thead></table>
</details>

### Previewer

The previewer is unavailable. Huawei has not yet ported the Rosen
rendering engine to Linux.

This also means `hvigorw test` (local unit tests run through the previewer)
cannot pass. Our patch makes it fail within seconds with an explanation
instead of hanging.

### DevEco CLI

With Huawei's DevEco CLI, you and your AI Agent can effortlessly handle project initialization, building, signing, and debugging, alongside documentation lookup.

This project provide environment support for DevEco CLI. Simply set `DEVECO_CLI_STUDIO_PATH=/opt/devecostudio`.

### C/C++

The C++ plugin loads its language server from a fixed path,
`/opt/devecostudio/tools/llvm/server/lsp/linux/clangd`. The package puts a
wrapper script there that forwards to the SDK's clangd, strips Huawei's private
options, and patches away the `chmod` the plugin tries to run.

## How it works and troubleshooting

The PKGBUILD extracts the Mac DMG and takes the platform-independent parts,
then replaces the macOS-specific bits (launcher, JBR, native libraries) with
their Linux counterparts from IntelliJ IDEA. The vmoptions and
product-info.json are transformed on the fly so the IDE knows it's running
on Linux.

The result is a native-feeling DevEco Studio that runs without Wine or
containers.

Why repackage from the Mac version? Huawei distributes DevEco Studio for
Windows, macOS, and Linux. The Linux distribution has two problems: the
installer is an `.exe` that is hard to extract, and the packaged version
lags behind in updates. The Mac DMG is trivially extractable and contains
all the cross-platform files we need.

<details>
<summary><b>Component details</b></summary>
<table><thead><tr><td>

### The emulator

The emulator's software agreements: the IDE launches the emulator binary
directly, and if the agreements were never accepted it waits silently for a
`y`. The `Emulator` wrapper auto-accepts them on first use, so by the time
you use the IDE the agreements are in place. To opt out of the auto-accept,
truncate `~/Library/Caches/Huawei/Emulator26.0/.emu_config`.

### Wayland

Under Wayland the CEF GPU process crashes (`eglCreateWindowSurface`
segfault). The launcher wrapper forces the X11 backend by default to work
around it.

To override, set `DEVECO_DISABLE_X11_WORKAROUND=1`, but expect CEF pages to
be blank or broken.

The launcher also enables JCEF's headless + out-of-process rendering by
default to fix blank CEF pages in some environments.

To opt out, set `DEVECO_DISABLE_JCEF_HEADLESS=1`.

If UI updates or hovering cause black repaint rectangles on NVIDIA GPUs
([#21](https://github.com/alex3236/devecostudio-linux/issues/21)), try native
Wayland with Vulkan:

    DEVECO_RENDER_MODE=vulkan devecostudio

This mode retains `WAYLAND_DISPLAY`, enables Java2D/Skiko Vulkan and remote
off-screen JCEF, and fixes the JCEF device scale at 1 so the browser viewport,
backing image, and input coordinates stay aligned on HiDPI displays. Automatic
HiDPI injection is skipped because native Wayland obtains scale from the
compositor; an explicit `DEVECO_UI_SCALE` still takes effect.

This mode was tested with JBR 25.0.5.1. Older bundled runtimes may still have
Wayland dialog compatibility issues; set `DEVECOSTUDIO_JDK=/path/to/jbr` to use
a newer JetBrains Runtime. Non-Wayland sessions warn and fall back to `auto`.
The existing default rendering mode is unchanged.

### Software rendering (LLVMpipe)

When the vendor DRM driver fails to load, Mesa falls back to CPU
rasterization.

To work around this, the launcher switches to software rendering when that
happens. To override:

    DEVECO_RENDER_MODE=software devecostudio   # always software
    DEVECO_RENDER_MODE=gl devecostudio         # keep GL even when detected as software

### HiDPI

XWayland does not report per-monitor scale to the JVM (it reports 1.0), so
on a HiDPI screen the IDE would lock its UI scale to 1.0 — too small. The
launcher reads the compositor's real scale (`wlr-randr`), rounds it to the
nearest quarter step, and injects it as `-Dide.ui.scale` via a user
vmoptions overlay.

Override the value or disable the detection:

    DEVECO_UI_SCALE=1.2 devecostudio   # use 1.2 as-is
    DEVECO_UI_SCALE=off devecostudio   # leave scaling to the JVM

You can also set the scale manually via the IDE's *Help → Edit Custom VM
Options*. For more, see [the IDEA HiDPI
documentation](https://intellij-support.jetbrains.com/hc/en-us/articles/360007994999-HiDPI-configuration).

</td></tr></thead></table>
</details>

For the sake of brevity, you can check [DETAILS.md](DETAILS.md) to learn about other magic used in this project.

## License situation

This project is not affiliated with or endorsed by Huawei.

<details>
<summary><b>Terms, redistribution and component licenses</b></summary>
<br><table><thead><tr><td>

DevEco Studio is a commercial product owned by Huawei. Before using it, you agree to the HUAWEI DevEco Studio User Agreement (reproduced in LICENSE.huawei). As of this writing:

- The agreement grants a "limited, non-exclusive, free, non-transferable, non-sublicensable, and revocable" license to use DevEco Studio solely for developing applications that run on OpenHarmony-compatible devices and/or HarmonyOS.
- The agreement prohibits copying or modifying the service, or merging any part of it with other programs.
- The agreement prohibits reverse engineering, decompiling, or creating derivative works.
- The agreement prohibits distributing, selling, or transferring the service.

This packaging project extracts platform-independent files from the Mac DMG and recombines them with Linux-native components (launcher, JBR, native libraries) from IntelliJ IDEA. The Java bytecode and resources are not modified, but configuration files are transformed. This likely constitutes "modification" and "merging" as described above.

Please note:
- Building this package for personal use is what the author does, and the project exists to document that process.
- Distributing the resulting package to others is likely not permitted under Huawei's terms.
- If you have legal concerns, consult Huawei's official licensing at https://developer.huawei.com/consumer/cn/deveco-studio/ and your legal counsel.

### Licensing of the packaging scripts

The files that make up this packaging project are provided under the BSD 2-Clause license.

They are not part of DevEco Studio and carry no restrictions from Huawei's terms.

### Licensing of bundled components

- DevEco Studio itself and its plugins are proprietary works of Huawei.
- JetBrains Runtime (JBR) is GPLv2 with the classpath exception, based on OpenJDK.
- IntelliJ IDEA Community components are available under Apache 2.0.
- Various third-party libraries bundled with DevEco Studio carry their own licenses.

</td></tr></thead></table>
</details>
