// Ruins of Aster — single dead leaves scattered over the floors (bản 8). Alpha-tested so each leaf has a crisp edge,
// two-sided, and it takes the sun's shadows like the stone it lies on (a leaf in the shade of a wall stays in shade).
// Kept in Resources so it ships in builds (the leaves are made at run time).
Shader "Aster/Leaf"
{
    Properties
    {
        _Color ("Tint", Color) = (1,1,1,1)
        _MainTex ("Leaves (A = shape)", 2D) = "white" {}
        _Cutoff ("Alpha Cutoff", Range(0, 1)) = 0.5
    }
    SubShader
    {
        Tags { "Queue" = "AlphaTest" "RenderType" = "TransparentCutout" "IgnoreProjector" = "True" }
        LOD 200
        Cull Off

        CGPROGRAM
        #pragma surface surf Leaf alphatest:_Cutoff addshadow
        #pragma target 3.0

        sampler2D _MainTex;
        fixed4 _Color;
        float _AsterRuin;

        struct Input { float2 uv_MainTex; float4 color : COLOR; };

        // a thin leaf lets a little light through and is lit from either face
        half4 LightingLeaf(SurfaceOutput s, half3 lightDir, half atten)
        {
            half d = abs(dot(s.Normal, lightDir)) * 0.75 + 0.25;
            half4 c;
            c.rgb = s.Albedo * _LightColor0.rgb * d * atten;
            c.a = s.Alpha;
            return c;
        }

        void surf(Input IN, inout SurfaceOutput o)
        {
            fixed4 c = tex2D(_MainTex, IN.uv_MainTex) * _Color;
            c.rgb *= IN.color.rgb;                                   // per-leaf shade from the mesh
            o.Albedo = c.rgb;
            o.Alpha = c.a;
        }
        ENDCG
    }
    FallBack "Legacy Shaders/Transparent/Cutout/Diffuse"
}
