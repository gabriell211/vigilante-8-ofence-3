using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace Vigilante8.Gameplay
{
    /// <summary>One shared marker mesh per kind and per match. No collider on the animated visual.</summary>
    internal sealed class WeaponMarkers
    {
        private static readonly Color32[] Palette =
        {
            new(185, 91, 37, 255), new(255, 87, 43, 255), new(40, 198, 255, 255),
            new(255, 188, 32, 255), new(192, 102, 255, 255), new(255, 62, 148, 255),
            new(255, 122, 19, 255), new(36, 243, 122, 255)
        };
        private static readonly string[] Symbols =
        {
            "11111000010001000100001000000000100", // ?
            "00100011100111001110111110010001010", // rocket
            "00100010101000100100010101000100100", // guidance
            "01110100011010110101101011000101110", // barrel
            "00110010011000100001000010000100001", // arc
            "00100101010111011111011101010100100", // mine
            "00100011000110111111110111000101110", // flame
            "00100011101111101110111110111000100"
        };
        private readonly Dictionary<int, Mesh> meshes = new();
        private readonly Material surface;
        internal WeaponMarkers()
        {
            var shader = Resources.Load<Shader>("Armament/Beacon");
            if (shader == null) throw new System.InvalidOperationException("Missing pickup beacon shader");
            surface = new Material(shader);
        }

        internal Transform Create(Transform parent, WeaponKind kind, bool surprise)
        {
            int index = surprise ? 0 : (int)kind;
            if (!meshes.TryGetValue(index, out var mesh))
            {
                mesh = Build(index);
                meshes.Add(index, mesh);
            }
            var model = new GameObject("Sinal");
            model.transform.SetParent(parent, false);
            model.AddComponent<MeshFilter>().sharedMesh = mesh;
            var renderer = model.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = surface;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            return model.transform;
        }

        private static Mesh Build(int index)
        {
            var vertices = new List<Vector3>();
            var colors = new List<Color>();
            var triangles = new List<int>();
            Color accent = Palette[index];
            if (QualitySettings.activeColorSpace == ColorSpace.Linear) accent = accent.linear;
            void Quad(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Color paint)
            {
                int n = vertices.Count;
                vertices.Add(a); vertices.Add(b); vertices.Add(c); vertices.Add(d);
                for (int i = 0; i < 4; i++) colors.Add(paint);
                triangles.Add(n); triangles.Add(n + 1); triangles.Add(n + 2);
                triangles.Add(n); triangles.Add(n + 2); triangles.Add(n + 3);
            }
            for (int i = 0; i < 4; i++)
            {
                var turn = Quaternion.Euler(0f, i * 90f, 0f);
                void Face(float x, float y, float w, float h, float z, Color color) =>
                    Quad(turn * new Vector3(x, y, z), turn * new Vector3(x + w, y, z),
                        turn * new Vector3(x + w, y + h, z), turn * new Vector3(x, y + h, z), color);
                Face(-.56f, -.51f, 1.12f, 1.02f, .56f, accent * (index is 0 or 7 ? .48f : .12f));
                Face(-.33f, -.41f, .66f, .82f, .565f, new Color(.013f, .022f, .041f));
                Face(-.56f, .41f, 1.12f, .1f, .568f, accent);
                Face(-.56f, -.51f, 1.12f, .1f, .568f, accent);
                Face(-.5f, -.4f, .055f, .8f, .568f, accent * .5f);
                Face(.445f, -.4f, .055f, .8f, .568f, accent * .5f);
                for (int px = 0; px < Symbols[index].Length; px++)
                    if (Symbols[index][px] == '1') Face((px % 5 - 2.5f) * .1f, (2.5f - px / 5) * .1f,
                        .102f, .102f, .575f, Color.Lerp(accent, Color.white, .62f));
            }
            foreach (float y in new[] { -.51f, .51f })
                Quad(new(-.56f, y, -.56f), new(.56f, y, -.56f), new(.56f, y, .56f), new(-.56f, y, .56f), accent * .52f);
            for (int i = 0; i < 40; ++i)
            {
                var a = Quaternion.Euler(0, i * 9, 0) * Vector3.right;
                var b = Quaternion.Euler(0, i * 9 + 7, 0) * Vector3.right;
                var basePoint = Vector3.down * .72f;
                Quad(basePoint + a, basePoint + b, basePoint + b * .91f, basePoint + a * .91f, accent);
            }
            var mesh = new Mesh { name = "Pickup " + index };
            mesh.SetVertices(vertices);
            mesh.SetColors(colors);
            mesh.SetTriangles(triangles, 0);
            mesh.UploadMeshData(true);
            return mesh;
        }

        internal void Release()
        {
            foreach (var mesh in meshes.Values) Object.Destroy(mesh);
            Object.Destroy(surface);
        }
    }
}
