#!/usr/bin/env bash
set -euo pipefail

REPO_URL="${GLASSTETRIS_REPO:-https://github.com/lukejmorrison/glasstetris.git}"
DEST="${GLASSTETRIS_DIR:-$HOME/.config/omarchy/plugins/tonydeagle.tetris}"
BRANCH="${GLASSTETRIS_BRANCH:-main}"

log() {
  printf '[glasstetris] %s\n' "$*"
}

warn() {
  printf '[glasstetris] WARNING: %s\n' "$*" >&2
}

die() {
  printf '[glasstetris] ERROR: %s\n' "$*" >&2
  exit 1
}

normalize_repo_url() {
  local url="$1"
  url="${url%/}"
  url="${url%.git}"
  case "$url" in
    git@github.com:*)
      url="https://github.com/${url#git@github.com:}"
      ;;
  esac
  printf '%s' "$url"
}

repo_urls_match() {
  local a b
  a="$(normalize_repo_url "$1")"
  b="$(normalize_repo_url "$2")"
  [[ "$a" == "$b" ]]
}

require_git() {
  if ! command -v git >/dev/null 2>&1; then
    die "git is required but was not found on PATH"
  fi
}

tracked_changes_in() {
  local dir="$1"
  local out
  if ! out="$(git -C "$dir" status --porcelain --untracked-files=no)"; then
    die "git status failed in $dir; not updating"
  fi
  [[ -n "$out" ]]
}

find_remote_matching_url() {
  local dir="$1"
  local url="$2"
  local name fetch_url
  while IFS= read -r name; do
    [[ -z "$name" ]] && continue
    fetch_url="$(git -C "$dir" remote get-url "$name" 2>/dev/null)" || continue
    if repo_urls_match "$fetch_url" "$url"; then
      printf '%s' "$name"
      return 0
    fi
  done < <(git -C "$dir" remote)
  printf '%s' ""
}

pick_old_origin_rename_target() {
  local dir="$1"
  if ! git -C "$dir" remote get-url upstream >/dev/null 2>&1; then
    printf '%s' "upstream"
    return 0
  fi
  if ! git -C "$dir" remote get-url origin-previous >/dev/null 2>&1; then
    printf '%s' "origin-previous"
    return 0
  fi
  printf '%s' ""
}

ensure_origin_remote() {
  local dir="$1"
  local url="$2"
  local origin_url matching rename_to old_origin_url was_remote

  if origin_url="$(git -C "$dir" remote get-url origin 2>/dev/null)"; then
    if repo_urls_match "$origin_url" "$url"; then
      return 0
    fi
    rename_to="$(pick_old_origin_rename_target "$dir")"
    if [[ -z "$rename_to" ]]; then
      die "origin points at $origin_url but installer expects $url, and remotes upstream and origin-previous are already in use; fix remotes manually"
    fi
    old_origin_url="$origin_url"
    git -C "$dir" remote rename origin "$rename_to"
    matching="$(find_remote_matching_url "$dir" "$url")"
    if [[ -n "$matching" ]]; then
      was_remote="$matching"
      git -C "$dir" remote rename "$matching" origin
      log "Renamed remote origin -> $rename_to ($old_origin_url); origin now $url (was remote $was_remote)"
    else
      git -C "$dir" remote add origin "$url"
      log "Renamed remote origin -> $rename_to ($old_origin_url); origin now $url"
    fi
    return 0
  fi

  matching="$(find_remote_matching_url "$dir" "$url")"
  if [[ -n "$matching" ]]; then
    git -C "$dir" remote rename "$matching" origin
    log "Renamed remote $matching -> origin ($url)"
    return 0
  fi

  git -C "$dir" remote add origin "$url"
  log "Added remote origin ($url)"
}

branch_tracks_origin_branch() {
  local dir="$1"
  local branch="$2"
  local upstream
  upstream="$(git -C "$dir" rev-parse --abbrev-ref "${branch}@{upstream}" 2>/dev/null)" || return 1
  [[ "$upstream" == "origin/$branch" ]]
}

verify_origin_head_fetch() {
  local dir="$1"
  if ! git -C "$dir" fetch --quiet origin HEAD 2>/dev/null; then
    warn "git fetch origin HEAD failed; Omaplug plugin update checks may show fetch-failed"
  fi
}

clone_fresh() {
  mkdir -p "$(dirname "$DEST")"
  log "Cloning $REPO_URL (branch $BRANCH) into $DEST"
  git clone --branch "$BRANCH" "$REPO_URL" "$DEST"
}

update_existing_repo() {
  local current_branch

  if ! git -C "$DEST" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    die "$DEST exists but is not a git repository; move it aside or set GLASSTETRIS_DIR"
  fi

  if tracked_changes_in "$DEST"; then
    die "Working tree has uncommitted tracked changes in $DEST; commit or stash before updating"
  fi

  current_branch="$(git -C "$DEST" branch --show-current)"
  if [[ "$current_branch" != "$BRANCH" ]]; then
    if [[ -z "$current_branch" ]]; then
      die "$DEST is not on $BRANCH (detached HEAD); switch to $BRANCH (git -C $DEST switch $BRANCH) and rerun"
    fi
    die "$DEST is on branch $current_branch; switch to $BRANCH (git -C $DEST switch $BRANCH) and rerun"
  fi

  ensure_origin_remote "$DEST" "$REPO_URL"
  log "Fetching $BRANCH from origin"
  git -C "$DEST" fetch origin "$BRANCH"

  if ! git -C "$DEST" merge --ff-only "origin/$BRANCH"; then
    die "Could not fast-forward $BRANCH to origin/$BRANCH (local commits diverged, or untracked files would be overwritten); nothing was reset"
  fi

  if ! branch_tracks_origin_branch "$DEST" "$BRANCH"; then
    git -C "$DEST" branch --set-upstream-to="origin/$BRANCH" "$BRANCH"
  fi

  verify_origin_head_fetch "$DEST"
}

sync_plugin_sources() {
  if [[ -d "$DEST" ]]; then
    update_existing_repo
  else
    clone_fresh
  fi
  local local_sha
  local_sha="$(git -C "$DEST" rev-parse --short HEAD)"
  log "Installed revision: $local_sha"
}

enable_plugin() {
  if command -v omarchy >/dev/null 2>&1; then
    log "Enabling Omarchy shell plugin tonydeagle.tetris"
    local enable_out enable_status=0
    set +e
    enable_out="$(omarchy plugin enable tonydeagle.tetris 2>&1)"
    enable_status=$?
    set -e
    if [[ "$enable_status" -eq 0 ]]; then
      printf '%s\n' "$enable_out"
    elif printf '%s' "$enable_out" | grep -qi 'already enabled'; then
      log "Plugin already enabled"
      printf '%s\n' "$enable_out"
    else
      warn "omarchy plugin enable failed; enable manually: omarchy plugin enable tonydeagle.tetris"
      printf '%s\n' "$enable_out" >&2
    fi
  else
    log "omarchy not found on PATH; enable manually: omarchy plugin enable tonydeagle.tetris"
  fi

  if command -v qs >/dev/null 2>&1 && [[ -d /usr/share/omarchy/shell ]]; then
    if ! qs -p /usr/share/omarchy/shell ipc call shell reloadPlugins 2>/dev/null; then
      warn "Could not reload Omarchy shell plugins (shell may not be running)"
    fi
  fi
}

install_app_launcher_entry() {
  local icon_dest="${HOME}/.local/share/icons/glass-tetris.svg"
  local apps_dir="${HOME}/.local/share/applications"
  local desktop_dest="${apps_dir}/glass-tetris.desktop"
  local icon_src="${DEST}/assets/glass-tetris.svg"
  local tmp_desktop icon_dir

  if [[ -f "$icon_src" ]]; then
    set +e
    icon_dir="$(dirname "$icon_dest")"
    if ! mkdir -p "$icon_dir"; then
      warn "Could not create $icon_dir; skipping launcher icon install"
    elif ! cp -f "$icon_src" "$icon_dest"; then
      warn "Could not copy icon to $icon_dest; launcher entry will still be attempted"
    fi
    set -e
  else
    warn "Icon not found at $icon_src; launcher entry will still be written"
  fi

  set +e
  if ! mkdir -p "$apps_dir"; then
    warn "Could not create $apps_dir; skipping desktop launcher entry"
    set -e
    return 0
  fi

  tmp_desktop="$(mktemp "${apps_dir}/glass-tetris.desktop.XXXXXX" 2>/dev/null)"
  if [[ -z "${tmp_desktop:-}" || ! -e "$tmp_desktop" ]]; then
    warn "Could not create temporary desktop entry file in $apps_dir; skipping launcher entry"
    set -e
    return 0
  fi

  if ! cat >"$tmp_desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Glass Tetris
Comment=Toggle the Glass Tetris Omarchy desktop widget
Exec=omarchy-shell tonydeagle.tetris toggle
Icon=${HOME}/.local/share/icons/glass-tetris.svg
Terminal=false
Categories=Game;
Keywords=tetris;widget;desktop;glass;game;
EOF
  then
    warn "Could not write desktop entry; skipping launcher entry"
    rm -f "$tmp_desktop"
    set -e
    return 0
  fi

  if ! chmod 644 "$tmp_desktop"; then
    warn "Could not chmod temporary desktop entry; skipping launcher entry"
    rm -f "$tmp_desktop"
    set -e
    return 0
  fi

  if ! mv -f "$tmp_desktop" "$desktop_dest"; then
    warn "Could not install desktop entry to $desktop_dest"
    rm -f "$tmp_desktop"
    set -e
    return 0
  fi
  set -e

  if command -v update-desktop-database >/dev/null 2>&1; then
    if ! update-desktop-database "$apps_dir" 2>/dev/null; then
      warn "update-desktop-database failed for $apps_dir"
    fi
  fi
}

maybe_install_supercollider() {
  if [[ "${GLASSTETRIS_SKIP_SC:-}" == "1" ]]; then
    log "Skipping SuperCollider install (GLASSTETRIS_SKIP_SC=1)"
    log "Install manually when ready: sudo pacman -S --needed supercollider"
    return 0
  fi
  if command -v sclang >/dev/null 2>&1; then
    log "SuperCollider already available ($(command -v sclang))"
    return 0
  fi
  if ! command -v pacman >/dev/null 2>&1; then
    warn "pacman not found; install SuperCollider manually: sudo pacman -S --needed supercollider"
    return 0
  fi
  if { : </dev/tty; } 2>/dev/null; then
    log "Installing SuperCollider via pacman (may prompt for sudo)"
    local pacman_status=0
    set +e
    # shellcheck disable=SC2024
    sudo pacman -S --needed supercollider < /dev/tty
    pacman_status=$?
    set -e
    if [[ "$pacman_status" -ne 0 ]]; then
      warn "SuperCollider install failed (plugin is installed); install music support manually:"
      log "sudo pacman -S --needed supercollider"
    fi
  else
    warn "No interactive TTY (e.g. curl | bash); install SuperCollider manually:"
    log "sudo pacman -S --needed supercollider"
  fi
}

main() {
  require_git
  log "Glass Tetris installer (repo=$REPO_URL branch=$BRANCH dest=$DEST)"
  sync_plugin_sources
  install_app_launcher_entry
  enable_plugin
  maybe_install_supercollider
  log "Done. Rerun this script anytime to update the plugin."
}

main "$@"