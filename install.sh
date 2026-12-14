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
  [[ -n "$(git -C "$dir" status --porcelain --untracked-files=no)" ]]
}

find_fetch_remote() {
  local url="$1"
  local name fetch_url origin_url
  origin_url=""
  if origin_url="$(git remote get-url origin 2>/dev/null)" && repo_urls_match "$origin_url" "$url"; then
    printf '%s' "origin"
    return 0
  fi
  while IFS= read -r name; do
    [[ -z "$name" ]] && continue
    fetch_url="$(git remote get-url "$name")"
    if repo_urls_match "$fetch_url" "$url"; then
      printf '%s' "$name"
      return 0
    fi
  done < <(git remote)
  printf '%s' ""
}

ensure_fetch_remote() {
  local url="$1"
  local remote existing_url
  remote="$(find_fetch_remote "$url")"
  if [[ -n "$remote" ]]; then
    printf '%s' "$remote"
    return 0
  fi
  if existing_url="$(git remote get-url glasstetris-upstream 2>/dev/null)"; then
    if repo_urls_match "$existing_url" "$url"; then
      printf '%s' "glasstetris-upstream"
      return 0
    fi
    die "Remote glasstetris-upstream points at $existing_url but installer expects $url; fix remotes manually"
  fi
  git remote add glasstetris-upstream "$url"
  printf '%s' "glasstetris-upstream"
}

clone_fresh() {
  mkdir -p "$(dirname "$DEST")"
  log "Cloning $REPO_URL (branch $BRANCH) into $DEST"
  git clone --branch "$BRANCH" "$REPO_URL" "$DEST"
}

update_existing_repo() {
  local remote current_branch local_sha

  if ! git -C "$DEST" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    die "$DEST exists but is not a git repository; move it aside or set GLASSTETRIS_DIR"
  fi

  if tracked_changes_in "$DEST"; then
    die "Working tree has uncommitted tracked changes in $DEST; commit or stash before updating"
  fi

  pushd "$DEST" >/dev/null
  remote="$(ensure_fetch_remote "$REPO_URL")"
  log "Fetching $BRANCH from remote $remote"
  git fetch "$remote" "$BRANCH"

  current_branch="$(git branch --show-current)"
  if [[ "$current_branch" == "$BRANCH" ]]; then
    if ! git merge --ff-only "$remote/$BRANCH"; then
      die "Branch $BRANCH has diverged from $remote/$BRANCH; resolve manually (no reset performed)"
    fi
  else
    if git show-ref --verify --quiet "refs/heads/$BRANCH"; then
      if git merge-base --is-ancestor "$BRANCH" "$remote/$BRANCH"; then
        git fetch "$remote" "$BRANCH:$BRANCH"
        git switch "$BRANCH"
      else
        die "Local branch $BRANCH has diverged from $remote/$BRANCH; stay on $current_branch, resolve manually"
      fi
    else
      git branch --track "$BRANCH" "$remote/$BRANCH"
      git switch "$BRANCH"
    fi
  fi
  popd >/dev/null
}

sync_plugin_sources() {
  if [[ -d "$DEST" ]]; then
    update_existing_repo
  else
    clone_fresh
  fi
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
    elif printf '%s' "$enable_out" | grep -qi 'already'; then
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
  enable_plugin
  maybe_install_supercollider
  log "Done. Rerun this script anytime to update the plugin."
}

main "$@"