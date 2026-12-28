using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Rendering;
using Vigilante8.Content;

namespace Vigilante8.Gameplay
{
    /// <summary>Drive the garage FBX without changing or certifying production prefabs.</summary>
    public sealed class WeaponPractice : MonoBehaviour
    {
#if UNITY_EDITOR
        public static Func<string, Mesh> FindImportedSurface;
#endif
        private readonly List<ShowroomRemodel> paintSets = new();
        private readonly List<Material> materials = new();
        private Mesh courseMesh;
        public bool Compact { get; private set; }
        public ArenaScenery Scenery { get; private set; }
        private Transform surface;
        private Collider ground;
        private readonly List<Vector3> pads = new();
        private WeaponArena arena;
        private readonly List<VehicleDrive> roster = new(4);
        private float lowerLimit;

        public void Build(string id, VehicleEntry[] cars, List<VehicleDrive> opponents,
            out VehicleDrive driver)
        {
            if (!V82PickupLayout.TryGet(id, out var layout) || cars.Length != 4)
                throw new ArgumentException("Seleção de treino incompleta.");
            arena = gameObject.AddComponent<WeaponArena>();
            surface = new GameObject("Pista de treinamento").transform;
            surface.SetParent(transform, false);
            Mesh mesh = null;
#if UNITY_EDITOR
            if (layout.HasStandaloneTerrain) mesh = FindImportedSurface?.Invoke(id);
#endif
            if (mesh == null) Scenery = ArenaScenery.Create(id, surface);
            if (Scenery != null)
            {
                ground = Scenery.Floor;
                Physics.SyncTransforms();
                foreach (var spawn in Scenery.Starts)
                {
                    if (!ground.Raycast(new Ray(spawn + Vector3.up * 3f, Vector3.down), out var hit, 6f) ||
                        hit.normal.y < .98f)
                        throw new InvalidOperationException("Largada sem apoio no terreno.");
                    pads.Add(hit.point);
                }
                lowerLimit = ground.bounds.min.y - 20f;
            }
            else PrepareLegacyOrCompact(id, layout, mesh);
            driver = Car(cars[0], pads[0], pads[1], true);
            for (int k = 1; k < cars.Length; ++k)
            {
                var opponent = Car(cars[k], pads[k], pads[0], false);
                opponent.gameObject.AddComponent<BotVehicleInput>().target = driver.transform;
                opponents.Add(opponent);
            }
            arena.Open(id, surface, Compact);
        }

        private void PrepareLegacyOrCompact(string id, V82PickupLayout layout, Mesh mesh)
        {
            Compact = mesh == null;
            if (Compact) mesh = Course(id);
            var filter = surface.gameObject.AddComponent<MeshFilter>();
            filter.sharedMesh = mesh;
            var renderer = surface.gameObject.AddComponent<MeshRenderer>();
            if (Compact)
            {
                renderer.sharedMaterial = MaterialFor("Pátio", Resources.Load<Shader>("Armament/Beacon"), Color.white);
                var box = surface.gameObject.AddComponent<BoxCollider>();
                box.center = Vector3.down;
                box.size = new Vector3(200f, 2f, 200f);
                ground = box;
                for (int k = 0; k < 4; k++)
                {
                    var wall = new GameObject("Limite").transform;
                    wall.SetParent(transform, false);
                    wall.localRotation = Quaternion.Euler(0f, 90f * k, 0f);
                    wall.localPosition = wall.forward * 99f;
                    wall.gameObject.AddComponent<BoxCollider>().size = new Vector3(200f, 4f, 2f);
                }
            }
            else
            {
                var shader = Shader.Find(GraphicsSettings.currentRenderPipeline == null ?
                    "Standard" : "Universal Render Pipeline/Lit");
                var material = MaterialFor("Terreno de teste", shader, new Color(.32f, .41f, .45f));
                renderer.sharedMaterials = Enumerable.Repeat(material, mesh.subMeshCount).ToArray();
                var collider = surface.gameObject.AddComponent<MeshCollider>();
                collider.sharedMesh = mesh;
                ground = collider;
            }
            Physics.SyncTransforms();
            lowerLimit = ground.bounds.min.y - 20f;
            FindStartingPositions(layout);
        }

        private Material MaterialFor(string label, Shader shader, Color tint)
        {
            if (shader == null) throw new InvalidOperationException("Shader ausente no treino.");
            var material = new Material(shader) { name = label };
            materials.Add(material);
            if (material.HasProperty("_BaseColor")) material.SetColor("_BaseColor", tint);
            else if (material.HasProperty("_Color")) material.color = tint;
            return material;
        }

        private void FindStartingPositions(V82PickupLayout layout)
        {
            if (Compact)
            {
                pads.Add(new Vector3(0, 0, -80));
                pads.Add(new Vector3(0, 0, 82));
                pads.Add(new Vector3(78, 0, 42));
                pads.Add(new Vector3(-78, 0, 42));
                return;
            }
            var area = ground.bounds;
            var candidates = new List<Vector3>();
            var sockets = layout.Points.Concat(layout.FixedPoints)
                .Where(p => p.WeaponMask != 0 && !p.InitiallyBlocked).Select(p => p.LocalPosition).ToArray();

            bool Surface(Vector3 location, out Vector3 result)
            {
                location.y = area.max.y + 5f;
                bool valid = ground.Raycast(new Ray(location, Vector3.down), out var hit, area.size.y + 10f);
                result = hit.point;
                return valid && hit.normal.y >= .94f;
            }

            bool FlatFootprint(Vector3 pad)
            {
                // A bus can ground a corner several metres away from an apparently flat centre.
                for (int ring = 1; ring <= 2; ring++)
                for (int i = 0; i < 8; i++)
                {
                    Vector3 offset = Quaternion.Euler(0f, i * 45f, 0f) * Vector3.right * (3f * ring);
                    if (!Surface(pad + offset, out var p) || Mathf.Abs(p.y - pad.y) > .4f) return false;
                }
                return true;
            }

            foreach (var near in sockets)
            for (int distance = 14; distance <= 30; distance += 16)
            for (int i = 0; i < 8; i++)
            {
                var pt = near + Quaternion.Euler(0f, i * 45f, 0f) * Vector3.right * distance;
                if (!Surface(pt, out var p) ||
                    sockets.Any(s => (s.x - p.x) * (s.x - p.x) + (s.z - p.z) * (s.z - p.z) < 36f) ||
                    !FlatFootprint(p)) continue;
                candidates.Add(p);
            }
            var checkedPads = new Dictionary<Vector3, bool>();
            bool Safe(Vector3 pad)
            {
                if (checkedPads.TryGetValue(pad, out var cached)) return cached;
                for (int x = -14; x <= 14; x++)
                for (int z = -14; z <= 14; z++)
                {
                    if (x * x + z * z > 196) continue;
                    if (!Surface(pad + new Vector3(.5f * x, 0f, .5f * z), out var hit) ||
                        Mathf.Abs(pad.y - hit.y) > .4f) return checkedPads[pad] = false;
                }
                return checkedPads[pad] = true;
            }

            // Try the tightest formation first. An isolated first pad must not strand the player.
            for (int radius = 150; radius <= 300; radius += 150)
            foreach (var start in candidates)
            {
                if (candidates.Count(p => (p - start).sqrMagnitude <= radius * radius) < 4 || !Safe(start)) continue;
                pads.Clear();
                pads.Add(start);
                foreach (var pos in candidates)
                {
                    if ((pos - start).sqrMagnitude > radius * radius ||
                        pads.Any(p => (p - pos).sqrMagnitude < 34f * 34f) || !Safe(pos)) continue;
                    pads.Add(pos);
                    if (pads.Count == 4) return;
                }
            }
            throw new InvalidOperationException("O terreno não tem quatro largadas seguras.");
        }

        private VehicleDrive Car(VehicleEntry descriptor, Vector3 point, Vector3 facing, bool human)
        {
            var model = ShowroomRemodel.Load(descriptor);
            if (model == null) throw new InvalidOperationException("Modelo indisponível: " + descriptor.id);
            paintSets.Add(model);
            var car = new GameObject(descriptor.officialName);
            car.transform.SetParent(transform, false);
            var pivot = new GameObject("Chassi").transform;
            pivot.SetParent(car.transform, false);
            var visual = Instantiate(model.Source, pivot, false);
            visual.transform.localPosition = Vector3.zero;
            var renderers = visual.GetComponentsInChildren<Renderer>(true);
            model.Apply(renderers);
            var bounds = Offence3VehicleShowroom.Measure(renderers);
            var front = model.Forward(visual, bounds.center, out _);
            visual.transform.localPosition -= bounds.center;
            pivot.localRotation = Quaternion.Inverse(Quaternion.LookRotation(front));
            bounds = Offence3VehicleShowroom.Measure(renderers);
            float halfHeight = Mathf.Clamp(bounds.extents.y, .50f, 1.24f);
            pivot.localPosition += Vector3.up * (halfHeight - bounds.extents.y);
            var box = car.AddComponent<BoxCollider>();
            box.size = new Vector3(bounds.size.x * .97f, halfHeight * 2f, bounds.size.z * .94f);
            var body = car.AddComponent<Rigidbody>();
            body.constraints = RigidbodyConstraints.FreezeRotationX | RigidbodyConstraints.FreezeRotationZ;
            var drive = car.AddComponent<VehicleDrive>();
            if (GarageVehicleStats.TryGet(descriptor.id, out var stats))
            {
                drive.maximumSpeed = 23f + stats.TopSpeed * .052f;
                drive.acceleration = 14f + stats.Acceleration * .035f;
                drive.turningSpeed = 59f + stats.TargetAvoidance * .105f;
                body.mass = 940f + stats.Armor * 5f;
            }
            car.transform.SetPositionAndRotation(point + Vector3.up * (halfHeight + .5f),
                Quaternion.LookRotation(Vector3.ProjectOnPlane(facing - point, Vector3.up)));
            roster.Add(drive);
            arena.Register(drive, descriptor.id, human);
            if (human) car.AddComponent<PlayerVehicleInput>();
            return drive;
        }

        // Original training surface for missing geometry. Lines are baked into one draw call.
        private Mesh Course(string id)
        {
            var vertices = new List<Vector3>();
            var triangles = new List<int>();
            var colors = new List<Color>();
            void Quad(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Color color)
            {
                int n = vertices.Count;
                vertices.Add(a); vertices.Add(b); vertices.Add(c); vertices.Add(d);
                for (int i = 0; i < 4; i++) colors.Add(color);
                triangles.Add(n); triangles.Add(n + 1); triangles.Add(n + 2);
                triangles.Add(n); triangles.Add(n + 2); triangles.Add(n + 3);
            }
            Color tone = id switch
            {
                "v82_winter_games" => new Color(.26f,.32f,.40f),
                "v82_ghastly_bayou" => new Color(.042f,.088f,.069f),
                "v82_meteor_crater" => new Color(.16f,.075f,.042f),
                "v82_alaskan_pipeline" => new Color(.135f,.20f,.25f),
                _ => new Color(.05f,.066f,.082f)
            };
            for (int i = -100; i < 100; i += 10)
            for (int j = -100; j < 100; j += 10)
            {
                var a = new Vector3(i, 0, j);
                var x = Vector3.right * 10f;
                var z = Vector3.forward * 10f;
                Quad(a, a + z, a + z + x, a + x, tone * ((i + j) % 20 == 0 ? 1f : .87f));
            }
            for (int k = 0; k < 4; k++)
            {
                var r = Quaternion.Euler(0, 90f * k, 0);
                for (int i = -100; i < 100; i += 5)
                {
                    var p = r * new Vector3(i, 0, 98);
                    var d = r * Vector3.right * 5f;
                    var up = Vector3.up * 2f;
                    Quad(p, p + up, p + up + d, p + d, i % 10 == 0 ? tone * .42f : new Color(.88f,.34f,.026f));
                    var edge = r * new Vector3(i, .025f, 95);
                    Quad(edge, edge + d * .64f, edge + d * .64f + r * Vector3.forward * .28f,
                        edge + r * Vector3.forward * .28f, Color.white);
                }
            }
            courseMesh = new Mesh { name = "Pátio de treino" };
            courseMesh.SetVertices(vertices);
            courseMesh.SetTriangles(triangles, 0);
            courseMesh.SetColors(colors);
            return courseMesh;
        }

        private void FixedUpdate()
        {
            // A terrain mesh may have open boundaries. Recover a fallen car at its own start.
            if (arena == null || !arena.Running) return;
            for (int i = 0; i < roster.Count; i++)
            {
                var drive = roster[i];
                if (drive == null || !drive.IsAlive || drive.transform.position.y >= lowerLimit) continue;
                var body = drive.GetComponent<Rigidbody>();
                body.linearVelocity = Vector3.zero;
                body.angularVelocity = Vector3.zero;
                body.position = pads[i] + Vector3.up * 1.9f;
                body.rotation = Quaternion.LookRotation(Vector3.ProjectOnPlane(
                    pads[i == 0 ? 1 : 0] - pads[i], Vector3.up));
            }
        }

        private void OnDestroy()
        {
            foreach (var model in paintSets) model.Release();
            foreach (var material in materials) Destroy(material);
            if (courseMesh != null) Destroy(courseMesh);
        }
    }
}
