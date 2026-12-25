// Ruins of Aster — the moonbeam from the observatory mirror down to the sacred pool (bản 8). It replaces two crossed
// glowing quads (a flat "plank" of light with a ruled top edge) with lit air, traced the same way as the torch shaft:
// for every pixel the view ray is met against the beam's axis and the light is the glow of the misty air around it —
// densest in the core, dying away smoothly to nothing at the edge (no outline), stronger where the eye looks along the
// beam. Along its length it gathers in below the mirror, keeps its strength through the middle and thins out before
// the water. Inside it: faint streaks running along the beam (the light broken by the mirror's rim and the cloud edge),
// slow drifting mist, and the drizzle — falling drops catch the light as short bright flecks. The overall strength is
// driven from C# (weather, clouds passing in front of the moon). The mesh (a cone, back faces only, so it also works
// with the eye inside it) only marks the pixels to shade. In Resources so it ships.
Shader "Aster/MoonShaft"
{
    Properties
    {
        _Color ("Colour", Color) = (0.62, 0.72, 0.9, 1)
        _Intensity ("Intensity", Range(0, 2)) = 0.2
        _AxisO ("Axis origin (world)", Vector) = (0, 0, 0, 0)
        _AxisD ("Axis direction (world)", Vector) = (0, -1, 0, 0)
        _Shape ("Length, radius at source, radius at end", Vector) = (10, 0.4, 1.0, 0)
        _Rain ("Drizzle in the beam", Range(0, 1)) = 0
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
            half _Intensity, _Rain;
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
                float s = max((b * e - d_) / den, 0.0);
                float3 P = C + V * s;
                float t = clamp(dot(P - O, A), 0.0, L);
                float3 Q = O + A * t;
                float3 off = P - Q;
                float dist = length(off);
                float u = t / L;
                float R = lerp(r0, r1, u);
                float k = dist / max(R, 1e-3);
                // soft core: gaussian with a wider, faint halo — no edge anywhere
                float across = exp(-k * k * 2.2) + 0.18 * exp(-k * k * 0.55);
                // more lit air when looking along the beam
                float along = 0.3 + 0.7 * pow(abs(b), 2.5);
                // gathers in under the mirror, holds through the middle, thins out before it reaches the water
                float profile = smoothstep(0.0, 0.12, u) * (1.0 - 0.35 * u) * (1.0 - smoothstep(0.82, 1.0, u));
                // streaks along the beam: low-frequency noise of the position across the axis, constant along it
                float3 side = normalize(cross(A, abs(A.y) < 0.95 ? float3(0, 1, 0) : float3(1, 0, 0)));
                float3 up2 = cross(A, side);
                float2 xy = float2(dot(off, side), dot(off, up2)) / max(R, 1e-3);
                float streak = 0.72 + 0.28 * N3(float3(xy * 2.3, t * 0.08 + _Time.y * 0.02));
                // slow mist
                float mist = 0.75 + 0.25 * N3(P * 0.9 + float3(_Time.y * 0.07, -_Time.y * 0.03, _Time.y * 0.05));
                // drizzle: thin vertical flecks falling through the light (stretched noise moving down)
                float drops = smoothstep(0.86, 0.98, N3(P * float3(9.0, 0.55, 9.0) + float3(0, _Time.y * 5.5, 0))) * _Rain * 1.4;
                float dens = across * along * profile * (streak * mist + drops * exp(-k * k * 1.2));
                // the eye inside the beam: keep it from washing over the whole screen
                dens *= saturate(s / 0.6);
                fixed4 c = _Color * (dens * _Intensity);
                UNITY_APPLY_FOG_COLOR(i.fogCoord, c, fixed4(0, 0, 0, 0));
                return c;
            }
            ENDCG
        }
    }
    FallBack Off
}
