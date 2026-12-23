#!/usr/bin/env sh
# BMAD Planning & Orchestrator — find the BMAD project a folder belongs to (sourced).
#
#   . "${CLAUDE_PLUGIN_ROOT}/scripts/lib-locate.sh"
#   bmad_locate [start-dir]     sets BMAD_ROOT, BMAD_CFG, BMAD_VIA; returns 1 when none is found
#
# BMAD_ROOT  the folder that holds the output folder (the project root)
# BMAD_CFG   <BMAD_ROOT>/<output>/config.yaml
# BMAD_VIA   here         the start folder itself
#            parent       a parent folder, up to the top of the git repository
#                         (Claude, Antigravity or Copilot opened in a subfolder)
#            main-worktree the main checkout of a linked git worktree whose own copy has no
#                         config (the output folder is usually not committed)
#
# POSIX sh, so it runs from sh, bash and Git Bash on Windows. Git paths come back as C:/…
# on Windows, which Git Bash's tests accept. Reads only; never writes, never runs git writes.

_bmad_cfg_in() {  # _bmad_cfg_in <dir>: print the BMAD config.yaml inside <dir>, if any
  if [ -f "$1/bmad-output/config.yaml" ]; then
    printf '%s\n' "$1/bmad-output/config.yaml"; return 0
  fi
  for _c in "$1"/*/config.yaml; do
    if [ -f "$_c" ] && grep -q '^bmad_version:' "$_c" 2>/dev/null; then
      printf '%s\n' "$_c"; return 0
    fi
  done
  return 1
}

bmad_locate() {
  BMAD_ROOT=""; BMAD_CFG=""; BMAD_VIA=""
  _d=$(cd "${1:-.}" 2>/dev/null && pwd) || return 1
  _d="${_d%/}"; [ -n "$_d" ] || _d="/"

  if _c=$(_bmad_cfg_in "$_d"); then
    BMAD_ROOT="$_d"; BMAD_CFG="$_c"; BMAD_VIA=here; return 0
  fi
  command -v git >/dev/null 2>&1 || return 1

  # 1. parent folders, never above the top of the git repository
  _top=$(git -C "$_d" rev-parse --show-toplevel 2>/dev/null | tr -d '\r')
  if [ -n "$_top" ]; then
    _top=$(cd "$_top" 2>/dev/null && pwd)
    _p="$_d"
    while [ "$_p" != "$_top" ] && [ "$_p" != "/" ] && [ -n "$_p" ]; do
      _p=$(dirname "$_p")
      if _c=$(_bmad_cfg_in "$_p"); then
        BMAD_ROOT="$_p"; BMAD_CFG="$_c"; BMAD_VIA=parent; return 0
      fi
    done
  else
    return 1
  fi

  # 2. linked worktree: the main checkout is the folder that holds the common .git
  _git=$(git -C "$_d" rev-parse --git-dir 2>/dev/null | tr -d '\r')
  _common=$(git -C "$_d" rev-parse --git-common-dir 2>/dev/null | tr -d '\r')
  [ -n "$_git" ] && [ -n "$_common" ] || return 1
  _git=$(cd "$_d" && cd "$_git" 2>/dev/null && pwd)
  _common=$(cd "$_d" && cd "$_common" 2>/dev/null && pwd)
  [ -n "$_common" ] && [ "$_git" != "$_common" ] || return 1   # not a linked worktree
  case "$_common" in */.git) ;; *) return 1 ;; esac              # bare repository: no checkout
  _main=$(dirname "$_common")
  [ -n "$_top" ] && [ "$_main" = "$_top" ] && return 1
  # the subfolder the session started in, inside the main checkout
  _rel="${_d#"$_top"}"
  for _m in "$_main$_rel" "$_main"; do
    if _c=$(_bmad_cfg_in "$_m"); then
      BMAD_ROOT="$_m"; BMAD_CFG="$_c"; BMAD_VIA=main-worktree; return 0
    fi
  done
  return 1
}
