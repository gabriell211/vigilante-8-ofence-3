using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace Vigilante8.Gameplay
{
    /// <summary>Short-lived strokes in world space. One shared material and a bounded pool per battle.</summary>
    internal sealed class WeaponEffectsVisuals
    {
        private const int MaxLines = 224;
        private const int Segments = 28;
        private sealed class Stroke
        {
            public LineRenderer line;
            public float width, born, duration;
        }

        private readonly Transform root;
        private readonly List<Stroke> pool = new();
        private readonly Material material;
        private readonly MaterialPropertyBlock properties;
        private readonly int colorKey;
        private int cursor;

        public WeaponEffectsVisuals(Transform root)
        {
            this.root = root;
            if (SystemInfo.graphicsDeviceType == GraphicsDeviceType.Null) return;
            var shader = GraphicsSettings.currentRenderPipeline != null
                ? Shader.Find("Universal Render Pipeline/Unlit") : Shader.Find("Unlit/Color");
            if (shader == null || !shader.isSupported)
                shader = Shader.Find(GraphicsSettings.currentRenderPipeline != null
                    ? "Universal Render Pipeline/Lit" : "Standard");
            if (shader == null || !shader.isSupported) return;
            material = new Material(shader) { name = "Battle illumination", hideFlags = HideFlags.DontSave };
            colorKey = Shader.PropertyToID(material.HasProperty("_BaseColor") ? "_BaseColor" : "_Color");
            if (material.HasProperty("_EmissionColor")) material.EnableKeyword("_EMISSION");
            properties = new MaterialPropertyBlock();
        }

        private LineRenderer Rent(Color tint, float width, float duration, int points, bool closed)
        {
            if (material == null) return null;
            Stroke item = null;
            for (int i = 0; i < pool.Count; i++)
            {
                var candidate = pool[(cursor + i) % pool.Count];
                if (candidate.line.enabled) continue;
                item = candidate;
                break;
            }
            if (item == null && pool.Count < MaxLines)
            {
                var go = new GameObject("Combat light") { layer = root.gameObject.layer };
                go.transform.SetParent(root, false);
                var line = go.AddComponent<LineRenderer>();
                line.useWorldSpace = true;
                line.sharedMaterial = material;
                line.shadowCastingMode = ShadowCastingMode.Off;
                line.receiveShadows = false;
                line.numCapVertices = 3;
                line.numCornerVertices = 2;
                item = new Stroke { line = line };
                pool.Add(item);
            }
            item ??= pool[cursor];
            cursor = (cursor + 1) % pool.Count;
            item.width = width;
            item.born = Time.time;
            item.duration = duration;
            item.line.loop = closed;
            item.line.positionCount = points;
            item.line.widthMultiplier = width;
            properties.SetColor(colorKey, tint);
            if (material.HasProperty("_EmissionColor")) properties.SetColor("_EmissionColor", tint);
            item.line.SetPropertyBlock(properties);
            item.line.enabled = true;
            return item.line;
        }

        public void Beam(Vector3 start, Vector3 end, Color tint, float width = 0.12f, float duration = 0.1f)
        {
            var line = Rent(tint, width, duration, 2, false);
            if (line == null) return;
            line.SetPosition(0, start);
            line.SetPosition(1, end);
        }

        public void Ring(Vector3 center, float radius, Color tint, float duration = 0.24f, float width = 0.14f)
        {
            var line = Rent(tint, width, duration, Segments, true);
            if (line == null) return;
            for (int n = 0; n < Segments; ++n)
            {
                float angle = n * Mathf.PI * 2f / Segments;
                line.SetPosition(n, center + new Vector3(Mathf.Cos(angle), 0, Mathf.Sin(angle)) * radius);
            }
        }

        public void Discharge(Vector3 start, Vector3 end, Color tint)
        {
            var arc = Rent(tint, 0.25f, 0.32f, 13, false);
            if (arc == null) return;
            var side = Vector3.Cross(Vector3.up, end - start).normalized;
            arc.SetPosition(0, start);
            arc.SetPosition(12, end);
            for (int i = 1; i < 12; ++i)
            {
                float t = i / 12f;
                var jitter = side * Mathf.Sin(i * 8.7f) + Vector3.up * Mathf.Cos(i * 3.3f);
                arc.SetPosition(i, Vector3.Lerp(start, end, t) + jitter * (0.62f * Mathf.Sin(t * Mathf.PI)));
            }
        }

        public void Flash(Vector3 center, Color tint)
        {
            // Alternating heights break up the expanding ring without a particle texture.
            for (int i = 0; i < 7; ++i)
            {
                float angle = i * Mathf.PI * 2f / 7f;
                var ray = new Vector3(Mathf.Cos(angle), 0.5f + i % 3 * 0.43f, Mathf.Sin(angle));
                Beam(center + ray * 0.2f, center + ray * 1.28f, tint, 0.16f, 0.18f);
            }
        }

        public void Tick()
        {
            foreach (var item in pool)
            {
                if (!item.line.enabled) continue;
                float t = (Time.time - item.born) / item.duration;
                if (t >= 1f) item.line.enabled = false;
                else item.line.widthMultiplier = item.width * (1f - t * t);
            }
        }

        public void Release()
        {
            if (material != null) Object.Destroy(material);
            foreach (var item in pool)
                if (item.line != null) Object.Destroy(item.line.gameObject);
            pool.Clear();
        }
    }
}
