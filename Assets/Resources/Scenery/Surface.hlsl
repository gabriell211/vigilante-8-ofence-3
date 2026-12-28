// The same treatment is used by URP and the built-in pipeline.
// Vertices carry sRGB paint plus metalness, smoothness and emission in TEXCOORD0.
float4 _Origin, _Soil, _High;
float _Ground, _Concrete, _Wet, _Water, _UseAtlas;
sampler2D _BaseMap;

float microNoise(float2 p)
{
    float2 cell = floor(p), f = frac(p);
    f = f*f*(3.0-2.0*f);
    float4 u = frac((cell.x + float4(0,1,0,1))*.1031);
    float4 v = frac((cell.y + float4(0,0,1,1))*.11369);
    float4 h = (u+v)*31.32+u*v;
    float4 corners = frac((u+h)*(v+h));
    float2 strip = lerp(corners.xz, corners.yw, f.x);
    return lerp(strip.x,strip.y,f.y);
}

float laneField(float2 p)
{
    float bend = _Origin.w;
    float dx = p.x - bend*(1.0-cos(max(abs(p.y)-180.0,0.0)*.007));
    float dy = p.y + 101.0 + .22*bend*sin(p.x*.014);
    float ring = length(p * float2(.90,1.06))-436.0;
    return min(min(abs(dx),abs(dy)),abs(ring));
}

half3 shadeArena(float3 pos, float3 n, float3 paint, float3 finish,
    float3 lightDir, float3 sunlight, float visibility)
{
    float3 eye = _WorldSpaceCameraPos.xyz - pos;
    float range = max(.01, length(eye));
    float3 view = eye/range;
    n = normalize(n);
    float2 uv = pos.xz + pos.y * float2(.72,.42);
    float sharp = 1.0 - smoothstep(12.,108.,range);
    float fine = (microNoise(uv*9.34)-.5)*sharp;
    float mid = microNoise(uv*.73);
    float drift = microNoise(uv*.041);
    float metal = finish.x;
    float rough = 1.0 - finish.y;
    float glow = finish.z;

    #if !defined(UNITY_COLORSPACE_GAMMA)
        paint = pow(max(.0,paint),2.2);
    #endif
    if (_UseAtlas > .5)
    {
        // V8M1 stores texel centres in the existing UV channel.
        half4 surface = tex2D(_BaseMap, finish.xy);
        clip(surface.a - .39);
        paint *= surface.rgb * (.74 + .28*mid + .25*drift + .20*fine);
        rough = .48 + .33*mid;
        glow = 0.;
        metal = .045;
        // Open surfaces use both sides of the original triangles.
        if (dot(n,view)<0.) n = -n;
        float3 detail = float3(fine, (drift-.5)*.3, (mid-.5)*sharp);
        n = normalize(n+.14*(detail-n*dot(detail,n)));
    }
    else if (_Ground > .5)
    {
        float2 p = pos.xz - _Origin.xz;
        float distanceField = laneField(p);
        float aa = clamp(fwidth(distanceField),.015,1.5);
        float wear = .5*mid + .32*drift + .18*microNoise(uv*.115);
        float r = distanceField + (wear-.5)*.45 + fine*.34;
        float edge = 1.0-smoothstep(9.6,11.4,r);
        float exposed = smoothstep(.09,.38,1.-n.y);
        float base = smoothstep(.23,.82,wear + (pos.y-_Origin.y)*.004 + .2*exposed);
        paint = lerp(_Soil.rgb,_High.rgb,base)*(1.-.24*exposed);
        float yard = _Concrete*(1.-smoothstep(59.5,61.,max(abs(p.x),abs(p.y))));
        float joint = min(abs(frac(p.x/6.)-.5),abs(frac(p.y/6.)-.5));
        float seam = (1.-smoothstep(.002,.012,joint))*sharp;
        paint = lerp(paint, float3(.22,.21,.20)*(1.-seam*.48),yard);
        // Abraded paint, a pair of darker tyre tracks and a gravel shoulder.
        float white = (1.-smoothstep(.12,.12+aa,abs(r-8.7)))*saturate(.3+wear);
        float amber = (1.-smoothstep(.095,.095+aa,abs(r-.31))) *
            smoothstep(.32,.38,frac((p.x+p.y)*.093))*saturate(1.4*wear);
        float rut = (1.-smoothstep(.15,.58,abs(abs(r-4.1)-1.0)));
        float3 road = float3(.059,.064,.071)*(1.-rut*.24+mid*.25);
        road = lerp(road,float3(.88,.48,.05),amber);
        road = lerp(road,float3(.8,.81,.77),white);
        paint = lerp(paint,road,edge);
        paint *= .76+.40*mid+.33*fine+.09*drift;
        float wet = _Wet*smoothstep(.42,.71,.68*drift+.32*mid);
        paint *= 1.-wet*.24;
        rough = lerp(.88,.54,edge)-.29*wet;
        metal = .012;
        glow = 0.;
        n = normalize(n+float3(fine,0.,(mid-.5)*sharp)*lerp(.31,.1,edge));
    }
    else if (_Water > .5)
    {
        float2 q = pos.xz;
        float a = microNoise(q*.64+_Time.y*.29)-.5;
        float b = microNoise(q*float2(.23,1.2)-_Time.y*.45)-.5;
        n = normalize(float3(.15*a,1.,.12*b));
        rough = .18;
        metal = .42;
    }
    else
    {
        paint *= .84 + drift*.21 + .12*mid + .11*fine;
        rough += (mid-.5)*.11;
    }

    // GGX distribution, Smith visibility and Schlick Fresnel.
    float3 halfway = normalize(view+lightDir);
    float nv = saturate(dot(n,view))+.0001;
    float nl = saturate(dot(n,lightDir));
    float nh = saturate(dot(n,halfway));
    float vh = saturate(dot(view,halfway));
    rough = clamp(rough,.16,1.);
    float a2 = rough*rough*rough*rough;
    float denom = nh*nh*(a2-1.)+1.;
    float distribution = a2 / max(3.141593*denom*denom,.00001);
    float k = (rough+1.)*(rough+1.)*.125;
    float smith = .25 / max(.001,(nv*(1.-k)+k)*(nl*(1.-k)+k));
    float3 f0 = lerp(float3(.04,.04,.04),paint,metal);
    float3 reflectance = f0 + (1.-f0)*pow(1.-vh,5.);
    float3 diffuse = paint*(1.-metal)*(1.-reflectance);
    float3 spec = min(12.,distribution*smith*reflectance);
    float3 key = sunlight * nl * visibility * (diffuse + spec);
    float3 fill = lerp(float3(.126,.109,.092),float3(.43,.52,.67),n.y*.5+.5);
    float3 ambient = fill*paint*(1.-.42*metal);
    float3 reflected = reflect(-view,n);
    float3 env = lerp(float3(.08,.07,.06),unity_FogColor.rgb,smoothstep(-.22,.44,reflected.y));
    float3 sky = env * (f0+(1.-f0)*pow(saturate(1.-nv),5.)) * (1.-rough*.77);
    float3 result = ambient + key + sky + paint*glow;
    #if defined(UNITY_COLORSPACE_GAMMA)
        result = result * .88 + paint*.13;
    #endif
    return result;
}
