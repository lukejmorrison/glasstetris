# Glass Tetris for Omarchy

![Glass Tetris Preview](preview.png)

A modern, frosted-glass mini Tetris desktop widget built as a native **Omarchy Shell (`omarchy-shell`)** service plugin. It pins directly onto your Wayland desktop behind your windows (`WlrLayer.Bottom`), supports real Hyprland backdrop blur, stays fully controllable right on the desktop, and includes customizable glass themes, two sizes, crystalline sound effects, and Audioflo, a live pulse that gets busier and louder as you play faster.

## Install (one line)

```bash
curl -fsSL https://raw.githubusercontent.com/lukejmorrison/glasstetris/main/install.sh | bash
```

This clones or updates `~/.config/omarchy/plugins/tonydeagle.tetris` from GitHub (`main` by default), prints the installed commit, installs a **Glass Tetris** app launcher entry (`~/.local/share/applications/glass-tetris.desktop` and icon) so you can toggle the widget from the Omarchy app launcher, enables the Omarchy plugin when `omarchy` is available, reloads shell plugins when possible, and installs SuperCollider via `pacman` when needed. On updates, the installer keeps `origin` on [lukejmorrison/glasstetris](https://github.com/lukejmorrison/glasstetris) so Omaplug update checks work, and renames a different existing `origin` to `upstream` when needed. **Rerun the same command anytime to fast-forward an existing install** (the plugin checkout must already be on the tracked branch—if you are on another branch, the installer refuses and tells you to `git switch main` first).

Override defaults with environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `GLASSTETRIS_REPO` | `https://github.com/lukejmorrison/glasstetris.git` | Git remote URL |
| `GLASSTETRIS_DIR` | `~/.config/omarchy/plugins/tonydeagle.tetris` | Install directory |
| `GLASSTETRIS_BRANCH` | `main` | Branch to track |

The script asks for your sudo password only to install SuperCollider; set `GLASSTETRIS_SKIP_SC=1` to skip that step.

Set `GLASSTETRIS_SKIP_SC=1` to skip the SuperCollider install step and print the manual command instead:

```bash
sudo pacman -S --needed supercollider
```

## Features

- **Native Desktop Widget** — runs inside `omarchy-shell` (Quickshell / Qt Quick) on `WlrLayer.Bottom` behind windows, or pin it **On Top** (`WlrLayer.Overlay`, above fullscreen video) with one click.
- **Frosted Glass Styling** — 5 curated palettes (**Aurora**, **Omarchy** live theme sync, **Cyber Mint**, **Sunset**, **Frost**) and 3 glass opacity modes (**Air**, **Frost**, **Deep**).
- **Modern Guideline Tetris** — 7-bag randomizer, SRS rotation with wall kicks, ghost landing preview, Hold piece, 3-piece Next queue, lock delay, combos, Back-to-Back Tetris bonuses, and persistent high score.
- **Two Sizes** — switch between **Mini** (`296 × 480`) and **Large** (`390 × 616`) right from the style drawer.
- **Crystalline Sound Effects** — 9 lightweight synthesized glass audio cues via `QtMultimedia`, **muted by default** (zero audio streams until unmuted).
- **Audioflo** — live music from SuperCollider. Key taps, falling pieces, locks, and line clears drive the rhythm and the volume. Pause, close, or click away and it fades out.
- **Full Desktop Control** — click the widget to focus keyboard controls (auto-pauses when you click another window), drag the header bar anywhere on screen, use the tactile bottom mouse buttons, or close (`✕`) and reopen anytime.

## Installation

Install directly with the Omarchy CLI:

```bash
omarchy plugin add https://github.com/lukejmorrison/glasstetris.git --enable
```

> **Note:** If the widget does not appear immediately after enabling, reload or restart the shell with `omarchy restart shell`.

Live music needs SuperCollider. Install it once with:

```bash
omarchy pkg add supercollider
```

This fork keeps the original game by [tonydeagle](https://github.com/tonydeagle/omarchy-glass-tetris) and adds Audioflo.

### Enable Frosted Glass Blur (Recommended)

Add the Hyprland layer rule to `~/.config/hypr/looknfeel.lua` so Hyprland blurs your wallpaper behind the widget:

```lua
-- Glass Tetris desktop widget: enable Omarchy frosted glass blur behind its layer surface.
require("default.hypr.glass")()
hl.layer_rule({
  match = { namespace = "^omarchy-tetris$" },
  blur = true,
  ignore_alpha = 0.2,
})
```

Then reload Hyprland:

```bash
hyprctl reload
```

### Optional: App Launcher Entry (Reopen After Closing)

The one-line installer already writes `~/.local/share/applications/glass-tetris.desktop` and copies the icon into `~/.local/share/icons/glass-tetris.svg`, so you can toggle the widget from the Omarchy app launcher (`Super + Space`) after clicking `✕`.

If you installed without `install.sh` or want to recreate the entry by hand:

```bash
mkdir -p ~/.local/share/applications ~/.local/share/icons
cp ~/.config/omarchy/plugins/tonydeagle.tetris/assets/glass-tetris.svg ~/.local/share/icons/glass-tetris.svg

cat <<EOF > ~/.local/share/applications/glass-tetris.desktop
[Desktop Entry]
Version=1.0
Type=Application
Name=Glass Tetris
Comment=Toggle the Glass Tetris Omarchy desktop widget
Exec=omarchy-shell tonydeagle.tetris toggle
Icon=$HOME/.local/share/icons/glass-tetris.svg
Terminal=false
Categories=Game;
Keywords=tetris;widget;desktop;glass;game;
EOF
```

## Controls

| Action | Keyboard | Mouse / Widget |
|---|---|---|
| Move Left / Right | `←` / `→` or `A` / `D` | `◀` / `▶` |
| Soft Drop | `↓` / `S` | `▼` |
| Rotate CW / CCW | `↑` / `W` / `X` · `Z` | `↺` / `↻` |
| Hard Drop | `Space` | `⤓` |
| Hold Piece | `C` / `Shift` | `HOLD` or Hold box |
| Pause / Resume | `P` / `Enter` | `▶` / `❚❚` |
| New Game | `R` | `↻` (header) |
| Toggle Sound | `M` | `♪` (header) |
| Pause & Unfocus | `Esc` | Click outside widget |
| Reposition Widget | — | Drag the `TETRIS` header bar |
| Close Widget | — | `✕` (header) |

## IPC Commands

Control the widget from scripts or Hyprland keybindings:

```bash
omarchy-shell tonydeagle.tetris toggle          # Show or hide the widget
omarchy-shell tonydeagle.tetris open            # Show the widget
omarchy-shell tonydeagle.tetris close           # Hide the widget
omarchy-shell tonydeagle.tetris toggleLayer     # Switch Desktop vs. On Top
omarchy-shell tonydeagle.tetris toggleSound     # Mute / unmute sound effects
omarchy-shell tonydeagle.tetris size large      # Switch size: mini | large
omarchy-shell tonydeagle.tetris palette aurora  # aurora | omarchy | cyber | sunset | frosted
omarchy-shell tonydeagle.tetris resetPosition   # Reset to default desktop position
```

State (position, high score, palette, glass opacity, size, sound, and visibility) is stored in `~/.local/state/omarchy/tetris-widget.json`.

## License

MIT — see [LICENSE](LICENSE).
