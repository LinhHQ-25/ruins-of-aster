#!/usr/bin/env bash
# Builds the UnityCompileCheck tool with the SDK's csc.dll directly (no NuGet / MSBuild restore needed).
set -eo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOTNET_ROOT="${DOTNET_ROOT:-$(dirname "$(readlink -f "$(command -v dotnet)")")}"
SDK_DIR="$(ls -d "$DOTNET_ROOT"/sdk/*/ | sort -V | tail -1)"
ROSLYN="$SDK_DIR/Roslyn/bincore"
REFPACK="$(ls -d "$DOTNET_ROOT"/packs/Microsoft.NETCore.App.Ref/*/ref/net*/ | sort -V | tail -1)"
FWVER="$(basename "$(dirname "$(dirname "$REFPACK")")")"
TFM="$(basename "$REFPACK")"
OUT="$HERE/bin"
mkdir -p "$OUT"
REFS=()
for f in "$REFPACK"*.dll; do REFS+=("-r:$f"); done
REFS+=("-r:$ROSLYN/Microsoft.CodeAnalysis.dll" "-r:$ROSLYN/Microsoft.CodeAnalysis.CSharp.dll")
dotnet "$ROSLYN/csc.dll" -nologo -noconfig -nostdlib+ -langversion:latest -nullable:disable -optimize+ -debug:portable \
  -target:exe -out:"$OUT/UnityCompileCheck.dll" "${REFS[@]}" -nowarn:CS1591 "$HERE"/src/*.cs
cp -f "$ROSLYN/Microsoft.CodeAnalysis.dll" "$ROSLYN/Microsoft.CodeAnalysis.CSharp.dll" "$OUT/"
cat > "$OUT/UnityCompileCheck.runtimeconfig.json" <<JSON
{ "runtimeOptions": { "tfm": "$TFM", "framework": { "name": "Microsoft.NETCore.App", "version": "${FWVER%%.*}.0.0" },
  "configProperties": { "System.Globalization.Invariant": true, "System.GC.Server": false } } }
JSON
echo "built $OUT/UnityCompileCheck.dll"
