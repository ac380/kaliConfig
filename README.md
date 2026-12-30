# kaliConfig v2

A workstation installer for Kali, Ubuntu and Debian. The v2 installer sets up desktop preferences, terminal utilities and development tools. It runs independently of the legacy Ansible playbook.

The visual installer, server detection and grouped tool menu take inspiration from [haccer/hacking-lab on GitHub](https://github.com/haccer/hacking-lab). [View the original installer screenshot](https://github.com/haccer/hacking-lab/blob/HEAD/assets/screenshots/installer.webp).

## Test the v2 branch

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

Confirm the first line prints `v2`. Preview the detected profile and both overrides without changing the system.

```sh
git branch --show-current
./install.sh --dry-run
./install.sh --desktop --dry-run
./install.sh --server --dry-run
```

Start the interactive installer as your regular user. It requests sudo when needed.

```sh
./install.sh
```

The installer shows the distribution, architecture and virtual environment when detectable. A display manager, X11 or Wayland suggests Desktop. SSH and WSL suggest Server even with display forwarding. Enter accepts the suggestion. Choose sections by number, then review the plan before installing. Use `NO_COLOR=1` for line-by-line output.

Open [comparison.html](comparison.html) locally to filter 20 catalog entries by task or project and copy a command. GitHub displays HTML source, so use the file in your checkout. The picker changes nothing by itself. Examples for the terminal follow.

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

## Choosing what to keep

This comparison covers selected everyday tools. It compares explicit entries in [config.yaml](config.yaml) with [setup.sh](https://github.com/haccer/hacking-lab/blob/HEAD/setup.sh) and the [reference documentation](https://github.com/haccer/hacking-lab#everyday-tools), including optional choices. A base image may supply other apps.

| Scope | kaliConfig only | Both projects | Reference only |
| --- | --- | --- | --- |
| Shell and search | bat, eza | Zsh, fzf, ripgrep, Git, curl, wget, unzip | rlwrap |
| Development and data | | Go, pipx, Docker, VS Code, ExifTool | jq |
| Desktop | i3, i3blocks, Rofi, Thunar, Alacritty, Flameshot, Dunst, Fira Code, LibreOffice | | Obsidian, KeePassXC |

The original config customizes tmux and installs plugins. The reference explicitly installs tmux. LibreOffice appears in the reference cleanup list. The picker only includes supported options, so this table also covers some choices outside the picker. V2 adds tldr, rich-cli, pipdeptree, Ruff, uv and an optional time MCP server.

## Updates and package ownership

- The system supplies desktop and base packages through apt. The installer requests no removals during apt installation. Each upstream CLI gets its own virtual environment. pip upgrades to the latest compatible release, building tldr and rich-cli from source distributions and using ordinary PyPI resolution for the others. Versions float. Review upstream releases before deploying widely.
- On Kali the installer checks for matching ruff, pipdeptree, rich-cli and tldr packages. The default keeps them. Explicit confirmation or `--replace-kali` requests system-wide removal after the user-local versions pass dependency and executable checks. dpkg simulates removal first and does not cascade to dependents. Other users lose those system copies. Prefer keeping them on shared machines.
- A new Bash or Zsh session puts `~/.local/bin` first. The installer adds one source line to regular startup files, skips symlinks, preserves existing tmux and i3 configs and refuses to replace unrelated command links. It does not change the login shell.
- The optional MCP section writes a client configuration example to `~/.local/share/kaliconfig/mcp.json`. It does not start a service or modify clients.

## Finding tools

Run `kclist` in a new shell for grouped examples. On desktop use `kc` or search for kaliConfig in the app launcher. In the supplied i3 layout, Super+Space opens the library, Super+D opens Rofi and Super+Enter opens a terminal. The local index records versions from successful runs. It is not a live system inventory.

Edit [catalog.json](workstation/catalog.json) to maintain the sections. Each row contains package ID, comparison group, install method, executable or display name, purpose and example. Regenerate the picker and check it before committing.

```sh
./install.sh --catalog > comparison.html
python3 -B -m unittest discover -s tests
```

The log and index are in `~/.local/share/kaliconfig/`. Setup stops on failure and keeps completed changes. Inspect `install.log` and rerun the same selection. Test on disposable Kali and Ubuntu machines before promoting this branch.

---

## Legacy Ansible setup

Prepares a brand new Kali installation with all the tools and customizations needed for pentesting.

It also ports the [xct/kali-clean](https://github.com/xct/kali-clean) i3 setup
as-is (i3-gaps built from source, the bullseye Alacritty `.deb`, compton, pywal
and oh-my-zsh, plus the original i3/compton/rofi/alacritty config files),
installed as an alternate session alongside XFCE. The only omission is the
wallpaper. After a run, pick `i3` from the login screen, then run `lxappearance`
and select the Arc-Dark theme.

### Legacy shortcuts (main branch only)
Install Ansible  
```
sudo apt update && sudo apt install ansible -y
```

Clone the repository  
```
git clone https://github.com/ac380/kaliConfig.git /tmp/kaliConfig
```

Install the required Ansible collections  
```
ansible-galaxy collection install -r /tmp/kaliConfig/requirements.yml
```

Run the config

```
ansible-playbook /tmp/kaliConfig/config.yaml -K
```

### Legacy troubleshooting

**Re-running is safe.** The playbook is idempotent — if a run dies partway
(dropped network, a mirror timing out), just run it again. Tasks that already
completed are skipped, so the second run picks up where the first left off.

**See the real error.** Many tasks retry on failure, and by default a retrying
task only prints `FAILED - RETRYING` with no reason until its last attempt.
Add `-vvv` to see the actual error as it happens:
```
ansible-playbook /tmp/kaliConfig/config.yaml -K -vvv
```

**Resume from a specific task** instead of re-running the whole playbook. Copy
the task name from the failed output:
```
ansible-playbook /tmp/kaliConfig/config.yaml -K --start-at-task "<task name>"
```

**Check syntax without running anything**, e.g. after editing the playbook:
```
ansible-playbook /tmp/kaliConfig/config.yaml --syntax-check
```

**Preview changes** without applying them, to see what a run would do:
```
ansible-playbook /tmp/kaliConfig/config.yaml -K --check
```

**A task looks frozen but isn't.** Ansible buffers a task's output until it
finishes, so a big apt batch or a large download shows nothing for a while.
Watch progress from a second terminal:
```
tail -f /var/log/apt/term.log
```

**apt/dpkg lock errors** (`Could not get lock`, `Unable to acquire the dpkg
frontend lock`) mean another process is using the package manager — often an
automatic background update. Wait for it to finish, or find what holds the lock:
```
sudo fuser -v /var/lib/dpkg/lock-frontend
```

**"Missing sudo password" or permission errors** — the playbook needs the
become (sudo) password. Always pass `-K` and enter your password when prompted:
```
ansible-playbook /tmp/kaliConfig/config.yaml -K
```

**Newly installed CLIs aren't found** after a run. Tools land in `~/.local/bin`,
`~/go/bin`, and `~/.cargo/bin`; open a new shell (or `source ~/.zshrc`) so your
`PATH` picks them up. A full reboot is also needed for the `docker` group
membership to take effect.
