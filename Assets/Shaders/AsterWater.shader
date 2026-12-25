// Ruins of Aster — stylized water for basins, channels and falls.
// Vertex colour: R = position along the flow 0..1, G = foam, B = depth 0..1, A = edge alpha.
// UV: U across, V along the flow in metres.
// Per renderer (MaterialPropertyBlock): _Fill reveals water up to that fraction of the flow, _Drain dries it from the
// upstream end (a channel empties from where the water stopped coming), _Fade fades the whole surface.
// Globals: _AsterRain (0..1) draws drizzle rings on still water.
//
// Round 5: flowing water is textured in WORLD space along its own flow direction (taken from the mesh tangent frame, so
// it follows a turntable's rotor when it turns and respects _Reverse). Two pieces of water that flow the same way therefore
// show one continuous pattern across a joint (channel -> turntable -> channel), instead of each piece starting its own
// scroll at its own end.
Shader "Aster/Water"
{
    Properties
    {
        _Shallow ("Shallow Colour", Color) = (0.31, 0.76, 0.71, 1)
        _Deep ("Deep Colour", Color) = (0.07, 0.42, 0.44, 1)
        _FoamColor ("Foam Colour", Color) = (0.92, 0.97, 0.94, 1)
        [Normal] _NormalA ("Ripples", 2D) = "bump" {}
        [Normal] _NormalB ("Flow Ripples", 2D) = "bump" {}
        _FoamTex ("Foam (A)", 2D) = "white" {}
        _RippleScale ("Ripple Tiling", Float) = 0.6
        _FlowSpeed ("Flow Speed (m/s)", Float) = 0.6
        _NormalStrength ("Normal Strength", Range(0, 2)) = 0.6
        _Smoothness ("Smoothness", Range(0, 1)) = 0.93
        _AlphaShallow ("Alpha Shallow", Range(0, 1)) = 0.55
        _AlphaDeep ("Alpha Deep", Range(0, 1)) = 0.9
        _FoamAmount ("Foam Amount", Range(0, 2)) = 1
        _Fill ("Fill (0..1 along flow)", Range(0, 1.05)) = 1.05
        _Drain ("Drain (0..1 along flow)", Range(0, 1.05)) = 0
        _FrontSoft ("Fill Front Softness", Range(0.001, 0.3)) = 0.1
        _Fade ("Global Fade", Range(0, 1)) = 1
        [HideInInspector] _Reverse ("Reverse Flow (0/1)", Range(0, 1)) = 0
    }
    SubShader
    {
        Tags { "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        LOD 300
        Cull Off
        ZWrite Off

        CGPROGRAM
        #pragma surface surf Standard alpha:fade vertex:vert
        #pragma target 3.5
        #pragma multi_compile_instancing

        sampler2D _NormalA, _NormalB, _FoamTex;
        float4 _Shallow, _Deep, _FoamColor;
        float _RippleScale, _FlowSpeed, _NormalStrength, _Smoothness, _AlphaShallow, _AlphaDeep, _FoamAmount, _FrontSoft;
        float _AsterRain;

        UNITY_INSTANCING_BUFFER_START(Props)
            UNITY_DEFINE_INSTANCED_PROP(float, _Fill)
            UNITY_DEFINE_INSTANCED_PROP(float, _Drain)
            UNITY_DEFINE_INSTANCED_PROP(float, _Fade)
            UNITY_DEFINE_INSTANCED_PROP(float, _Reverse)
        UNITY_INSTANCING_BUFFER_END(Props)

        struct Input
        {
            float2 uv_NormalA;
            float4 color : COLOR;
            float3 worldPos;
            float2 flowW;          // world metres: x across the flow, y downstream (flowing water only)
        };

        float2 Hash2(float2 p)
        {
            p = float2(dot(p, float2(127.1, 311.7)), dot(p, float2(269.5, 183.3)));
            return frac(sin(p) * 43758.5453);
        }

        float Hash1(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }

        // smooth value noise: soft strands on falling water, drifting sheen and flow lines on running water
        float VNoise(float2 p)
        {
            float2 i = floor(p);
            float2 f = frac(p);
            f = f * f * (3.0 - 2.0 * f);
            float a = Hash1(i), b = Hash1(i + float2(1, 0)), c = Hash1(i + float2(0, 1)), d = Hash1(i + float2(1, 1));
            return lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y);
        }

        // drizzle rings: one expanding ring per jittered cell, two offset grids; returns a tangent-space slope
        float2 RainRings(float2 p, float t)
        {
            float2 acc = float2(0, 0);
            for (int k = 0; k < 2; k++)
            {
                float2 q = p * (k == 0 ? 1.0 : 1.37) + k * 17.31;
                float2 cell = floor(q);
                float2 h = Hash2(cell);
                float2 c = cell + 0.25 + 0.5 * h;
                float ph = frac(t * (0.55 + 0.35 * h.y) + h.x * 7.3);
                float2 dv = q - c;
                float d = length(dv);
                float x = (d - ph * 0.4) * 26.0;
                float ring = sin(clamp(x, -3.1416, 3.1416)) * (1.0 - ph) * (1.0 - ph) * step(abs(x), 3.1416);
                acc += dv / max(d, 0.001) * ring;
            }
            return acc * 0.5;
        }

        void vert(inout appdata_full v, out Input o)
        {
            UNITY_INITIALIZE_OUTPUT(Input, o);
            UNITY_SETUP_INSTANCE_ID(v);
            float3 wp = mul(unity_ObjectToWorld, v.vertex).xyz;
            float flowing = saturate(_FlowSpeed * 2.0);
            float isFall = saturate((_FlowSpeed - 1.2) * 2.0);
            float rev = UNITY_ACCESS_INSTANCED_PROP(Props, _Reverse);

            // downstream direction in world space = the +V tangent-frame axis (bitangent), flipped when the flow runs reversed
            float3 wN = UnityObjectToWorldNormal(v.normal);
            float3 wT = UnityObjectToWorldDir(v.tangent.xyz);
            float3 wB = cross(wN, wT) * v.tangent.w * unity_WorldTransformParams.w;
            float2 d = wB.xz;
            d = d / max(length(d), 1e-4) * (1.0 - 2.0 * rev);
            o.flowW = float2(dot(wp.xz, float2(d.y, -d.x)), dot(wp.xz, d));

            // gentle swell on open water; on running water small soft waves travelling downstream; a falling sheet bends
            // and breathes a little along its normal so it never looks like a pane of glass
            float along = o.flowW.y;
            float sw = sin(_Time.y * 1.1 + wp.x * 0.9 + wp.z * 0.7) * 0.006 + sin(_Time.y * 0.6 - wp.x * 0.45 + wp.z * 1.2) * 0.004;
            float tr = (sin(along * 4.2 - _Time.y * _FlowSpeed * 4.2) * 0.6 + sin(along * 7.1 - _Time.y * _FlowSpeed * 6.3 + o.flowW.x * 3.0) * 0.4) * 0.004;
            float h = lerp(sw, tr, flowing) * (1.0 - isFall);
            v.vertex.xyz += mul((float3x3)unity_WorldToObject, float3(0, h * v.color.a, 0));
            float fa = v.texcoord.y;
            float bend = (sin(fa * 2.3 - _Time.y * 3.1 + v.texcoord.x * 1.7) * 0.6 + sin(fa * 5.1 - _Time.y * 4.7) * 0.4) * 0.018;
            v.vertex.xyz += v.normal * bend * isFall * v.color.a;
        }

        void surf(Input IN, inout SurfaceOutputStandard o)
        {
            float fill = UNITY_ACCESS_INSTANCED_PROP(Props, _Fill);
            float drain = UNITY_ACCESS_INSTANCED_PROP(Props, _Drain);
            float fade = UNITY_ACCESS_INSTANCED_PROP(Props, _Fade);
            float rev = UNITY_ACCESS_INSTANCED_PROP(Props, _Reverse);
            float along = lerp(IN.color.r, 1.0 - IN.color.r, rev);
            float reveal = smoothstep(0.0, 1.0, saturate((fill - along) / (_FrontSoft * 1.5))) * saturate((along - drain) / _FrontSoft + step(drain, 0.0001));
            float dir = 1.0 - 2.0 * rev;
            float flowing = saturate(_FlowSpeed * 2.0);
            float isFall = saturate((_FlowSpeed - 1.2) * 2.0);
            float run = flowing * (1.0 - isFall);                     // running (not falling) water
            float t = _Time.y;

            // flow coordinates: world-anchored for running water (continuous across joints), mesh UV for falls
            float2 fc = lerp(float2(IN.uv_NormalA.x * 0.5, IN.uv_NormalA.y * dir), IN.flowW, run);

            // still water: two drifting ripple layers (+ drizzle rings)
            float2 pondUV = IN.worldPos.xz * _RippleScale;
            float3 n1 = UnpackNormal(tex2D(_NormalA, pondUV + t * float2(0.021, 0.013)));
            float3 n2 = UnpackNormal(tex2D(_NormalA, pondUV * 1.37 - t * float2(0.017, 0.024)));
            // running water: three flow layers at different scales and speeds, distorted by the still ripples and a slow
            // sideways meander, so the pattern swirls instead of sliding like a belt
            float2 baseUV = fc * _RippleScale + n1.xy * 0.06;
            baseUV.x += sin(fc.y * 1.9 - t * 0.8) * 0.06 + sin(fc.y * 0.7 + t * 0.45) * 0.04;
            float sp = _FlowSpeed * _RippleScale;
            float2 flowA = baseUV + float2(0, -t * sp);
            float2 flowB = baseUV * 1.63 + float2(0.37, -t * sp * 0.62 * 1.63);
            float2 flowC = baseUV * 0.71 + float2(0.53, -t * sp * 0.8 * 0.71) + n2.xy * 0.05;
            float3 nc = UnpackNormal(tex2D(_NormalB, flowC));
            float3 nf = UnpackNormal(tex2D(_NormalB, flowA)) + UnpackNormal(tex2D(_NormalB, flowB)) * 0.7 + nc * 0.35;
            // flow lines: long soft ridges along the current that catch the light as they slide downstream
            float fl1 = VNoise(float2(fc.x * 9.0, fc.y * 1.2 - t * _FlowSpeed * 1.1));
            float fl2 = VNoise(float2(fc.x * 17.0 + 3.7, fc.y * 2.1 - t * _FlowSpeed * 1.45));
            nf.x += ((fl1 - 0.5) * 0.5 + (fl2 - 0.5) * 0.3) * run;
            float3 n = lerp(n1 + n2, nf * lerp(1.0, 0.8, 1.0 - isFall), flowing);
            n.xy += RainRings(IN.worldPos.xz * 1.7, t) * _AsterRain * (1.0 - flowing) * 0.9;
            n.xy *= _NormalStrength;
            o.Normal = normalize(n);

            float depth = IN.color.b;
            float3 col = lerp(_Shallow.rgb, _Deep.rgb, depth);
            // foam: vertex foam, foam on the advancing front and on the drying edge (soft: biased lookups, no cell lines)
            float ft = tex2Dbias(_FoamTex, float4(flowA * 1.7 + n.xy * 0.05, 0, 1.5)).a;
            float lip = (1.0 - smoothstep(0.0, 0.12, along)) + smoothstep(0.82, 1.0, along);
            float front = saturate(1.0 - abs(fill - along) / (_FrontSoft * 3.0)) * step(along, fill + 0.01) * step(fill, 1.0);
            float dryEdge = saturate(1.0 - abs(along - drain) / (_FrontSoft * 2.0)) * step(0.0001, drain);
            // running water: a soft drifting sheen and thin bank foam where the water runs along the walls (edge alpha < 1)
            float sheen = VNoise(float2(fc.x * 3.0, fc.y * 0.8 - t * _FlowSpeed)) * 0.6
                        + VNoise(float2(fc.x * 6.0 + 3.1, fc.y * 1.9 - t * _FlowSpeed * 1.35)) * 0.4;
            float bank = saturate(1.0 - (IN.color.a - 0.55) / 0.3) * run;
            float foam = saturate((IN.color.g * 1.4 + front * 0.8 + dryEdge * 0.5 + bank * 0.35 * sheen) * _FoamAmount * (0.45 + ft));
            // falling water (bản 9b): white water, not a glass pane. Broad bands of aerated white run down the sheet with
            // fine threads between them sliding at different speeds; between the bands the water stays a little see-through
            // and greenish; it is glassier just over the lip, whitens and thickens as it falls and takes in air, the lower
            // part tears into separate ropes and drops, and it churns white where it lands.
            float2 fu = IN.uv_NormalA;
            float fs = t * _FlowSpeed;
            fu.x += (VNoise(float2(fu.y * 0.9 - fs * 0.55, fu.x * 2.0 + t * 0.35)) - 0.5) * 0.1 * saturate(along * 2.0);
            float sA = VNoise(float2(fu.x * 22.0, fu.y * 0.8 - fs * 1.5));
            float sB = VNoise(float2(fu.x * 47.0 + 5.3, fu.y * 1.5 - fs * 2.1));
            float sC = VNoise(float2(fu.x * 7.0 + 11.7, fu.y * 0.3 - fs * 0.9));
            float sD = VNoise(float2(fu.x * 95.0 + 2.1, fu.y * 2.8 - fs * 2.9));
            float sE = VNoise(float2(fu.x * 3.2 + 7.7, fu.y * 0.6 - fs * 1.2));                 // broad curtain bands
            float strands = sA * 0.32 + sB * 0.24 + sC * 0.2 + sD * 0.12 + sE * 0.12;
            float streak = smoothstep(0.34, 0.66, strands);
            float bands = smoothstep(0.35, 0.75, sE * 0.6 + sC * 0.4);
            float aer = pow(saturate(along * 1.1), 0.7);
            float lipTop = 1.0 - smoothstep(0.0, 0.16, along);
            float landing = smoothstep(0.7, 1.0, along);
            float fallFoam = saturate(streak * (0.5 + 0.5 * aer) + bands * (0.25 + 0.45 * aer) + aer * 0.22 + landing * 0.8 - lipTop * 0.35);
            // between the white bands the body is clear greenish water, not teal
            float3 clearCol = lerp(_Shallow.rgb, float3(0.7, 0.8, 0.79), 0.55);
            col = lerp(col, clearCol, isFall);
            foam = lerp(foam, max(foam * 0.5, fallFoam), isFall);
            // glints run along the threads
            o.Normal = normalize(o.Normal + float3((sB - sA) * 0.9, (sD - 0.5) * 0.3, 0) * isFall);
            col *= lerp(1.0, 0.92 + sheen * 0.16, run);
            o.Albedo = lerp(col, _FoamColor.rgb, foam);
            o.Metallic = 0;
            o.Smoothness = lerp(_Smoothness, lerp(0.4, 0.55, isFall), foam);
            // white water scatters light: it keeps a little of its own brightness in shade (falls only)
            o.Emission = _FoamColor.rgb * foam * 0.12 * isFall;
            // grazing angles reflect more and look more opaque (horizontal surfaces only)
            float3 V = normalize(_WorldSpaceCameraPos - IN.worldPos);
            float fres = pow(1.0 - saturate(abs(V.y)), 4.0) * (1.0 - isFall);
            float alpha = lerp(_AlphaShallow, _AlphaDeep, depth) + foam * 0.5 + fres * 0.3;
            // falls: clear body + white threads, feathered ragged sides, breaking up into threads and drops low down,
            // softened where the jet goes into the water below
            float side = saturate((IN.color.a - 0.12) / 0.88);
            float ragged = saturate(side * 1.8 - (1.0 - strands) * 0.75);
            float brk = VNoise(float2(fu.x * 14.0 + 1.3, fu.y * 5.0 - fs * 3.2)) * 0.65 + sD * 0.35;
            float breakup = lerp(1.0, smoothstep(0.3, 0.6, brk), smoothstep(0.5, 0.95, along) * 0.75);
            float fallA = (0.2 + aer * 0.22 + streak * 0.5 + bands * 0.3 + landing * 0.35 + lipTop * 0.12) * ragged * breakup
                        * (1.0 - smoothstep(0.95, 1.0, along) * 0.5);
            alpha = lerp(alpha, fallA, isFall);
            o.Alpha = saturate(alpha) * lerp(IN.color.a, 1.0, isFall) * reveal * fade;
        }
        ENDCG
    }
    FallBack "Legacy Shaders/Transparent/Diffuse"
}
