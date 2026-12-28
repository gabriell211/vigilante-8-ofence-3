Shader "V82/Armament Beacon"
{
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        Pass
        {
            Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            struct Input { float4 position : POSITION; float4 color : COLOR; };
            struct Output { float4 position : SV_POSITION; float4 color : COLOR; };
            Output vert(Input i)
            {
                Output o;
                o.position = UnityObjectToClipPos(i.position);
                o.color = i.color;
                return o;
            }
            half4 frag(Output i) : SV_Target { return half4(i.color.rgb, 1); }
            ENDHLSL
        }
    }
}
