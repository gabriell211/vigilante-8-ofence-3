Shader "V82/Horizon"
{
    Properties
    {
        _Zenith ("Zenith", Color) = (0.15, 0.38, 0.67, 1)
        _Horizon ("Horizon", Color) = (0.91, 0.84, 0.74, 1)
        [HDR] _SunTint ("Sun tint", Color) = (1, 0.87, 0.67, 1)
        _SunDir ("Direction to sun", Vector) = (0.42, 0.34, 0.84, 0)
        _Cover ("Cloud cover", Range(0, 1)) = 0.46
    }
    SubShader
    {
        Tags { "Queue"="Background" "RenderType"="Background" "PreviewType"="Skybox" }
        Cull Off
        ZWrite Off
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #include "UnityCG.cginc"

            float4 _Zenith, _Horizon, _SunTint, _SunDir;
            float _Cover;

            struct Input
            {
                float4 position : POSITION;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };
            struct Output
            {
                float4 position : SV_POSITION;
                float3 direction : TEXCOORD0;
                UNITY_VERTEX_OUTPUT_STEREO
            };
            Output vert(Input i)
            {
                Output o;
                UNITY_SETUP_INSTANCE_ID(i);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.position = UnityObjectToClipPos(i.position);
                o.direction = i.position.xyz;
                return o;
            }

            // Evaluate the four lattice corners together. Fade unresolved detail
            // toward the mean to keep distant clouds stable while driving.
            float cloudNoise(float2 p, float footprint)
            {
                float2 cell = floor(p);
                float2 t = frac(p);
                t = t*t*(3.0 - 2.0*t);
                float4 x = frac((cell.x + float4(0,1,0,1)) * 0.1031);
                float4 y = frac((cell.y + float4(0,0,1,1)) * 0.11369);
                float4 h = (x + y) * 31.32 + x*y;
                float4 corners = frac((x + h) * (y + h));
                float2 row = lerp(corners.xz, corners.yw, t.x);
                return (lerp(row.x, row.y, t.y) - 0.5) * saturate(1.2 - footprint);
            }

            float2 nextOctave(float2 p)
            {
                return float2(1.64*p.x - 1.23*p.y, 1.23*p.x + 1.64*p.y) + float2(3.7, 11.2);
            }

            float4 frag(Output i) : SV_Target
            {
                float3 ray = normalize(i.direction);
                float3 sun = _SunDir.xyz * rsqrt(max(dot(_SunDir.xyz, _SunDir.xyz), 0.00001));
                float3 tint = clamp(_SunTint.rgb, 0.0, 2.0);
                float cover = saturate(_Cover);
                float altitude = saturate(ray.y);
                float daylight = smoothstep(-0.10, 0.035, sun.y);
                float distanceToSun = length(ray - sun);
                float angle2 = distanceToSun * distanceToSun;
                float edge = max(0.00025, 0.55 * fwidth(distanceToSun));
                float disc = 1.0 - smoothstep(0.0055 - edge, 0.0055 + edge, distanceToSun);
                float halo = 0.20 / (1.0 + 18.0 * angle2) + 0.73 / (1.0 + 960.0 * angle2);

                float haze = exp2(-5.2 * altitude);
                float3 sky = lerp(_Zenith.rgb, _Horizon.rgb, haze);
                sky += tint * daylight * (halo + 7.0 * disc) * smoothstep(-0.018, 0.018, ray.y);
                sky *= 1.0 - 0.38 * smoothstep(0.0, 0.42, -ray.y);

                // Project onto a distant, gently curved layer in world space.
                float2 wind = _Time.y * float2(0.006, 0.0025);
                float2 p = ray.xz * (1.85 * rsqrt(altitude*altitude + 0.0064)) + wind;
                float footprint = max(length(ddx(p)), length(ddy(p)));
                if (ray.y > 0.012 && cover > 0.0)
                {
                    float2 q = nextOctave(p);
                    float2 r = nextOctave(q) + wind * 0.34;
                    float2 s = nextOctave(r);
                    float bulk = 0.54 * cloudNoise(p, footprint) + 0.25 * cloudNoise(q, footprint*2.05);
                    float detail = 0.14 * cloudNoise(r, footprint*4.2)
                                 + 0.08 * cloudNoise(s, footprint*8.6)
                                 + 0.045 * cloudNoise(nextOctave(s), footprint*17.7);
                    float density = bulk + detail + (cover - 0.51) * 0.72;
                    float opacity = smoothstep(-0.08, 0.12, density) * smoothstep(0.0, 0.13, cover);
                    opacity *= smoothstep(0.012, 0.20, altitude);

                    // Two lightward samples give the bank a shaded core and a sunlit edge.
                    float2 lit = p + (sun.xz - ray.xz * sun.y) * 0.21;
                    float blocker = 0.54 * cloudNoise(lit, footprint)
                                  + 0.25 * cloudNoise(nextOctave(lit), footprint*2.05);
                    float light = saturate(0.80 + (bulk - blocker)*2.7 - density*1.6 - cover*0.15);
                    float rim = (1.0 - smoothstep(0.0, 0.18, density)) * (0.12 + halo*1.65);
                    float3 shade = _Zenith.rgb * 0.54 + _Horizon.rgb * 0.30;
                    float3 cloud = shade + daylight * tint * (0.70 * light + rim);
                    cloud = lerp(cloud, _Horizon.rgb, haze * 0.64);
                    sky = lerp(sky, cloud, opacity);
                }
                return float4(sky, 1.0);
            }
            ENDHLSL
        }
    }
    Fallback Off
}
