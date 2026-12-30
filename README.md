# kaliConfig v2

A workstation installer for Kali, Ubuntu and Debian. The v2 installer sets up desktop preferences, terminal utilities and development tools. Use `./install.sh` for both installation and updates.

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

### Preview without installing

```sh
./install.sh --dry-run
./install.sh --desktop --dry-run
./install.sh --server --dry-run
```

The installer shows the distribution, architecture and virtual environment when detectable. A display manager, X11 or Wayland suggests Desktop. SSH and WSL suggest Server even with display forwarding. Enter accepts the suggestion. Choose sections by number, then review the plan before installing. Use `NO_COLOR=1` for line-by-line output.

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
| Ubuntu and Debian desktop | The same CLI tools plus Obsidian and KeePassXC. Keeps the current desktop. |
| Kali desktop | The same CLI tools and desktop apps plus i3, i3blocks, Rofi, Thunar, Alacritty, Flameshot, Dunst, Fira Code and LibreOffice. |

The shared `Desktop` section installs KeePassXC through apt and Obsidian from Flathub. The installer adds Flathub for the current user, installs or updates Obsidian, and records the Flatpak commit in the library. Sign out and back in if the launcher hasn't appeared yet.

Kali desktop mode always adds the alternate i3 session, i3blocks, Rofi, Thunar and Dunst. The `Kali` section adds Alacritty, Flameshot, Fira Code and LibreOffice. Select i3 at login to try it. To preview just the shared desktop apps, run `./install.sh --desktop --section Desktop --dry-run`.

Every run includes the base packages, shell settings and library. Selections are additive. Omitting an app leaves it installed. Use `--yes` to skip installer questions. Sudo may still prompt.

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
- Supported downloads are a standalone executable, ZIP, tar, tar.gz, tgz, tar.xz or tar.bz2. Archives must contain exactly one regular file whose basename matches `command`, which defaults to `package`.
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

The log and index are in `~/.local/share/kaliconfig/`. Setup stops on failure and keeps completed changes. Inspect `install.log` and rerun the same selection. Test on disposable Kali and Ubuntu machines before promoting this branch.
