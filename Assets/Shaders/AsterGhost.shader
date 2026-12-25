// Ruins of Aster — x-ray view of the diorama (AR-2): the miniature turns into a faint glassy outline so the hidden
// regulator under it shows. Additive fresnel rim, _Alpha per renderer.
Shader "Aster/Ghost"
{
    Properties
    {
        [HDR] _Color ("Rim Colour", Color) = (0.55, 0.9, 1.0, 1)
        _Alpha ("Alpha", Range(0, 1)) = 1
        _Fill ("Body Fill", Range(0, 1)) = 0.12
    }
    SubShader
    {
        Tags { "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Blend SrcAlpha One
        ZWrite Off
        Cull Back
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            half4 _Color;
            half _Alpha, _Fill;

            struct appdata { float4 vertex : POSITION; float3 normal : NORMAL; };
            struct v2f { float4 pos : SV_POSITION; float3 n : TEXCOORD0; float3 v : TEXCOORD1; float3 wp : TEXCOORD2; };

            v2f vert(appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.n = UnityObjectToWorldNormal(v.normal);
                o.wp = mul(unity_ObjectToWorld, v.vertex).xyz;
                o.v = _WorldSpaceCameraPos - o.wp;
                return o;
            }

            half4 frag(v2f i) : SV_Target
            {
                half f = 1.0 - saturate(abs(dot(normalize(i.n), normalize(i.v))));
                half scan = 0.9 + 0.1 * sin(i.wp.y * 120.0 - _Time.y * 6.0);
                half k = (_Fill + f * f * 1.4) * scan;
                return half4(_Color.rgb, saturate(k * _Alpha));
            }
            ENDCG
        }
    }
    FallBack Off
}
