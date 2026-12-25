// Ruins of Aster — Aster script laid on the world as decals (GlyphPlate meshes): carved into stone, struck into bronze,
// charcoal on paper, or a soft shadow on plaster. White glyphs with alpha in T_Glyphs_A; T_Glyphs_N gives the carved ones
// their cut edge under the sun and the torch. _Reveal (per plate, MaterialPropertyBlock) fades the whole block in.
Shader "Aster/Glyph"
{
    Properties
    {
        _MainTex ("Glyph Atlas (A)", 2D) = "white" {}
        [Normal] _BumpMap ("Glyph Normal Atlas", 2D) = "bump" {}
        _Color ("Ink / Cavity Colour (A = strength)", Color) = (0.17, 0.14, 0.11, 0.85)
        _Depth ("Cut Depth (normal strength)", Range(0, 2)) = 1
        _Soft ("Softness (mip bias)", Range(0, 4)) = 0
        _Metallic ("Metallic", Range(0, 1)) = 0
        _Smoothness ("Smoothness", Range(0, 1)) = 0.15
        _Reveal ("Reveal", Range(0, 1)) = 1
    }
    SubShader
    {
        Tags { "Queue" = "AlphaTest+20" "RenderType" = "Transparent" "IgnoreProjector" = "True" "ForceNoShadowCasting" = "True" }
        Offset -1, -1
        Cull Off

        CGPROGRAM
        #pragma surface surf Standard decal:blend
        #pragma target 3.0

        sampler2D _MainTex;
        sampler2D _BumpMap;
        fixed4 _Color;
        half _Depth, _Soft, _Metallic, _Smoothness, _Reveal;

        struct Input { float2 uv_MainTex; };

        void surf(Input IN, inout SurfaceOutputStandard o)
        {
            half a = tex2Dbias(_MainTex, float4(IN.uv_MainTex, 0, _Soft)).a;
            o.Albedo = _Color.rgb;
            o.Normal = UnpackScaleNormal(tex2D(_BumpMap, IN.uv_MainTex), _Depth);
            o.Metallic = _Metallic;
            o.Smoothness = _Smoothness;
            o.Alpha = saturate(a * _Color.a * _Reveal);
        }
        ENDCG
    }
    FallBack Off
}
