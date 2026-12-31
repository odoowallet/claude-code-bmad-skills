#!/usr/bin/env sh
# BMAD Planning & Orchestrator — find the BMAD project a folder belongs to (sourced).
#
#   . "${CLAUDE_PLUGIN_ROOT}/scripts/lib-locate.sh"
#   bmad_locate [start-dir]     sets BMAD_ROOT, BMAD_CFG, BMAD_VIA; returns 1 when none is found
#
# BMAD_ROOT  the folder that holds the output folder (the project root)
# BMAD_CFG   <BMAD_ROOT>/<output>/config.yaml
# BMAD_VIA   here          the start folder itself
#            parent        a parent folder, up to the top of the git repository
#                          (Claude, Antigravity or Copilot opened in a subfolder)
#            main-worktree the main checkout of a linked git worktree whose own copy has no
#                          config (the output folder is usually not committed)
#
# POSIX sh, so it runs from sh, bash and Git Bash on Windows. The walk up counts levels from
# git's --show-prefix instead of comparing path strings, so a symlinked folder or a C:/ vs /c/
# spelling on Windows cannot send it past the repository. Reads only; never writes, never runs
# git writes.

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
  [ "$(git -C "$_d" rev-parse --is-inside-work-tree 2>/dev/null | tr -d '\r')" = true ] || return 1

  # 1. parent folders: exactly as many levels up as the prefix has parts (apps/web/ = 2)
  _prefix=$(git -C "$_d" rev-parse --show-prefix 2>/dev/null | tr -d '\r')
  _prefix="${_prefix%/}"
  _p="$_d"; _rest="$_prefix"
  while [ -n "$_rest" ]; do
    _p=$(dirname "$_p")
    case "$_rest" in */*) _rest="${_rest%/*}" ;; *) _rest="" ;; esac
    if _c=$(_bmad_cfg_in "$_p"); then
      BMAD_ROOT="$_p"; BMAD_CFG="$_c"; BMAD_VIA=parent; return 0
    fi
  done

  # 2. linked worktree: the main checkout is the folder that holds the common .git
  _git=$(git -C "$_d" rev-parse --git-dir 2>/dev/null | tr -d '\r')
  _common=$(git -C "$_d" rev-parse --git-common-dir 2>/dev/null | tr -d '\r')
  [ -n "$_git" ] && [ -n "$_common" ] || return 1
  _git=$(cd "$_d" && cd "$_git" 2>/dev/null && pwd -P)
  _common=$(cd "$_d" && cd "$_common" 2>/dev/null && pwd -P)
  [ -n "$_common" ] && [ "$_git" != "$_common" ] || return 1   # not a linked worktree
  case "$_common" in */.git) ;; *) return 1 ;; esac              # bare repository: no checkout
  _main=$(dirname "$_common")
  # the subfolder the session started in, inside the main checkout, then its root
  for _m in "$_main${_prefix:+/$_prefix}" "$_main"; do
    if _c=$(_bmad_cfg_in "$_m"); then
      BMAD_ROOT="$_m"; BMAD_CFG="$_c"; BMAD_VIA=main-worktree; return 0
    fi
  done
  return 1
}

# bmad_out_folder [arg]: print the output folder to read. The arg stands when it is one. Agents
# also pass the project root, or nothing when the folder is not called bmad-output; reading that
# as "not initialized" would send the user back to bmad:init, so look for the real one.
bmad_out_folder() {
  _a="${1:-bmad-output}"
  if [ -f "$_a/config.yaml" ] || [ -f "$_a/project-context.md" ]; then
    printf '%s\n' "$_a"; return 0
  fi
  if [ -d "$_a" ]; then
    if _o=$(_bmad_cfg_in "${_a%/}"); then _o="${_o%/config.yaml}"; printf '%s\n' "${_o#./}"; return 0; fi
  elif [ "$_a" = "bmad-output" ] && bmad_locate .; then
    printf '%s\n' "${BMAD_CFG%/config.yaml}"; return 0
  fi
  printf '%s\n' "$_a"
}
