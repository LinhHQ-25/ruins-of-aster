// Ruins of Aster — soft light shafts and the mirror sunbeam (additive, unlit).
Shader "Aster/Beam"
{
    Properties
    {
        _MainTex ("Beam Gradient (A)", 2D) = "white" {}
        _Color ("Colour", Color) = (1, 0.88, 0.6, 1)
        _Intensity ("Intensity", Range(0, 4)) = 0.35
        _NearFade ("Near Camera Fade (m)", Float) = 1.5
        _Scroll ("Dust Scroll", Float) = 0.05
    }
    SubShader
    {
        Tags { "Queue" = "Transparent+10" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Blend One One
        ZWrite Off
        Cull Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"

            sampler2D _MainTex;
            float4 _MainTex_ST;
            fixed4 _Color;
            half _NearFade, _Scroll;

            UNITY_INSTANCING_BUFFER_START(Props)
                UNITY_DEFINE_INSTANCED_PROP(half, _Intensity)
            UNITY_INSTANCING_BUFFER_END(Props)

            struct appdata
            {
                float4 vertex : POSITION;
                float2 uv : TEXCOORD0;
                fixed4 color : COLOR;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct v2f
            {
                float4 pos : SV_POSITION;
                float2 uv : TEXCOORD0;
                fixed4 color : COLOR;
                float fade : TEXCOORD1;
                UNITY_FOG_COORDS(2)
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            v2f vert(appdata v)
            {
                v2f o;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_TRANSFER_INSTANCE_ID(v, o);
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex);
                o.color = v.color;
                float3 wp = mul(unity_ObjectToWorld, v.vertex).xyz;
                float d = distance(wp, _WorldSpaceCameraPos);
                o.fade = saturate((d - 0.3) / max(_NearFade, 0.01));
                UNITY_TRANSFER_FOG(o, o.pos);
                return o;
            }

            fixed4 frag(v2f i) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i);
                half inten = UNITY_ACCESS_INSTANCED_PROP(Props, _Intensity);
                half a = tex2D(_MainTex, i.uv).a;
                half dust = 0.85 + 0.15 * sin(i.uv.y * 40.0 + _Time.y * _Scroll * 60.0);
                fixed4 c = _Color * a * inten * i.fade * dust;
                UNITY_APPLY_FOG_COLOR(i.fogCoord, c, fixed4(0, 0, 0, 0));
                return c;
            }
            ENDCG
        }
    }
}
