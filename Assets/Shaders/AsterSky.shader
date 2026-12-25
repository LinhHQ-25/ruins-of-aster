// Ruins of Aster — sky (skybox material): the painted afternoon sky with drifting clouds and a soft sun, blended by
// Atmosphere into sunset / night / dawn. Night: T_NightSky_A (u = 0.5 + azimuth/360, azimuth clockwise from layout north;
// _NightRotation / _SkyMirror turn the Unity heading into that azimuth), twinkling stars and a moon disc at _MoonDir.
// _Tint grades the painted sky (warm at sunset, rose at dawn), _Horizon adds a glow band above the treeline.
Shader "Aster/Sky"
{
    Properties
    {
        _MainTex ("Sky (equirect)", 2D) = "white" {}
        _NightTex ("Night Sky (equirect)", 2D) = "black" {}
        _Exposure ("Exposure", Range(0, 3)) = 1
        _SunColor ("Sun Colour", Color) = (1, 0.92, 0.75, 1)
        _SunSize ("Sun Size", Range(0.001, 0.2)) = 0.035
        _SunGlow ("Sun Glow", Range(0, 2)) = 0.6
        _Rotation ("Rotation (deg)", Range(0, 360)) = 0
        _CloudDrift ("Cloud Drift (deg/s)", Range(0, 2)) = 0.25
        _Night ("Night", Range(0, 1)) = 0
        _Stars ("Stars", Range(0, 2)) = 1
        _Tint ("Day Sky Tint", Color) = (1, 1, 1, 1)
        _Horizon ("Horizon Glow", Color) = (0, 0, 0, 1)
        _MoonColor ("Moon Colour", Color) = (0.8, 0.86, 1, 1)
        _MoonDir ("Direction to the Moon", Vector) = (0.3, 0.6, -0.7, 0)
        _SunDirSky ("Direction to the Sun", Vector) = (0, 0, 0, 0)
        _NightRotation ("Night Sky Rotation (deg)", Float) = 0
        _SkyMirror ("Night Sky Sense (+1 / -1)", Float) = 1
        _Overcast ("Overcast (rain cloud)", Range(0, 1)) = 0
    }
    SubShader
    {
        Tags { "Queue" = "Background" "RenderType" = "Background" "PreviewType" = "Skybox" }
        Cull Off
        ZWrite Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #include "UnityCG.cginc"

            sampler2D _MainTex, _NightTex;
            half _Exposure, _SunSize, _SunGlow, _Rotation, _CloudDrift, _Night, _Stars, _NightRotation, _SkyMirror, _Overcast;
            fixed4 _SunColor, _Tint, _Horizon, _MoonColor;
            float4 _MoonDir, _SunDirSky;

            struct appdata { float4 vertex : POSITION; };
            struct v2f { float4 pos : SV_POSITION; float3 dir : TEXCOORD0; };

            v2f vert(appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.dir = v.vertex.xyz;
                return o;
            }

            float Hash(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
            float VNoise(float2 p)
            {
                float2 i = floor(p), f = frac(p);
                f = f * f * (3.0 - 2.0 * f);
                return lerp(lerp(Hash(i), Hash(i + float2(1, 0)), f.x), lerp(Hash(i + float2(0, 1)), Hash(i + float2(1, 1)), f.x), f.y);
            }
            float Fbm(float2 p)
            {
                float v = 0.0, a = 0.5;
                for (int k = 0; k < 5; k++) { v += a * VNoise(p); p = p * 2.03 + 17.1; a *= 0.5; }
                return v;
            }

            half4 frag(v2f i) : SV_Target
            {
                float3 d = normalize(i.dir);
                float el = asin(clamp(d.y, -1.0, 1.0));
                float head = atan2(d.x, d.z);

                // ---- day: painted sky, clouds drift above ~13 deg
                float a = head + radians(_Rotation);
                float2 uv = float2(0.5 + a / (2.0 * UNITY_PI), 0.5 + el / UNITY_PI);
                half3 still = tex2Dlod(_MainTex, float4(uv, 0, 0)).rgb;
                float2 uvc = float2(frac(uv.x + _Time.y * _CloudDrift / 360.0), uv.y);
                half3 moving = tex2Dlod(_MainTex, float4(uvc, 0, 0)).rgb;
                half k = smoothstep(0.21, 0.36, el);
                half3 day = lerp(still, moving, k) * _Exposure * _Tint.rgb;

                // ---- horizon band (sunset, dawn): strongest just above the trees, toward the sun
                float3 Ls = dot(_SunDirSky.xyz, _SunDirSky.xyz) > 0.01 ? normalize(_SunDirSky.xyz) : normalize(_WorldSpaceLightPos0.xyz);
                half toSun = saturate(dot(normalize(float3(d.x, 0, d.z) + 1e-4), normalize(float3(Ls.x, 0, Ls.z) + 1e-4)) * 0.5 + 0.5);
                half band = exp(-abs(el - 0.04) * 9.0) * (0.35 + 0.65 * toSun * toSun);
                day += _Horizon.rgb * band;

                // ---- night: star map turned to the site's north, twinkle on the bright stars
                float az = _SkyMirror * degrees(head) + _NightRotation;
                float2 nuv = float2(frac(0.5 + az / 360.0), 0.5 + el / UNITY_PI);
                half3 stars = tex2Dlod(_NightTex, float4(nuv, 0, 0)).rgb;
                half lumS = dot(stars, half3(0.3, 0.59, 0.11));
                float2 cell = floor(nuv * float2(2048.0, 1024.0));
                half tw = 0.75 + 0.25 * sin(_Time.y * (2.0 + Hash(cell) * 3.0) + Hash(cell + 7.1) * 6.28);
                half bright = saturate((lumS - 0.18) * 3.0);
                half3 night = stars * lerp(1.0, tw, bright) * lerp(0.6, 1.0, _Stars) + stars * bright * (_Stars - 1.0) * 0.6;
                night += _Horizon.rgb * band * 0.4;

                half3 col = lerp(day, night, _Night);

                // ---- moon: a pale disc with soft maria and a wide halo
                float3 M = normalize(_MoonDir.xyz + float3(0, 1e-4, 0));
                float sm = dot(d, M);
                if (sm > 0.0)
                {
                    float3 mr = normalize(cross(M, float3(0, 1, 0)) + 1e-4);
                    float3 mu = cross(mr, M);
                    float2 mp = float2(dot(d, mr), dot(d, mu)) / 0.022;
                    half disc = saturate((1.0 - length(mp)) * 18.0);
                    half maria = 0.82 + 0.18 * sin(mp.x * 5.0 + 1.3) * sin(mp.y * 4.0 - 0.6);
                    half halo = pow(saturate(sm), 180.0) * 0.6 + pow(saturate(sm), 18.0) * 0.12;
                    // behind rain cloud the disc is hidden and only a broad, dim glow comes through
                    half veil = _Overcast;
                    col += _MoonColor.rgb * (disc * maria * 1.5 * (1.0 - 0.9 * veil) + halo * (1.0 - 0.5 * veil)) * (0.25 + 0.75 * _Night);
                    col += _MoonColor.rgb * pow(saturate(sm), 6.0) * 0.07 * veil * _Night;
                }

                // ---- rain cloud (bản 8): a low, ragged, slowly moving deck that covers the stars; dark grey-blue at night,
                // faintly lit from behind where the moon is, grey by day; a few thin breaks
                if (_Overcast > 0.001)
                {
                    float2 cp = d.xz / max(d.y + 0.12, 0.08) * 0.55 + _Time.y * float2(0.012, 0.005);
                    float f = Fbm(cp) * 0.7 + Fbm(cp * 2.7 + 5.3) * 0.3;
                    half cover = saturate((f - 0.62 + 0.55 * _Overcast) * 3.2) * _Overcast;
                    cover = max(cover, smoothstep(0.35, -0.05, el) * _Overcast);                // thick toward the horizon
                    half lit = pow(saturate(dot(d, M) * 0.5 + 0.5), 6.0);
                    half3 nightCloud = half3(0.035, 0.042, 0.055) * (0.75 + 0.5 * f) + _MoonColor.rgb * lit * 0.06;
                    half3 dayCloud = half3(0.5, 0.53, 0.57) * (0.7 + 0.4 * f) * _Exposure;
                    col = lerp(col, lerp(dayCloud, nightCloud, _Night), cover);
                }

                // ---- sun: full disc in the blue breaks, dim behind thick cloud; the halo is always there
                float s = dot(d, Ls);
                half lum = dot(day, half3(0.3, 0.59, 0.11));
                half blueSky = saturate((day.b - day.r) * 6.0 - 0.4);
                half thin = saturate(max(blueSky, (lum - 0.35) * 2.5));
                half sdisc = smoothstep(1.0 - _SunSize * 0.05, 1.0 - _SunSize * 0.04, s) * lerp(0.15, 1.0, thin);
                half glow = (pow(saturate(s), 32.0) * _SunGlow + pow(saturate(s), 5.0) * _SunGlow * 0.22) * lerp(0.6, 1.0, thin);
                col += _SunColor.rgb * (sdisc * 1.6 + glow) * (1.0 - _Night);
                return half4(col, 1);
            }
            ENDCG
        }
    }
}
