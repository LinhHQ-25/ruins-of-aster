// Ruins of Aster — weathered stone (sandstone blocks, paving, rock). Built-in RP surface shader.
// Vertex colour: R = baked AO, G = 1 - edge wear, B = unused, A = per-block tint variation.
// Global _AsterWet (0..1, set by Atmosphere while it drizzles) darkens and glosses the stone; _AsterDryA/B/C are the
// roofed interiors (world xz min.xy / max.zw) where the floor stays dry.
// Age: T_Weather_A is projected in world space (walls: along the wall and up; floors: from above) so weathering runs on
// across block seams — rain streaks washed down the faces, lichen blotches, hairline cracks and settled grime; a touch
// of desaturation. _AsterAge (global, 1 = ruined, 0.75 once the site lives again) scales it.
Shader "Aster/Stone"
{
    Properties
    {
        _Color ("Tint", Color) = (1,1,1,1)
        _MainTex ("Albedo (UV in metres, set tiling = 1/tile size)", 2D) = "white" {}
        [Normal] _BumpMap ("Normal", 2D) = "bump" {}
        _BumpScale ("Normal Strength", Range(0, 2)) = 0.9
        _Smoothness ("Smoothness", Range(0, 1)) = 0.16
        _TintVar ("Per-block Tint Variation", Range(0, 0.5)) = 0.16
        _WarmCool ("Per-block Hue Shift", Range(0, 0.2)) = 0.05
        _EdgeLight ("Worn Edge Lightening", Range(0, 1)) = 0.45
        _AOStrength ("Vertex AO Strength", Range(0, 1)) = 0.9
        _MossTex ("Moss Albedo (alpha = height)", 2D) = "white" {}
        _MossColor ("Moss Tint", Color) = (0.55, 0.62, 0.33, 1)
        _MossAmount ("Moss Amount", Range(0, 1)) = 0.4
        _MossScale ("Moss Tiling (1/m)", Float) = 0.7
        _NoiseTex ("Noise (R low, G high)", 2D) = "grey" {}
        _GrimeColor ("Grime Colour", Color) = (0.36, 0.33, 0.27, 1)
        _Grime ("Grime in Occlusion", Range(0, 1)) = 0.35
        _WeatherTex ("Weathering (R streaks, G lichen, B cracks, A grime)", 2D) = "black" {}
        _Weather ("Weathering Amount", Range(0, 1)) = 0.6
        _WeatherScale ("Weathering Tiling (1/m)", Float) = 0.33
        _StreakColor ("Rain Streak Colour", Color) = (0.42, 0.40, 0.36, 1)
        _LichenColor ("Lichen Colour", Color) = (0.78, 0.74, 0.52, 1)
        _Desaturate ("Age Desaturation", Range(0, 1)) = 0.14
        [HideInInspector] _Glow ("Highlight", Range(0, 1)) = 0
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
        sampler2D _MossTex;
        sampler2D _NoiseTex;
        sampler2D _WeatherTex;
        fixed4 _Color;
        fixed4 _StreakColor, _LichenColor;
        half _Weather, _WeatherScale, _Desaturate;
        half _AsterAge;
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
        fixed4 _MossColor;
        fixed4 _GrimeColor;
        half _BumpScale, _Smoothness, _TintVar, _WarmCool, _EdgeLight, _AOStrength, _MossAmount, _MossScale, _Grime;
        half _AsterWet;
        float4 _AsterDryA, _AsterDryB, _AsterDryC;

        UNITY_INSTANCING_BUFFER_START(Props)
            UNITY_DEFINE_INSTANCED_PROP(half, _Glow)
        UNITY_INSTANCING_BUFFER_END(Props)

        half InBox(float4 b, float2 p)
        {
            float2 a = step(b.xy, p) * step(p, b.zw);
            return a.x * a.y;
        }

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
            float2 uv = IN.uv_MainTex;
            fixed4 c = tex2D(_MainTex, uv) * _Color;
            half var = IN.color.a;
            // per-element value + slight warm/cool shift
            half k = 1.0 + (var - 0.5) * 2.0 * _TintVar;
            half3 hue = lerp(half3(1.0 - _WarmCool, 1.0, 1.0 + _WarmCool), half3(1.0 + _WarmCool, 1.0, 1.0 - _WarmCool), var);
            half3 albedo = c.rgb * k * hue;
            // large scale weathering from world noise
            half n1 = tex2D(_NoiseTex, IN.worldPos.xz * 0.045 + IN.worldPos.y * 0.03).r;
            half n2 = tex2D(_NoiseTex, (IN.worldPos.xz + IN.worldPos.yy) * 0.31).g;
            albedo *= lerp(0.9, 1.08, n1);
            // worn convex edges are lighter
            half wear = saturate(1.0 - IN.color.g);
            albedo = lerp(albedo, albedo * 1.25 + 0.05, wear * _EdgeLight * 2.0);
            // grime gathers where occluded
            half ao = lerp(1.0, IN.color.r, _AOStrength);
            albedo = lerp(albedo, albedo * _GrimeColor.rgb * 1.6, (1.0 - ao) * _Grime);
            // moss on upward faces and in damp occluded areas
            half up = saturate((normalize(IN.wN).y - 0.45) * 2.2);
            fixed4 moss = tex2D(_MossTex, IN.worldPos.xz * _MossScale);
            half mask = saturate(up * (n1 * 1.4 - 0.25) + (1.0 - ao) * 0.35 * n2);
            mask = saturate((mask * _MossAmount * (2.0 + 1.4 * _AsterRuin) + moss.a * 0.5 - 0.5) * 3.0);   // more moss while abandoned
            albedo = lerp(albedo, moss.rgb * _MossColor.rgb, mask);
            // age: world-projected weathering
            half age = _Weather * lerp(1.0, _AsterAge, step(0.001, _AsterAge)) * (1.0 + 0.9 * _AsterRuin);
            float3 wn = normalize(IN.wN);
            half wall = 1.0 - saturate(abs(wn.y) * 1.6 - 0.4);
            float2 along = abs(wn.x) > abs(wn.z) ? IN.worldPos.zy : IN.worldPos.xy;
            float2 wuv = lerp(IN.worldPos.xz, along, wall) * _WeatherScale;
            half4 wt = tex2D(_WeatherTex, wuv);
            half4 wt2 = tex2D(_WeatherTex, wuv * 2.7 + 0.37);
            // streaks: walls only (the texture smears downward in world space), broken up by the large noise
            half streak = wt.r * wall * (0.55 + 0.45 * n1);
            albedo = lerp(albedo, albedo * _StreakColor.rgb * 1.9, saturate(saturate(streak * 1.1) * age * 0.75));
            // lichen: pale crusts, more on the weather side, never on the walked floor
            half lichen = saturate((wt.g * 1.3 - 0.35) * (0.4 + 0.6 * wall + up * 0.3)) * (1.0 - mask);
            albedo = lerp(albedo, _LichenColor.rgb * (0.85 + 0.3 * wt2.a), saturate(lichen * age * 0.55));
            // hairline cracks and grime in the occluded, lower parts
            half crack = max(wt.b, wt2.b * 0.6);
            albedo *= 1.0 - saturate(crack * age * 0.45);
            albedo *= lerp(1.0, 0.78 + 0.22 * wt.a, saturate(age * (0.5 + (1.0 - ao) * 0.5)));
            half lum = dot(albedo, half3(0.3, 0.59, 0.11));
            albedo = lerp(albedo, lum.xxx, saturate(_Desaturate * age));
            // drizzle: wet stone is darker and glossier, most on upward faces and in the damp occluded spots
            half dry = saturate(InBox(_AsterDryA, IN.worldPos.xz) + InBox(_AsterDryB, IN.worldPos.xz) + InBox(_AsterDryC, IN.worldPos.xz));
            half upw = saturate(normalize(IN.wN).y);
            half wet = saturate(_AsterWet * (1.0 - dry) * (0.3 + 0.7 * upw) * (0.65 + 0.35 * n2 + (1.0 - ao) * 0.3));
            albedo *= lerp(1.0, 0.74, wet);
            albedo = Ruined(albedo, ao, saturate(0.75 - wt.a) + crack * 0.5, 1.0, up * (1.0 - mask), n1);
            o.Albedo = albedo * lerp(0.82, 1.0, ao);
            fixed3 nrm = UnpackScaleNormal(tex2D(_BumpMap, uv), _BumpScale);
            nrm.xy += (wt.b * 2.0 - wt2.b) * age * 0.18;
            o.Normal = normalize(lerp(nrm, fixed3(0, 0, 1), mask * 0.5 + wet * upw * 0.35));
            o.Metallic = 0;
            o.Smoothness = lerp(_Smoothness * (1.0 - mask * 0.5) * (0.7 + 0.6 * n2), 0.6, wet * upw);
            o.Occlusion = ao;
            o.Emission = albedo * UNITY_ACCESS_INSTANCED_PROP(Props, _Glow) * 0.5;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
