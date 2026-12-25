// Ruins of Aster — additive glowing particles (fireflies, lumen motes): vertex colour times a soft round texture, with a
// slow per-particle blink.
Shader "Aster/ParticleAdd"
{
    Properties
    {
        _MainTex ("Texture", 2D) = "white" {}
        _Boost ("Brightness", Range(0, 8)) = 2.5
        _Blink ("Blink", Range(0, 1)) = 0.6
    }
    SubShader
    {
        Tags { "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" "PreviewType" = "Plane" }
        Blend SrcAlpha One
        ZWrite Off
        Cull Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            sampler2D _MainTex;
            float4 _MainTex_ST;
            half _Boost, _Blink;
            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; fixed4 color : COLOR; };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; fixed4 color : COLOR; half blink : TEXCOORD1; };
            v2f vert(appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex);
                o.color = v.color;
                float3 wp = mul(unity_ObjectToWorld, v.vertex).xyz;
                float ph = frac(sin(dot(floor(wp * 3.0), float3(12.9898, 78.233, 37.719))) * 43758.5453) * 6.28;
                o.blink = lerp(1.0, 0.5 + 0.5 * sin(_Time.y * 2.2 + ph), _Blink);
                return o;
            }
            half4 frag(v2f i) : SV_Target
            {
                half4 t = tex2D(_MainTex, i.uv);
                half a = t.a * i.color.a * i.blink;
                return half4(i.color.rgb * _Boost, a);
            }
            ENDCG
        }
    }
    FallBack Off
}
