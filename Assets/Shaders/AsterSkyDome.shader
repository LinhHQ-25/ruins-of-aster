// Ruins of Aster — the star dome of AR-3 / the desk planetarium: T_NightSky_A on the inside of a sphere around the viewer
// (local +Z = layout north, azimuth clockwise, the same layout as the world sky), stars slightly boosted and twinkling.
Shader "Aster/SkyDome"
{
    Properties
    {
        _MainTex ("Night Sky (equirect)", 2D) = "black" {}
        _Boost ("Star Brightness", Range(0, 4)) = 1.6
        _Horizon ("Horizon Haze", Color) = (0.05, 0.07, 0.1, 1)
    }
    SubShader
    {
        Tags { "Queue" = "Geometry-50" "RenderType" = "Opaque" }
        Cull Front
        ZWrite Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #include "UnityCG.cginc"

            sampler2D _MainTex;
            half _Boost;
            fixed4 _Horizon;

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

            half4 frag(v2f i) : SV_Target
            {
                float3 d = normalize(i.dir);
                float el = asin(clamp(d.y, -1.0, 1.0));
                float az = degrees(atan2(d.x, d.z));
                float2 uv = float2(frac(0.5 + az / 360.0), 0.5 + el / UNITY_PI);
                half3 c = tex2Dlod(_MainTex, float4(uv, 0, 0)).rgb;
                half lum = dot(c, half3(0.3, 0.59, 0.11));
                float2 cell = floor(uv * float2(2048.0, 1024.0));
                half tw = 0.7 + 0.3 * sin(_Time.y * (2.0 + Hash(cell) * 3.0) + Hash(cell + 3.7) * 6.28);
                half bright = saturate((lum - 0.15) * 3.0);
                c *= lerp(1.0, tw, bright) * lerp(1.0, _Boost, bright);
                c = lerp(_Horizon.rgb, c, smoothstep(-0.05, 0.08, el));
                return half4(c, 1);
            }
            ENDCG
        }
    }
    FallBack Off
}
