// Ruins of Aster — leaves, grass, ivy, bark-less cards. Alpha cutout, two-sided, wind sway, soft translucency.
// Vertex colour: R = AO, B = sway weight (0 rigid .. 1 tips), A = per-cluster tint.
Shader "Aster/Foliage"
{
    Properties
    {
        _Color ("Tint", Color) = (1,1,1,1)
        _MainTex ("Albedo (A = cutout)", 2D) = "white" {}
        _Cutoff ("Alpha Cutoff", Range(0.05, 0.95)) = 0.45
        _TintVar ("Cluster Tint Variation", Range(0, 0.5)) = 0.18
        _YellowShift ("Sunny Highlight Shift", Range(0, 1)) = 0.35
        _Translucency ("Translucency", Range(0, 2)) = 0.6
        _TransColor ("Translucent Colour", Color) = (0.75, 0.95, 0.35, 1)
        _AOStrength ("Vertex AO Strength", Range(0, 1)) = 0.8
        _WindStrength ("Wind Strength", Range(0, 0.3)) = 0.06
        _WindSpeed ("Wind Speed", Range(0, 4)) = 1.1
        _Smoothness ("Smoothness", Range(0, 1)) = 0.12
    }
    SubShader
    {
        Tags { "Queue" = "AlphaTest" "RenderType" = "TransparentCutout" "IgnoreProjector" = "True" }
        LOD 300
        Cull Off

        CGPROGRAM
        // bản 8: a softer, more natural leaf. Its own lighting: light wraps round the leaves (a crown is lit as a soft
        // volume, not as a hard-shaded ball), leaves facing away from the sun glow yellow-green where it shines through
        // them, both faces of a card are lit the right way round (VFACE), and every leaf varies a little in hue and
        // brightness (world-space noise), with a faint waxy sheen on the sunny side.
        #pragma surface surf Foliage alphatest:_Cutoff vertex:vert addshadow
        #pragma target 3.0
        #pragma multi_compile_instancing
        #include "UnityPBSLighting.cginc"

        sampler2D _MainTex;
        fixed4 _Color;
        fixed4 _TransColor;
        half _TintVar, _YellowShift, _Translucency, _AOStrength, _WindStrength, _WindSpeed, _Smoothness;
        float _AsterWindGust;
        // _AsterRuin (global, 1 while the site lies abandoned, 0 once it lives again): bleached, dusty, drier leaves
        half _AsterRuin;
        half3 Ruined(half3 c, half ao, half grime, half amount, half up, half n)
        {
            half r = _AsterRuin * amount;
            half lum = dot(c, half3(0.3, 0.59, 0.11));
            c = lerp(c, lum.xxx * half3(1.04, 1.0, 0.9), 0.32 * r);
            c = lerp(c, half3(0.6, 0.55, 0.46), saturate(up * (0.25 + 0.5 * n)) * 0.38 * r);
            c *= 1.0 - saturate((1.0 - ao) * 0.35 + grime * 0.18) * r;
            return c;
        }

        float Hash3(float3 p)
        {
            p = frac(p * 0.3183099 + 0.1);
            p *= 17.0;
            return frac(p.x * p.y * p.z * (p.x + p.y + p.z));
        }
        float Noise3(float3 x)
        {
            float3 i = floor(x), f = frac(x);
            f = f * f * (3.0 - 2.0 * f);
            return lerp(lerp(lerp(Hash3(i), Hash3(i + float3(1, 0, 0)), f.x), lerp(Hash3(i + float3(0, 1, 0)), Hash3(i + float3(1, 1, 0)), f.x), f.y),
                        lerp(lerp(Hash3(i + float3(0, 0, 1)), Hash3(i + float3(1, 0, 1)), f.x), lerp(Hash3(i + float3(0, 1, 1)), Hash3(i + float3(1, 1, 1)), f.x), f.y), f.z);
        }

        struct SurfaceOutputLeaf
        {
            fixed3 Albedo;
            fixed3 Normal;
            fixed3 Emission;
            half Specular;
            fixed Gloss;
            fixed Alpha;
            half Occlusion;
        };

        half4 LightingFoliage(SurfaceOutputLeaf s, half3 viewDir, UnityGI gi)
        {
            half3 L = gi.light.dir;
            half nl = dot(s.Normal, L);
            // wrapped diffuse: the shaded side of a crown is dimmer, never black
            half wrap = saturate((nl + 0.5) / 1.5);
            wrap = wrap * wrap * (3.0 - 2.0 * wrap);
            // light through the leaf: from behind, toward the viewer
            half through = saturate(-nl) * 0.5 + pow(saturate(dot(viewDir, -L)), 4.0) * 0.5;
            half3 trans = s.Albedo * _TransColor.rgb * through * _Translucency;
            // a faint waxy sheen
            half3 h = normalize(L + viewDir);
            half spec = pow(saturate(dot(s.Normal, h)), s.Specular * 128.0 + 4.0) * s.Gloss * saturate(nl);
            half3 c = (s.Albedo * wrap + trans + spec * 0.25) * gi.light.color;
            c += s.Albedo * gi.indirect.diffuse * s.Occlusion;
            return half4(c, s.Alpha);
        }

        void LightingFoliage_GI(SurfaceOutputLeaf s, UnityGIInput data, inout UnityGI gi)
        {
            gi = UnityGlobalIllumination(data, s.Occlusion, s.Normal);
        }

        struct Input
        {
            float2 uv_MainTex;
            float4 color : COLOR;
            float3 worldPos;
            fixed facing : VFACE;
        };

        void vert(inout appdata_full v)
        {
            float3 wp = mul(unity_ObjectToWorld, v.vertex).xyz;
            float w = v.color.b;
            float t = _Time.y * _WindSpeed;
            float phase = dot(wp, float3(0.31, 0.17, 0.23));
            float gust = 0.6 + 0.4 * sin(t * 0.37 + wp.x * 0.05) + _AsterWindGust;
            // the crown sways slowly as a whole, the leaf tips flutter quickly and each a little differently
            float3 sway = float3(sin(t + phase), 0.0, cos(t * 0.83 + phase * 1.3)) * _WindStrength * gust;
            float flick = sin(t * 5.3 + dot(wp, float3(3.1, 2.3, 2.7))) * _WindStrength * 0.22 * gust;
            float3 offs = sway * w * w + float3(flick, flick * 0.6, -flick) * w;
            v.vertex.xyz += mul((float3x3)unity_WorldToObject, offs);
        }

        void surf(Input IN, inout SurfaceOutputLeaf o)
        {
            fixed4 c = tex2D(_MainTex, IN.uv_MainTex) * _Color;
            half var = IN.color.a;
            half3 albedo = c.rgb * (1.0 + (var - 0.5) * 2.0 * _TintVar);
            albedo = lerp(albedo, albedo * half3(1.12, 1.08, 0.8), saturate(var - 0.5) * _YellowShift * 2.0);
            // leaf-to-leaf variation: a little lighter, darker, yellower or bluer from one leaf to the next
            half n1 = Noise3(IN.worldPos * 2.3);
            half n2 = Noise3(IN.worldPos * 0.45 + 11.0);
            albedo *= 0.86 + 0.28 * n1;
            albedo = lerp(albedo, albedo * half3(1.1, 1.06, 0.78), saturate(n2 - 0.55) * 0.9);
            albedo = lerp(albedo, albedo * half3(0.88, 0.98, 1.06), saturate(0.45 - n2) * 0.7);
            half ao = lerp(1.0, IN.color.r, _AOStrength);
            albedo = lerp(albedo, albedo * half3(1.25, 1.05, 0.55), saturate(var * 1.6 - 0.45) * 0.55 * _AsterRuin);
            albedo = Ruined(albedo, 1.0, 0.0, 0.6, 0.0, 0.5);
            o.Albedo = albedo * lerp(0.62, 1.0, ao);
            o.Normal = IN.facing > 0 ? half3(0, 0, 1) : half3(0, 0, -1);
            o.Specular = 0.3;
            o.Gloss = _Smoothness;
            o.Occlusion = ao;
            o.Emission = 0;
            o.Alpha = c.a;
        }
        ENDCG
    }
    FallBack "Legacy Shaders/Transparent/Cutout/Diffuse"
}
