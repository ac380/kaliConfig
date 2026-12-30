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

Open [comparison.html](comparison.html) locally to filter catalog entries by task or project and copy a command. GitHub displays HTML source, so use the file in your checkout. The picker changes nothing by itself. Examples for the terminal follow.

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

Run these commands from the checkout. `add`, `pin` and `unpin` edit [the catalog](workstation/catalog.json) and rebuild [the picker](comparison.html). They do not install anything. Commit both files to share your choices with other machines.

For example, add the Black formatter at a specific release, preview the plan, then install it.

```sh
./install.sh add black --method pypi --section Development --version 24.10.0 \
  --description "Format Python files" --example "black --check ."
./install.sh --tools black --dry-run
./install.sh --tools black
```

Change a pin by running `pin` again. Use `unpin` to follow compatible releases. Run the installer after either change to apply it.

```sh
./install.sh pin black 25.1.0
./install.sh --tools black
./install.sh unpin black
./install.sh --tools black --dry-run
```

| Method | Example | Exact version format |
| --- | --- | --- |
| apt (default) | `./install.sh add tree` | Full package version from `apt-cache policy tree`, including any epoch and distro revision |
| pypi | `./install.sh add isort --method pypi --version 5.13.2` | Python release number |
| source | `./install.sh pin tldr 3.4.4` | Python release number built from a source distribution |
| flatpak | `./install.sh add org.gnome.Calculator --method flatpak` | Full 64-character commit from `flatpak remote-info --user --log flathub org.gnome.Calculator` |

Use `./install.sh add --help` for options. Most apps default to Terminal. Flatpaks default to Desktop. Use `--section Desktop` for GUI packages or `--section Kali` for Kali desktop only. For Python CLIs, supply `--command` when the executable differs from the package name. It must support `--help`. Apps join their section's normal installs and appear in the local library after installation.

Pins apply when the installer selects the app. They do not freeze dependencies or prevent external updates. A shared apt pin must be available on each target distro. The installer will not force apt downgrades. For a new pinned Flatpak, the installer installs from Flathub first and then switches to the requested commit. If the commit is unavailable the install fails and the current version may remain installed.

## Updates and package ownership

- The system supplies desktop and base packages through apt. The installer requests no removals during apt installation. Each upstream CLI gets its own virtual environment. pip upgrades to the latest compatible release, building tldr and rich-cli from source distributions and using ordinary PyPI resolution for the others. Unpinned versions float. Review upstream releases before deploying widely.
- On Kali the installer checks for matching ruff, pipdeptree, rich-cli and tldr packages. The default keeps them. Explicit confirmation or `--replace-kali` requests system-wide removal after the user-local versions pass dependency and executable checks. dpkg simulates removal first and does not cascade to dependents. Other users lose those system copies. Prefer keeping them on shared machines.
- A new Bash or Zsh session puts `~/.local/bin` first. The installer adds one source line to regular startup files, skips symlinks, preserves existing tmux and i3 configs and refuses to replace unrelated command links. It does not change the login shell.
- The optional MCP section writes a client configuration example to `~/.local/share/kaliconfig/mcp.json`. It does not start a service or modify clients.

## Finding tools

Run `kclist` in a new shell for grouped examples. On desktop use `kc` or search for kaliConfig in the app launcher. In the supplied i3 layout, Super+Space opens the library, Super+D opens Rofi and Super+Enter opens a terminal. The local index records versions from successful runs. It is not a live system inventory.

Edit [catalog.json](workstation/catalog.json) to maintain the sections. Each row contains package ID, comparison group, install method, executable or display name, purpose, example and an optional exact version string. Regenerate the picker and check it before committing.

```sh
./install.sh --catalog > comparison.html
python3 -B -m unittest discover -s tests
```

The log and index are in `~/.local/share/kaliconfig/`. Setup stops on failure and keeps completed changes. Inspect `install.log` and rerun the same selection. Test on disposable Kali and Ubuntu machines before promoting this branch.
