# Magic Mirror OS (Yocto · Raspberry Pi 3B+ / Pi 4)

A custom smart-mirror distro built with **Yocto Project 5.0 "Scarthgap" (LTS, supported to April 2028)**.
It boots straight into a fullscreen **Qt 6 / QML** mirror UI running under **Weston (kiosk-shell)**.

This repo holds only our own work. Vendor layers, downloads, and build output live on the
Linux build host and are never committed.

```
magic-mirror/
├── manifest.xml               vendor layers (repo-tool format; branches or pinned SHAs)
├── docker/
│   └── Dockerfile             Ubuntu 22.04 (or 24.04) scarthgap build-tools image
├── scripts/
│   ├── docker.sh              build image / create named container on your work dir / shell / bitbake
│   ├── fetch-layers.sh        clone/update vendor layers from manifest.xml
│   ├── init-build.sh          create build/conf (local.conf, bblayers.conf) from templates
│   ├── setup-env.sh           source -> initialize BitBake env for the build dir
│   └── flash-sd.sh            write the image to an SD card (bmaptool/dd)
├── meta-mirror/               our Yocto layer
│   ├── conf/
│   │   ├── layer.conf
│   │   ├── distro/mirror.conf           distro: poky + systemd + wayland, no x11
│   │   └── templates/mirror/
│   │       ├── local.conf.sample
│   │       ├── bblayers.conf.sample
│   │       └── conf-notes.txt
│   ├── recipes-core/images/mirror-image.bb
│   ├── recipes-mirror/magic-mirror/
│   │   ├── magic-mirror_0.1.bb          app recipe
│   │   └── files/
│   │       ├── magic-mirror.service
│   │       ├── magic-mirror-audio.service   PulseAudio shared by UI and voice
│   │       └── config.json
│   ├── recipes-python/mirror-yt-dlp/    yt-dlp + challenge solver scripts
│   ├── recipes-devtools/quickjs-ng/     Small JS runtime used by yt-dlp
│   ├── recipes-qt/qt6/qtmultimedia_%.bbappend   GStreamer live media backend
│   ├── recipes-graphics/wayland/
│   │   ├── weston-init.bbappend
│   │   └── weston-init/weston.ini       kiosk display config
│   └── recipes-connectivity/mirror-network/
│       ├── mirror-network.bb
│       └── files/
│           ├── 20-wired.network
│           └── 25-wireless.network
└── app/
    ├── CMakeLists.txt         Qt6/QML application build
    ├── LICENSE
    ├── src/
    │   ├── main.cpp
    │   ├── mirrorconfig.h / mirrorconfig.cpp
    │   ├── weatherservice.h / weatherservice.cpp
    │   └── youtuberesolver.h / youtuberesolver.cpp   yt-dlp stream lookup
    └── qml/
        ├── Main.qml
        ├── ClockWidget.qml
        ├── WeatherWidget.qml
        ├── ComplimentWidget.qml
        └── YouTubePlayer.qml
```

## Stack

| Piece        | Choice                                                    |
|--------------|-----------------------------------------------------------|
| Yocto        | scarthgap (poky, meta-openembedded, meta-raspberrypi)     |
| Qt           | meta-qt6 `6.8` (Qt 6.8 LTS)                               |
| MACHINE      | `raspberrypi3-64` (default), `raspberrypi4-64`, or `raspberrypi-armv8` (see below) |
| GPU driver   | full KMS `vc4-kms-v3d` on every board, Mesa GLES          |
| Init         | systemd, systemd-networkd, wpa_supplicant                 |
| Display      | Weston `kiosk-shell.so` + Qt `wayland` QPA                |
| Weather      | [Open-Meteo](https://open-meteo.com) (no API key needed)  |
| Video        | Qt Multimedia (GStreamer backend) + yt-dlp, no web browser |
| Audio        | PulseAudio shared by the UI and the voice assistant       |

## Supported boards

The layer, the app, and the scripts don't depend on a particular board. Only `MACHINE` changes:

| `MACHINE`           | Boards                    | Notes                                                        |
|---------------------|---------------------------|--------------------------------------------------------------|
| `raspberrypi3-64`   | Pi 3B, **Pi 3B+**         | default; Cortex-A53 tuned                                    |
| `raspberrypi4-64`   | **Pi 4B**, Pi 400, CM4    | Cortex-A72 tuned; much faster CPU/GPU                        |
| `raspberrypi-armv8` | Pi 3 **and** Pi 4 (one SD image) | generic A53 tuning, ships every board's firmware/DTBs |

Choose the board per build. One build dir and its caches serve all boards, and each board's
images go to its own `tmp/deploy/images/<machine>/` folder:

```bash
bitbake mirror-image                                   # MACHINE from conf/local.conf
MACHINE=raspberrypi4-64 bitbake mirror-image           # one-off, inside the env
MACHINE=raspberrypi4-64 ./scripts/docker.sh bitbake mirror-image      # via Docker, from the host
MACHINE=raspberrypi4-64 ./scripts/flash-sd.sh /dev/sdX # auto-detected if only one board built
```

To switch permanently, change `MACHINE ??=` in `conf/local.conf`. Most of the cached build output
is reused, but packages tuned for each CPU (Qt, the app, etc.) are built again for each board.

What differs between the boards, and how this repo handles it:

| Topic         | Pi 3B+                         | Pi 4                                        | Handled by |
|---------------|--------------------------------|---------------------------------------------|------------|
| SoC / GPU     | BCM2837, VideoCore IV (vc4)    | BCM2711, VideoCore VI (v3d + vc4 display)   | meta-raspberrypi + Mesa |
| Display driver| defaults to fake KMS (`fkms`)  | full KMS                                    | `mirror.conf` forces `vc4-kms-v3d` on all |
| HDMI          | 1 × HDMI (`HDMI-A-1`)          | 2 × micro-HDMI; use **HDMI0** next to USB-C (`HDMI-A-1`) | `MIRROR_HDMI_OUTPUT` |
| Wi-Fi/BT fw   | BCM43455                       | BCM43455 / BCM43456 (Pi 400)                | machine `MACHINE_EXTRA_RRECOMMENDS` |
| Power         | 5 V 2.5 A micro-USB            | 5 V **3 A USB-C** (undervoltage = random crashes) | hardware |
| RAM           | 1 GB                           | 1–8 GB                                      | nothing needed |

No app code changes are needed: Qt/QML runs the same way on both GPUs.

## Build host requirements

- **Linux** (any distro when using Docker), a Linux VM, or **WSL2**. On WSL2, keep the repo and work
  dir inside the Linux filesystem (`~/...`), **not** on `/mnt/c` or `/mnt/e`: Windows drives are
  slow and case-insensitive, and the build will break there.
- About **100 GB** of free disk, **16 GB+ RAM** recommended (8 GB minimum), as many CPU cores as possible.
- Plan for several hours for the first build. Later builds reuse `downloads/` and `sstate-cache/`.
- No spaces in the repo or work dir paths (BitBake's layer list is space-separated).

Everything lives on the **host**: this repo (e.g. `~/magic-mirror`) and one **work directory** that
you choose (Docker: `scripts/docker.sh create <DIR>`; native: `MIRROR_WORKDIR`; default
`~/yocto/magic-mirror`):

```
<work dir>/
├── sources/                  downloaded by fetch-layers.sh from manifest.xml
│   ├── poky/
│   │   ├── meta/             OpenEmbedded core
│   │   └── meta-poky/        Poky distribution layer
│   ├── meta-openembedded/
│   │   ├── meta-oe/          additional OpenEmbedded recipes
│   │   └── meta-python/      Python recipes
│   ├── meta-raspberrypi/     Raspberry Pi board support
│   └── meta-qt6/             Qt 6 recipes
├── downloads/     source tarballs/git mirrors (DL_DIR)
├── sstate-cache/  shared state cache (SSTATE_DIR)
└── build/
    ├── conf/      local.conf, bblayers.conf  (init-build.sh)
    └── tmp/deploy/images/<machine>/
        └── mirror-image-<machine>.rootfs.wic.bz2
```

The repository and work directory are separate. BitBake uses the source layers to build a
bootable image; the image does not contain this source tree. The image includes the Pi system,
systemd, networking, Weston, Qt, and the mirror app. On boot, systemd starts Weston and the
mirror service. The filename above is the expected output after a successful build.

## Host setup: Ubuntu PC or Windows with WSL2

Choose **one** of the following host setups. After that, use the common Docker build steps in
section 1a. Run all `./scripts/...` commands from the repository directory in the Ubuntu terminal,
not in Windows PowerShell.

### Separate Ubuntu PC

1. Install Git and Docker on Ubuntu:

   ```bash
   sudo apt update
   sudo apt install git
   ```

   Follow the [Docker Engine installation guide for Ubuntu](https://docs.docker.com/engine/install/ubuntu/)
   and, if needed, Docker's [post-install steps](https://docs.docker.com/engine/install/linux-postinstall/)
   to run Docker as your normal user. Log out and back in after changing group membership.
2. Verify the tools and get the project (replace the placeholder with your repository URL):

   ```bash
   git --version
   docker --version
   docker info
   git clone <this-repo-url> ~/magic-mirror
   cd ~/magic-mirror
   ```

   Alternatively, copy an existing project into `~/magic-mirror`. Do not overwrite an existing
   directory without checking its contents.
3. Continue with **section 1a, step 3**.

### Windows PC with WSL2

1. In Windows PowerShell, install Ubuntu if it is not already installed:

   ```powershell
   wsl --install -d Ubuntu-22.04
   ```

   Restart if prompted and complete the Ubuntu user setup.
2. Install Docker Desktop and enable WSL integration for the Ubuntu distribution. In the Ubuntu
   terminal, check that `docker --version` and `docker info` work.
3. Put the project in the WSL Linux filesystem. Clone it as shown in the Ubuntu instructions, or,
   for the existing Windows project at `E:\my codes\magic-mirror`, copy it once:

   ```bash
   test ! -e ~/magic-mirror && cp -a "/mnt/e/my codes/magic-mirror" ~/magic-mirror
   cd ~/magic-mirror
   ```

   If `~/magic-mirror` already exists, the copy is skipped; verify that it is the intended
   project before continuing. Edits to this WSL copy and the original Windows copy are separate.
4. Continue with **section 1a, step 3**. Keep the work directory in WSL as well, not under `/mnt/e`.

## 1a. Build with Docker (recommended)

The Docker image is only the **toolbox**: an Ubuntu 22.04 with exactly the packages Scarthgap
needs. Scarthgap officially supports Ubuntu 22.04 and 24.04; 22.04 is the default because it has
been tested since the 5.0 release. You create **one named container** from it that bind-mounts the
repo and **your work dir** from the host, so sources, caches, and images all stay on the host. You
can stop, delete, or recreate the container without losing anything.

| Host path                          | Container path               |
|------------------------------------|------------------------------|
| this repo                          | `/home/builder/magic-mirror` |
| your work dir (`create <DIR>`)     | `/home/builder/work`         |

### Steps 1–2: prepare the host and project

Follow the Ubuntu PC or Windows/WSL2 instructions above, then run the remaining commands from
`~/magic-mirror` in the Ubuntu terminal.

### Step 3: build the Docker image from the Dockerfile (once)

```bash
./scripts/docker.sh image
```

This builds `magic-mirror-builder:22.04`. Your host UID/GID are baked into the image's `builder`
user, so files the build writes to the host are owned by you. Rerun it after changing `docker/Dockerfile`.

### Step 4: create the named container with your work dir (once)

```bash
./scripts/docker.sh create ~/yocto/mirror-work     # any folder you like (created if missing)
./scripts/docker.sh info                           # shows host <-> container mounts
```

The folder is mounted at `/home/builder/work`, and BitBake's `sources/`, `downloads/`,
`sstate-cache/`, and `build/` go there. Without an argument the default is `~/yocto/magic-mirror`.
The container remembers the folder, so later commands don't need it. To switch folders, run
`./scripts/docker.sh rm`, then `create <new DIR>` (data in the old folder stays where it is).

### Step 5: open a shell in the container

```bash
./scripts/docker.sh shell         # starts the container if it is stopped
```

You land in `/home/builder/magic-mirror` (this repo). Steps 6–9 run **inside the container**.

### Step 6: clone the vendor layers from `manifest.xml`

```bash
./scripts/fetch-layers.sh         # -> <work dir>/sources/
```

Run it again later to update the layers (branch tips, or the pinned SHAs if the manifest pins them).

### Step 7: create the build `conf/` folder

```bash
./scripts/init-build.sh           # -> <work dir>/build/conf/{local,bblayers}.conf
# Pi 4 instead:  MACHINE=raspberrypi4-64 ./scripts/init-build.sh
```

It checks that every layer in `bblayers.conf` exists. It never overwrites an existing config;
`--force` regenerates it and keeps the old files as `*.bak`. Now edit `local.conf` (Wi-Fi SSID/PSK,
`DEFAULT_TIMEZONE`, `MIRROR_ROTATION`), either here with `vim.tiny` or from the host with any editor at
`<work dir>/build/conf/local.conf`.

### Step 8: initialize BitBake

```bash
source ./scripts/setup-env.sh     # cd's into the build dir, bitbake on PATH
```

Do this in every new shell before using `bitbake`.

### Step 9: build the image

```bash
bitbake mirror-image              # first build: several hours
exit                              # leaves the shell; the container keeps running
```

The image lands on the host in `<work dir>/build/tmp/deploy/images/<machine>/`.
Flash it from the **host** (section 2 below), not from inside the container. `flash-sd.sh` finds
your work dir through the container automatically.

### Day-to-day

```bash
./scripts/docker.sh shell                              # then: source scripts/setup-env.sh && bitbake ...
./scripts/docker.sh bitbake mirror-image               # one-shot from the host, no interactive shell
./scripts/docker.sh bitbake magic-mirror               # rebuild only the app
./scripts/docker.sh run ./scripts/fetch-layers.sh      # any command inside the container
./scripts/docker.sh info | status | stop | rm          # rm deletes only the container, not host data
```

Alternatively, run the initial fetch, configuration and build without entering an interactive
container shell:

```bash
./scripts/docker.sh run ./scripts/fetch-layers.sh
./scripts/docker.sh run ./scripts/init-build.sh
# Edit ~/yocto/magic-mirror/build/conf/local.conf on the host first.
./scripts/docker.sh bitbake mirror-image
```

These are alternatives to steps 5–9 above, not additional steps to repeat.

| Variable                         | Effect                                                  |
|----------------------------------|---------------------------------------------------------|
| `CONTAINER_NAME=mm2`             | use a different container name (default `magic-mirror-builder`); lets you keep several work dirs side by side |
| `UBUNTU_VERSION=24.04`           | Ubuntu 24.04 image/container instead of 22.04           |
| `MACHINE=raspberrypi4-64`        | board for `bitbake`/`run`, overrides `local.conf`       |

Plain Docker equivalents of `image`, `create`, and `shell`:

```bash
docker build --build-arg USER_UID=$(id -u) --build-arg USER_GID=$(id -g) \
    -t magic-mirror-builder:22.04 docker/
docker create -it --init --name magic-mirror-builder --hostname magic-mirror-builder \
    -v ~/magic-mirror:/home/builder/magic-mirror \
    -v /path/to/your/workdir:/home/builder/work \
    -w /home/builder/magic-mirror magic-mirror-builder:22.04 bash
docker start magic-mirror-builder
docker exec -it magic-mirror-builder bash -l
```

> Don't use the same work dir for both Docker and native builds. `bblayers.conf` stores absolute
> paths, and they differ between the two. Use a separate work dir for each.

## 1b. Build natively (alternative)

On an Ubuntu 22.04/24.04 or Debian 12 host, the same steps 6–9 work without Docker:

```bash
sudo apt install build-essential chrpath cpio debianutils diffstat file gawk gcc git \
    iputils-ping libacl1 lz4 locales python3 python3-git python3-jinja2 \
    python3-pexpect python3-pip python3-subunit socat texinfo unzip wget xz-utils zstd
sudo locale-gen en_US.UTF-8

git clone <this-repo-url> ~/magic-mirror && cd ~/magic-mirror
export MIRROR_WORKDIR=~/yocto/mirror-native   # your work dir (default ~/yocto/magic-mirror)
./scripts/fetch-layers.sh            # -> $MIRROR_WORKDIR/sources/*
./scripts/init-build.sh              # -> $MIRROR_WORKDIR/build/conf/
# edit $MIRROR_WORKDIR/build/conf/local.conf: Wi-Fi, timezone, rotation
source ./scripts/setup-env.sh        # cd's into the build dir
bitbake mirror-image
```

Set the same `MIRROR_WORKDIR` in every new shell (or put the `export` in `~/.bashrc`).

## Troubleshooting the build

- **Ubuntu 24.04 host (native or Docker), error writing `uid_map` / user namespaces:** run
  `sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0` on the host. To keep it after
  a reboot, put that line in `/etc/sysctl.d/60-yocto.conf`.
- **Out of memory / `cc1plus` killed** (Qt is heavy C++): limit parallelism in
  `conf/local.conf`, e.g. `BB_NUMBER_THREADS = "4"` and `PARALLEL_MAKE = "-j 4"`.
- **WSL2 runs out of RAM:** set `memory=` (and `swap=`) in `%UserProfile%\.wslconfig`.
- **Disk full:** `rm_work` is already on. You can delete `build/tmp` at any time; `downloads/` and
  `sstate-cache/` make the rebuild fast.

## 2. Flash and boot

Install `bmap-tools` on the host (`sudo apt install bmap-tools`) for fast flashing; `dd` is used as
a fallback. On WSL2, SD card readers aren't visible: copy the `.wic.bz2` to Windows and write it
with balenaEtcher or Raspberry Pi Imager ("Use custom").

```bash
./scripts/flash-sd.sh /dev/sdX
```

On first boot the Pi starts `weston.service` and then `magic-mirror.service`. Dev images allow
root login with no password over SSH (dropbear) and on the serial console (GPIO14/15, 115200).

```bash
ssh root@<pi-ip>
journalctl -u magic-mirror -f
systemctl restart magic-mirror
vi /etc/magic-mirror/config.json      # location, units, compliments
```

## Configuration

Build-time settings go in `build/conf/local.conf` (created from
`meta-mirror/conf/templates/mirror/local.conf.sample`):

| Variable              | Meaning                                                         |
|-----------------------|-----------------------------------------------------------------|
| `MACHINE`             | `raspberrypi3-64`, `raspberrypi4-64`, `raspberrypi-armv8`       |
| `MIRROR_ROTATION`     | `normal`, `rotate-90`, `rotate-180`, `rotate-270` (weston)      |
| `MIRROR_HDMI_OUTPUT`  | DRM connector, default `HDMI-A-1` (Pi 4: `HDMI-A-2` = HDMI1)   |
| `MIRROR_WIFI_SSID/PSK`| Wi-Fi credentials baked into the image (no `'` or `"` chars)    |
| `MIRROR_WIFI_COUNTRY` | Regulatory domain, e.g. `PK`, `US`, `DE`                        |
| `DEFAULT_TIMEZONE`    | e.g. `Asia/Karachi`                                             |
| `EXTRA_IMAGE_FEATURES`| Dev conveniences (empty root password); remove for production   |

The image also installs `/etc/wpa_supplicant/wpa_supplicant-wlan0.conf`. When Wi-Fi
credentials are left blank in `local.conf`, edit only the `ssid` and `psk` values in the
layer template at `meta-mirror/recipes-connectivity/mirror-network/files/wpa_supplicant-wlan0.conf`
before building, then enable the image normally.

Runtime settings live in `/etc/magic-mirror/config.json`. The default copy is at
`meta-mirror/recipes-mirror/magic-mirror/files/config.json`.

An existing build dir keeps its own `conf/local.conf`. Template changes only apply when you
regenerate it with `./scripts/init-build.sh --force` (the old file is kept as `local.conf.bak`).

## Voice Control

Voice control is optional and uses a USB microphone plus the Pi's configured audio output. The
pretrained local wake model is currently **Hey Jarvis**. Microphone audio is processed locally until
the wake word is detected; the following utterance is sent to the Gemini Live API. Gemini provides
the conversational response and is not the same service as Google Assistant on a phone.

1. Connect the USB microphone, reboot, and check it with `arecord -l` and `aplay -l`.
2. All Python voice packages, the OpenWakeWord wake model, and the Vosk English model are
   installed during the image build. The Pi does not download or install voice software on boot,
   and offline local wake-word and command recognition require no Wi-Fi.
3. For optional conversational Gemini responses, create a Gemini API key in Google AI Studio.
   Keep the key outside the repository; Gemini calls require Internet access when used.
4. Create a service-owned state directory and store the key so only `weston` can read it:

```bash
install -d -m 0700 -o weston -g weston /var/lib/magic-mirror
printf '%s\n' 'YOUR_GEMINI_API_KEY' > /var/lib/magic-mirror/gemini-api-key
chown weston:weston /var/lib/magic-mirror/gemini-api-key
chmod 600 /var/lib/magic-mirror/gemini-api-key
```

5. Review `geminiModel`, `geminiVoice`, `inputDevice`, and `outputDevice` in
   `/etc/magic-mirror/voice.json`. The bundled local Vosk model is enabled at
   `/usr/share/vosk/vosk-model-small-en-us-0.15`. Both devices default to `pulse`, so the
   assistant shares the speaker with YouTube. The physical speaker and microphone are chosen by
   `MIRROR_AUDIO_SINK` (default `Jabra`) and `MIRROR_AUDIO_SOURCE` (default `USB_Audio_Device`)
   in `magic-mirror-audio.service`; these are substrings of the names listed by
   `pactl list short sinks` / `pactl list short sources`.
6. Enable YouTube playback by creating a restricted YouTube Data API v3 key and setting
   `youtubeApiKey` in `/etc/magic-mirror/config.json`. The key is sent from the Pi to Google and
   should have a strict quota and API restriction. The API is only used for search; the video is
   resolved by `yt-dlp` (with the QuickJS-NG runtime for YouTube's JavaScript challenges) and
   streamed live at up to 480p by Qt Multimedia/GStreamer in a panel below the clock and weather.
   Playback begins after only the initial network buffer. The yt-dlp and yt-dlp-ejs
   wheels are version-pinned and checksum-verified. To update them, deliberately change the
   recipe version and checksums, then run
   `bitbake -c cleansstate mirror-yt-dlp && bitbake mirror-image` and reflash.

   The voice Python wheels are also fixed artifacts in
   `meta-mirror/recipes-python/magic-mirror-voice-python/wheel-sources.inc`. BitBake downloads and
   verifies all 30 wheels during `do_fetch`; `do_compile` performs no package resolution or network
   access. Once the files are present in `DL_DIR`, the recipe builds offline from those checksummed
   inputs.

   YouTube challenge solving uses QuickJS-NG rather than Deno to keep simultaneous video resolution
   and voice recognition within the Pi 3's RAM budget. The voice service has a 450 MiB soft limit,
   a 650 MiB hard limit, and is protected from the OOM killer relative to one-shot video helpers.
7. Restart the services with `systemctl restart magic-mirror magic-mirror-voice`.
8. Stop the voice service temporarily, then run `/usr/bin/magic-mirror-voice-test` as `weston` to
   test microphone capture, VAD, Vosk, persistent Gemini Live turns, function calls, and the Qt
   socket. Confirm that the weather widget disappears and returns during the test.

```bash
systemctl stop magic-mirror-voice
sudo -u weston /usr/bin/magic-mirror-voice-test
systemctl start magic-mirror-voice
```

On the Pi, the test emits a one-second 440 Hz speaker tone before recording. The voice test can
also be rerun with `--skip-gemini` for audio/VAD checks without a network connection. To exercise
the real YouTube search and yt-dlp resolution path, run:

```bash
/usr/bin/magic-mirror-youtube-test
```

Supported commands include `play <title>` / `play <title> on YouTube`, `pause` / `pause video`,
`resume` / `play video`, `close video` / `stop video`, `show weather`, and `hide weather`. Fillers
such as "please" or "can you" are ignored, and the wake word is removed even when it is misheard
(for example "hey travis"). A command can follow the wake word in the same breath. These commands
are handled locally when Vosk recognizes them; other utterances use Gemini. If a video cannot be
played (for example age-restricted or region-blocked), the player automatically tries the next
search result. A successful Gemini
answer opens a five-second follow-up window, so
another utterance can continue the session without repeating the wake word. Check voice logs with
`journalctl -u magic-mirror-voice -f`. Protect the API key; anyone with it can consume your quota.

Song titles are open vocabulary, and the small offline Vosk model often mishears them. When a
Gemini key is configured, play requests are sent to Gemini (`preferGeminiForPlay`), whose
transcription is much more accurate; the Vosk result is only used if Gemini fails. To check what
the microphone actually captured, set `"debugAudioPath": "/tmp/last-command.wav"` in `voice.json`,
restart the service, speak a command, and play the file back with
`aplay /tmp/last-command.wav`. If it sounds quiet or distorted, adjust the capture level with
`alsamixer` (F6 to select the USB microphone, F4 for capture) and speak within about 1 m of the mic.

## App development

**On a desktop with Qt ≥ 6.5** and the Qt Multimedia module (fastest loop; YouTube playback also
needs `yt-dlp` and `qjs` on `PATH`):

```bash
cmake -S app -B app/build -DCMAKE_PREFIX_PATH=/path/to/Qt/6.x/gcc_64
cmake --build app/build
./app/build/magic-mirror --windowed --config meta-mirror/recipes-mirror/magic-mirror/files/config.json
```

**Against the image:** build an SDK with `bitbake -c populate_sdk mirror-image`, install it, source its
environment script, then build with `cmake`. Copy the binary to the Pi with `scp`. To iterate within
Yocto, use `bitbake magic-mirror` (any change under `app/` triggers a rebuild), or run
`devtool modify magic-mirror`.

## Pinning layers

After a known-good build, freeze the vendor layers to their exact commits:

```bash
./scripts/fetch-layers.sh --print-lock > manifest-lock.xml   # write to a NEW file
./scripts/fetch-layers.sh manifest-lock.xml                  # reproduce that state later
```

Once you're happy with the pinned set, commit `manifest-lock.xml` or copy it over `manifest.xml`.
The manifest uses the format of Google's `repo` tool, so
`repo init -u <this-repo-url> -m manifest.xml && repo sync` also works if you prefer `repo`.

## Roadmap ideas

- Calendar (iCal), news/RSS, and indoor sensor (I²C BME280) widgets
- PIR motion sensor to blank the screen (DPMS) when no one is in front of the mirror
- Read-only rootfs + overlayfs for `/etc`, and A/B OTA updates (RAUC or SWUpdate)
- Production image: drop `EXTRA_IMAGE_FEATURES` dev items, add SSH keys
