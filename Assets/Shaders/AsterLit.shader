// Ruins of Aster — general lit material for props, wood, bronze, cloth, carved atlases.
// Vertex colour: R = baked AO, G = 1 - edge wear, A = per-part tint variation.
// Age: _Age greys and dries the albedo (old wood, faded cloth), _Verdigris grows green-blue corrosion in the cavities of
// bronze / rust on iron (_VerdigrisColor), and T_Weather_A (world-projected) adds stains and hairline cracks.
Shader "Aster/Lit"
{
    Properties
    {
        _Color ("Tint", Color) = (1,1,1,1)
        _MainTex ("Albedo", 2D) = "white" {}
        [Normal] _BumpMap ("Normal", 2D) = "bump" {}
        _BumpScale ("Normal Strength", Range(0, 2)) = 0.8
        _MaskTex ("Mask (R metallic, G smoothness)", 2D) = "white" {}
        _Metallic ("Metallic", Range(0, 1)) = 0
        _Smoothness ("Smoothness", Range(0, 1)) = 0.3
        _UseMask ("Use Mask Texture", Range(0, 1)) = 0
        _TintVar ("Per-part Tint Variation", Range(0, 0.5)) = 0.1
        _EdgeLight ("Worn Edge Lightening", Range(0, 1)) = 0.35
        _EdgeColor ("Worn Edge Colour", Color) = (1, 0.9, 0.7, 1)
        _AOStrength ("Vertex AO Strength", Range(0, 1)) = 0.9
        [HDR] _EmissionColor ("Emission", Color) = (0,0,0,1)
        _WeatherTex ("Weathering (R streaks, G blotches, B cracks, A grime)", 2D) = "black" {}
        _Age ("Age (grey, dry)", Range(0, 1)) = 0
        _AgeColor ("Aged Tint", Color) = (0.62, 0.6, 0.56, 1)
        _Verdigris ("Corrosion", Range(0, 1)) = 0
        _VerdigrisColor ("Corrosion Colour", Color) = (0.32, 0.55, 0.47, 1)
        _Stains ("Stains and Cracks", Range(0, 1)) = 0.4
        [HideInInspector] _Glow ("Highlight / Glow", Range(0, 4)) = 0
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "Queue" = "Geometry" }
        LOD 300

        CGPROGRAM
        #pragma surface surf Standard fullforwardshadows vertex:vert
        #pragma target 3.0
        #pragma multi_compile_instancing

        sampler2D _MainTex;
        sampler2D _BumpMap;
        sampler2D _MaskTex;
        sampler2D _WeatherTex;
        fixed4 _AgeColor, _VerdigrisColor;
        half _Age, _Verdigris, _Stains, _AsterAge;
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
        fixed4 _Color;
        fixed4 _EdgeColor;
        half4 _EmissionColor;
        half _BumpScale, _Metallic, _Smoothness, _UseMask, _TintVar, _EdgeLight, _AOStrength;

        UNITY_INSTANCING_BUFFER_START(Props)
            UNITY_DEFINE_INSTANCED_PROP(half, _Glow)
        UNITY_INSTANCING_BUFFER_END(Props)

        struct Input
        {
            float2 uv_MainTex;
            float4 color : COLOR;
            float3 worldPos;
            float3 wN;
        };

        void vert(inout appdata_full v, out Input o)
        {
            UNITY_INITIALIZE_OUTPUT(Input, o);
            o.wN = UnityObjectToWorldNormal(v.normal);
        }

        void surf(Input IN, inout SurfaceOutputStandard o)
        {
            fixed4 c = tex2D(_MainTex, IN.uv_MainTex) * _Color;
            half k = 1.0 + (IN.color.a - 0.5) * 2.0 * _TintVar;
            half3 albedo = c.rgb * k;
            half wear = saturate(1.0 - IN.color.g);
            albedo = lerp(albedo, albedo * _EdgeColor.rgb * 1.35 + 0.04, wear * _EdgeLight * 2.0);
            half ao = lerp(1.0, IN.color.r, _AOStrength);
            // age
            half ageG = lerp(1.0, _AsterAge, step(0.001, _AsterAge));
            float3 wn = normalize(IN.wN);
            float2 wuv = (abs(wn.y) > 0.6 ? IN.worldPos.xz : (abs(wn.x) > abs(wn.z) ? IN.worldPos.zy : IN.worldPos.xy)) * 0.9;
            half4 wt = tex2D(_WeatherTex, wuv);
            half lum = dot(albedo, half3(0.3, 0.59, 0.11));
            albedo = lerp(albedo, lum * _AgeColor.rgb * 1.25, _Age * ageG * (0.6 + 0.4 * wt.a));
            half cav = saturate((1.0 - ao) * 1.6 + wt.g * 0.6 - 0.25);
            half corr = saturate(cav * _Verdigris * ageG * (0.55 + 0.9 * wt.a));
            albedo = lerp(albedo, _VerdigrisColor.rgb * (0.8 + 0.4 * wt.g), corr);
            albedo *= 1.0 - (wt.b * 0.55 + wt.r * 0.25) * _Stains * ageG;
            // wood and metal age too: more verdigris on bronze, grey sun-bleached wood, deeper stains
            albedo = lerp(albedo, _VerdigrisColor.rgb * (0.8 + 0.4 * wt.g), saturate(cav * _Verdigris * _AsterRuin * 0.6 * (0.55 + 0.9 * wt.a)));
            albedo *= 1.0 - (wt.b * 0.4 + wt.r * 0.2) * _Stains * _AsterRuin;
            albedo = Ruined(albedo, ao, saturate(0.75 - wt.a) + wt.b * 0.4, 1.0, saturate(wn.y * 1.4 - 0.3), wt.a);
            o.Albedo = albedo * lerp(0.8, 1.0, ao);
            o.Normal = UnpackScaleNormal(tex2D(_BumpMap, IN.uv_MainTex), _BumpScale);
            fixed4 m = tex2D(_MaskTex, IN.uv_MainTex);
            o.Metallic = lerp(_Metallic, m.r, _UseMask);
            o.Smoothness = lerp(_Smoothness, m.g, _UseMask) * lerp(1.0, 1.15, wear) * (1.0 - corr * 0.7) * (1.0 - _Age * ageG * 0.3);
            o.Metallic *= 1.0 - corr * 0.85;
            o.Occlusion = ao;
            half glow = UNITY_ACCESS_INSTANCED_PROP(Props, _Glow);
            o.Emission = _EmissionColor.rgb * (1.0 + glow) + c.rgb * glow * 0.6;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
