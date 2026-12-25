// Ruins of Aster — fluorescent ink: the Aster UV lines and Mai's paint marks. Invisible in ordinary light; glows only inside
// the cone of the violet torch (globals from Torch: _AsterUvPos, _AsterUvDir, _AsterUvParams = cos outer, cos inner,
// range m, intensity). _UseAlpha = 1 reads a white-on-alpha atlas (glyphs), 0 a coloured RGBA picture (paint).
Shader "Aster/Ink"
{
    Properties
    {
        _MainTex ("Ink (RGBA)", 2D) = "white" {}
        [HDR] _Color ("Fluorescence", Color) = (1.4, 1.1, 2.6, 1)
        _UseAlpha ("Atlas Alpha Only", Range(0, 1)) = 1
        _Reveal ("Reveal", Range(0, 1)) = 1
    }
    SubShader
    {
        Tags { "Queue" = "Transparent-20" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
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
            float4 _MainTex_ST;
            half4 _Color;
            half _UseAlpha, _Reveal;
            float4 _AsterUvPos, _AsterUvDir, _AsterUvParams;

            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float3 wp : TEXCOORD1; };

            v2f vert(appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex);
                o.wp = mul(unity_ObjectToWorld, v.vertex).xyz;
                return o;
            }

            half4 frag(v2f i) : SV_Target
            {
                float3 L = i.wp - _AsterUvPos.xyz;
                float dist = max(length(L), 1e-3);
                float cosA = dot(L / dist, normalize(_AsterUvDir.xyz + 1e-5));
                half cone = smoothstep(_AsterUvParams.x, _AsterUvParams.y, cosA);
                half range = saturate(1.0 - dist / max(_AsterUvParams.z, 0.01));
                half lit = cone * range * range * _AsterUvParams.w;
                half4 t = tex2D(_MainTex, i.uv);
                half3 ink = lerp(t.rgb * t.a * _Color.rgb, _Color.rgb * t.a, _UseAlpha);
                // fluorescent ink breathes very slightly as the hand-held lamp trembles
                half shimmer = 0.92 + 0.08 * sin(_Time.y * 7.0 + i.wp.x * 3.0 + i.wp.z * 2.0);
                return half4(ink * lit * _Reveal * shimmer, 0);
            }
            ENDCG
        }
    }
    FallBack Off
}
