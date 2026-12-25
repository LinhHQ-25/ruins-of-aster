// Ruins of Aster — the torch's shaft of light at night (bản 8). Not a glowing cone: for every pixel the view ray is
// traced against the beam's axis and the light is the glow of the air around that axis — densest along the middle,
// falling away smoothly to nothing at the edge (no silhouette), stronger where the eye looks along the beam (more air in
// the light), fading with distance from the lens, with slow drifting motes of dust and mist in it. The mesh (a cone,
// back faces only, so it works with the eye inside it) only marks the pixels to shade. In Resources so it ships.
Shader "Aster/TorchShaft"
{
    Properties
    {
        _Color ("Colour", Color) = (1, 0.93, 0.8, 1)
        _Intensity ("Intensity", Range(0, 2)) = 0.1
        _AxisO ("Axis origin (world)", Vector) = (0, 0, 0, 0)
        _AxisD ("Axis direction (world)", Vector) = (0, 0, 1, 0)
        _Shape ("Length, radius at lens, radius at end", Vector) = (8, 0.03, 2, 0)
    }
    SubShader
    {
        Tags { "Queue" = "Transparent+10" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Blend One One
        ZWrite Off
        Cull Front
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #pragma multi_compile_fog
            #include "UnityCG.cginc"

            fixed4 _Color;
            half _Intensity;
            float4 _AxisO, _AxisD, _Shape;

            struct appdata { float4 vertex : POSITION; };
            struct v2f { float4 pos : SV_POSITION; float3 wp : TEXCOORD0; UNITY_FOG_COORDS(1) };

            v2f vert(appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.wp = mul(unity_ObjectToWorld, v.vertex).xyz;
                UNITY_TRANSFER_FOG(o, o.pos);
                return o;
            }

            float H3(float3 p) { p = frac(p * 0.3183099 + 0.1); p *= 17.0; return frac(p.x * p.y * p.z * (p.x + p.y + p.z)); }
            float N3(float3 x)
            {
                float3 i = floor(x), f = frac(x);
                f = f * f * (3.0 - 2.0 * f);
                return lerp(lerp(lerp(H3(i), H3(i + float3(1, 0, 0)), f.x), lerp(H3(i + float3(0, 1, 0)), H3(i + float3(1, 1, 0)), f.x), f.y),
                            lerp(lerp(H3(i + float3(0, 0, 1)), H3(i + float3(1, 0, 1)), f.x), lerp(H3(i + float3(0, 1, 1)), H3(i + float3(1, 1, 1)), f.x), f.y), f.z);
            }

            fixed4 frag(v2f i) : SV_Target
            {
                float3 C = _WorldSpaceCameraPos;
                float3 V = normalize(i.wp - C);
                float3 O = _AxisO.xyz;
                float3 A = normalize(_AxisD.xyz);
                float L = _Shape.x, r0 = _Shape.y, r1 = _Shape.z;
                // closest approach between the view ray (C + s V) and the beam axis (O + t A)
                float3 w = C - O;
                float b = dot(V, A);
                float d_ = dot(V, w), e = dot(A, w);
                float den = max(1.0 - b * b, 1e-4);
                float s = (b * e - d_) / den;
                float t = (e - b * d_) / den;
                s = max(s, 0.0);
                t = clamp(t, 0.0, L);
                // the axis point is re-taken for the clamped ray point, so a ray passing beside the end stays soft
                float3 P = C + V * s;
                t = clamp(dot(P - O, A), 0.0, L);
                float3 Q = O + A * t;
                float dist = length(P - Q);
                float R = lerp(r0, r1, t / L);
                float k = dist / max(R, 1e-3);
                // gaussian across the beam, no hard edge
                float across = exp(-k * k * 2.6);
                // more air in the light when looking along the beam (path length through it ~ 1/sin)
                float along = 0.35 + 0.65 * pow(abs(b), 3.0);
                // bright off the lens, gently fading with distance, gone by the end
                float u = t / L;
                float fade = (1.0 - u) * (1.0 - u) * saturate(t / 0.25) / (1.0 + t * 0.35);
                // motes and slow drifting mist
                float3 mp = Q + (P - Q) * 0.5;
                float mist = 0.7 + 0.3 * N3(mp * 1.7 + float3(0, _Time.y * 0.12, _Time.y * 0.05));
                float motes = smoothstep(0.82, 0.97, N3(mp * 14.0 + float3(_Time.y * 0.08, -_Time.y * 0.05, 0))) * 0.6;
                float dens = across * along * fade * (mist + motes);
                // the eye right in the beam near the torch: keep it from washing over the whole screen
                dens *= saturate(s / 0.35);
                fixed4 c = _Color * (dens * _Intensity);
                UNITY_APPLY_FOG_COLOR(i.fogCoord, c, fixed4(0, 0, 0, 0));
                return c;
            }
            ENDCG
        }
    }
    FallBack Off
}
