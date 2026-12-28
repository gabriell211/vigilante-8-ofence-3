using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Rendering;
using Vigilante8.Content;

namespace Vigilante8.Gameplay
{
    /// <summary>Display-only FBX data. The garage owns all material instances.</summary>
    internal sealed class ShowroomRemodel
    {
        private static readonly HashSet<string> VehicleIds = new(StringComparer.Ordinal)
        {
            "v82_thunderbolt", "v82_el_guerrero", "v82_marathon", "v82_excelsior_stretch",
            "v82_palomino_xiii", "v82_tsunami", "v82_vertigo", "v82_chrono_stinger",
            "v82_wonderwagon", "v82_goliath_halftrack", "v82_dakota_stunt_cycle",
            "v82_moon_trekker", "v82_xanadu_rv", "v82_samson_tow_truck", "v82_wapiti_4wd",
            "v82_livingston_truck", "v82_blue_burro_bus", "v82_grubb_dual_loader"
        };

        [Serializable]
        private sealed class Palette
        {
            public string id = null;
            public string[] roll = null;
            public int triangles = 0;
            public float[] dimensions = null;
            public Swatch[] materials = null;
        }

        [Serializable]
        private sealed class Swatch
        {
            public string name = null;
            public float[] color = null, emission = null;
            public float metallic = 0f, smoothness = 0f;
        }

        private readonly Dictionary<string, Material> paints = new(StringComparer.Ordinal);
        private readonly bool urp = GraphicsSettings.currentRenderPipeline != null;
        private readonly Palette palette;
        private readonly string stem;
        private Material body;
        private Color original;
        private string ColorKey => urp ? "_BaseColor" : "_Color";
        public bool CanRepaint => body != null;
        public GameObject Source { get; }

        private ShowroomRemodel(string stem, GameObject source, Palette palette)
        {
            this.stem = stem;
            Source = source;
            this.palette = palette;
        }

        public static ShowroomRemodel Load(VehicleEntry entry)
        {
            if (entry.game != "v82" || entry.assetId != entry.id || !VehicleIds.Contains(entry.id)) return null;
            string key = entry.id.Substring(4);
            var json = Resources.Load<TextAsset>("RemodelV82/Palettes/" + key);
            if (json == null) return null;
            var info = JsonUtility.FromJson<Palette>(json.text);
            if (info == null || info.id != entry.id || info.triangles < 1 || info.dimensions?.Length != 3 ||
                info.dimensions.Any(n => !(n > 0f && n < 100f)) || info.materials == null || info.materials.Length == 0 ||
                info.roll == null || info.roll.Length < 2)
                throw new InvalidOperationException("Invalid vehicle metadata");
            var model = Resources.Load<GameObject>("RemodelV82/Models/" + key);
            if (model == null) return null;
            // Reject components with behaviour before instantiation, even when disabled.
            if (model.GetComponentsInChildren<Component>(true).Any(c =>
                !(c is Transform || c is MeshRenderer || c is MeshFilter)))
                throw new InvalidOperationException("The display FBX must contain static meshes only");
            return new ShowroomRemodel(key, model, info);
        }

        public void Apply(Renderer[] renderers)
        {
            var shader = Shader.Find(urp ? "Universal Render Pipeline/Lit" : "Standard");
            if (shader == null || !shader.isSupported)
                throw new InvalidOperationException("No compatible showroom shader");
            foreach (var swatch in palette.materials)
            {
                if (swatch == null || string.IsNullOrWhiteSpace(swatch.name) || paints.ContainsKey(swatch.name) ||
                    swatch.color?.Length != 4 || swatch.emission?.Length != 3 ||
                    swatch.color.Any(x => !(x >= 0f && x <= 1f)) || swatch.emission.Any(x => !(x >= 0f && x < 65504f)) ||
                    !(swatch.metallic >= 0f && swatch.metallic <= 1f && swatch.smoothness >= 0f && swatch.smoothness <= 1f))
                    throw new InvalidOperationException("Invalid PBR swatch");
                var mat = new Material(shader) { name = swatch.name, hideFlags = HideFlags.DontSave };
                paints.Add(swatch.name, mat);
                var c = swatch.color;
                Color srgb = new Color(c[0], c[1], c[2], c[3]).gamma;
                mat.SetColor(ColorKey, srgb);
                mat.SetFloat("_Metallic", swatch.metallic);
                mat.SetFloat(urp ? "_Smoothness" : "_Glossiness", swatch.smoothness);
                if (c[3] < 1f) Transparent(mat, urp);
                var e = swatch.emission;
                var emission = new Color(e[0], e[1], e[2]);
                if (emission.maxColorComponent > 0f)
                {
                    mat.EnableKeyword("_EMISSION");
                    mat.SetColor("_EmissionColor", QualitySettings.activeColorSpace == ColorSpace.Linear
                        ? emission : emission.gamma);
                }
                if (swatch.name.Equals(stem + "_enamel", StringComparison.OrdinalIgnoreCase) ||
                    swatch.name == stem + "_pearl" || swatch.name == stem + " Coachwork " + stem)
                {
                    body = mat;
                    original = srgb;
                }
            }

            bool bodyFound = false;
            foreach (var renderer in renderers)
            {
                var mesh = renderer.GetComponent<MeshFilter>()?.sharedMesh;
                if (mesh == null || mesh.vertexCount < 3) throw new InvalidOperationException("Missing static mesh");
                var slots = renderer.sharedMaterials;
                if (slots.Length != mesh.subMeshCount || slots.Length == 0)
                    throw new InvalidOperationException("Incomplete material assignment");
                for (int i = 0; i < slots.Length; i++)
                {
                    if (slots[i] == null || !paints.TryGetValue(slots[i].name, out var mapped))
                        throw new InvalidOperationException("Unmapped FBX material");
                    slots[i] = mapped;
                    bodyFound |= mapped == body;
                }
                renderer.sharedMaterials = slots;
                renderer.reflectionProbeUsage = ReflectionProbeUsage.Simple;
            }
            if (!bodyFound) throw new InvalidOperationException("Missing vehicle paint");
        }

        public static void Transparent(Material mat, bool universal)
        {
            mat.SetOverrideTag("RenderType", "Transparent");
            mat.renderQueue = (int)RenderQueue.Transparent;
            mat.SetInt("_ZWrite", 0);
            mat.SetInt("_SrcBlend", (int)BlendMode.SrcAlpha);
            mat.SetInt("_DstBlend", (int)BlendMode.OneMinusSrcAlpha);
            mat.DisableKeyword("_ALPHATEST_ON");
            mat.DisableKeyword("_ALPHAPREMULTIPLY_ON");
            mat.SetShaderPassEnabled("ShadowCaster", false);
            if (universal)
            {
                mat.SetFloat("_Surface", 1f);
                mat.SetFloat("_Blend", 0f);
                // Composite the glass and shadow over the UI hangar plate.
                mat.SetInt("_SrcBlendAlpha", (int)BlendMode.One);
                mat.SetInt("_DstBlendAlpha", (int)BlendMode.OneMinusSrcAlpha);
                mat.SetInt("_Cull", (int)CullMode.Off);
                mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                mat.SetShaderPassEnabled("DepthOnly", false);
                mat.SetShaderPassEnabled("DepthNormals", false);
            }
            else
            {
                mat.SetFloat("_Mode", 2f);
                mat.EnableKeyword("_ALPHABLEND_ON");
            }
        }

        public void SetPaint(Color? srgb)
        {
            if (body == null) return;
            var paint = srgb ?? original;
            paint.a = original.a;
            body.SetColor(ColorKey, paint);
        }

        public Vector3 Forward(GameObject model, Vector3 center, out float cameraSide)
        {
            var transforms = model.GetComponentsInChildren<Transform>(true);
            var points = new Dictionary<string, Vector3>(StringComparer.Ordinal);
            foreach (var name in palette.roll)
            {
                if (name == null || !name.StartsWith("Wheel_", StringComparison.Ordinal))
                    throw new InvalidOperationException("Invalid wheel tag");
                string tag = name.Substring(6);
                var wheel = transforms.SingleOrDefault(t => t.name == name);
                if (wheel == null || wheel.parent == null || wheel.parent.name != "Axle_" + tag)
                    throw new InvalidOperationException("Missing wheel assembly " + tag);
                points.Add(tag, Vector3.ProjectOnPlane(wheel.position, Vector3.up));
            }
            Vector3 front = Vector3.zero;
            Vector3 side = Vector3.zero;
            // The motorcycle has a third, offset sidecar wheel. Use only the main chassis.
            if (points.TryGetValue("F", out var f) && points.TryGetValue("R", out var r))
            {
                front = f - r;
                if (points.TryGetValue("Side", out var sidecar)) side = sidecar - f;
            }
            else if (points.TryGetValue("FL", out var fl) && points.TryGetValue("FR", out var fr))
            {
                var across = fl - fr;
                side = across;
                if (across.sqrMagnitude < 0.001f) throw new InvalidOperationException("Invalid track width");
                // The halftrack has no rotating rear axle.
                var rear = points.TryGetValue("RL", out var rl) && points.TryGetValue("RR", out var rr)
                    ? (rl + rr) * 0.5f : Vector3.ProjectOnPlane(center, Vector3.up);
                front = Vector3.ProjectOnPlane((fl + fr) * 0.5f - rear, across);
            }
            if (!(front.sqrMagnitude > 0.001f)) throw new InvalidOperationException("Invalid wheelbase");
            cameraSide = Vector3.Dot(Vector3.Cross(Vector3.up, front), side) > 0f ? 1f : -1f;
            return front.normalized;
        }

        public void Release()
        {
            foreach (var mat in paints.Values) UnityEngine.Object.Destroy(mat);
            paints.Clear();
            body = null;
        }
    }
}
