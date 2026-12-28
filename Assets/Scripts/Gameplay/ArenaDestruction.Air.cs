using System.Collections.Generic;
using UnityEngine;

namespace Vigilante8.Gameplay
{
    public sealed partial class ArenaDestruction
    {
        // Pickup cases 0, 7 and 8 are independent of weapon slots.
        private enum Bonus { Repair, Air, Sea }
        private const double WheelDuration = 500.0 / StageRate;
        private static readonly Color[] BonusColors =
            { new(.25f, 1f, .36f), new(.13f, .86f, 1f), new(.15f, .40f, 1.35f) };
        private static readonly string[] BonusNames = { "Reparo", "Rodas aéreas", "Rodas marítimas" };

        private sealed class StageBonus
        {
            public Bonus kind;
            public Transform icon;
            public Vector3 position;
            public VehicleDrive owner;
            public Rigidbody body;
            public double remaining;
        }

        private readonly List<StageBonus> airWheels = new();
        private readonly List<VehicleDrive> airCandidates = new();
        private WeaponArena airArena;
        private readonly Mesh[] emblems = new Mesh[3];
        private Material airMaterial;

        private void AirWheelsAt(Vector3 at) => BonusAt(at, Bonus.Air);
        private void SeaWheelsAt(Vector3 at) => BonusAt(at, Bonus.Sea);
        private void RepairAt(Vector3 at) => BonusAt(at, Bonus.Repair);

        private void BonusAt(Vector3 at, Bonus kind)
        {
            airArena = GetComponent<WeaponArena>();
            if (airArena == null || !airArena.Running || !airArena.Ground(at, out var spot)) return;
            if (airMaterial == null)
            {
                var shader = Resources.Load<Shader>("Armament/Beacon");
                if (shader == null) return;
                airMaterial = new Material(shader);
            }
            if (emblems[(int)kind] == null) emblems[(int)kind] = BonusEmblem(kind);
            if (kind == Bonus.Sea && stageTerrain == null) stageTerrain = GetComponentInChildren<ArenaScenery>();

            // WeaponArena closes registration before play. Never query cars in other battles.
            GetComponentsInChildren(true, airCandidates);
            var marker = new GameObject(BonusNames[(int)kind]);
            marker.transform.SetParent(transform, false);
            marker.transform.position = spot;
            marker.AddComponent<MeshFilter>().sharedMesh = emblems[(int)kind];
            marker.AddComponent<MeshRenderer>().sharedMaterial = airMaterial;
            airWheels.Add(new StageBonus { kind = kind, icon = marker.transform, position = spot });
            Burst(spot, BonusColors[(int)kind], 1.4f);
        }

        private void AirTick(float dt)
        {
            if (airWheels.Count == 0 || !(dt > 0f) || float.IsInfinity(dt)) return;
            if (airArena == null || !airArena.Running)
            {
                AirDispose();
                return;
            }
            for (int i = airWheels.Count - 1; i >= 0; i--)
            {
                var wheel = airWheels[i];
                if (wheel.icon == null)
                {
                    EndAir(i);
                    continue;
                }
                if (wheel.remaining <= 0f)
                {
                    wheel.icon.position = wheel.position + Vector3.up * (.15f * Mathf.Sin(Time.time * 3f));
                    wheel.icon.rotation = Quaternion.Euler(0, Time.time * 72f, 0);
                    foreach (var car in airCandidates)
                    {
                        if (!ActiveCar(car) || car.Armament == null || car.Armament.Arena != airArena ||
                            !car.TryGetComponent<Rigidbody>(out var body) || body.isKinematic) continue;
                        var nearest = car.TryGetComponent<BoxCollider>(out var box) && box.enabled
                            ? box.ClosestPoint(wheel.position) : car.transform.position;
                        if ((nearest - wheel.position).sqrMagnitude > 1.24f * 1.24f) continue;
                        Burst(wheel.position, BonusColors[(int)wheel.kind], 2f);
                        if (wheel.kind == Bonus.Repair)
                        {
                            car.Repair(500f);
                            EndAir(i);
                            break;
                        }
                        // A second wheel pickup replaces the mode without stacking forces.
                        var active = airWheels.Find(other => other.owner == car);
                        car.AirAssist = wheel.kind == Bonus.Air ? this : null;
                        if (active != null)
                        {
                            active.kind = wheel.kind;
                            active.icon.GetComponent<MeshFilter>().sharedMesh = emblems[(int)wheel.kind];
                            active.icon.name = BonusNames[(int)wheel.kind];
                            active.remaining = WheelDuration;
                            EndAir(i);
                            break;
                        }
                        wheel.owner = car;
                        wheel.body = body;
                        wheel.remaining = WheelDuration;
                        break;
                    }
                    continue;
                }

                var driver = wheel.owner;
                if (!ActiveCar(driver) || driver.Armament == null || driver.Armament.Arena != airArena ||
                    (wheel.kind == Bonus.Air && driver.AirAssist != this) ||
                    wheel.body == null || wheel.body.isKinematic)
                {
                    EndAir(i);
                    continue;
                }

                // Damped hover above the same terrain or water used for pickup projection.
                // Ground already includes the .95 m item offset. Never snap a car onto a roof.
                var position = wheel.body.position;
                if (wheel.kind == Bonus.Sea)
                {
                    var water = stageTerrain != null ? stageTerrain.WaterSurface : null;
                    if (water != null && water.enabled && airArena.Ground(position, out var support) &&
                        Mathf.Abs(support.y - .95f - water.bounds.max.y) < .06f &&
                        water.Raycast(new Ray(position + Vector3.up, Vector3.down), out _, 3.5f))
                        driver.SeaThrust();
                }
                else if (airArena.Ground(position, out var floor))
                {
                    float error = floor.y + 2.1f - position.y;
                    if (error <= 4f && error >= -5f)
                    {
                        float gravity = wheel.body.useGravity ? -Physics.gravity.y : 0f;
                        float lift = gravity + error * 20f - wheel.body.linearVelocity.y * 7f;
                        wheel.body.AddForce(Vector3.up * Mathf.Clamp(lift, 0f, 48f), ForceMode.Acceleration);
                    }
                }
                wheel.icon.position = position + Vector3.up * 2.1f;
                wheel.icon.rotation = driver.transform.rotation;
                wheel.icon.localScale = Vector3.one * (.52f * Mathf.Clamp01((float)wheel.remaining));
                wheel.remaining -= dt;
                if (wheel.remaining <= 0f)
                {
                    Burst(position, BonusColors[(int)wheel.kind], 1f);
                    EndAir(i);
                }
            }
        }

        private void EndAir(int index)
        {
            var wheel = airWheels[index];
            if (wheel.owner != null && wheel.owner.AirAssist == this) wheel.owner.AirAssist = null;
            if (wheel.icon != null) Destroy(wheel.icon.gameObject);
            airWheels.RemoveAt(index);
        }

        private void AirDispose()
        {
            while (airWheels.Count > 0) EndAir(airWheels.Count - 1);
            airCandidates.Clear();
            for (int i = 0; i < emblems.Length; ++i)
            {
                if (emblems[i] != null) Destroy(emblems[i]);
                emblems[i] = null;
            }
            if (airMaterial != null) Destroy(airMaterial);
            airMaterial = null;
            airArena = null;
        }

        // Double-sided unlit wheel and swept wings. No primitive colliders or scene-wide resources.
        private static Mesh BonusEmblem(Bonus kind)
        {
            Color tint = BonusColors[(int)kind];
            var vertices = new List<Vector3>();
            var indices = new List<int>();
            var colors = new List<Color>();
            void Quad(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Color tint)
            {
                int n = vertices.Count;
                vertices.Add(a); vertices.Add(b); vertices.Add(c); vertices.Add(d);
                for (int i = 0; i < 4; i++) colors.Add(tint);
                indices.Add(n); indices.Add(n + 1); indices.Add(n + 2);
                indices.Add(n); indices.Add(n + 2); indices.Add(n + 3);
            }
            for (int i = 0; i < 32; i++)
            {
                var a = Quaternion.Euler(0, 0, i * 11.25f) * Vector3.right;
                var b = Quaternion.Euler(0, 0, (i + 1) * 11.25f) * Vector3.right;
                Quad(a * .61f, b * .61f, b * .46f, a * .46f, i % 2 == 0 ? tint : tint * .65f);
                if (kind == Bonus.Air) Quad(a * .31f, b * .31f, b * .24f, a * .24f, Color.white);
                var floor = Vector3.down * .78f;
                var u = new Vector3(a.x, 0, a.y);
                var v = new Vector3(b.x, 0, b.y);
                Quad(floor + u, floor + v, floor + v * .91f, floor + u * .91f, tint);
            }
            if (kind == Bonus.Repair)
            {
                Quad(new(-.11f,-.4f,0),new(.11f,-.4f,0),new(.11f,.4f,0),new(-.11f,.4f,0),Color.white);
                Quad(new(-.4f,-.11f,0),new(.4f,-.11f,0),new(.4f,.11f,0),new(-.4f,.11f,0),Color.white);
            }
            else if (kind == Bonus.Sea)
            {
                for (int row = -1; row <= 1; row++)
                    for (int i = -5; i < 5; i++)
                    {
                        var a = new Vector3(i * .19f, row * .21f + .079f * Mathf.Sin(i * 1.6f), .01f);
                        var b = new Vector3((i+1)*.19f, row*.21f + .079f * Mathf.Sin((i+1)*1.6f), .01f);
                        Quad(a, b, b + Vector3.up * .09f, a + Vector3.up * .09f, Color.white);
                    }
            }
            else for (int side = -1; side <= 1; side += 2)
                for (int i = 0; i < 3; i++)
                {
                    float y = .23f - .20f * i;
                    float x = side * (1.26f - .15f * i);
                    Quad(new(side * .54f, y, 0), new(x, y + .29f, 0), new(x - side * .11f, y + .08f, 0),
                        new(side * .54f, y - .15f, 0), i == 0 ? Color.white : tint);
                }
            var mesh = new Mesh { name = "Emblema • " + BonusNames[(int)kind] };
            mesh.SetVertices(vertices);
            mesh.SetColors(colors);
            mesh.SetTriangles(indices, 0);
            mesh.UploadMeshData(true);
            return mesh;
        }
    }
}
