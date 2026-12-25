// Ruins of Aster — the focused torch beam: a cone mesh (uv.y = 1 at the lens, 0 at the far end) drawn as soft additive
// light, brightest along the axis and near the lens, fading at the silhouette so it reads as lit dust, not a solid cone.
Shader "Aster/Cone"
{
    Properties
    {
        _Color ("Colour", Color) = (1, 0.92, 0.75, 1)
        _Intensity ("Intensity", Range(0, 4)) = 0.25
        _NearFade ("Near Fade (m)", Float) = 0.35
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
            #include "UnityCG.cginc"

            fixed4 _Color;
            half _Intensity, _NearFade;

            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float3 n : TEXCOORD1; float3 v : TEXCOORD2; float nearK : TEXCOORD3; UNITY_FOG_COORDS(4) };

            v2f vert(appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = v.uv;
                // the cone runs along local +Z: its side normal is radial
                float3 radial = float3(v.vertex.xy, 0);
                o.n = UnityObjectToWorldNormal(normalize(radial + float3(0, 0, -0.15) * length(radial) + 1e-5));
                float3 wp = mul(unity_ObjectToWorld, v.vertex).xyz;
                o.v = _WorldSpaceCameraPos - wp;
                o.nearK = saturate(distance(wp, _WorldSpaceCameraPos) / max(_NearFade, 0.01));
                UNITY_TRANSFER_FOG(o, o.pos);
                return o;
            }

            fixed4 frag(v2f i) : SV_Target
            {
                half facing = abs(dot(normalize(i.n), normalize(i.v)));
                half soft = facing * facing;
                half along = pow(saturate(i.uv.y), 1.6);
                half dust = 0.85 + 0.15 * sin(i.uv.y * 60.0 - _Time.y * 2.0 + i.uv.x * 25.0);
                fixed4 c = _Color * (soft * along * dust * _Intensity * i.nearK);
                UNITY_APPLY_FOG_COLOR(i.fogCoord, c, fixed4(0, 0, 0, 0));
                return c;
            }
            ENDCG
        }
    }
    FallBack Off
}
