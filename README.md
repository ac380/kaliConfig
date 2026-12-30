# kaliConfig v2

A workstation installer for Kali, Ubuntu and Debian. The v2 installer sets up desktop preferences, terminal utilities and development tools. Run `./install.sh` to install and `./install.sh update` to update.

The visual installer, server detection and grouped tool menu take inspiration from [haccer/hacking-lab on GitHub](https://github.com/haccer/hacking-lab). [View the original installer screenshot](https://github.com/haccer/hacking-lab/blob/HEAD/assets/screenshots/installer.webp).

## Install v2

Use a regular account with sudo and Python 3.10 or newer. On Ubuntu, enable Universe for community packages. On a fresh VM, install the prerequisites and clone `v2` into a separate directory.

```sh
sudo apt update && sudo apt install -y git python3
git clone --branch v2 --single-branch https://github.com/ac380/kaliConfig.git "$HOME/kaliConfig-v2"
cd "$HOME/kaliConfig-v2"
```

If you already have the repository, run these commands inside your existing checkout instead.

```sh
git fetch origin v2 && git switch v2 && git pull --ff-only origin v2
```

Run the installer as your regular user. It shows the plan before making changes and requests sudo when needed.

```sh
./install.sh
```

### Update an existing installation

Run these commands from the checkout. The first previews the local catalog without pulling or installing anything. The second fast-forwards the current tracking branch, reloads the installer, and shows the update plan for confirmation.

```sh
./install.sh update --dry-run
./install.sh update
```

Use `./install.sh update --local` to use your current files without a Git pull, including uncommitted catalog edits. Normal updates stop on a dirty checkout or a diverged branch. To get this command on older v2 checkouts, run `git pull --ff-only` once first.

The installer remembers the desktop or server profile, selected sections and individual apps in `~/.local/share/kaliconfig/choices.json`. Choices are additive. Updates include new entries in remembered sections, skip removed catalog entries, respect pins, and leave unrelated OS packages alone. Prior versions supply the recorded app list on the first update because their original section choices were never saved. An update does not repeat optional Kali package removal. Use `--server` for a terminal-only update.

### Preview without installing

```sh
./install.sh --dry-run
./install.sh --desktop --dry-run
./install.sh --server --dry-run
```

The installer shows the distribution, architecture and virtual environment when detectable. A display manager, X11 or Wayland suggests Desktop. SSH suggests Server even with display forwarding. WSL always uses Server. Enter accepts the suggestion. Use ↑/↓ to move, Space to toggle sections and A to select or clear all. Enter reviews the plan before confirmation. Esc goes back or cancels. Small terminals and `NO_COLOR=1` use numbered prompts.

## Homepage and bookmarks

Edit [workstation/bookmarks.json](workstation/bookmarks.json) to add, rename, reorder or remove categories and links. Each top-level key is a category. Each list follows the order in the file. The optional description appears on hover or keyboard focus. Use HTTP or HTTPS links without embedded credentials. Everyone with the checkout or generated page can read these URLs.

```json
{
  "Documentation": [
    {"name": "Python", "url": "https://docs.python.org/3/", "description": "Python 3 reference"}
  ],
  "Work": [
    {"name": "GitHub", "url": "https://github.com/"}
  ]
}
```

Preview your changes without installing anything.

```sh
./install.sh --homepage > /tmp/kaliconfig-home.html
xdg-open /tmp/kaliconfig-home.html
```

Press `/` to search, Enter to focus the first match and Esc to clear filters. **Browse apps** opens the full catalog in the preview and your installed apps on the installed page. The artwork, fonts and library are embedded. Opening the page requires no network connection.

Run `./install.sh update --local` to apply checkout edits as part of a local update. Normal installs and updates regenerate the page opened by `kc` and refresh the Firefox copy when the theme is enabled. App sections still come from [catalog.json](workstation/catalog.json).

The terminal interface and homepage adapt [Hacking Lab](https://github.com/haccer/hacking-lab) by Cody Zacharias under [Apache 2.0](workstation/menu/LICENSE) with its [notice](workstation/menu/NOTICE). The bundled Inter Tight, Inter and IBM Plex Mono fonts use the [SIL Open Font License](workstation/OFL-1.1.txt).

## App picker

To browse apps by task or project, generate a local picker from the current catalog and open it in your browser. The picker lets you copy an install command. Regenerate it after changing the catalog.

```sh
./install.sh --catalog > comparison.html
xdg-open comparison.html
```

You can also select apps directly in the terminal.

```sh
./install.sh --server --section Terminal --section Data
./install.sh --desktop --tools obsidian,keepassxc
./install.sh --section Development --dry-run
./install.sh --server --tools tldr,ruff --mcp
```

Press Enter to accept the defaults for your system. Explicit `--section` or `--tools` choices replace the default selections.

| Profile | Default setup |
| --- | --- |
| Server on all supported distributions | Terminal, Development and Data, including rlwrap and jq. No desktop apps. |
| Ubuntu and Debian desktop | The same CLI tools plus Obsidian, KeePassXC, Fastfetch and the top-bar Apps menu on GNOME. Keeps the current desktop environment. |
| Kali desktop | The same CLI tools and desktop apps plus i3, i3blocks, Rofi, Thunar, Alacritty, Flameshot, Dunst, Fira Code and LibreOffice. |

The shared `Desktop` section installs KeePassXC through apt and Obsidian from Flathub. The installer adds Flathub for the current user, installs or updates Obsidian, and records the Flatpak commit in the library. Sign out and back in to load the GNOME Apps menu.

Kali desktop mode always adds the alternate i3 session, i3blocks, Rofi, Thunar and Dunst. The `Kali` section adds Alacritty, Flameshot, Fira Code and LibreOffice. Select i3 at login to try it. To preview just the shared desktop apps, run `./install.sh --desktop --section Desktop --dry-run`.

Every run includes the base packages, shell settings and library. Selections are additive. Omitting an app leaves it installed. Use `--yes` to skip installer questions. Sudo may still prompt.

## Package protection

Desktop, server and WSL installs and updates include [Aikido Safe Chain](https://github.com/AikidoSec/safe-chain), even with a single app selected. After apt, the installer verifies the SHA-256 digest of the official Linux x64 or ARM64 release, runs Safe Chain's per-user shell setup and checks the wrapper before starting parallel app installs. The `safe-chain` entry in [catalog.json](workstation/catalog.json) is required. Add a `tag` there to pin a release.

Open a new Bash or Zsh terminal and check the integration.

```sh
safe-chain --version
pip safe-chain-verify
```

Safe Chain wraps supported package managers, including pip, npm and uv. It uses a local proxy and Aikido's threat feeds to screen supported registry downloads. The installer invokes Safe Chain explicitly for pip installs inside each Python environment, including dependencies of GitHub Python builds, with a 48-hour minimum package age. Recent exact pins may be unavailable until they age past that window.

Verification checks the wrapper. It does not test access to every threat feed. If the proxy or a feed fails, check `~/.local/share/kaliconfig/install.log` and network access before retrying. The installer never retries a failed protected pip install through plain pip.

This protection does not cover apt, Flatpak, Go modules, the contents of GitHub repositories or binaries, or arbitrary commands. No application sandbox is installed. Safe Chain's own `safe-chain teardown` removes its shell hooks. A subsequent kaliConfig install or update sets them up again.

## Progress, background jobs and failures

An interactive install uses a dedicated tmux session after confirmation. The first run may install tmux in the current terminal. Enter your sudo password in the session, then press **Ctrl+B**, release both keys and press **D** to detach. Closing the terminal also leaves the job running while the host and user session stay alive.

| Command | Purpose |
| --- | --- |
| `./install.sh --attach` | Reconnect to the live dashboard or see the last summary |
| `./install.sh --status` | Print current tasks and failures without attaching |
| `./install.sh --background` | Start detached. Attach promptly if the job is waiting for sudo authentication |
| `./install.sh --foreground` | Run directly in this terminal. This is also the default with `--yes` |
| `./install.sh --jobs 2` | Limit concurrent app tasks to two. The default is three and the range is one through eight |

The wave and elapsed time refresh while work is running. Bars count completed tasks, including failures. Narrow terminals and `NO_COLOR=1` use plain text. Use `tail -f ~/.local/share/kaliconfig/install.log` to see command output.

APT runs first. If the combined install fails, the installer retries prerequisites together and optional packages individually. Failed prerequisites stop the run. Independent app installs continue after individual errors, and Flatpak operations run one at a time. The installer skips optional Kali package removal on failure. A failed or interrupted installation returns a nonzero status. Check `--status` and rerun the affected selections after resolving the cause. Reattachment cannot resume a rebooted VM or a stopped WSL instance.

### WSL and ARM64

WSL uses the terminal profile even with WSLg. Detection checks the kernel and WSL environment variables. Use a regular user inside the Linux distribution. Native ARM64 hosts use distro packages for their own CPU, and GitHub downloads recognize both `arm64` and `aarch64`. Individual projects must publish compatible assets or support native builds.

## Desktop appearance and GNOME Apps menu

![Tide, Dusk and Orbit wallpaper previews](docs/wallpapers.jpg)

Desktop installs create three 3840 × 2160 wallpapers in `~/Pictures/kaliConfig`. The default is Tide. Choose `--no-theme` during installation to keep your current desktop preferences and browser homepage. To apply a look later, run the command in your logged-in desktop session.

```sh
./install.sh --desktop --no-theme
./install.sh --look dusk
./install.sh --look orbit
./install.sh --look tide
./install.sh --restore-appearance
```

### Apps menu

On GNOME, log out and back in after installing. Open **Apps** in the top bar. The left column lists the installed catalog sections. Select a category to see its applications on the right. GUI entries open directly, and CLI entries show a description, an example and help, then leave your normal shell open. Other Apps keeps the rest of the system applications accessible.

The installer enables the distribution's GNOME Apps Menu extension and generates the per-user GNOME menu from installed catalog entries. An existing custom menu is backed up as `~/.config/menus/gnome-applications.menu.before-kaliconfig`. The app grid is left alone.

GNOME 50 gets the original [hacking-lab menu styling](https://github.com/haccer/hacking-lab/tree/ac147c5c5f169675988bacb959659eb233770e8a3130a7eccf58c511139baab4/theme/menu) by Cody Zacharias, included under [Apache 2.0](workstation/menu/LICENSE) with its [notice](workstation/menu/NOTICE). Other supported GNOME versions use the stock menu. The upstream styling extension declares support for GNOME 50 only. Use `--no-theme` on first install for the plain menu. Restoring appearance disables the styling and retains the categorized menu.

XFCE and i3 keep their own menus. There is no separate launcher window. A desktop install or update removes the previous generated GTK launcher shortcuts and its supplied i3 key binding. The offline HTML library remains available with `kc`.

### Theme details

- **Appearance** — GNOME gets dark styling, Papirus icons, title-bar buttons, fonts, wallpaper and dock sizing where supported. XFCE uses its own theme, window and wallpaper settings. The supplied i3 config loads the selected wallpaper on startup. Existing i3 configs stay intact.
- **Terminal** — Open **kaliConfig · Night Terminal** for the custom palette. The theme also colors the default GNOME Terminal profile where available. Desktop installs include Fastfetch from GitHub by default. Run `fastfetch` in a new shell for the KC logo.
- **Firefox** — The theme sets the offline bookmarks page with its app library as the homepage for existing Firefox profiles in the current account. Restart Firefox to see it. On a fresh machine, launch Firefox once to create a profile, close it and rerun `./install.sh --look tide`. A separate Firefox Home shortcut is also available.
- **Restore** — Close Firefox first. Restore reapplies saved GNOME, XFCE and Firefox preferences and disables the Fastfetch logo. The supplied i3 session returns to its solid background. Apps, wallpaper files, shell integration and launcher entries remain installed.

## Add apps and pin versions

Edit **[workstation/catalog.json](workstation/catalog.json)** in the repository. This is the only file to change. The installer reads it on each run. Commit the file and pull the updated branch on the machines that should use it.

Add an object to the appropriate section's array, separating entries with commas. For example, add this entry to `Development` to install a specific release of Black.

```json
{
  "package": "black",
  "method": "pypi",
  "version": "24.10.0",
  "description": "Format Python files",
  "example": "black --check ."
}
```

For apt, PyPI, source distributions and Flatpak, only `package` and `method` are required. [GitHub apps](#install-apps-from-github) also specify a repository and build or release details. For example, `{"package": "tree", "method": "apt"}` follows the distro version. Change `version` to update a pin or delete the field to follow available releases. Always quote versions. Set `command` if the executable differs from the package name. Python CLIs must support `--help`. The optional `origin` field controls the comparison filter and defaults to `new`.

| Method | Package ID | Optional version |
| --- | --- | --- |
| `apt` | Distro package name | Full version from `apt-cache policy PACKAGE`, including epoch and revision |
| `pypi` | Python project name | Exact release number |
| `source` | Python project built from a source distribution | Exact release number |
| `flatpak` | Full Flathub ID | Full 64-character commit from `flatpak remote-info --user --log flathub APP_ID` |

Keep the six section names. Terminal, Development and Data are shared defaults. Desktop applies to graphical systems, Kali to Kali desktops only, and MCP is optional. Flatpaks belong in Desktop or Kali. Use an empty array to leave a section empty. Removing an entry leaves existing installations in place.

After adding the Black example, preview the selected version without changing the machine.

```sh
./install.sh --tools black --dry-run
```

Pins apply when the installer selects the app. They do not freeze dependencies or prevent external updates. A shared apt pin must be available on each target distro. The installer will not force apt downgrades. For a new pinned Flatpak, the installer installs from Flathub first and then switches to the requested commit. If the commit is unavailable the install fails and the current version may remain installed.

### Install apps from GitHub

Put either object in an existing section of [catalog.json](workstation/catalog.json). These methods support public GitHub repositories with a single CLI entry point. Choose trusted projects. Builds and the `--help` check run upstream code as your user.

#### Download a release

This example follows the latest stable release of fd, selects the Linux archive for the current CPU and installs the executable named `fd`.

```json
{
  "package": "fd",
  "method": "github-release",
  "repo": "sharkdp/fd",
  "asset": "fd-{tag}-{arch}-unknown-linux-gnu.tar.gz",
  "description": "Find files by name",
  "example": "fd README"
}
```

- Add `"tag": "v10.5.2"` for that exact release. Omit it to use GitHub's latest release on each run. A release must have a published asset. Use a source build to pin a commit.
- Match the asset filename exactly. For tag `v1.2.3`, `{tag}` includes the v and `{version}` expands to `1.2.3`. Use `{arch}` for `x86_64` or `aarch64`, and `{goarch}` for `amd64` or `arm64`.
- Supported downloads are a standalone executable, ZIP, tar, tar.gz, tgz, tar.xz or tar.bz2. Archives must contain exactly one regular file whose basename matches `command`, which defaults to `package`. Set `member` to a path suffix such as `usr/bin/fastfetch` to disambiguate files. Use `asset_arm64` to override the filename template on ARM64.
- The installer checks GitHub's SHA-256 asset digest. You can supply an independent `sha256` string of 64 lowercase hex characters, which takes precedence. The download fails if neither digest is available or verification fails. A fixed checksum applies to one asset, so update it when changing releases or architectures.

#### Build from source

This example builds the Python Packaging Authority's sample CLI at a specific commit.

```json
{
  "package": "sampleproject",
  "method": "github-source",
  "repo": "pypa/sampleproject",
  "build": "python",
  "command": "sample",
  "commit": "621e4974ca25ce531773def586ba3ed8e736b3fc"
}
```

Choose one source revision policy.

| Catalog fields | Revision |
| --- | --- |
| Neither `tag` nor `commit` | Current default branch HEAD |
| `"tag": "v1.2.3"` | Exact Git tag, even without a published release |
| `"commit": "…"` | Full 40-character lowercase Git commit ID |

Use `"build": "python"` for a pip-installable repository root. The installer creates a separate virtual environment. For a Go module, use `"build": "go"`. It builds the root package by default. Set `"target": "./cmd/myapp"` for a nested command. The distro supplies Go. Project-specific native dependencies must already be installed.

Preview with `./install.sh --dry-run` after editing the catalog. The preview shows the requested revision without contacting GitHub. During installation, the new command must pass `--help` before replacing a previous GitHub installation in `~/.local/bin`. Unrelated commands there are preserved.

## Updates and package ownership

- The system supplies desktop and base packages through apt. The installer requests no removals during apt installation. Each Python CLI gets its own virtual environment. pip upgrades to the latest compatible release, building tldr and rich-cli from source distributions and using ordinary PyPI resolution for the others. Unpinned versions float. Review upstream releases before deploying widely.
- On Kali the installer checks for matching ruff, pipdeptree, rich-cli and tldr packages. The default keeps them. Explicit confirmation or `--replace-kali` requests system-wide removal after the user-local versions pass dependency and executable checks. dpkg simulates removal first and does not cascade to dependents. Other users lose those system copies. Prefer keeping them on shared machines.
- A new Bash or Zsh session puts `~/.local/bin` first. The installer adds one source line to regular startup files, skips symlinks, preserves existing tmux and i3 configs and refuses to replace unrelated command links. It does not change the login shell.
- The optional MCP section writes a client configuration example to `~/.local/share/kaliconfig/mcp.json`. It does not start a service or modify clients.

## Finding tools

Run `kclist` in a new shell for grouped examples. On desktop use `kc` or search for kaliConfig in the app launcher. In the supplied i3 layout, Super+Space opens the library, Super+D opens Rofi and Super+Enter opens a terminal. The local index records versions from successful runs. It is not a live system inventory.

Run the repository checks after editing the catalog.

```sh
python3 -B -m unittest discover -s tests
```

The log and index are in `~/.local/share/kaliconfig/`. The most recent run summary is in `status.json`. Inspect `install.log` and rerun the same selection. Test on disposable Kali and Ubuntu machines before promoting this branch.
