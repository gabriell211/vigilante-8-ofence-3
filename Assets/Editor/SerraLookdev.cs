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
    public sealed class SerraLookdev : EditorWindow
    {
        private const string Folder = "Assets/Art/Serra/";
        private readonly Dictionary<string, Material> materials = new Dictionary<string, Material>();
        private PreviewRenderUtility preview;
        private string error;
        private bool urp;
        private Vector3 target, initialOffset, offset, wheelAxis;
        private float steering, spin;
        private readonly List<(Transform Hub, Transform Wheel, Quaternion Rest, bool Front)> corners = new();

        [Serializable] private class Palette { public Swatch[] materials = null; }
        [Serializable] private class Swatch
        {
            public string name = null;
            public float[] color = null, emission = null;
            public float metallic = 0f, smoothness = 0.5f;
        }

        [MenuItem("Ferramentas/Serra Seca/Abrir estudo 3D")]
        public static void Open()
        {
            GetWindow<SerraLookdev>("Brasa GT • Serra Seca").minSize = new Vector2(460, 300);
        }

        private void OnEnable() => Reload();
        private void OnDisable() => ReleasePreview();

        private void ReleasePreview()
        {
            corners.Clear();
            steering = spin = 0;
            preview?.Cleanup();
            preview = null;
            foreach (Material mat in materials.Values) DestroyImmediate(mat);
            materials.Clear();
        }

        private void Reload()
        {
            ReleasePreview();
            error = null;
            try
            {
                urp = GraphicsSettings.currentRenderPipeline is UniversalRenderPipelineAsset;
                if (!urp && GraphicsSettings.currentRenderPipeline != null)
                    throw new InvalidOperationException("Escolha o pipeline Universal (URP) para abrir o estudo.");
                LoadPalette();
                // A cena de prévia fica fora da hierarquia e não participa do salvamento do projeto.
                preview = new PreviewRenderUtility { ambientColor = new Color(0.5f, 0.55f, 0.62f) };
                var car = LoadModel("BrasaGT.fbx");
                LoadModel("SerraSeca.fbx");
                FrameCar(car);
                var camera = preview.camera;
                camera.clearFlags = CameraClearFlags.SolidColor;
                camera.backgroundColor = new Color(0.63f, 0.78f, 0.9f);
                camera.nearClipPlane = 0.08f;
                camera.farClipPlane = 1500f;
                var sun = preview.lights[0];
                sun.transform.rotation = Quaternion.LookRotation(-initialOffset.normalized - Vector3.up * 0.65f);
                sun.intensity = 1.55f;
                sun.color = new Color(1f, 0.91f, 0.78f);
                sun.shadows = LightShadows.Soft;
                var fill = preview.lights[1];
                fill.transform.rotation = Quaternion.LookRotation(initialOffset.normalized - Vector3.up);
                fill.intensity = 0.55f;
                fill.color = new Color(0.68f, 0.8f, 1f);
            }
            catch (Exception ex)
            {
                ReleasePreview();
                ReleasePreview();
                error = ex.Message;
            }
        }

        private void LoadPalette()
        {
            var json = AssetDatabase.LoadAssetAtPath<TextAsset>(Folder + "palette.json");
            var entries = json == null ? null : JsonUtility.FromJson<Palette>(json.text)?.materials;
            if (entries == null || entries.Length == 0) throw new InvalidDataException("Paleta ausente ou vazia.");
            var shader = Shader.Find(urp ? "Universal Render Pipeline/Lit" : "Standard");
            if (shader == null) throw new InvalidOperationException("Shader de iluminação indisponível.");
            foreach (var swatch in entries)
            {
                if (swatch == null || string.IsNullOrWhiteSpace(swatch.name) || materials.ContainsKey(swatch.name)
                    || swatch.color?.Length != 4 || swatch.emission?.Length != 3)
                    throw new InvalidDataException("Material inválido ou duplicado em palette.json.");
                var mat = new Material(shader) { name = swatch.name, hideFlags = HideFlags.HideAndDontSave };
                materials.Add(swatch.name, mat);
                // SetColor espera sRGB para a cor base. A emissão HDR usa valores lineares.
                var c = swatch.color;
                mat.SetColor(urp ? "_BaseColor" : "_Color", new Color(c[0], c[1], c[2], c[3]).gamma);
                mat.SetFloat("_Metallic", Mathf.Clamp01(swatch.metallic));
                mat.SetFloat(urp ? "_Smoothness" : "_Glossiness", Mathf.Clamp01(swatch.smoothness));
                var e = swatch.emission;
                var emission = new Color(e[0], e[1], e[2]);
                if (emission.maxColorComponent <= 0f) continue;
                mat.EnableKeyword("_EMISSION");
                mat.SetColor("_EmissionColor", QualitySettings.activeColorSpace == ColorSpace.Linear
                    ? emission : emission.gamma);
            }
        }

        private GameObject LoadModel(string file)
        {
            var asset = AssetDatabase.LoadAssetAtPath<GameObject>(Folder + file);
            if (asset == null) throw new FileNotFoundException("Modelo ausente em " + Folder + file);
            var instance = preview.InstantiatePrefabInScene(asset);
            instance.transform.position = Vector3.zero;
            foreach (var renderer in instance.GetComponentsInChildren<Renderer>(true))
            {
                var slots = renderer.sharedMaterials;
                for (int i = 0; i < slots.Length; i++)
                {
                    string key = slots[i] == null ? "" : slots[i].name;
                    if (!materials.TryGetValue(key, out slots[i]))
                        throw new InvalidDataException($"Sem cor para '{key}' em {file} ({renderer.name}).");
                }
                renderer.sharedMaterials = slots;
            }
            return instance;
        }

        private void FrameCar(GameObject car)
        {
            var parts = car.GetComponentsInChildren<Transform>(true);
            Vector3 Wheel(string name)
            {
                var part = parts.FirstOrDefault(t => t.name == name);
                if (part == null) throw new InvalidDataException("Pivô de roda ausente em BrasaGT.fbx — " + name);
                var hub = part.parent;
                if (hub == null || hub.name != name.Replace("Wheel_", "Axle_"))
                    throw new InvalidDataException("Confira a hierarquia de " + name);
                corners.Add((hub, part, hub.rotation, name.StartsWith("Wheel_F", StringComparison.Ordinal)));
                return Vector3.ProjectOnPlane(part.position, Vector3.up);
            }
            var fl = Wheel("Wheel_FL");
            var fr = Wheel("Wheel_FR");
            var rl = Wheel("Wheel_RL");
            var rr = Wheel("Wheel_RR");
            var front = (fl + fr - rl - rr).normalized;
            var side = (fl + rl - fr - rr).normalized;
            if (Vector3.Cross(front, side).sqrMagnitude < 0.9f)
                throw new InvalidDataException("Confira os quatro pivôs de roda do Brasa GT.");
            wheelAxis = side;
            target = (fl + fr + rl + rr) * 0.25f + Vector3.up;
            offset = initialOffset = front * 6.5f + side * 8f + Vector3.up * 0.44f;
        }

        private void OnGUI()
        {
            using (new EditorGUILayout.HorizontalScope(EditorStyles.toolbar))
            {
                if (GUILayout.Button("Enquadrar carro", EditorStyles.toolbarButton)) offset = initialOffset;
                if (GUILayout.Button("Vista aérea", EditorStyles.toolbarButton))
                    offset = Vector3.up * 75f + initialOffset;
                if (GUILayout.Button("Recarregar", EditorStyles.toolbarButton))
                {
                    Reload();
                    GUIUtility.ExitGUI();
                }
                GUILayout.FlexibleSpace();
                GUILayout.Label("Arraste para girar • Rolagem para zoom", EditorStyles.miniLabel);
            }
            if (preview == null)
            {
                EditorGUILayout.HelpBox(error, MessageType.Error);
                return;
            }
            if (!urp)
                EditorGUILayout.HelpBox("Prévia com Standard. Ative a URP e recarregue para usar Lit.", MessageType.Info);
            EditorGUI.BeginChangeCheck();
            steering = EditorGUILayout.Slider("Direção dianteira (°)", steering, -15f, 15f);
            spin = EditorGUILayout.Slider("Rotação das rodas (°)", spin, 0f, 360f);
            if (EditorGUI.EndChangeCheck())
            {
                foreach (var corner in corners)
                {
                    var turn = Quaternion.AngleAxis(corner.Front ? steering : 0f, Vector3.up);
                    corner.Hub.rotation = turn * corner.Rest;
                    // A pinça acompanha a direção, mas só a roda gira ao redor do semieixo.
                    corner.Wheel.rotation = turn * Quaternion.AngleAxis(spin, wheelAxis) * corner.Rest;
                }
                Repaint();
            }
            Rect rect = GUILayoutUtility.GetRect(1, 1, GUILayout.ExpandWidth(true), GUILayout.ExpandHeight(true));
            Event ev = Event.current;
            if (rect.Contains(ev.mousePosition) && ev.type == EventType.MouseDrag && ev.button == 0)
            {
                Vector3 heading = Quaternion.AngleAxis(ev.delta.x * 0.35f, Vector3.up)
                    * Vector3.ProjectOnPlane(offset, Vector3.up).normalized;
                float pitch = Mathf.Clamp(Mathf.Asin(offset.normalized.y) * Mathf.Rad2Deg + ev.delta.y * 0.3f, 0f, 88f);
                offset = Quaternion.AngleAxis(-pitch, Vector3.Cross(Vector3.up, heading)) * heading * offset.magnitude;
                ev.Use();
                Repaint();
            }
            if (rect.Contains(ev.mousePosition) && ev.type == EventType.ScrollWheel)
            {
                offset = offset.normalized * Mathf.Clamp(offset.magnitude * Mathf.Exp(ev.delta.y * 0.055f), 3f, 400f);
                ev.Use();
                Repaint();
            }
            if (ev.type != EventType.Repaint || rect.width < 1f || rect.height < 1f) return;
            Camera camera = preview.camera;
            camera.transform.SetPositionAndRotation(target + offset, Quaternion.LookRotation(-offset));
            camera.fieldOfView = 2f * Mathf.Atan(0.36f * rect.height / rect.width) * Mathf.Rad2Deg;
            preview.BeginPreview(rect, GUIStyle.none);
            Texture frame;
            try { preview.Render(urp, false); }
            finally { frame = preview.EndPreview(); }
            GUI.DrawTexture(rect, frame, ScaleMode.StretchToFill, false);
        }
    }
}
#endif
