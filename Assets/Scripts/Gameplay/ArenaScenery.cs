using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Text;
using UnityEngine;
using UnityEngine.Rendering;

namespace Vigilante8.Gameplay
{
    // V8M1 and ALP1 contain meshes and metadata only. No prefab scripts or scene execution.
    [DisallowMultipleComponent]
    public sealed partial class ArenaScenery : MonoBehaviour
    {
        private const int Side = 257;
        private const int Step = 6;
        private const int Radius = Step * (Side - 1) / 2;
        private readonly List<UnityEngine.Object> owned = new();
        private Vector3 origin;
        private Material props, water;
        public MeshCollider Floor { get; private set; }
        public MeshCollider WaterSurface { get; private set; }
        public bool UsesSourceGeometry { get; private set; }
        // Number of source batches. StructureCount tracks individual damage pivots.
        public int InstanceCount { get; private set; }
        public Vector3[] Starts { get; private set; }

        public static ArenaScenery Create(string id, Transform surface)
        {
            if (!V82PickupLayout.TryGet(id, out _) || surface == null)
                throw new ArgumentException("Arena de treino desconhecida.");
            string name = id.Substring(4);
            var packed = Resources.Load<TextAsset>("Scenery/Original/" + name);
            bool original = packed != null;
            if (!original) packed = Resources.Load<TextAsset>("Scenery/" + name);
            if (packed == null) return null;
            var result = surface.gameObject.AddComponent<ArenaScenery>();
            try
            {
                using var source = new MemoryStream(packed.bytes, false);
                using var compressed = new GZipStream(source, CompressionMode.Decompress);
                using var buffer = new BufferedStream(compressed, 65536);
                using var input = new BinaryReader(buffer, Encoding.ASCII, true);
                if (original) result.ReadSource(input, name);
                else
                {
                    result.Read(input, name);
                    if (buffer.ReadByte() != -1) throw new InvalidDataException("Dados extras na arena.");
                }
                return result;
            }
            catch
            {
                Destroy(result);
                throw;
            }
        }

        private static string Code(BinaryReader input, int n)
        {
            var bytes = input.ReadBytes(n);
            if (bytes.Length != n) throw new EndOfStreamException();
            return Encoding.ASCII.GetString(bytes).TrimEnd('\0');
        }

        private static Color Tint(BinaryReader reader) =>
            new Color32(reader.ReadByte(), reader.ReadByte(), reader.ReadByte(), 255);

        private static void Require(bool valid)
        {
            if (!valid) throw new InvalidDataException("Cenário inválido. Verifique os dados de exportação.");
        }

        private T Own<T>(T item) where T : UnityEngine.Object
        {
            owned.Add(item);
            return item;
        }

        private Material MaterialFor(string resource, string label)
        {
            var shader = Resources.Load<Shader>("Scenery/" + resource);
            if (shader == null || !shader.isSupported)
                throw new InvalidOperationException("Shader indisponível no treino: " + resource);
            return Own(new Material(shader) { name = label, enableInstancing = SystemInfo.supportsInstancing });
        }

        private void Read(BinaryReader reader, string name)
        {
            Require(Code(reader, 4) == "ALP1" && Code(reader, 24) == name);
            int x = reader.ReadInt32(), z = reader.ReadInt32();
            Require(x > 0 && x < 16000 && z > 0 && z < 16000);
            origin = new Vector3(x, -280, z);
            Require(reader.ReadUInt16() == Side && reader.ReadUInt16() == Step);
            var soil = Tint(reader);
            var high = Tint(reader);
            var horizon = Tint(reader);
            var zenith = Tint(reader);
            var solar = Tint(reader);
            int altitude = reader.ReadInt16(), azimuth = reader.ReadInt16(), bend = reader.ReadInt16();
            Require(altitude > 0 && altitude < 90 && Mathf.Abs(azimuth) <= 360 && Mathf.Abs(bend) <= 256);
            Starts = new Vector3[4];
            for (int k = 0; k < Starts.Length; k++)
            {
                int u = reader.ReadInt16(), v = reader.ReadInt16();
                Require(Mathf.Abs(u) < Radius && Mathf.Abs(v) < Radius);
                Starts[k] = origin + new Vector3(u, 0, v);
                for (int j = 0; j < k; j++) Require((Starts[j] - Starts[k]).sqrMagnitude > 34 * 34);
            }
            var pavement = MaterialFor("Landscape", "Solo e pavimento");
            props = MaterialFor("Landscape", "Estruturas e vegetação");
            pavement.SetFloat("_Ground", 1);
            pavement.SetVector("_Origin", new Vector4(x, -280, z, bend));
            pavement.SetColor("_Soil", soil);
            pavement.SetColor("_High", high);
            pavement.SetFloat("_Concrete", name == "pacific_harbor" || name == "nuclear_plant" ||
                name == "launch_site" || name == "steel_mill" ? 1f : 0f);
            pavement.SetFloat("_Wet", name == "ghastly_bayou" || name == "pacific_harbor" ? 1f : .28f);
            BuildGround(reader, pavement);
            var palette = ReadPalette(reader);
            int count = reader.ReadByte();
            Require(count > 0 && count <= 32);
            var models = new Mesh[count];
            for (int i = 0; i < count; i++) models[i] = ReadModel(reader, palette);

            // A sibling keeps scenery colliders out of WeaponArena's ground-only ray casts.
            var detail = new GameObject("Estruturas • " + name).transform;
            detail.SetParent(transform.parent, false);
            detail.localPosition = origin;
            InstanceCount = reader.ReadUInt16();
            Require(InstanceCount > 0 && InstanceCount <= 3000);
            int landmarks = 0;
            for (int i = 0; i < InstanceCount; i++)
            {
                int index = reader.ReadByte();
                Require(index < models.Length);
                var model = models[index];
                float u = reader.ReadSingle(), v = reader.ReadSingle(), h = reader.ReadSingle();
                float yaw = reader.ReadSingle(), scale = reader.ReadSingle();
                Require(Mathf.Abs(u) <= 2048 && Mathf.Abs(v) <= 2048 && Mathf.Abs(h) <= 384 &&
                    Mathf.Abs(yaw) <= 360 && scale > 0 && scale <= 64);
                if (model.name == "landmark") landmarks++;
                Place(detail, model, new Vector3(u, h, v), yaw, scale);
            }
            Require(landmarks == 1);
            var sky = MaterialFor("Horizon", "Céu • " + name);
            gameObject.AddComponent<ArenaLight>().Apply(sky, horizon, zenith, solar,
                altitude, azimuth, name == "ghastly_bayou");
        }

        private void BuildGround(BinaryReader reader, Material pavement)
        {
            var vertices = new Vector3[Side * Side];
            var triangles = new int[6 * (Side - 1) * (Side - 1)];
            int t = 0;
            for (int i = 0; i < vertices.Length; i++)
            {
                int row = i / Side, col = i % Side;
                vertices[i] = origin + new Vector3(col * Step - Radius, reader.ReadInt16() * .01f,
                    row * Step - Radius);
                if (row == Side - 1 || col == Side - 1) continue;
                triangles[t++] = i;
                triangles[t++] = i + Side;
                triangles[t++] = i + 1;
                triangles[t++] = i + 1;
                triangles[t++] = i + Side;
                triangles[t++] = i + Side + 1;
            }
            var mesh = Own(new Mesh { name = "Relevo", indexFormat = IndexFormat.UInt32 });
            mesh.vertices = vertices;
            mesh.triangles = triangles;
            mesh.RecalculateNormals();
            gameObject.AddComponent<MeshFilter>().sharedMesh = mesh;
            gameObject.AddComponent<MeshRenderer>().sharedMaterial = pavement;
            Floor = gameObject.AddComponent<MeshCollider>();
            Floor.sharedMesh = mesh;
            // Ground rises into a mountain rim. A final guard stops fast cars before its open edge.
            for (int k = 0; k < 4; k++)
            {
                var wall = new GameObject("Perímetro").transform;
                wall.SetParent(transform.parent, false);
                wall.localRotation = Quaternion.Euler(0, k * 90, 0);
                wall.localPosition = origin + wall.localRotation * Vector3.forward * 713;
                wall.gameObject.AddComponent<BoxCollider>().size = new Vector3(1436, 560, 6);
            }
        }

        private readonly struct Paint
        {
            public readonly Color32 Color;
            public readonly Vector3 Finish;
            public Paint(BinaryReader input)
            {
                Color = new Color32(input.ReadByte(), input.ReadByte(), input.ReadByte(), 255);
                Finish = new Vector3(input.ReadByte() / 255f, input.ReadByte() / 255f, input.ReadByte());
            }
        }

        private static Paint[] ReadPalette(BinaryReader reader)
        {
            int n = reader.ReadByte();
            Require(n > 0 && n <= 64);
            var result = new Paint[n];
            for (int i = 0; i < n; i++) result[i] = new Paint(reader);
            return result;
        }

        private Mesh ReadModel(BinaryReader reader, Paint[] palette)
        {
            string name = Code(reader, 12);
            int points = reader.ReadUInt16();
            int faces = reader.ReadInt32();
            Require(points >= 3 && faces >= 1 && faces <= 40000);
            var source = new Vector3[points];
            for (int i = 0; i < points; i++)
            {
                int x = reader.ReadInt16(), z = reader.ReadInt16(), y = reader.ReadInt16();
                source[i] = new Vector3(x, y, z) * .01f;
            }
            // Split painted faces at hard edges, sharing this mesh between every instance.
            var pos = new Vector3[faces * 3];
            var indices = new int[pos.Length];
            var paints = new Color32[pos.Length];
            var finish = new List<Vector3>(pos.Length);
            for (int i = 0; i < pos.Length; i += 3)
            {
                for (int j = i; j < i + 3; j++)
                {
                    int p = reader.ReadUInt16();
                    Require(p < points);
                    pos[j] = source[p];
                    // Z-up to Y-up swaps handedness. Reverse winding for normals and physics.
                    indices[j] = i + 2 - (j - i);
                }
                int paint = reader.ReadByte();
                Require(paint < palette.Length);
                for (int j = i; j < i + 3; j++)
                {
                    paints[j] = palette[paint].Color;
                    finish.Add(palette[paint].Finish);
                }
            }
            var model = Own(new Mesh { name = name, indexFormat = pos.Length > 65535 ?
                IndexFormat.UInt32 : IndexFormat.UInt16 });
            model.vertices = pos;
            model.colors32 = paints;
            model.SetUVs(0, finish);
            model.triangles = indices;
            model.RecalculateNormals();
            return model;
        }

        private void Place(Transform parent, Mesh model, Vector3 p, float yaw, float scale)
        {
            var obj = new GameObject(model.name);
            var frame = obj.transform;
            frame.SetParent(parent, false);
            frame.localPosition = p;
            frame.localRotation = Quaternion.Euler(0, -yaw, 0);
            frame.localScale = Vector3.one * scale;
            obj.AddComponent<MeshFilter>().sharedMesh = model;
            var renderer = obj.AddComponent<MeshRenderer>();
            if (model.name == "water" && water == null)
            {
                water = Own(new Material(props) { name = "Água" });
                water.SetFloat("_Water", 1);
            }
            renderer.sharedMaterial = model.name == "water" ? water : props;
            renderer.lightProbeUsage = LightProbeUsage.Off;
            renderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
            switch (model.name)
            {
                case "grass":
                case "gravel":
                case "cliff":
                case "water":
                    renderer.shadowCastingMode = ShadowCastingMode.Off;
                    break;
                case "tree":
                case "lamp":
                    var trunk = obj.AddComponent<CapsuleCollider>();
                    trunk.radius = model.name == "tree" ? .54f : .32f;
                    trunk.height = 9;
                    trunk.center = Vector3.up * 4;
                    break;
                case "landmark":
                case "rocks":
                case "freight":
                case "mast":
                    obj.AddComponent<MeshCollider>().sharedMesh = model;
                    break;
                default:
                    var box = obj.AddComponent<BoxCollider>();
                    box.center = model.bounds.center;
                    box.size = model.bounds.size;
                    break;
            }
        }

        private void OnDestroy()
        {
            foreach (var asset in owned) if (asset != null) Destroy(asset);
        }
    }
}
