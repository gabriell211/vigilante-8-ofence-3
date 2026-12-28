using System.Collections.Generic;
using UnityEngine;

namespace Vigilante8.Gameplay
{
    public sealed partial class ArenaDestruction
    {
        // Reuse the painted triangles of the detached child, never the parent's
        // collision mesh. Bounds are in the local axes of the supplied XOBF part.
        private void AttachPart(StageEvent e, ArenaBreakable owner, Bounds? section = null)
        {
            MeshFilter original = owner.OriginalMesh;
            if (original == null || original.sharedMesh == null ||
                !original.TryGetComponent<MeshRenderer>(out var renderer)) return;
            Mesh data = original.sharedMesh;
            Vector3 offset = owner.transform.InverseTransformPoint(e.position);
            if (e.kind == EventKind.Orca) offset = Vector3.zero;
            if (section.HasValue)
            {
                if (!data.isReadable) return;
                var vertices = data.vertices;
                var indices = data.triangles;
                var retained = new List<int>();
                // ReadDamage builds a unique in-memory mesh for each HEAD. Remove the moving
                // triangles from that instance while the stationary variant is still pending.
                bool detachNow = e.tick == 0 && owner.TransitionDelay > 0 && original.gameObject.activeSelf;
                var fixedPart = detachNow ? new List<int>() : null;
                var bounds = section.Value;
                for (int i = 0; i < indices.Length; i += 3)
                {
                    int a = indices[i], b = indices[i + 1], c = indices[i + 2];
                    bool moves = bounds.Contains(vertices[a] - offset) && bounds.Contains(vertices[b] - offset) &&
                        bounds.Contains(vertices[c] - offset);
                    var batch = moves ? retained : fixedPart;
                    if (batch == null) continue;
                    batch.Add(a);
                    batch.Add(b);
                    batch.Add(c);
                }
                if (retained.Count == 0) return;
                e.cutout = Instantiate(data);
                e.cutout.SetTriangles(retained, 0, true);
                if (fixedPart != null && fixedPart.Count > 0)
                {
                    data.SetTriangles(fixedPart, 0, true);
                    if (owner.Solid is MeshCollider solid) solid.sharedMesh = data;
                }
                data = e.cutout;
            }
            var go = new GameObject("Peça móvel • " + e.kind);
            e.visual = go.transform;
            e.visual.SetParent(transform, false);
            e.visual.SetPositionAndRotation(e.position, owner.transform.rotation);
            var part = new GameObject("XOBF • " + owner.SourceName);
            part.transform.SetParent(e.visual, false);
            part.transform.localPosition = -offset;
            part.AddComponent<MeshFilter>().sharedMesh = data;
            part.AddComponent<MeshRenderer>().sharedMaterial = renderer.sharedMaterial;
            if (e.tick < 0) go.SetActive(false);
        }

        private static void ReleasePart(StageEvent e)
        {
            if (e.visual != null) Destroy(e.visual.gameObject);
            if (e.cutout != null) Destroy(e.cutout);
        }

        private VehicleDrive ChooseCar(Vector3 point, bool random = false)
        {
            VehicleDrive target = null;
            float best = float.PositiveInfinity;
            int count = 0;
            foreach (var car in stageCars)
            {
                if (!ActiveCar(car)) continue;
                float gap = (car.transform.position - point).sqrMagnitude;
                if (random ? eventRandom.Next(++count) != 0 : gap >= best) continue;
                best = gap;
                target = car;
            }
            return target;
        }

        private bool FloorAt(Vector3 position, out RaycastHit hit)
        {
            var floor = stageTerrain != null ? stageTerrain.Floor : null;
            if (floor != null)
            {
                var bounds = floor.bounds;
                position.y = bounds.max.y + 1;
                return floor.Raycast(new Ray(position, Vector3.down), out hit, bounds.size.y + 2);
            }
            hit = default;
            return false;
        }

        private bool MoveHazard(StageEvent e)
        {
            if (e.cooldown > 0) e.cooldown--;
            switch (e.kind)
            {
                case EventKind.Doughnut:
                    if (!Roll(e, false)) return false;
                    break;
                case EventKind.Drum:
                    if (!Roll(e, true)) return false;
                    break;
                case EventKind.Thruster:
                case EventKind.Ghost:
                    if (!Pursue(e)) return false;
                    break;
                case EventKind.ForkLoad:
                    e.velocity.y -= .009f;
                    e.position += e.velocity;
                    if (e.visual != null) e.visual.Rotate(0, 0, 6);
                    if (e.tick >= 1800 || (FloorAt(e.position, out var ground) &&
                        e.position.y <= ground.point.y + 1.3f) || TouchingCar(e, 2.6f) != null)
                    {
                        Burst(e.position, Spectral, 6);
                        Radiation(e.position, 0x28561 * NativeScale);
                        return false;
                    }
                    break;
                case EventKind.Rocket:
                    if (e.tick % 8 == 0) Burst(e.position - Vector3.up * 49, Plasma, 4);
                    if (e.tick < 60) return true;
                    e.velocity.y = Mathf.Min(e.velocity.y + 42 * NativeScale, 0x12a06 * NativeScale);
                    e.position += e.velocity;
                    // Destruction launches mode 10/11, which breaks up at the first altitude threshold.
                    if (transform.InverseTransformPoint(e.position).y > -0x205801 * NativeScale)
                    {
                        Burst(e.position, Plasma, 22);
                        return false;
                    }
                    break;
                case EventKind.Meteor:
                    if (e.tick < 360) return true;
                    e.position.y -= 30517 * NativeScale;
                    if (e.tick % 6 == 0) Burst(e.position, Plasma, 7);
                    if (e.position.y > e.referenceY) return true;
                    e.position.y = e.referenceY;
                    Burst(e.position, Plasma, 16);
                    for (int n = 0; n < 12; n++)
                        Burst(e.position + new Vector3(eventRandom.Next(-4096, 4096) * .01f, 6f,
                            eventRandom.Next(-4096, 4096) * .01f), Steam, 2);
                    foreach (var car in stageCars)
                        if (ActiveCar(car)) Strike(car, Vector3.up * 7, 0);
                    return false;
                case EventKind.Orca:
                    Swim(e);
                    break;
            }
            if (e.visual != null) e.visual.position = e.position;
            return true;
        }

        private VehicleDrive TouchingCar(StageEvent e, float radius)
        {
            if (e.cooldown != 0) return null;
            var nearest = ChooseCar(e.position);
            if (nearest == null || (nearest.transform.position - e.position).sqrMagnitude > radius * radius)
                return null;
            return nearest;
        }

        // Config 195 has twelve radial sections. A compound kinematic collider
        // follows the painted ring, leaving the central opening clear for shots.
        private const float RingCenter = 9.15f;
        private const float RingWidth = 3.85f;
        private const float DrumRadius = 4.48f;
        private readonly RaycastHit[] ringHits = new RaycastHit[32];

        private void PrepareRoller(StageEvent e)
        {
            var root = e.visual.gameObject;
            var body = root.AddComponent<Rigidbody>();
            body.isKinematic = true;
            body.useGravity = false;
            e.wheel = root.AddComponent<ArenaBreakable>();
            bool steel = e.kind == EventKind.Drum;
            var broken = new ArenaBreakable.State(null, steel ? 786 : 196, 0, false);
            e.wheel.Initialize(this, e.source.Stage, steel ? "SheetMetalDrum2" : "Donut", e.source.HeadIndex,
                steel ? 1000 : e.source.ObjectId, steel ? e.source.ConfigIndex : 195, 0, 0, 0x80,
                e.source.MaxHealth, new[] { broken }, null, null, null);
            if (!steel) e.wheel.Intact.localRotation = Quaternion.Euler(0, 45, 0);
            e.visual.GetChild(0).SetParent(e.wheel.Intact, true);
            if (steel)
            {
                var drum = e.wheel.Intact.gameObject.AddComponent<CapsuleCollider>();
                drum.direction = 0;
                drum.radius = DrumRadius;
                drum.height = 15.6f;
                return;
            }
            for (int n = 0; n < 12; n++)
            {
                var segment = new GameObject("Aro").transform;
                segment.SetParent(e.wheel.Intact, false);
                var arc = Quaternion.Euler(n * 30, 0, 0);
                segment.localRotation = arc;
                segment.localPosition = arc * Vector3.up * RingCenter;
                segment.gameObject.AddComponent<BoxCollider>().size = new Vector3(6.6f, RingWidth * 2, 4.92f);
            }
        }

        private void SweepDoughnut(StageEvent e)
        {
            float distance = e.velocity.magnitude;
            if (distance < .0001f || e.wheel == null) return;
            var direction = e.velocity / distance;
            Vector3 normal = default;
            float travel = distance;
            var axis = Vector3.Cross(e.wheel.Intact.right, Vector3.up).normalized;
            for (int n = 0; n < 12; n++)
            {
                float angle = n * Mathf.PI / 6f;
                var point = e.position + (Vector3.up * Mathf.Cos(angle) + axis * Mathf.Sin(angle)) * RingCenter;
                int count = physicsScene.SphereCast(point, 3.35f, direction, ringHits, travel + .02f,
                    Physics.AllLayers, QueryTriggerInteraction.Ignore);
                for (int i = 0; i < count; i++)
                {
                    var hit = ringHits[i];
                    var obstacle = hit.collider;
                    if (hit.distance <= 0 || hit.distance >= travel + .02f || obstacle.attachedRigidbody != null ||
                        !obstacle.transform.IsChildOf(transform) || obstacle == stageTerrain.Floor ||
                        obstacle == stageTerrain.WaterSurface || (e.tick <= 30 && obstacle.transform.IsChildOf(e.source.transform)) ||
                        Vector3.Dot(direction, hit.normal) >= 0) continue;
                    normal = hit.normal;
                    travel = Mathf.Max(0, hit.distance - .02f);
                }
            }
            e.position += direction * travel;
            if (normal.sqrMagnitude <= .01f) return;
            e.velocity = Vector3.Reflect(e.velocity, normal);
            Burst(e.position - normal * RingCenter, Steam, 2);
        }

        private bool Roll(StageEvent e, bool steel)
        {
            if (e.tick > 3600 || (e.wheel != null && e.wheel.Destroyed)) return false;
            float radius = steel ? DrumRadius : 13f;
            if (!FloorAt(e.position, out var ground)) return false;
            float floor = ground.point.y;
            if (steel)
            {
                // SheetMetalDrum2 reverses after 240 ticks on level ground, sooner after a strike.
                if (e.tick == 1) e.referenceY = floor + .0655f;
                float slope = Mathf.Max(0, e.referenceY - floor);
                if (slope < .3276f && e.cooldown == 0)
                {
                    slope += .3276f;
                    e.cooldown = 240;
                    e.velocity.z *= -1;
                }
                e.position.y = floor + radius;
                e.position.z += slope / 12 * Mathf.Sign(e.velocity.z);
                e.spin += Mathf.Sign(e.velocity.z) * slope / (12 * radius) * Mathf.Rad2Deg;
            }
            else
            {
                if (e.position.y <= floor + radius + .2048f && e.velocity.y < 0)
                {
                    e.velocity = Vector3.Reflect(e.velocity, ground.normal);
                    e.velocity.y *= .5f;
                    e.position.y = floor + radius;
                    if (Vector3.ProjectOnPlane(e.velocity, Vector3.up).magnitude < .0457f) return false;
                }
                else e.velocity.y -= .009f;
                if (e.wheel != null) SweepDoughnut(e);
                else e.position += e.velocity;
                e.spin += e.velocity.magnitude / radius * Mathf.Rad2Deg;
            }
            if (e.visual != null)
            {
                var forward = Vector3.ProjectOnPlane(e.velocity, Vector3.up);
                var rotation = steel || forward.sqrMagnitude < .0001f ? Quaternion.identity : Quaternion.LookRotation(forward);
                e.visual.rotation = rotation * Quaternion.Euler(e.spin, 0, 0) *
                    (steel ? Quaternion.identity : Quaternion.Euler(0, -45, 0));
            }
            // The reversal countdown is independent of vehicle contact.
            foreach (var car in stageCars)
            {
                if (!ActiveCar(car)) continue;
                var delta = car.transform.position - e.position;
                if (delta.sqrMagnitude > (radius + 2) * (radius + 2) || Vector3.Dot(delta, e.velocity) <= 0)
                    continue;
                if (!steel && e.wheel != null)
                {
                    var local = Quaternion.Inverse(e.wheel.Intact.rotation) * delta;
                    float distance = Mathf.Sqrt(local.y * local.y + local.z * local.z);
                    if (Mathf.Abs(local.x) > 4.6f || Mathf.Abs(distance - RingCenter) > RingWidth + 1.3f)
                        continue;
                }
                Strike(car, Vector3.up * 4 + e.velocity.normalized * 10, steel ? 10 : .3f);
                Burst(car.transform.position, Steam, 2);
                if (steel)
                {
                    e.velocity.z *= -1;
                    e.cooldown = 60;
                }
                else e.velocity = Vector3.Reflect(e.velocity, delta.normalized);
                break;
            }
            return true;
        }

        private bool Pursue(StageEvent e)
        {
            bool ghost = e.kind == EventKind.Ghost;
            if (e.tick < (ghost ? 60 : 30)) return true;
            if (e.tick >= (ghost ? 480 : 750))
            {
                Burst(e.position, ghost ? Spectral : Plasma, 3);
                return false;
            }
            if (ghost && e.tick < 180)
            {
                if (e.tick % 12 == 0) Burst(e.position, Spectral, 1.45f);
                return true;
            }
            if (!ActiveCar(e.target)) e.target = ChooseCar(e.position, !ghost);
            if (e.target != null)
            {
                var delta = e.target.transform.position - e.position;
                if (ghost)
                {
                    var desired = (delta + Vector3.up * 2.048f).normalized * 1.5258f;
                    e.velocity += Vector3.ClampMagnitude((desired - e.velocity) / 16f, .0256f);
                }
                else
                {
                    e.velocity = Vector3.RotateTowards(e.velocity, delta.normalized * .7629f, .043f, .03814f);
                    if (FloorAt(e.position, out var ground) && e.position.y < ground.point.y + 6)
                        e.velocity.y = Mathf.Abs(e.velocity.y);
                    if (e.visual != null && e.velocity.sqrMagnitude > .001f)
                        e.visual.rotation = Quaternion.LookRotation(e.velocity) * Quaternion.Euler(11.95f, 0, 0);
                }
            }
            e.position += e.velocity;
            if (e.tick % 4 == 0) Burst(e.position, ghost ? Spectral : Plasma, ghost ? 1.65f : 2.3f);
            var car = TouchingCar(e, ghost ? 3.1f : 7);
            if (car == null) return true;
            Strike(car, e.velocity.normalized * 12 + Vector3.up * 2, ghost ? 0 : .1f);
            Burst(car.transform.position, ghost ? Spectral : Plasma, 3);
            if (ghost) return false;
            e.target = ChooseCar(e.position, true);
            e.velocity *= .5f;
            e.cooldown = 15;
            return true;
        }

        // Closed RSEG route 16 in Oilfield/OILFIELD.unity, starting at the
        // segment selected by the platform's off-shore spawn position.
        private static readonly Vector2[] OrcaRoute =
        {
            new(8298.7304f, 6243.708f), new(8382.0544f, 6259.624f), new(8359.5856f, 6396.3136f),
            new(8300.8112f, 6491.7048f), new(8306.2192f, 6591.0496f), new(8373.628f, 6630.3704f),
            new(8453.2864f, 6591.7512f), new(8490.0344f, 6435.8704f), new(8547.7656f, 6342.012f),
            new(8647.9432f, 6316.7336f), new(8702.4784f, 6386.7168f), new(8658.8272f, 6535.344f),
            new(8496.3256f, 6498.2072f), new(8324.9448f, 6495.5536f), new(8245.4264f, 6617.596f),
            new(8184.1552f, 6643.6856f), new(8131.616f, 6607.3368f), new(8132.0208f, 6532.4896f),
            new(8189.1912f, 6440.3168f), new(8234.1304f, 6333.5856f)
        };

        private void Swim(StageEvent e)
        {
            var waypoint = OrcaRoute[e.waypoint];
            var goal = transform.TransformPoint(waypoint.x, 0, waypoint.y);
            float surface = stageTerrain != null && stageTerrain.WaterSurface != null
                ? stageTerrain.WaterSurface.bounds.center.y : e.source.transform.position.y - 23.59f;
            goal.y = surface - (e.submerged ? 20.48f : 0);
            var delta = goal - e.position;
            if (Mathf.Max(Mathf.Abs(delta.x), Mathf.Abs(delta.z)) < 6.5536f)
            {
                e.waypoint = (e.waypoint + (eventRandom.Next(2) == 0 ? 1 : -1) + OrcaRoute.Length) % OrcaRoute.Length;
                if (eventRandom.Next(4) == 0) e.submerged = !e.submerged;
            }
            var heading = Vector3.ProjectOnPlane(delta, Vector3.up).normalized;
            heading.y = Mathf.Clamp(delta.y / 20.48f, -.5f, .5f);
            e.velocity = Vector3.RotateTowards(e.velocity, heading.normalized, 22 * Mathf.PI / 2048, 0);
            e.position += e.velocity * .7629f;
            if (e.visual != null) e.visual.rotation = Quaternion.LookRotation(e.velocity);
            if (e.tick % 16 == 0 && !e.submerged) Burst(e.position, Steam, 2.4f);
            var car = TouchingCar(e, 12);
            if (car == null) return;
            Strike(car, e.velocity * 10 + Vector3.up * 5, 1.3f);
            e.cooldown = 60;
        }
    }
}
