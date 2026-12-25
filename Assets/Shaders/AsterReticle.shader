// Ruins of Aster — AR placement reticle on a detected plane: a gold ring with four ticks, gently pulsing. No texture.
Shader "Aster/Reticle"
{
    Properties
    {
        _Color ("Colour", Color) = (0.95, 0.78, 0.42, 1)
    }
    SubShader
    {
        Tags { "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Blend SrcAlpha OneMinusSrcAlpha
        ZWrite Off
        Cull Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            fixed4 _Color;

            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; };

            v2f vert(appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = v.uv * 2.0 - 1.0;
                return o;
            }

            half4 frag(v2f i) : SV_Target
            {
                float r = length(i.uv);
                float pulse = 0.5 + 0.5 * sin(_Time.y * 3.0);
                half ring = smoothstep(0.74, 0.78, r) * (1.0 - smoothstep(0.86, 0.9, r));
                half inner = smoothstep(0.42 + pulse * 0.08, 0.45 + pulse * 0.08, r) * (1.0 - smoothstep(0.47 + pulse * 0.08, 0.5 + pulse * 0.08, r)) * 0.45;
                float2 a = abs(i.uv);
                half tick = (step(a.x, 0.025) * step(0.9, a.y) + step(a.y, 0.025) * step(0.9, a.x)) * step(r, 1.0);
                half dot0 = 1.0 - smoothstep(0.04, 0.06, r);
                half alpha = saturate(ring + inner + tick + dot0) * _Color.a;
                return half4(_Color.rgb, alpha);
            }
            ENDCG
        }
    }
    FallBack Off
}
