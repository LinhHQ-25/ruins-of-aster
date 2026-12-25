// Ruins of Aster — moonlit script: the reflection of the pool lintel on the water and the constellation figures of the
// sky dome. Additive and pale; the reflection wavers with the water. Brighter at night (_AsterNight).
Shader "Aster/MoonGlyph"
{
    Properties
    {
        _MainTex ("Glyph Atlas (A)", 2D) = "white" {}
        [HDR] _Color ("Moonlight", Color) = (0.75, 0.86, 1.3, 1)
        _Waver ("Water Waver", Range(0, 0.01)) = 0.0035
        _Reveal ("Reveal", Range(0, 1)) = 1
    }
    SubShader
    {
        Tags { "Queue" = "Transparent+5" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Blend One One
        ZWrite Off
        Cull Off
        Offset -1, -1
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            sampler2D _MainTex;
            half4 _Color;
            half _Waver, _Reveal, _AsterNight;

            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float3 wp : TEXCOORD1; };

            v2f vert(appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = v.uv;
                o.wp = mul(unity_ObjectToWorld, v.vertex).xyz;
                return o;
            }

            half4 frag(v2f i) : SV_Target
            {
                float t = _Time.y;
                float2 w = float2(sin(t * 1.7 + i.wp.z * 6.0 + i.wp.x * 2.0), sin(t * 1.3 + i.wp.x * 5.0)) * _Waver;
                half a = tex2D(_MainTex, i.uv + w).a;
                half glint = 0.85 + 0.15 * sin(t * 2.3 + i.wp.x * 9.0 + i.wp.z * 4.0);
                half night = lerp(0.45, 1.0, saturate(_AsterNight));
                return half4(_Color.rgb * a * glint * night * _Reveal, 0);
            }
            ENDCG
        }
    }
    FallBack Off
}
