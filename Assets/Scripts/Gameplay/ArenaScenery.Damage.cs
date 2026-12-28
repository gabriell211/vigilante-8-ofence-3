using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Text;
using UnityEngine;

namespace Vigilante8.Gameplay
{
    public sealed partial class ArenaScenery
    {
        public int StructureCount { get; private set; }

        private ArenaBreakable[] ReadDamage(string stage, Transform group, Mesh batch,
            Material material, int[] hidden)
        {
            var packed = Resources.Load<TextAsset>("Scenery/Damage/" + stage);
            if (packed == null) return null;
            using var source = new MemoryStream(packed.bytes, false);
            using var compressed = new GZipStream(source, CompressionMode.Decompress);
            using var buffer = new BufferedStream(compressed, 65536);
            using var input = new BinaryReader(buffer, Encoding.ASCII, true);
            Require(Code(input, 4) == "V8B1" && Code(input, 24) == stage);
            int count = input.ReadUInt16(), groups = input.ReadUInt16();
            Require(count > 0 && count <= 1024 && groups > 0 && groups <= count);
            var variants = new Dictionary<int, ArenaBreakable.State[]>();
            int vertexBudget = 200000, triangleBudget = 200000;
            for (int i = 0; i < groups; i++)
            {
                int config = input.ReadUInt16(), length = input.ReadByte();
                Require(length <= 16 && !variants.ContainsKey(config));
                var stages = new ArenaBreakable.State[length];
                for (int j = 0; j < length; j++)
                {
                    int index = input.ReadUInt16(), ticks = input.ReadUInt16();
                    int tmd = input.ReadInt16(), collider = input.ReadInt16();
                    Require(tmd >= -1 && tmd < 2047 && ticks <= 3600);
                    var mesh = tmd < 0 ? null : ReadSourceMesh(input, "TMD " + tmd,
                        ref vertexBudget, ref triangleBudget);
                    stages[j] = new ArenaBreakable.State(mesh, index, ticks, collider >= 0);
                }
                variants.Add(config, stages);
            }

            var events = transform.parent.GetComponent<ArenaDestruction>();
            if (events == null) events = transform.parent.gameObject.AddComponent<ArenaDestruction>();
            var items = new ArenaBreakable[count];
            var vertices = batch.vertices;
            var uv = batch.uv;
            var colors = batch.colors32;
            var indices = batch.triangles;
            int removed = 0, offset = 0, previous = -1;
            for (int i = 0; i < count; i++)
            {
                string label = Code(input, 32);
                int head = input.ReadUInt16(), id = input.ReadInt16(), config = input.ReadUInt16();
                int kind = input.ReadByte(), tag = input.ReadSByte();
                uint flags = input.ReadUInt32();
                int health = input.ReadUInt16();
                var position = ReadPosition(input);
                const float turn = 360f / 4096f;
                var rotation = Quaternion.Euler(-input.ReadInt16() * turn, input.ReadInt16() * turn,
                    -input.ReadInt16() * turn);
                int faces = input.ReadUInt16(), volume = input.ReadByte();
                Require(head > previous && label.Length > 0 && variants.ContainsKey(config) && volume <= 1);
                previous = head;
                Bounds? trunk = null;
                if (volume == 1)
                {
                    var center = ReadPosition(input);
                    var size = ReadPosition(input);
                    Require(size.x > 0 && size.y > 0 && size.z > 0);
                    trunk = new Bounds(center, size);
                }
                // V8B1 references pre-mask triangles, while V8D1 has already compacted
                // the batch. An entire canopy can have zero original triangles left.
                int end = offset + removed + faces;
                while (removed < hidden.Length && hidden[removed] < end) removed++;
                faces = end - removed - offset;
                Require(faces >= 0 && (faces > 0 || trunk.HasValue) && offset + faces <= indices.Length / 3);
                Mesh mesh = null;
                if (faces > 0)
                {
                    var coords = new Vector3[3 * faces];
                    var texels = new Vector2[coords.Length];
                    var tints = new Color32[coords.Length];
                    var triangles = new int[coords.Length];
                    var inverse = Quaternion.Inverse(rotation);
                    for (int j = 0; j < coords.Length; j++)
                    {
                        int v = indices[3 * offset + j];
                        coords[j] = inverse * (vertices[v] - position);
                        texels[j] = uv[v];
                        tints[j] = colors[v];
                        triangles[j] = j;
                    }
                    mesh = Own(new Mesh { name = label, vertices = coords, uv = texels,
                        colors32 = tints, triangles = triangles });
                    mesh.RecalculateNormals();
                    offset += faces;
                }
                var pivot = new GameObject(label + " • " + head);
                pivot.transform.SetParent(group, false);
                pivot.transform.localPosition = position;
                pivot.transform.localRotation = rotation;
                items[i] = pivot.AddComponent<ArenaBreakable>();
                items[i].Initialize(events, stage, label, head, id, config, kind, tag, flags,
                    health, variants[config], material, mesh, trunk);
            }
            Require(removed == hidden.Length && offset * 3 == indices.Length && buffer.ReadByte() == -1);
            StructureCount = items.Length;
            return items;
        }
    }
}
