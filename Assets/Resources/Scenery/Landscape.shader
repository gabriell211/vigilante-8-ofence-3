Shader "V82/Landscape"
{
    Properties
    {
        _BaseMap ("Textura do cenário", 2D) = "white" {}
        _UseAtlas ("Usar textura", Float) = 0
        _Soil ("Base", Color) = (.3,.3,.25,1)
        _High ("Variation", Color) = (.5,.5,.4,1)
        _Origin ("Origin and road bend", Vector) = (0,0,0,0)
        _Ground ("Terrain", Float) = 0
        _Water ("Water", Float) = 0
        _Concrete ("Paved yard", Float) = 0
        _Wet ("Saturation", Float) = 0
    }
    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" "RenderType"="Opaque" "Queue"="Geometry" }
        Pass
        {
            Tags { "LightMode"="UniversalForwardOnly" }
            Cull Off
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #pragma multi_compile_fog
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile_fragment _ _SHADOWS_SOFT
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "Surface.hlsl"

            struct InVertex
            {
                float4 vertex : POSITION;
                float3 normal : NORMAL;
                float4 color : COLOR;
                float3 finish : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };
            struct Raster
            {
                float4 clipPos : SV_POSITION;
                float3 world : TEXCOORD0;
                float3 normal : TEXCOORD1;
                half4 paint : COLOR;
                float3 finish : TEXCOORD2;
                float fog : TEXCOORD3;
            };
            Raster vert(InVertex v)
            {
                UNITY_SETUP_INSTANCE_ID(v);
                Raster o;
                o.world = TransformObjectToWorld(v.vertex.xyz);
                o.clipPos = TransformWorldToHClip(o.world);
                o.normal = TransformObjectToWorldNormal(v.normal);
                o.paint = v.color;
                o.finish = v.finish;
                o.fog = ComputeFogFactor(o.clipPos.z);
                return o;
            }
            half4 frag(Raster i) : SV_Target
            {
                #if defined(_MAIN_LIGHT_SHADOWS_SCREEN)
                    float4 coord = ComputeScreenPos(TransformWorldToHClip(i.world));
                #else
                    float4 coord = TransformWorldToShadowCoord(i.world);
                #endif
                Light sun = GetMainLight(coord);
                half3 c = shadeArena(i.world, i.normal, i.paint.rgb, i.finish,
                    sun.direction, sun.color, sun.shadowAttenuation);
                return half4(MixFog(c, i.fog),1.);
            }
            ENDHLSL
        }
        UsePass "Universal Render Pipeline/Lit/ShadowCaster"
        UsePass "Universal Render Pipeline/Lit/DepthOnly"
        UsePass "Universal Render Pipeline/Lit/DepthNormals"
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        Pass
        {
            Tags { "LightMode"="ForwardBase" }
            Cull Off
            CGPROGRAM
            #pragma target 3.5
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #pragma multi_compile_fog
            #pragma multi_compile_fwdbase nolightmap nodirlightmap nodynlightmap novertexlight
            #include "UnityCG.cginc"
            #include "Lighting.cginc"
            #include "AutoLight.cginc"
            #include "Surface.hlsl"

            struct InVertex
            {
                float4 vertex : POSITION;
                float3 normal : NORMAL;
                float4 color : COLOR;
                float3 finish : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };
            struct Raster
            {
                float4 pos : SV_POSITION;
                float3 world : TEXCOORD0;
                float3 normal : TEXCOORD1;
                float4 paint : COLOR;
                float3 finish : TEXCOORD2;
                UNITY_FOG_COORDS(3)
                SHADOW_COORDS(4)
            };
            Raster vert(InVertex v)
            {
                UNITY_SETUP_INSTANCE_ID(v);
                Raster o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.world = mul(unity_ObjectToWorld,v.vertex).xyz;
                o.normal = UnityObjectToWorldNormal(v.normal);
                o.paint = v.color;
                o.finish = v.finish;
                UNITY_TRANSFER_FOG(o,o.pos);
                TRANSFER_SHADOW(o);
                return o;
            }
            half4 frag(Raster i) : SV_Target
            {
                half4 c = half4(shadeArena(i.world, i.normal, i.paint.rgb, i.finish,
                    normalize(_WorldSpaceLightPos0.xyz), _LightColor0.rgb, SHADOW_ATTENUATION(i)),1.);
                UNITY_APPLY_FOG(i.fog,c);
                return c;
            }
            ENDCG
        }
        UsePass "Legacy Shaders/VertexLit/SHADOWCASTER"
    }
    Fallback Off
}
