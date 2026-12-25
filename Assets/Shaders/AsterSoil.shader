// Ruins of Aster — the dig pit of AR-5: three soil layers whose _Mask (R8, painted by the brush) cuts holes in them.
// _Layer picks the soil: 0 dark topsoil with roots, 1 ochre clay, 2 grey gravel, 3 (bản 8) the pit floor: packed dark
// grey-brown subsoil, never brushed (its mask is plain white). Crumbly darker rims around each hole.
Shader "Aster/Soil"
{
    Properties
    {
        _MainTex ("Soil Albedo", 2D) = "white" {}
        _NoiseTex ("Noise", 2D) = "grey" {}
        _Mask ("Brush Mask (R)", 2D) = "white" {}
        _Layer ("Layer", Range(0, 3)) = 0
        _Tiling ("Soil Tiling", Float) = 3
    }
    SubShader
    {
        Tags { "Queue" = "AlphaTest" "RenderType" = "TransparentCutout" }
        Cull Off

        CGPROGRAM
        #pragma surface surf Standard addshadow
        #pragma target 3.0

        sampler2D _MainTex, _NoiseTex, _Mask;
        half _Layer, _Tiling;

        struct Input { float2 uv_Mask; };

        void surf(Input IN, inout SurfaceOutputStandard o)
        {
            float2 uv = IN.uv_Mask;
            half n = tex2D(_NoiseTex, uv * 2.3 + _Layer * 0.37).r;
            half m = tex2D(_Mask, uv).r + (n - 0.5) * 0.18;
            clip(m - 0.5);
            half3 tint = _Layer < 0.5 ? half3(0.48, 0.36, 0.25) : (_Layer < 1.5 ? half3(0.78, 0.56, 0.33) : (_Layer < 2.5 ? half3(0.62, 0.6, 0.55) : half3(0.34, 0.29, 0.24)));
            half3 c = tex2D(_MainTex, uv * _Tiling + _Layer * 0.21).rgb;
            half lum = dot(c, half3(0.3, 0.59, 0.11));
            half rim = 1.0 - saturate((m - 0.5) * 7.0);
            half3 col = lum * 1.6 * tint * lerp(0.85, 1.12, n);
            o.Albedo = col * lerp(1.0, 0.55, rim);
            o.Smoothness = 0.06 + rim * 0.08;
            o.Metallic = 0;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Legacy Shaders/Transparent/Cutout/Diffuse"
}
