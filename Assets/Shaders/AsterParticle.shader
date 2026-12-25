// Ruins of Aster — soft particles (dust motes, splash, fireflies). Alpha blended, vertex colour.
Shader "Aster/Particle"
{
    Properties
    {
        _MainTex ("Texture", 2D) = "white" {}
        _Boost ("Brightness", Range(0, 4)) = 1
        _NearFade ("Near Fade Start (m)", Float) = 0
        _NearFadeRange ("Near Fade Range (m)", Float) = 0.001
    }
    SubShader
    {
        Tags { "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" "PreviewType" = "Plane" }
        Blend SrcAlpha OneMinusSrcAlpha
        ZWrite Off
        Cull Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #include "UnityCG.cginc"
            sampler2D _MainTex;
            float4 _MainTex_ST;
            half _Boost;
            float _NearFade, _NearFadeRange;
            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; fixed4 color : COLOR; };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; fixed4 color : COLOR; UNITY_FOG_COORDS(1) };
            v2f vert(appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex);
                o.color = v.color;
                // large soft sprites (mist) fade out as the camera walks into them instead of cutting the view
                float viewZ = -UnityObjectToViewPos(v.vertex).z;
                o.color.a *= saturate((viewZ - _NearFade) / max(_NearFadeRange, 0.001)) * step(0.0001, _NearFade) + (1.0 - step(0.0001, _NearFade));
                UNITY_TRANSFER_FOG(o, o.pos);
                return o;
            }
            fixed4 frag(v2f i) : SV_Target
            {
                fixed4 c = tex2D(_MainTex, i.uv) * i.color;
                c.rgb *= _Boost;
                UNITY_APPLY_FOG(i.fogCoord, c);
                return c;
            }
            ENDCG
        }
    }
}
