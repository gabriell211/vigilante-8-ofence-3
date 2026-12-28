using System;
using System.Linq;
using UnityEngine;
using UnityEngine.Rendering;
using Vigilante8.Content;

namespace Vigilante8.Gameplay
{
    /// <summary>
    /// Render-only garage. Selecting a remodel never promotes it to a match prefab.
    /// </summary>
    public sealed class Offence3VehicleShowroom : MonoBehaviour
    {
        private const int PreviewLayer = 30;
        private static readonly Vector3 PreviewCenter = new Vector3(0f, -10000f, 0f);
        private RenderTexture previewTexture;
        private GameObject stage, pivot, vehicle;
        private Camera previewCamera;
        private ShowroomRemodel remodel;
        private Material shadow;
        private Texture2D shadowMask;
        private Mesh shadowPlane;
        private Cubemap studioMap;
        private string selectedId, selectedGame, selectedAsset;
        private bool active, rotating = true;
        private float rotationAngle;
        private Quaternion facing;

        public RenderTexture Texture => previewTexture;
        public bool IsRemodel => vehicle != null && remodel != null;
        public bool CanRepaint => IsRemodel && remodel.CanRepaint;

        private void Awake()
        {
            // UI Toolkit holds this reference for the life of the menu. Allocate
            // its GPU storage only while there is a model on screen.
            previewTexture = new RenderTexture(1440, 810, 24, RenderTextureFormat.ARGB32)
            {
                name = "Offence3 Garage Preview",
                antiAliasing = 2,
                useMipMap = false
            };
        }

        public void SetVisible(bool visible)
        {
            active = visible;
            if (!visible)
            {
                ClearVehicle();
                if (previewTexture != null && previewTexture.IsCreated()) previewTexture.Release();
                return;
            }
            if (vehicle == null || previewCamera == null) return;
            if (!previewTexture.IsCreated() && !previewTexture.Create())
            {
                Debug.LogWarning("Unable to allocate the garage render target.");
                ClearVehicle();
                return;
            }
            previewCamera.targetTexture = previewTexture;
            previewCamera.enabled = visible && vehicle != null;
            stage.SetActive(true);
        }

        public bool ShowOfficialVehicle(VehicleEntry descriptor)
        {
            if (descriptor == null || string.IsNullOrWhiteSpace(descriptor.id) ||
                string.IsNullOrWhiteSpace(descriptor.assetId))
            {
                ClearVehicle();
                return false;
            }
            if (vehicle != null && selectedId == descriptor.id && selectedGame == descriptor.game &&
                selectedAsset == descriptor.assetId) return true;

            ClearVehicle();
            try
            {
                remodel = ShowroomRemodel.Load(descriptor);
                if (remodel != null) return Prepare(descriptor, remodel.Source);
            }
            catch (Exception ex)
            {
                Debug.LogWarning("Remodel preview unavailable for " + descriptor.id + ": " + ex.Message);
                ClearVehicle();
            }

            GameObject source = CatalogRepository.LoadVehiclePrefab(descriptor);
            if (source == null || source.GetComponent<LegacyVehiclePlaytest>() != null) return false;
            var identity = source.GetComponent<OfficialAssetIdentity>();
            if (identity == null || !identity.Matches(descriptor.id, descriptor.game) ||
                source.GetComponent<VehicleDrive>() == null) return false;

            try { return Prepare(descriptor, source); }
            catch (Exception ex)
            {
                Debug.LogWarning("Official showroom unavailable for " + descriptor.id + ": " + ex.Message);
                ClearVehicle();
                return false;
            }
        }

        private static GameObject Child(string label, Transform parent)
        {
            var child = new GameObject(label) { layer = PreviewLayer };
            child.transform.SetParent(parent, false);
            return child;
        }

        private bool Prepare(VehicleEntry descriptor, GameObject source)
        {
            // The hierarchy stays inactive until scripts, colliders and extra
            // cameras have been disabled, including on the official fallback.
            stage = new GameObject("Offence3 Garage") { layer = PreviewLayer };
            stage.SetActive(false);
            pivot = Child("Vehicle turntable", stage.transform);
            vehicle = Instantiate(source, pivot.transform, false);
            vehicle.transform.localPosition = Vector3.zero;
            foreach (var item in vehicle.GetComponentsInChildren<Transform>(true))
                item.gameObject.layer = PreviewLayer;
            foreach (var behaviour in vehicle.GetComponentsInChildren<Behaviour>(true))
                behaviour.enabled = false;
            foreach (Rigidbody body in vehicle.GetComponentsInChildren<Rigidbody>(true))
            {
                body.isKinematic = true;
                body.useGravity = false;
                body.detectCollisions = false;
            }
            foreach (Collider collider in vehicle.GetComponentsInChildren<Collider>(true))
                collider.enabled = false;

            var renderers = vehicle.GetComponentsInChildren<Renderer>(true)
                .Where(r => r.enabled && (r is MeshRenderer || r is SkinnedMeshRenderer)).ToArray();
            if (renderers.Length == 0) throw new InvalidOperationException("No vehicle geometry");
            foreach (Renderer renderer in renderers)
            {
                var slots = renderer.sharedMaterials;
                if (slots.Length == 0 || slots.Any(m => m == null))
                    throw new InvalidOperationException("Incomplete vehicle materials");
            }
            remodel?.Apply(renderers);
            var bounds = Measure(renderers);
            float cameraSide = -1f;
            var front = remodel != null ? remodel.Forward(vehicle, bounds.center, out cameraSide) : vehicle.transform.forward;
            vehicle.transform.localPosition -= bounds.center;
            facing = Quaternion.Inverse(Quaternion.LookRotation(front, Vector3.up));
            rotationAngle = 0f;
            pivot.transform.localRotation = facing;
            bounds = Measure(renderers);
            SetupStudio(bounds, cameraSide);
            stage.transform.position = PreviewCenter;
            selectedId = descriptor.id;
            selectedGame = descriptor.game;
            selectedAsset = descriptor.assetId;
            if (active) SetVisible(true);
            return vehicle != null;
        }

        // Renderer.bounds may not have updated yet on an inactive import.
        internal static Bounds Measure(Renderer[] renderers)
        {
            Bounds result = default;
            bool first = true;
            foreach (var item in renderers)
            {
                var bounds = item.localBounds;
                for (int i = 0; i < 8; ++i)
                {
                    var corner = new Vector3((i & 1) == 0 ? bounds.min.x : bounds.max.x,
                        (i & 2) == 0 ? bounds.min.y : bounds.max.y,
                        (i & 4) == 0 ? bounds.min.z : bounds.max.z);
                    Vector3 world = item.transform.TransformPoint(corner);
                    if (first) result = new Bounds(world, Vector3.zero);
                    else result.Encapsulate(world);
                    first = false;
                }
            }
            if (!(result.size.sqrMagnitude > 0.001f && result.size.sqrMagnitude < 10000f) ||
                !(result.size.x > 0f && result.size.y > 0f && result.size.z > 0f))
                throw new InvalidOperationException("Invalid vehicle bounds");
            return result;
        }

        private void SetupStudio(Bounds bounds, float cameraSide)
        {
            var cameraObject = Child("Garage camera", stage.transform);
            previewCamera = cameraObject.AddComponent<Camera>();
            previewCamera.enabled = false;
            previewCamera.clearFlags = CameraClearFlags.SolidColor;
            // The UI layer holds the static hangar plate. Preserve alpha for the
            // moving body, glass and contact shadow above it.
            previewCamera.backgroundColor = Color.clear;
            previewCamera.allowHDR = false;
            previewCamera.fieldOfView = 30f;
            previewCamera.aspect = 16f / 9f;
            previewCamera.depth = -5f;
            previewCamera.useOcclusionCulling = false;
            previewCamera.cullingMask = 1 << PreviewLayer;

            // Fit the swept wheelbase at every angle, including the long limousine.
            var extents = bounds.extents;
            float radius = new Vector2(extents.x, extents.z).magnitude;
            var eye = new Vector3(cameraSide * 1.77f, 0.46f, 1.31f).normalized;
            float slope = Mathf.Tan(previewCamera.fieldOfView * Mathf.Deg2Rad * 0.5f);
            float horizontal = radius / Mathf.Sin(Mathf.Atan(slope * previewCamera.aspect));
            float vertical = radius + (extents.y + radius * eye.y) / slope;
            float distance = Mathf.Max(horizontal, vertical) * 1.05f;
            cameraObject.transform.localPosition = eye * distance;
            cameraObject.transform.localRotation = Quaternion.LookRotation(-eye);
            previewCamera.nearClipPlane = distance * 0.018f;
            previewCamera.farClipPlane = distance * 3f;

            // Local lights stay far outside the playing area even on pipelines
            // that ignore per-object light masks for some rendering paths.
            Spot("Warm key", new Vector3(cameraSide * 1.35f, 1.94f, 1.71f), new Color(1f, 0.89f, 0.76f), 2.85f, radius);
            Spot("Blue rim", new Vector3(cameraSide * -1.06f, 1.5f, -1.76f), new Color(0.55f, 0.75f, 1f), 3.9f, radius);
            Spot("Side fill", new Vector3(cameraSide * 1.8f, 0.64f, -1.14f), new Color(0.76f, 0.87f, 1f), 1.45f, radius);
            AddReflections(radius);
            AddContactShadow(bounds);
        }

        private void Spot(string label, Vector3 position, Color color, float strength, float radius)
        {
            var lamp = Child(label, stage.transform).AddComponent<Light>();
            lamp.type = LightType.Spot;
            lamp.transform.localPosition = position * radius;
            lamp.transform.localRotation = Quaternion.LookRotation(-position);
            lamp.spotAngle = 83f;
            lamp.innerSpotAngle = 58f;
            lamp.range = 4.6f * radius;
            lamp.color = color;
            lamp.intensity = GraphicsSettings.currentRenderPipeline == null
                ? strength * 6f : strength * position.sqrMagnitude * radius * radius;
            lamp.cullingMask = 1 << PreviewLayer;
            lamp.shadows = LightShadows.None;
        }

        private static Vector3 Direction(CubemapFace face, float u, float v)
        {
            return face switch
            {
                CubemapFace.PositiveX => new Vector3(1, -v, -u),
                CubemapFace.NegativeX => new Vector3(-1, -v, u),
                CubemapFace.PositiveY => new Vector3(u, 1, v),
                CubemapFace.NegativeY => new Vector3(u, -1, -v),
                CubemapFace.PositiveZ => new Vector3(u, -v, 1),
                _ => new Vector3(-u, -v, -1)
            };
        }

        private void AddReflections(float radius)
        {
            // Synthetic strip lights for moving highlights on paint and chrome.
            // The custom probe avoids rendering six additional views every frame.
            const int size = 32;
            studioMap = new Cubemap(size, TextureFormat.RGBA32, true) { name = "Garage strip lights" };
            var pixels = new Color[size * size];
            for (int face = 0; face < 6; ++face)
            {
                for (int i = 0; i < pixels.Length; ++i)
                {
                    var d = Direction((CubemapFace)face, (i % size + 0.5f) * 2f / size - 1f,
                        (i / size + 0.5f) * 2f / size - 1f).normalized;
                    float ceiling = Mathf.SmoothStep(0.07f, 0.39f, Mathf.Clamp01(d.y));
                    float strip = Mathf.SmoothStep(1f, 0f, Mathf.Abs(d.y - 0.39f) / 0.092f);
                    float overhead = d.y > 0.5f ? Mathf.SmoothStep(1f, 0f,
                        Mathf.Abs(Mathf.Abs(d.x) - 0.37f) / 0.095f) : 0f;
                    pixels[i] = Color.Lerp(new Color(ceiling * 0.79f, ceiling * 0.89f, ceiling),
                        new Color(0.97f, 0.97f, 1f), Mathf.Max(strip, overhead));
                }
                studioMap.SetPixels(pixels, (CubemapFace)face);
            }
            studioMap.Apply(true, true);
            var probe = Child("Garage reflection", stage.transform).AddComponent<ReflectionProbe>();
            probe.mode = ReflectionProbeMode.Custom;
            probe.customBakedTexture = studioMap;
            probe.size = Vector3.one * (4.5f * radius);
            probe.cullingMask = 1 << PreviewLayer;
            probe.intensity = 1.15f;
            probe.importance = 10;
        }

        private void AddContactShadow(Bounds bounds)
        {
            bool universal = GraphicsSettings.currentRenderPipeline != null;
            var shader = Shader.Find(universal ? "Universal Render Pipeline/Lit" : "Standard");
            if (shader == null) return;
            const int size = 64;
            shadowMask = new Texture2D(size, size, TextureFormat.RGBA32, false)
            {
                name = "Soft contact mask", wrapMode = TextureWrapMode.Clamp
            };
            var pixels = new Color[size * size];
            for (int i = 0; i < pixels.Length; i++)
            {
                float u = (i % size + 0.5f) * 2f / size - 1f;
                float v = (i / size + 0.5f) * 2f / size - 1f;
                float opacity = Mathf.Clamp01(1f - u * u - v * v);
                pixels[i] = new Color(0, 0, 0, Mathf.SmoothStep(0f, 0.94f, opacity));
            }
            shadowMask.SetPixels(pixels);
            shadowMask.Apply(false, true);
            shadow = new Material(shader) { name = "Garage contact shadow" };
            ShowroomRemodel.Transparent(shadow, universal);
            shadow.SetTexture(universal ? "_BaseMap" : "_MainTex", shadowMask);
            shadow.SetFloat(universal ? "_Smoothness" : "_Glossiness", 0f);
            shadow.EnableKeyword("_SPECULARHIGHLIGHTS_OFF");
            shadow.EnableKeyword("_ENVIRONMENTREFLECTIONS_OFF");
            float x = bounds.extents.x * 1.55f;
            float z = bounds.extents.z * 1.32f;
            shadowPlane = new Mesh
            {
                name = "Garage shadow receiver",
                vertices = new[] { new Vector3(-x, 0, -z), new Vector3(-x, 0, z),
                    new Vector3(x, 0, z), new Vector3(x, 0, -z) },
                uv = new[] { Vector2.zero, Vector2.up, Vector2.one, Vector2.right },
                triangles = new[] { 0, 1, 2, 0, 2, 3 }
            };
            shadowPlane.RecalculateNormals();
            shadowPlane.RecalculateTangents();
            var floor = Child("Shadow", pivot.transform);
            floor.transform.SetLocalPositionAndRotation(Vector3.up * (bounds.min.y - 0.002f),
                Quaternion.Inverse(facing));
            floor.AddComponent<MeshFilter>().sharedMesh = shadowPlane;
            var renderer = floor.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = shadow;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            renderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
        }

        public void SetPaint(Color? srgb) => remodel?.SetPaint(srgb);
        public void SetRotation(bool enabled) => rotating = enabled;

        public void Turn(float degrees)
        {
            if (pivot == null || float.IsNaN(degrees) || float.IsInfinity(degrees)) return;
            rotationAngle = Mathf.Repeat(rotationAngle + degrees, 360f);
            pivot.transform.localRotation = Quaternion.Euler(0f, rotationAngle, 0f) * facing;
        }

        private void Update()
        {
            if (active && rotating && vehicle != null) Turn(16f * Time.unscaledDeltaTime);
        }

        private void ClearVehicle()
        {
            if (previewCamera != null)
            {
                previewCamera.enabled = false;
                previewCamera.targetTexture = null;
            }
            if (stage != null)
            {
                stage.SetActive(false);
                Destroy(stage);
            }
            remodel?.Release();
            remodel = null;
            if (studioMap != null) Destroy(studioMap);
            if (shadow != null) Destroy(shadow);
            if (shadowMask != null) Destroy(shadowMask);
            if (shadowPlane != null) Destroy(shadowPlane);
            studioMap = null;
            shadow = null;
            shadowMask = null;
            shadowPlane = null;
            previewCamera = null;
            stage = pivot = vehicle = null;
            selectedId = selectedGame = selectedAsset = null;
        }

        private void OnDisable() => SetVisible(false);

        private void OnDestroy()
        {
            ClearVehicle();
            if (previewTexture == null) return;
            previewTexture.Release();
            Destroy(previewTexture);
            previewTexture = null;
        }
    }
}
