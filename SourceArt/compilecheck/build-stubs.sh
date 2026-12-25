#!/usr/bin/env bash
# Regenerates the UnityEngine.dll / UnityEditor.dll API stubs from the UnityCsReference checkout.
set -eo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UCS="${UCC_UNITY_SOURCE:-$(cd "$HERE/.." && pwd)/ref/ucs}"
UNITY_VERSION="${UCC_UNITY_SOURCE_VERSION:-6000.3.9f1}"
DOTNET_ROOT="${DOTNET_ROOT:-$(dirname "$(readlink -f "$(command -v dotnet)")")}"
NETSTD="${UCC_NETSTANDARD:-$(ls -d "$DOTNET_ROOT"/packs/NETStandard.Library.Ref/2.1.*/ref/netstandard2.1 2>/dev/null | sort -V | tail -1)}"
TOOL="$HERE/tool/bin/UnityCompileCheck.dll"
if [ ! -f "$TOOL" ] || [ -n "$(find "$HERE/tool/src" -name '*.cs' -newer "$TOOL" 2>/dev/null | head -1)" ]; then "$HERE/tool/build.sh"; fi
rm -rf "$HERE/stubs/engine.tmp"
dotnet "$TOOL" engine-stubs "$UCS" "$NETSTD" "$HERE/stubs/engine.tmp" --patches "$HERE/patches" --version "$UNITY_VERSION"
rm -rf "$HERE/stubs/engine" && mv "$HERE/stubs/engine.tmp" "$HERE/stubs/engine"
rm -rf "$HERE/cache"   # package stubs depend on the engine stubs
echo "Engine stubs written to $HERE/stubs/engine"
