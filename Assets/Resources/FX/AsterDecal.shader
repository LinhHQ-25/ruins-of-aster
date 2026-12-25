// Ruins of Aster — thin see-through dressing: cobwebs, dead-leaf litter, spider threads (bản 8). Lit, alpha-blended,
// two-sided with wrapped lighting so a web catches the light from either side (and the torch at night). Kept in
// Resources so the shader ships in builds (the dressing is made at run time).
Shader "Aster/Decal"
{
    Properties
    {
        _Color ("Tint", Color) = (1,1,1,1)
        _MainTex ("Texture (A = coverage)", 2D) = "white" {}
        _Wrap ("Light Wrap", Range(0, 1)) = 0.55
    }
    SubShader
    {
        Tags { "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        LOD 200
        Cull Off
        ZWrite Off

        CGPROGRAM
        #pragma surface surf Wrap alpha:fade
        #pragma target 3.0

        sampler2D _MainTex;
        fixed4 _Color;
        half _Wrap;

        struct Input { float2 uv_MainTex; };

        half4 LightingWrap(SurfaceOutput s, half3 lightDir, half atten)
        {
            half d = abs(dot(s.Normal, lightDir)) * (1.0 - _Wrap) + _Wrap;
            half4 c;
            c.rgb = s.Albedo * _LightColor0.rgb * d * atten;
            c.a = s.Alpha;
            return c;
        }

        void surf(Input IN, inout SurfaceOutput o)
        {
            fixed4 c = tex2D(_MainTex, IN.uv_MainTex) * _Color;
            o.Albedo = c.rgb;
            o.Alpha = c.a;
        }
        ENDCG
    }
    FallBack "Legacy Shaders/Transparent/Diffuse"
}
