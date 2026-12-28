using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Text;
using UnityEngine;
using UnityEngine.Rendering;

namespace Vigilante8.Gameplay
{
    public sealed partial class ArenaScenery
    {
        public int DetailInstanceCount { get; private set; }

        private List<(Mesh mesh, Vector3 position, Quaternion rotation)> ReadDetails(
            string name, (Layer layer, Mesh mesh, Material material)[] blocks, out int[] hidden)
        {
            var details = ReadAttachments(name, "Details", "V8D1", blocks, out hidden);
            var architecture = ReadAttachments(name, "Architecture", "V8A1", blocks, out _);
            if (architecture == null) return details;
            if (details == null) return architecture;
            Require(details.Count + architecture.Count <= 2048);
            details.AddRange(architecture);
            return details;
        }

        private List<(Mesh mesh, Vector3 position, Quaternion rotation)> ReadAttachments(
            string name, string directory, string magic,
            (Layer layer, Mesh mesh, Material material)[] blocks, out int[] hidden)
        {
            hidden = Array.Empty<int>();
            var packed = Resources.Load<TextAsset>("Scenery/" + directory + "/" + name);
            if (packed == null) return null;
            bool architecture = magic == "V8A1";
            var bytes = packed.bytes;
            if (architecture) Require(bytes.Length <= 1024 * 1024);

            using var source = new MemoryStream(bytes, false);
            using var compressed = new GZipStream(source, CompressionMode.Decompress);
            using var buffer = new BufferedStream(compressed, 65536);
            using var input = new BinaryReader(buffer, Encoding.ASCII, true);
            Require(Code(input, 4) == magic && Code(input, 24) == name);

            int removed = input.ReadInt32();
            Require(removed >= 0 && (!architecture || removed == 0));
            if (removed > 0)
            {
                Mesh structures = null;
                foreach (var block in blocks)
                {
                    if (block.layer != Layer.Structures) continue;
                    Require(structures == null);
                    structures = block.mesh;
                }
                Require(structures != null);
                hidden = RemoveReplacedFaces(input, structures, removed);
            }

            int models = input.ReadUInt16();
            Require(models > 0 && models <= 512);
            var instances = new List<(Mesh, Vector3, Quaternion)>(models);
            int uniqueBudget = architecture ? 250000 : 600000;
            int visibleBudget = architecture ? 500000 : 4000000;
            for (int i = 0; i < models; i++)
            {
                var mesh = ReadModel(input, ReadPalette(input));
                int count = input.ReadUInt16();
                Require(count > 0 && count <= 256 && instances.Count + count <= 2048);
                // ReadModel emits exactly three vertices per painted triangle.
                int faces = mesh.vertexCount / 3;
                uniqueBudget -= faces;
                visibleBudget -= faces * count;
                Require(uniqueBudget >= 0 && visibleBudget >= 0);
                for (int j = 0; j < count; j++)
                {
                    var position = ReadPosition(input);
                    var rotation = new Quaternion(input.ReadSingle(), input.ReadSingle(),
                        input.ReadSingle(), input.ReadSingle());
                    Require(Mathf.Abs(Quaternion.Dot(rotation, rotation) - 1f) < .001f);
                    instances.Add((mesh, position, rotation.normalized));
                }
            }
            Require(buffer.ReadByte() == -1);
            return instances;
        }

        private static int[] RemoveReplacedFaces(BinaryReader input, Mesh mesh, int count)
        {
            int[] indices = mesh.triangles;
            Require(count < indices.Length / 3);
            // The IDs are triangle ordinals in the original batch. Compact the kept spans
            // in place without shifting the interpretation of any later ordinal.
            int start = 0, kept = 0;
            var hidden = new int[count];
            for (int i = 0; i < count; i++)
            {
                int face = input.ReadInt32();
                Require(face >= start / 3 && face < indices.Length / 3);
                hidden[i] = face;
                int length = face * 3 - start;
                Array.Copy(indices, start, indices, kept, length);
                kept += length;
                start = face * 3 + 3;
            }
            Array.Copy(indices, start, indices, kept, indices.Length - start);
            mesh.SetTriangles(indices, 0, indices.Length - count * 3, 0);
            mesh.RecalculateNormals();
            return hidden;
        }

        private void PlaceDetails(Transform parent, ArenaBreakable[] items,
            List<(Mesh mesh, Vector3 position, Quaternion rotation)> extras)
        {
            var group = parent;
            var material = MaterialFor("Landscape", "Detalhes do cenário");
            material.SetFloat("_UseAtlas", 0);
            foreach (var (mesh, position, rotation) in extras)
            {
                var localPosition = position;
                var localRotation = rotation;
                if (items != null)
                {
                    // The mirrored walls and reactors share positions in Nuclear.
                    // Pick the matching pivot orientation rather than the first wall.
                    ArenaBreakable owner = null;
                    float best = -1;
                    foreach (var candidate in items)
                    {
                        var pivot = candidate.transform;
                        if ((pivot.localPosition - position).sqrMagnitude > .002f * .002f) continue;
                        float alignment = Mathf.Abs(Quaternion.Dot(pivot.localRotation, rotation));
                        if (alignment <= best) continue;
                        owner = candidate;
                        best = alignment;
                    }
                    Require(owner != null);
                    group = owner.Intact;
                    var inverse = Quaternion.Inverse(owner.transform.localRotation);
                    localPosition = inverse * (position - owner.transform.localPosition);
                    localRotation = inverse * rotation;
                }
                var obj = new GameObject(mesh.name);
                obj.transform.SetParent(group, false);
                obj.transform.localPosition = localPosition;
                obj.transform.localRotation = localRotation;
                obj.AddComponent<MeshFilter>().sharedMesh = mesh;
                var renderer = obj.AddComponent<MeshRenderer>();
                renderer.sharedMaterial = material;
                renderer.lightProbeUsage = LightProbeUsage.Off;
                renderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
            }
            DetailInstanceCount = extras.Count;
        }
    }
}
