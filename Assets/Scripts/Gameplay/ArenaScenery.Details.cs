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
            string name, (Layer layer, Mesh mesh, Material material)[] blocks)
        {
            var packed = Resources.Load<TextAsset>("Scenery/Details/" + name);
            if (packed == null) return null;

            using var source = new MemoryStream(packed.bytes, false);
            using var compressed = new GZipStream(source, CompressionMode.Decompress);
            using var buffer = new BufferedStream(compressed, 65536);
            using var input = new BinaryReader(buffer, Encoding.ASCII, true);
            Require(Code(input, 4) == "V8D1" && Code(input, 24) == name);

            int removed = input.ReadInt32();
            Require(removed >= 0);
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
                RemoveReplacedFaces(input, structures, removed);
            }

            int models = input.ReadUInt16();
            Require(models > 0 && models <= 512);
            var instances = new List<(Mesh, Vector3, Quaternion)>(models);
            int uniqueBudget = 600000, visibleBudget = 4000000;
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

        private static void RemoveReplacedFaces(BinaryReader input, Mesh mesh, int count)
        {
            int[] indices = mesh.triangles;
            Require(count < indices.Length / 3);
            // The IDs are triangle ordinals in the original batch. Compact the kept spans
            // in place without shifting the interpretation of any later ordinal.
            int start = 0, kept = 0;
            for (int i = 0; i < count; i++)
            {
                int face = input.ReadInt32();
                Require(face >= start / 3 && face < indices.Length / 3);
                int length = face * 3 - start;
                Array.Copy(indices, start, indices, kept, length);
                kept += length;
                start = face * 3 + 3;
            }
            Array.Copy(indices, start, indices, kept, indices.Length - start);
            mesh.SetTriangles(indices, 0, indices.Length - count * 3, 0);
            mesh.RecalculateNormals();
        }

        private void PlaceDetails(Transform parent, List<(Mesh mesh, Vector3 position, Quaternion rotation)> extras)
        {
            var group = new GameObject("Detalhes").transform;
            group.SetParent(parent, false);
            var material = MaterialFor("Landscape", "Detalhes do cenário");
            material.SetFloat("_UseAtlas", 0);
            foreach (var (mesh, position, rotation) in extras)
            {
                var obj = new GameObject(mesh.name);
                obj.transform.SetParent(group, false);
                obj.transform.localPosition = position;
                obj.transform.localRotation = rotation;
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
