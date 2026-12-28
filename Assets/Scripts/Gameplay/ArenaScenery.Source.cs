using System.IO;
using UnityEngine;
using UnityEngine.Rendering;

namespace Vigilante8.Gameplay
{
    public sealed partial class ArenaScenery
    {
        private enum Layer : byte { Ground, Structures, Road, Water, Decoration }

        private void ReadSource(BinaryReader input, string name)
        {
            Require(Code(input, 4) == "V8M1" && Code(input, 24) == name);
            var horizon = Tint(input);
            var zenith = Tint(input);
            var solar = Tint(input);
            int altitude = input.ReadInt16(), azimuth = input.ReadInt16();
            Require(altitude > 0 && altitude < 90 && Mathf.Abs(azimuth) <= 360);
            Starts = new Vector3[4];
            for (int i = 0; i < Starts.Length; i++)
            {
                Starts[i] = ReadPosition(input);
                for (int j = 0; j < i; j++)
                    Require((Starts[j] - Starts[i]).sqrMagnitude > 34f * 34f);
            }

            int count = input.ReadUInt16();
            Require(count > 0 && count <= 24);
            var blocks = new (Layer layer, Mesh mesh, Material material)[count];
            int textureBudget = 64 * 1024 * 1024;
            int vertexBudget = 2000000, triangleBudget = 2000000;
            Mesh floor = null;
            bool haveWater = false;
            for (int i = 0; i < count; i++)
            {
                var layer = (Layer)input.ReadByte();
                Require((byte)layer <= (byte)Layer.Decoration);
                string label = name + " • " + layer + " " + i;
                var material = ReadSourceMaterial(input, label, layer, ref textureBudget);
                var mesh = ReadSourceMesh(input, label, ref vertexBudget, ref triangleBudget);
                if (layer == Layer.Ground)
                {
                    Require(floor == null);
                    floor = mesh;
                }
                if (layer == Layer.Water)
                {
                    Require(!haveWater && mesh.bounds.size.y == 0);
                    haveWater = true;
                }
                blocks[i] = (layer, mesh, material);
            }
            Require(floor != null && input.BaseStream.ReadByte() == -1);
            Bounds area = floor.bounds;
            foreach (var start in Starts)
                Require(start.x > area.min.x && start.x < area.max.x &&
                    start.z > area.min.z && start.z < area.max.z);

            // Remove replaced faces before any renderer or physics shape sees the mesh.
            var extras = ReadDetails(name, blocks, out var hidden);
            // WeaponArena gathers the terrain and any traversable water underneath this
            // transform. Keep props and the four boundary walls in a sibling hierarchy.
            var detail = new GameObject("Estruturas • " + name).transform;
            detail.SetParent(transform.parent, false);
            ArenaBreakable[] items = null;
            foreach (var (layer, mesh, material) in blocks)
            {
                if (layer == Layer.Structures)
                {
                    items = ReadDamage(name, detail, mesh, material, hidden);
                    if (items != null)
                    {
                        InstanceCount++;
                        continue;
                    }
                }
                var target = gameObject;
                if (layer != Layer.Ground)
                {
                    target = new GameObject(mesh.name);
                    target.transform.SetParent(layer == Layer.Water ? transform : detail, false);
                    InstanceCount++;
                }
                target.AddComponent<MeshFilter>().sharedMesh = mesh;
                var renderer = target.AddComponent<MeshRenderer>();
                renderer.sharedMaterial = material;
                renderer.lightProbeUsage = LightProbeUsage.Off;
                renderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
                if (layer != Layer.Structures && layer != Layer.Decoration)
                    renderer.shadowCastingMode = ShadowCastingMode.Off;
                if (layer == Layer.Ground || layer == Layer.Structures || layer == Layer.Water)
                {
                    var collider = target.AddComponent<MeshCollider>();
                    collider.sharedMesh = mesh;
                    if (layer == Layer.Ground) Floor = collider;
                    if (layer == Layer.Water) WaterSurface = collider;
                }
            }
            if (extras != null) PlaceDetails(detail, items, extras);
            if (items != null)
            {
                var events = transform.parent.GetComponent<ArenaDestruction>();
                foreach (var item in items) events.Register(item);
            }
            BuildPerimeter(detail, area);
            var sky = MaterialFor("Horizon", "Céu • " + name);
            gameObject.AddComponent<ArenaLight>().Apply(sky, horizon, zenith, solar,
                altitude, azimuth, name == "ghastly_bayou");
            UsesSourceGeometry = true;
        }

        private Material ReadSourceMaterial(BinaryReader input, string label, Layer layer, ref int budget)
        {
            int width = input.ReadUInt16(), height = input.ReadUInt16();
            Require(width > 0 && width <= 2048 && height > 0 && height <= 2048);
            int length = width * height * 4;
            Require(length <= budget);
            budget -= length;
            byte[] pixels = input.ReadBytes(length);
            Require(pixels.Length == length);
            var material = MaterialFor("Landscape", label);
            if (layer == Layer.Water)
            {
                material.SetFloat("_Water", 1);
                return material;
            }
            var texture = Own(new Texture2D(width, height, TextureFormat.RGBA32, false, false)
            {
                name = label,
                wrapMode = layer == Layer.Road ? TextureWrapMode.Repeat : TextureWrapMode.Clamp,
                filterMode = FilterMode.Bilinear
            });
            texture.LoadRawTextureData(pixels);
            texture.Apply(false, true);
            material.SetTexture("_BaseMap", texture);
            material.SetFloat("_UseAtlas", 1);
            return material;
        }

        private static Vector3 ReadPosition(BinaryReader input)
        {
            var p = new Vector3(input.ReadSingle(), input.ReadSingle(), input.ReadSingle());
            Require(Mathf.Abs(p.x) <= 32768 && Mathf.Abs(p.y) <= 32768 && Mathf.Abs(p.z) <= 32768);
            return p;
        }

        private Mesh ReadSourceMesh(BinaryReader input, string label, ref int vertexBudget, ref int triangleBudget)
        {
            int count = input.ReadInt32(), faces = input.ReadInt32();
            Require(count >= 3 && count <= vertexBudget && faces >= 1 && faces <= triangleBudget);
            vertexBudget -= count;
            triangleBudget -= faces;
            var vertices = new Vector3[count];
            var uv = new Vector2[count];
            var colors = new Color32[count];
            for (int i = 0; i < count; i++)
            {
                vertices[i] = ReadPosition(input);
                var texel = new Vector2(input.ReadSingle(), input.ReadSingle());
                Require(Mathf.Abs(texel.x) <= 65536 && Mathf.Abs(texel.y) <= 65536);
                uv[i] = texel;
                colors[i] = new Color32(input.ReadByte(), input.ReadByte(), input.ReadByte(), 255);
            }
            var indices = new int[faces * 3];
            for (int i = 0; i < indices.Length; i++)
            {
                int index = input.ReadInt32();
                Require(index >= 0 && index < count);
                indices[i] = index;
            }
            // V8M1 already has Unity winding, positions and bottom-left UV coordinates.
            var mesh = Own(new Mesh { name = label, indexFormat = count > 65535 ?
                IndexFormat.UInt32 : IndexFormat.UInt16 });
            mesh.vertices = vertices;
            mesh.uv = uv;
            mesh.colors32 = colors;
            mesh.triangles = indices;
            mesh.RecalculateNormals();
            return mesh;
        }

        private static void BuildPerimeter(Transform detail, Bounds area)
        {
            for (int i = 0; i < 4; i++)
            {
                var wall = new GameObject("Perímetro").transform;
                wall.SetParent(detail, false);
                bool alongX = i % 2 == 0;
                float halfDepth = alongX ? area.extents.z : area.extents.x;
                float length = alongX ? area.size.x : area.size.z;
                wall.localRotation = Quaternion.Euler(0, i * 90f, 0);
                wall.localPosition = area.center + wall.localRotation * Vector3.forward * (halfDepth - 3);
                wall.gameObject.AddComponent<BoxCollider>().size = new Vector3(length, area.size.y + 200, 6);
            }
        }
    }
}
