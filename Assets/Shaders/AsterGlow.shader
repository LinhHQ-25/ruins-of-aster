// Ruins of Aster — flames and glowing inlays (unlit, emissive, flicker).
Shader "Aster/Glow"
{
    Properties
    {
        [HDR] _Color ("Glow Colour", Color) = (1.6, 0.85, 0.3, 1)
        _MainTex ("Mask", 2D) = "white" {}
        _Flicker ("Flicker", Range(0, 1)) = 0.25
        _Glow ("Glow Amount", Range(0, 2)) = 1
    }
    SubShader
    {
        Tags { "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Blend SrcAlpha One
        ZWrite Off
        Cull Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"

            sampler2D _MainTex;
            float4 _MainTex_ST;
            half4 _Color;
            half _Flicker;

            UNITY_INSTANCING_BUFFER_START(Props)
                UNITY_DEFINE_INSTANCED_PROP(half, _Glow)
            UNITY_INSTANCING_BUFFER_END(Props)

            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float flick : TEXCOORD1; UNITY_VERTEX_INPUT_INSTANCE_ID };

            v2f vert(appdata v)
            {
                v2f o;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_TRANSFER_INSTANCE_ID(v, o);
                float3 wp = mul(unity_ObjectToWorld, float4(0, 0, 0, 1)).xyz;
                float t = _Time.y * 9.0 + wp.x * 3.1 + wp.z * 1.7;
                float f = 0.75 + 0.25 * sin(t) * sin(t * 0.37 + 1.3);
                float4 vv = v.vertex;
                vv.xyz *= lerp(1.0, f * 1.15, _Flicker);
                o.pos = UnityObjectToClipPos(vv);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex);
                o.flick = lerp(1.0, f, _Flicker);
                return o;
            }

            half4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i);
                half g = UNITY_ACCESS_INSTANCED_PROP(Props, _Glow);
                half4 c = _Color * tex2D(_MainTex, i.uv) * i.flick * g;
                c.a = saturate(c.a);
                return c;
            }
            ENDCG
        }
    }
}
