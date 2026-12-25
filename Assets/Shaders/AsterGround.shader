// Ruins of Aster — terrain splat: base grass + dirt (G) + forest litter (B) + mud (A); R = AO.
Shader "Aster/Ground"
{
    Properties
    {
        _GrassTex ("Grass (A = height)", 2D) = "white" {}
        _DirtTex ("Dirt (A = height)", 2D) = "white" {}
        _LitterTex ("Litter (A = height)", 2D) = "white" {}
        _MudTex ("Mud (A = height)", 2D) = "white" {}
        [Normal] _BumpMap ("Grass Normal", 2D) = "bump" {}
        _Tile ("Tiling (1/m)", Float) = 0.25
        _BlendSharp ("Height Blend Sharpness", Range(0.02, 1)) = 0.2
        _AOStrength ("Vertex AO Strength", Range(0, 1)) = 0.85
        _NoiseTex ("Noise", 2D) = "grey" {}
        _MacroVar ("Macro Variation", Range(0, 0.5)) = 0.18
        _RockTex ("Rock on Steep Slopes", 2D) = "white" {}
        _RockTile ("Rock Tiling (1/m)", Float) = 0.25
        _SlopeStart ("Slope Start (normal.y)", Range(0, 1)) = 0.72
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "Queue" = "Geometry-10" }
        LOD 300

        CGPROGRAM
        #pragma surface surf Standard fullforwardshadows
        #pragma target 3.0

        sampler2D _GrassTex, _DirtTex, _LitterTex, _MudTex, _BumpMap, _NoiseTex, _RockTex;
        half _Tile, _BlendSharp, _AOStrength, _MacroVar, _RockTile, _SlopeStart;
        half _AsterWet;     // global, set by Atmosphere while it drizzles
        // bản 8: _AsterRuin (global, 1 while the site lies abandoned, 0 once it lives again). Not a darker picture: the
        // marks of time — colours bleached and yellowed, dust settled on every upward face, grime packed into the
        // hollows. (Stone also doubles its rain streaks, lichen, cracks and moss with it.)
        half _AsterRuin;
        half3 Ruined(half3 c, half ao, half grime, half amount, half up, half n)
        {
            half r = _AsterRuin * amount;
            half lum = dot(c, half3(0.3, 0.59, 0.11));
            c = lerp(c, lum.xxx * half3(1.04, 1.0, 0.9), 0.32 * r);              // bleached, a little yellowed
            c = lerp(c, half3(0.6, 0.55, 0.46), saturate(up * (0.25 + 0.5 * n)) * 0.38 * r);   // settled dust
            c *= 1.0 - saturate((1.0 - ao) * 0.35 + grime * 0.18) * r;            // grime in hollows only
            return c;
        }

        struct Input
        {
            float3 worldPos;
            float4 color : COLOR;
            float3 worldNormal;
            INTERNAL_DATA
        };

        void surf(Input IN, inout SurfaceOutputStandard o)
        {
            float2 uv = IN.worldPos.xz * _Tile;
            fixed4 g = tex2D(_GrassTex, uv);
            fixed4 d = tex2D(_DirtTex, uv * 1.13 + 0.37);
            fixed4 l = tex2D(_LitterTex, uv * 0.91 + 0.61);
            fixed4 m = tex2D(_MudTex, uv * 1.07 + 0.19);
            half wd = IN.color.g, wl = IN.color.b, wm = IN.color.a;
            half wg = saturate(1.0 - wd - wl - wm);
            half4 h = half4(g.a + wg, d.a + wd, l.a + wl, m.a + wm) * half4(step(0.001, wg), step(0.001, wd), step(0.001, wl), step(0.001, wm));
            half mx = max(max(h.x, h.y), max(h.z, h.w)) - _BlendSharp;
            half4 b = max(h - mx, 0.0);
            b /= max(dot(b, half4(1, 1, 1, 1)), 0.0001);
            half3 col = g.rgb * b.x + d.rgb * b.y + l.rgb * b.z + m.rgb * b.w;
            half n = tex2D(_NoiseTex, IN.worldPos.xz * 0.03).r;
            col *= 1.0 + (n - 0.5) * 2.0 * _MacroVar;
            // steep banks show rock instead of stretched grass (projected on the dominant horizontal axis)
            float3 wn = WorldNormalVector(IN, float3(0, 0, 1));
            half steep = saturate((_SlopeStart - wn.y) * 5.0);
            float2 ruv = (abs(wn.x) > abs(wn.z) ? IN.worldPos.zy : IN.worldPos.xy) * _RockTile;
            col = lerp(col, tex2D(_RockTex, ruv).rgb * 0.9, steep);
            half ao = lerp(1.0, IN.color.r, _AOStrength);
            // drizzle: darker soil, wet sheen on dirt / mud / rock, grass only slightly
            half wet = saturate(_AsterWet * (0.6 + 0.4 * n));
            half shine = wet * saturate(b.y + b.w + steep * 0.7 + b.z * 0.4 + 0.15);
            col *= lerp(1.0, 0.8, wet);
            col = Ruined(col, ao, 0.0, 0.7, 0.0, 0.5);
            o.Albedo = col * lerp(0.8, 1.0, ao);
            o.Normal = normalize(lerp(UnpackNormal(tex2D(_BumpMap, uv)), half3(0, 0, 1), saturate(1.0 - b.x * 0.8 + steep)));
            o.Metallic = 0;
            o.Smoothness = lerp(0.06 + b.w * 0.45, 0.55, shine * saturate(wn.y));
            o.Occlusion = ao;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
