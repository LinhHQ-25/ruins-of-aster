// Ruins of Aster — lantern glass and lenses (transparent, reflective).
Shader "Aster/Glass"
{
    Properties
    {
        _Color ("Tint", Color) = (1, 0.95, 0.8, 0.25)
        _Smoothness ("Smoothness", Range(0, 1)) = 0.92
        [HDR] _EmissionColor ("Inner Glow", Color) = (0.6, 0.35, 0.1, 1)
    }
    SubShader
    {
        Tags { "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        ZWrite Off
        CGPROGRAM
        #pragma surface surf Standard alpha:fade
        #pragma target 3.0
        fixed4 _Color;
        half4 _EmissionColor;
        half _Smoothness;
        struct Input { float3 viewDir; };
        void surf(Input IN, inout SurfaceOutputStandard o)
        {
            half f = 1.0 - saturate(dot(normalize(IN.viewDir), o.Normal));
            o.Albedo = _Color.rgb;
            o.Metallic = 0;
            o.Smoothness = _Smoothness;
            o.Emission = _EmissionColor.rgb;
            o.Alpha = saturate(_Color.a + f * f * 0.5);
        }
        ENDCG
    }
    FallBack "Legacy Shaders/Transparent/Diffuse"
}
