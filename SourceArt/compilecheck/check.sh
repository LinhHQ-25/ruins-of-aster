#!/usr/bin/env bash
# Offline Unity 6000.3 C# compile check.
#   ./check.sh <UnityProjectPath> [--android] [options]      (see README.md)
# Exit code: 0 = compiles, 1 = compile errors, 2 = setup/usage problem.
set -eo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOL="$HERE/tool/bin/UnityCompileCheck.dll"
STUBS="${UCC_STUBS:-$HERE/stubs/engine}"
CACHE="${UCC_CACHE:-$HERE/cache}"
REF_ROOT="${UCC_REF_ROOT:-$(cd "$HERE/.." && pwd)/ref}"
DOTNET_ROOT="${DOTNET_ROOT:-$(dirname "$(readlink -f "$(command -v dotnet)")")}"
NETSTD="${UCC_NETSTANDARD:-$(ls -d "$DOTNET_ROOT"/packs/NETStandard.Library.Ref/2.1.*/ref/netstandard2.1 2>/dev/null | sort -V | tail -1)}"

if [ $# -lt 1 ] || [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
  sed -n '2,4p' "$0"; echo
  echo "options: --android            Android PLAYER build (no UNITY_EDITOR, editor scripts not compiled)"
  echo "         --android-editor     editor with Android as active build target (UNITY_EDITOR + UNITY_ANDROID)"
  echo "         --standalone-player  Windows standalone PLAYER build"
  echo "         --editor-os win|osx|linux   host OS for UNITY_EDITOR_* define (default win)"
  echo "         --dev                development build defines (players)"
  echo "         --warnings           list warnings too"
  echo "         --define A;B         extra scripting define symbols"
  echo "         --no-module-check    skip engine-module availability warnings"
  echo "         --rebuild-packages   rebuild cached package API stubs"
  echo "         --verbose"
  exit 2
fi
if [ -z "$NETSTD" ] || [ ! -f "$NETSTD/netstandard.dll" ]; then echo "error: netstandard 2.1 reference assemblies not found (set UCC_NETSTANDARD)" >&2; exit 2; fi

# (Re)build the tool when missing or older than its sources
if [ ! -f "$TOOL" ] || [ -n "$(find "$HERE/tool/src" -name '*.cs' -newer "$TOOL" 2>/dev/null | head -1)" ]; then
  "$HERE/tool/build.sh" >&2 || { echo "error: could not build the checker tool" >&2; exit 2; }
fi
if [ ! -f "$STUBS/UnityEngine.dll" ] || [ ! -f "$STUBS/UnityEditor.dll" ]; then
  echo "Engine stubs missing - generating them once (about 1 minute) ..." >&2
  "$HERE/build-stubs.sh" >&2 || exit 2
fi

PROJECT="$1"; shift
PKG_ARGS=(--packages "$REF_ROOT")
[ -d "$HERE/packages" ] && PKG_ARGS+=(--packages "$HERE/packages")
for extra in ${UCC_PACKAGE_DIRS//:/ }; do PKG_ARGS+=(--packages "$extra"); done

exec dotnet "$TOOL" check "$PROJECT" --stubs "$STUBS" --netstandard "$NETSTD" --cache "$CACHE" "${PKG_ARGS[@]}" "$@"
