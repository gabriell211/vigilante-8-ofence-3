using UnityEngine;
using UnityEngine.Rendering;

namespace Vigilante8.Gameplay
{
    public sealed partial class ArenaDestruction
    {
        // The fragments are cosmetic. No added rigidbodies or colliders to intercept weapons.
        private struct Chip
        {
            public Transform body;
            public Vector3 velocity, spin, size;
            public float remaining;
        }

        private readonly Chip[] chips = new Chip[96];
        private readonly System.Random debris = new();
        private int nextChip;
        private Mesh shard;
        private Material chipSurface;

        private Transform NewChip()
        {
            if (shard == null)
            {
                var shader = Resources.Load<Shader>("Scenery/Landscape");
                if (shader == null || !shader.isSupported) return null;
                chipSurface = new Material(shader) { name = "Fragmentos", hideFlags = HideFlags.DontSave };
                shard = new Mesh
                {
                    name = "Lascas",
                    vertices = new[] { new Vector3(-.7f, -.18f, -.4f), new Vector3(.82f, -.12f, -.36f),
                        new Vector3(.24f, .33f, .16f), new Vector3(-.32f, -.1f, .7f) },
                    colors32 = new Color32[] { new(85,68,54,255), new(184,153,116,255),
                        new(148,137,118,255), new(66,59,53,255) },
                    triangles = new[] { 0,1,3, 0,2,1, 1,2,3, 3,2,0 }
                };
                shard.RecalculateNormals();
            }
            var obj = new GameObject("Estilhaço");
            obj.transform.SetParent(transform, false);
            obj.AddComponent<MeshFilter>().sharedMesh = shard;
            var renderer = obj.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = chipSurface;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            return obj.transform;
        }

        private float Scatter(float scale) => (float)(debris.NextDouble() * 2 - 1) * scale;

        private void ThrowChips(Vector3 point, ArenaBreakable item, int number)
        {
            if (SystemInfo.graphicsDeviceType == GraphicsDeviceType.Null) return;
            float scale = Mathf.Clamp(.17f + item.MaxHealth * .001f, .17f, .64f);
            for (int i = 0; i < number; ++i)
            {
                ref var chip = ref chips[nextChip];
                nextChip = (nextChip + 1) % chips.Length;
                if (chip.body == null) chip.body = NewChip();
                if (chip.body == null) return;
                chip.body.gameObject.SetActive(true);
                chip.body.position = point;
                chip.velocity = new Vector3(Scatter(8), 6 + Scatter(4), Scatter(8));
                chip.spin = new Vector3(Scatter(660), Scatter(660), Scatter(660));
                chip.remaining = .78f + Scatter(.33f);
                chip.size = new Vector3(1f + Scatter(.5f), .63f, 1 + Scatter(.7f)) * scale;
                chip.body.localScale = chip.size;
            }
        }

        private void MoveChips(float dt)
        {
            if (shard == null || dt <= 0) return;
            for (int i = 0; i < chips.Length; i++)
            {
                ref var chip = ref chips[i];
                if (chip.remaining <= 0 || chip.body == null) continue;
                if ((chip.remaining -= dt) <= 0)
                {
                    chip.body.gameObject.SetActive(false);
                    continue;
                }
                chip.velocity += Vector3.down * (22f * dt);
                var step = chip.velocity * dt;
                if (chip.velocity.y < 0 && physicsScene.Raycast(chip.body.position, step.normalized,
                    out var hit, step.magnitude, Physics.AllLayers, QueryTriggerInteraction.Ignore) &&
                    hit.collider.transform.IsChildOf(transform))
                {
                    chip.velocity = Vector3.Reflect(chip.velocity, hit.normal) * .31f;
                    chip.body.position = hit.point + hit.normal * .04f;
                    chip.remaining = Mathf.Min(chip.remaining, .33f);
                }
                else chip.body.position += step;
                chip.body.Rotate(chip.spin * dt);
                chip.body.localScale = chip.size * Mathf.Min(1f, chip.remaining * 4f);
            }
        }

        private void ReleaseChips()
        {
            foreach (var chip in chips)
                if (chip.body != null) Destroy(chip.body.gameObject);
            if (shard != null) Destroy(shard);
            if (chipSurface != null) Destroy(chipSurface);
        }
    }
}
