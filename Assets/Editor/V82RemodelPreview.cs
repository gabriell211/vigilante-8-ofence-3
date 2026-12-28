#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Vigilante8.Editor
{
    /// <summary>Inspeção em memória, sem alterar cenas, importadores ou prefabs de produção.</summary>
    public sealed class V82RemodelPreview : EditorWindow
    {
        private const string ModelFolder = "Assets/Resources/RemodelV82/Models";
        private const string PaletteFolder = "Assets/Resources/RemodelV82/Palettes";
        private const string WheelPrefix = "Wheel_";

        [Serializable]
        private sealed class Model
        {
            public string id = null, name = null;
            public int triangles = 0;
            public float[] dimensions = null;
            public string[] roll = null;
            public Swatch[] materials = null;
        }

        [Serializable]
        private sealed class Swatch
        {
            public string name = null;
            public float[] color = null, emission = null;
            public float metallic = 0f, smoothness = 0.5f;
        }

        [SerializeField] private string selectedId = "v82_tsunami";
        private string[] names = Array.Empty<string>();
        private string[] paths = Array.Empty<string>();
        private int selected;
        private PreviewRenderUtility preview;
        private readonly Dictionary<string, Material> materials = new(StringComparer.Ordinal);
        private readonly List<(Transform Hub, Transform Wheel, Quaternion HubRest, Quaternion WheelRest, bool Front)> pivots = new();
        private string error, stats;
        private bool urp;
        private Vector3 target, initialOffset, offset, rollAxis;
        private float radius, steering, spin;

        [MenuItem("Ferramentas/V82/Prévia dos veículos remodelados")]
        public static void Open()
        {
            GetWindow<V82RemodelPreview>("V82 • Veículos").minSize = new Vector2(485, 360);
        }

        private void OnEnable() => Reload(true);
        private void OnDisable() => ReleasePreview();

        private void ReleasePreview()
        {
            pivots.Clear();
            preview?.Cleanup();
            preview = null;
            foreach (var mat in materials.Values) DestroyImmediate(mat);
            materials.Clear();
        }

        private static Model ReadModel(string path)
        {
            var json = AssetDatabase.LoadAssetAtPath<TextAsset>(path);
            var model = json == null ? null : JsonUtility.FromJson<Model>(json.text);
            if (model == null || string.IsNullOrWhiteSpace(model.name)
                || model.id != "v82_" + Path.GetFileNameWithoutExtension(path))
                throw new InvalidDataException("Identificação inválida em " + path);
            return model;
        }

        private void ReadIndex()
        {
            // Os nomes vêm dos JSON. Apenas o FBX selecionado entra na cena de prévia.
            var index = new List<(string Name, string Path, string Id)>();
            if (AssetDatabase.IsValidFolder(PaletteFolder))
            {
                foreach (string guid in AssetDatabase.FindAssets("t:TextAsset", new[] { PaletteFolder }))
                {
                    string path = AssetDatabase.GUIDToAssetPath(guid);
                    if (!path.EndsWith(".json", StringComparison.OrdinalIgnoreCase)
                        || path != PaletteFolder + "/" + Path.GetFileName(path)) continue;
                    try
                    {
                        var info = ReadModel(path);
                        index.Add((info.name, path, info.id));
                    }
                    catch (Exception)
                    {
                        // Um JSON danificado continua selecionável para exibir a falha localmente.
                        string key = Path.GetFileNameWithoutExtension(path);
                        index.Add((key + " (verificar JSON)", path, "v82_" + key));
                    }
                }
            }
            index.Sort((a, b) => string.CompareOrdinal(a.Name, b.Name));
            names = index.Select(item => item.Name).ToArray();
            paths = index.Select(item => item.Path).ToArray();
            selected = Mathf.Max(0, index.FindIndex(item => item.Id == selectedId));
            if (paths.Length == 0) throw new FileNotFoundException("Nenhuma paleta encontrada em " + PaletteFolder);
        }

        private void Reload(bool refreshIndex)
        {
            ReleasePreview();
            error = null;
            try
            {
                if (refreshIndex) ReadIndex();
                string path = paths[selected];
                var model = ReadModel(path);
                selectedId = model.id;
                urp = GraphicsSettings.currentRenderPipeline is UniversalRenderPipelineAsset;
                if (!urp && GraphicsSettings.currentRenderPipeline != null)
                    throw new InvalidOperationException("A prévia requer URP ou o pipeline padrão do Unity.");
                LoadMaterials(model.materials);
                preview = new PreviewRenderUtility { ambientColor = new Color(0.56f, 0.60f, 0.68f) };
                string modelPath = ModelFolder + "/" + Path.GetFileNameWithoutExtension(path) + ".fbx";
                var car = LoadModel(modelPath, out var bounds);
                FrameCar(car, bounds, model.roll);
                var camera = preview.camera;
                camera.clearFlags = CameraClearFlags.SolidColor;
                camera.backgroundColor = new Color(0.15f, 0.18f, 0.23f);
                camera.nearClipPlane = radius * 0.01f;
                camera.farClipPlane = radius * 24f;
                var key = preview.lights[0];
                key.transform.rotation = Quaternion.LookRotation(-initialOffset.normalized - Vector3.up * 0.45f);
                key.intensity = 1.65f;
                key.color = new Color(1f, 0.94f, 0.85f);
                var rim = preview.lights[1];
                rim.transform.rotation = Quaternion.LookRotation(initialOffset.normalized - Vector3.up);
                rim.intensity = 1.25f;
                rim.color = new Color(0.70f, 0.83f, 1f);
                var dims = model.dimensions;
                stats = $"{model.triangles:N0} triângulos • {pivots.Count} rodas";
                if (dims?.Length == 3) stats += $" • {dims[0]:F2} × {dims[1]:F2} × {dims[2]:F2} m";
                stats += urp ? " • URP/Lit" : " • Standard";
            }
            catch (Exception ex)
            {
                ReleasePreview();
                error = ex.Message;
            }
            Repaint();
        }

        private void LoadMaterials(Swatch[] entries)
        {
            if (entries == null || entries.Length == 0) throw new InvalidDataException("Paleta vazia.");
            var shader = Shader.Find(urp ? "Universal Render Pipeline/Lit" : "Standard");
            if (shader == null) throw new InvalidOperationException("Shader de iluminação indisponível.");
            foreach (var swatch in entries)
            {
                if (swatch == null || string.IsNullOrWhiteSpace(swatch.name) || materials.ContainsKey(swatch.name)
                    || swatch.color?.Length != 4 || swatch.emission?.Length != 3)
                    throw new InvalidDataException("Material inválido ou duplicado em " + paths[selected]);
                var mat = new Material(shader) { name = swatch.name, hideFlags = HideFlags.HideAndDontSave };
                materials.Add(swatch.name, mat);
                var c = swatch.color;
                mat.SetColor(urp ? "_BaseColor" : "_Color", new Color(c[0], c[1], c[2], c[3]).gamma);
                mat.SetFloat("_Metallic", Mathf.Clamp01(swatch.metallic));
                mat.SetFloat(urp ? "_Smoothness" : "_Glossiness", Mathf.Clamp01(swatch.smoothness));
                if (c[3] < 1f) ConfigureGlass(mat);
                var e = swatch.emission;
                var emission = new Color(e[0], e[1], e[2]);
                if (emission.maxColorComponent <= 0f) continue;
                mat.EnableKeyword("_EMISSION");
                mat.SetColor("_EmissionColor", QualitySettings.activeColorSpace == ColorSpace.Linear
                    ? emission : emission.gamma);
            }
        }

        private void ConfigureGlass(Material mat)
        {
            // No URP a face interna da lâmina de vidro também aparece pela janela oposta.
            mat.SetOverrideTag("RenderType", "Transparent");
            mat.renderQueue = (int)RenderQueue.Transparent;
            mat.SetInt("_ZWrite", 0);
            mat.SetInt("_SrcBlend", (int)BlendMode.SrcAlpha);
            mat.SetInt("_DstBlend", (int)BlendMode.OneMinusSrcAlpha);
            mat.DisableKeyword("_ALPHATEST_ON");
            mat.DisableKeyword("_ALPHAPREMULTIPLY_ON");
            mat.SetShaderPassEnabled("ShadowCaster", false);
            if (urp)
            {
                mat.SetFloat("_Surface", 1f);
                mat.SetFloat("_Blend", 0f);
                mat.SetInt("_Cull", (int)CullMode.Off);
                mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                mat.SetShaderPassEnabled("DepthOnly", false);
            }
            else
            {
                mat.SetFloat("_Mode", 2f);
                mat.EnableKeyword("_ALPHABLEND_ON");
            }
        }

        private GameObject LoadModel(string path, out Bounds bounds)
        {
            var asset = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (asset == null) throw new FileNotFoundException("Modelo ausente em " + path);
            var instance = preview.InstantiatePrefabInScene(asset);
            var renderers = instance.GetComponentsInChildren<Renderer>(true);
            if (renderers.Length == 0) throw new InvalidDataException("Modelo sem malhas em " + path);
            bounds = renderers[0].bounds;
            foreach (var renderer in renderers)
            {
                bounds.Encapsulate(renderer.bounds);
                var slots = renderer.sharedMaterials;
                if (slots.Length == 0) throw new InvalidDataException("Sem materiais em " + renderer.name);
                for (int i = 0; i < slots.Length; i++)
                {
                    string key = slots[i] == null ? "" : slots[i].name;
                    if (!materials.TryGetValue(key, out slots[i]))
                        throw new InvalidDataException($"Material '{key}' ausente no JSON de {names[selected]}.");
                }
                renderer.sharedMaterials = slots;
            }
            return instance;
        }

        private void FrameCar(GameObject car, Bounds bounds, string[] roll)
        {
            target = bounds.center;
            radius = bounds.extents.magnitude;
            if (!(radius > 0f) || roll == null || roll.Length < 2)
                throw new InvalidDataException("Dimensões ou eixos inválidos.");
            var parts = car.GetComponentsInChildren<Transform>(true);
            var points = new Dictionary<string, Vector3>(StringComparer.Ordinal);
            foreach (string tag in roll)
            {
                if (tag == null || !tag.StartsWith(WheelPrefix, StringComparison.Ordinal))
                    throw new InvalidDataException("Identificador de roda inválido.");
                var wheel = parts.SingleOrDefault(t => t.name == tag);
                var hub = wheel == null ? null : wheel.parent;
                string suffix = tag.Substring(WheelPrefix.Length);
                if (hub == null || hub.name != "Axle_" + suffix || points.ContainsKey(suffix))
                    throw new InvalidDataException("Confira o eixo de " + tag);
                pivots.Add((hub, wheel, hub.rotation, wheel.rotation, suffix.StartsWith("F", StringComparison.Ordinal)));
                points.Add(suffix, Vector3.ProjectOnPlane(wheel.position, Vector3.up));
            }

            Vector3 front, side;
            if (points.TryGetValue("F", out var f) && points.TryGetValue("R", out var r))
            {
                // A roda do sidecar é deslocada. Só as duas rodas da moto definem o rumo.
                front = (f - r).normalized;
                side = Vector3.Cross(front, Vector3.up);
                if (points.TryGetValue("Side", out var auxiliary) && Vector3.Dot(side, auxiliary - f) < 0f)
                    side = -side;
            }
            else if (points.TryGetValue("FL", out var fl) && points.TryGetValue("FR", out var fr))
            {
                side = (fl - fr).normalized;
                // O semilagarta tem apenas o eixo dianteiro articulado. As esteiras são estáticas.
                Vector3 rear = points.TryGetValue("RL", out var rl) && points.TryGetValue("RR", out var rr)
                    ? (rl + rr) * 0.5f : Vector3.ProjectOnPlane(target, Vector3.up);
                front = Vector3.ProjectOnPlane((fl + fr) * 0.5f - rear, side).normalized;
            }
            else throw new InvalidDataException("Não foi possível identificar o eixo dianteiro.");
            if (Vector3.Cross(front, side).sqrMagnitude < 0.9f)
                throw new InvalidDataException("Os pivôs não definem uma orientação válida.");
            rollAxis = Vector3.Cross(Vector3.up, front);
            initialOffset = (front * 1.31f + side * 1.77f + Vector3.up * 0.46f).normalized * (3.1f * radius);
            ResetView();
        }

        private void ResetView()
        {
            offset = initialOffset;
            steering = spin = 0f;
            ApplyWheels();
        }

        private void ApplyWheels()
        {
            foreach (var p in pivots)
            {
                if (p.Hub == null || p.Wheel == null) continue;
                var turn = Quaternion.AngleAxis(p.Front ? steering : 0f, Vector3.up);
                p.Hub.rotation = turn * p.HubRest;
                // A pinça fica no cubo. Apenas a malha filha acompanha a rolagem.
                p.Wheel.rotation = turn * Quaternion.AngleAxis(spin, rollAxis) * p.WheelRest;
            }
            Repaint();
        }

        private void OnGUI()
        {
            using (new EditorGUILayout.HorizontalScope(EditorStyles.toolbar))
            {
                if (names.Length > 0)
                {
                    int choice = EditorGUILayout.Popup(selected, names, EditorStyles.toolbarPopup, GUILayout.Width(205));
                    if (choice != selected)
                    {
                        selected = choice;
                        Reload(false);
                        GUIUtility.ExitGUI();
                    }
                    GUILayout.Label($"{selected + 1}/{names.Length}", EditorStyles.miniLabel);
                }
                GUILayout.FlexibleSpace();
                if (preview != null && GUILayout.Button("Restaurar", EditorStyles.toolbarButton)) ResetView();
                if (GUILayout.Button("Recarregar", EditorStyles.toolbarButton))
                {
                    Reload(true);
                    GUIUtility.ExitGUI();
                }
            }
            if (preview == null)
            {
                EditorGUILayout.HelpBox(error ?? "Carregando veículos…", MessageType.Error);
                return;
            }
            GUILayout.Label(stats, EditorStyles.miniLabel);
            EditorGUI.BeginChangeCheck();
            steering = EditorGUILayout.Slider("Direção dianteira (°)", steering, -15f, 15f);
            spin = EditorGUILayout.Slider("Rotação das rodas (°)", spin, 0f, 360f);
            if (EditorGUI.EndChangeCheck()) ApplyWheels();
            Rect rect = GUILayoutUtility.GetRect(1, 1, GUILayout.ExpandWidth(true), GUILayout.ExpandHeight(true));
            Event ev = Event.current;
            if (rect.Contains(ev.mousePosition) && ev.type == EventType.MouseDrag && ev.button == 0)
            {
                Vector3 heading = Quaternion.AngleAxis(ev.delta.x * 0.35f, Vector3.up)
                    * Vector3.ProjectOnPlane(offset, Vector3.up).normalized;
                float pitch = Mathf.Clamp(Mathf.Asin(offset.normalized.y) * Mathf.Rad2Deg + ev.delta.y * 0.3f, -80f, 88f);
                offset = Quaternion.AngleAxis(-pitch, Vector3.Cross(Vector3.up, heading)) * heading * offset.magnitude;
                ev.Use();
                Repaint();
            }
            if (rect.Contains(ev.mousePosition) && ev.type == EventType.ScrollWheel)
            {
                offset = offset.normalized * Mathf.Clamp(offset.magnitude * Mathf.Exp(ev.delta.y * 0.055f), radius * 0.5f, radius * 12f);
                ev.Use();
                Repaint();
            }
            if (ev.type != EventType.Repaint || rect.width < 1f || rect.height < 1f) return;
            Camera camera = preview.camera;
            camera.transform.SetPositionAndRotation(target + offset, Quaternion.LookRotation(-offset));
            camera.fieldOfView = 2f * Mathf.Atan(Mathf.Max(0.275f, 0.393f * rect.height / rect.width)) * Mathf.Rad2Deg;
            preview.BeginPreview(rect, GUIStyle.none);
            Texture frame;
            try { preview.Render(urp, false); }
            finally { frame = preview.EndPreview(); }
            GUI.DrawTexture(rect, frame, ScaleMode.StretchToFill, false);
            GUI.Label(new Rect(rect.x + 8, rect.y + 6, rect.width - 16, 20),
                "Arraste para girar • Use a roda do mouse para aproximar", EditorStyles.whiteMiniLabel);
        }
    }
}
#endif
