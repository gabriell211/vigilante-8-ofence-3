using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;
using static Vigilante8.Gameplay.WeaponEffects;

namespace Vigilante8.Gameplay
{
    /// <summary>All simulation, target queries and visual resources belong to a single arena.</summary>
    [DisallowMultipleComponent]
    internal sealed class WeaponEffectsSession : MonoBehaviour
    {
        private sealed class Effect
        {
            public VehicleDrive owner, target;
            public Pattern pattern;
            public Vector3 position, velocity;
            public Color tint;
            public float age, duration, nextPulse;
        }

        private static readonly Color Amber = new Color(1.5f, 0.46f, 0.05f);
        private static readonly Color Ice = new Color(0.2f, 1.1f, 1.7f);
        private static readonly Color Violet = new Color(0.96f, 0.32f, 1.65f);
        private static readonly Color Mint = new Color(0.33f, 1.1f, 0.55f);
        private const float Gravity = 27f;
        private readonly List<VehicleDrive> cars = new();
        private readonly List<Effect> active = new();
        private readonly HashSet<VehicleDrive> chained = new();
        private readonly Dictionary<ArenaBreakable, Vector3> coneHits = new();
        private ArenaDestruction destruction;
        private RaycastHit[] intersections = new RaycastHit[16];
        private WeaponEffectsVisuals fx;
        private PhysicsScene physicsScene;

        private void Awake()
        {
            fx = new WeaponEffectsVisuals(transform);
            TryGetComponent(out destruction);
            physicsScene = gameObject.scene.GetPhysicsScene();
        }

        private void OnDestroy() => fx?.Release();
        private void Update() => fx.Tick();

        private bool Member(VehicleDrive car) =>
            car != null && car.isActiveAndEnabled && car.IsAlive && car.transform.IsChildOf(transform);

        // Ignore the shooter and other sessions. For piercing beams and splash, only scenery blocks.
        private bool Trace(Vector3 start, Vector3 end, VehicleDrive owner, bool sceneryOnly,
            out RaycastHit closest, out VehicleDrive victim)
        {
            closest = default;
            victim = null;
            Vector3 ray = end - start;
            float distance = ray.magnitude;
            if (distance < 0.001f) return false;
            int count;
            do
            {
                count = physicsScene.SphereCast(start, sceneryOnly ? 0.035f : 0.18f, ray / distance,
                    intersections, distance, Physics.AllLayers, QueryTriggerInteraction.Ignore);
                if (count < intersections.Length) break;
                // Unsorted physics results must include the nearest wall.
                System.Array.Resize(ref intersections, intersections.Length * 2);
            } while (true);
            bool found = false;
            for (int i = 0; i < count; ++i)
            {
                var hit = intersections[i];
                var other = hit.collider.transform;
                if (other.IsChildOf(owner.transform) || !other.IsChildOf(transform) ||
                    (found && hit.distance >= closest.distance)) continue;
                var car = other.GetComponentInParent<VehicleDrive>();
                if (car != null && (sceneryOnly || !Member(car))) continue;
                closest = hit;
                victim = car;
                found = true;
            }
            return found;
        }

        private bool Clear(Vector3 start, Vector3 end, VehicleDrive owner) =>
            !Trace(start, end, owner, true, out _, out _);

        private VehicleDrive Acquire(VehicleDrive owner, Vector3 from, float range, bool chain = false)
        {
            VehicleDrive best = null;
            float score = float.PositiveInfinity;
            foreach (var other in cars)
            {
                if (!Member(other) || other == owner || (chain && chained.Contains(other))) continue;
                Vector3 delta = other.transform.position - from;
                float distance = delta.magnitude;
                if (distance > range || distance < 0.001f) continue;
                float cost = chain ? distance : distance + 24f * (1f - Vector3.Dot(owner.transform.forward, delta / distance));
                if (cost >= score || (chain && !Clear(from, other.transform.position, owner))) continue;
                score = cost;
                best = other;
            }
            return best;
        }

        private static void Push(VehicleDrive car, Vector3 impulse)
        {
            if (car != null && car.IsAlive && car.TryGetComponent<Rigidbody>(out var body) && !body.isKinematic)
                body.AddForce(impulse, ForceMode.VelocityChange);
        }

        private static void Hit(VehicleDrive car, VehicleDrive owner, float damage, Vector3 impulse)
        {
            Push(car, impulse);
            car.TakeDamage(damage, owner);
        }

        private Effect Add(VehicleDrive owner, VehicleDrive target, Pattern pattern, Vector3 position,
            Vector3 velocity, Color tint, float duration)
        {
            var effect = new Effect
            {
                owner = owner, target = target, pattern = pattern, position = position,
                velocity = velocity, tint = tint, duration = duration
            };
            active.Add(effect);
            return effect;
        }

        internal bool Fire(VehicleDrive owner, Pattern pattern)
        {
            if (pattern != Pattern.Primary) GetComponentsInChildren(false, cars);
            var start = owner.transform.position;
            var front = owner.transform.forward;
            var target = pattern == Pattern.Primary ? null : Acquire(owner, start, 240f);
            // Free aiming never needs an opponent. Only tracking and tether attacks
            // require a lock, so a rejected attempt won't consume the player's ammo.
            if (target == null && NeedsLock(pattern)) return false;
            var point = target == null ? start + front * 40f : target.transform.position;
            var delta = point - start;
            var aim = Vector3.Dot(front, delta.normalized) > 0.955f ? delta.normalized : front;
            switch (pattern)
            {
                case Pattern.Primary:
                    Add(owner, target, pattern, start, front * 138f, Amber, 0.88f);
                    break;
                case Pattern.Rocket:
                    Add(owner, target, pattern, start, aim * 62f, Amber, 3f);
                    break;
                case Pattern.Missile:
                    Add(owner, target, pattern, start, front * 44f, Ice, 5f);
                    break;
                case Pattern.Cannon:
                case Pattern.Slug:
                    Add(owner, target, pattern, start, aim * (pattern == Pattern.Slug ? 145f : 102f),
                        pattern == Pattern.Slug ? Ice : Amber, 2f);
                    break;
                case Pattern.Mortar:
                    float flightTime = Mathf.Clamp(delta.magnitude / 37f, 0.9f, 3.3f);
                    var offset = Vector3.ClampMagnitude(delta, 122f);
                    Add(owner, target, pattern, start, offset / flightTime + Vector3.up * (Gravity * flightTime / 2f),
                        Violet, flightTime);
                    fx.Ring(start + offset, 3f, Violet, flightTime);
                    break;
                case Pattern.Mine:
                case Pattern.Exhaust:
                    var behind = start - front * 3.5f;
                    if (!Clear(start, behind, owner)) return false;
                    if (pattern == Pattern.Mine && Trace(behind, behind + Vector3.down * 4f, owner, true,
                            out var ground, out _)) behind = ground.point + Vector3.up * 0.2f;
                    Add(owner, target, pattern, behind, Vector3.zero, pattern == Pattern.Mine ? Amber : Mint,
                        pattern == Pattern.Mine ? 18f : 1.45f);
                    break;
                case Pattern.Flame:
                    Cone(owner, front, 12f, 0.88f, 7f, 0.6f, Amber, flame: true);
                    break;
                case Pattern.Burst:
                case Pattern.Salvo:
                    bool guided = pattern == Pattern.Salvo;
                    for (int i = -1; i <= 1; i++)
                    {
                        var heading = Quaternion.AngleAxis((guided ? 26f : 5f) * i, Vector3.up) * aim;
                        Add(owner, target, pattern, start, heading * (guided ? 42f : 96f),
                            guided ? Violet : Amber, guided ? 4f : 1.1f);
                    }
                    break;
                case Pattern.Tow:
                case Pattern.Spin:
                case Pattern.Throw:
                    float reach = pattern == Pattern.Throw ? 13f : 38f;
                    if (delta.magnitude > reach || !Clear(start, point, owner)) return false;
                    Add(owner, target, pattern, start, Vector3.zero, pattern == Pattern.Spin ? Violet : Ice,
                        pattern == Pattern.Tow ? 0.34f : 0.68f);
                    break;
                case Pattern.Pressure:
                    Cone(owner, front, 23f, 0.45f, 28f, 17f, Ice);
                    break;
                case Pattern.Airstrike:
                    for (int i = -1; i <= 1; i++)
                    {
                        var landing = point + owner.transform.right * (i * 3.8f);
                        float delay = 0.68f + i * 0.15f;
                        fx.Ring(landing, 2.6f, Amber, delay);
                        Add(owner, target, pattern, landing + Vector3.up * 24f, Vector3.down * (24f / delay), Amber, delay);
                    }
                    break;
                case Pattern.Lance:
                    Cone(owner, aim, 100f, 0.994f, 39f, 6f, Ice);
                    break;
                case Pattern.Magnet:
                    Add(owner, target, pattern, start, aim * 40f, Violet, 4f);
                    break;
                case Pattern.Chain:
                    if (delta.magnitude > 54f || !Clear(start, point, owner)) return false;
                    chained.Clear();
                    for (int i = 0; i < 3 && target != null; i++)
                    {
                        chained.Add(target);
                        point = target.transform.position;
                        fx.Discharge(start, point, Ice);
                        Hit(target, owner, 43f - 10f * i, Vector3.up * 3f);
                        start = point;
                        target = Acquire(owner, start, 20f, true);
                    }
                    chained.Clear();
                    break;
                case Pattern.Slash:
                case Pattern.Rush:
                    Push(owner, front * (pattern == Pattern.Slash ? 12f : 18f));
                    Add(owner, target, pattern, start, front, pattern == Pattern.Slash ? Ice : Violet, 0.56f);
                    break;
                case Pattern.Pulse:
                    Add(owner, target, pattern, start, Vector3.zero, Violet, 1.1f);
                    break;
                case Pattern.Freeze:
                case Pattern.Column:
                case Pattern.Vortex:
                    if (!Clear(start, point, owner)) return false;
                    var center = pattern == Pattern.Vortex ? start : point;
                    float lifetime = pattern == Pattern.Freeze ? 2f : pattern == Pattern.Column ? 0.7f : 2.7f;
                    Add(owner, target, pattern, center, Vector3.zero, pattern == Pattern.Column ? Amber : Ice, lifetime);
                    break;
                default:
                    return false;
            }
            return true;
        }

        private static bool NeedsLock(Pattern pattern) => pattern switch
        {
            Pattern.Missile or Pattern.Salvo or Pattern.Tow or Pattern.Throw or Pattern.Spin or
            Pattern.Airstrike or Pattern.Magnet or Pattern.Chain or Pattern.Freeze or Pattern.Column or
            Pattern.Vortex => true,
            _ => false
        };

        private void Cone(VehicleDrive owner, Vector3 axis, float length, float dot, float damage,
            float push, Color tint, bool flame = false)
        {
            Vector3 start = owner.transform.position;
            coneHits.Clear();
            int rays = dot > 0.99f ? 0 : 3;
            for (int i = -rays; i <= rays; ++i)
            {
                float yaw = i * Mathf.Acos(dot) * Mathf.Rad2Deg / 3f;
                var end = start + Quaternion.AngleAxis(yaw, Vector3.up) * axis * length;
                if (Trace(start, end, owner, true, out var hit, out _))
                {
                    end = hit.point;
                    var obstacle = hit.collider.GetComponentInParent<ArenaBreakable>();
                    if (obstacle != null) coneHits[obstacle] = end;
                }
                if (flame)
                {
                    var hot = Vector3.Lerp(start, end, 0.56f);
                    fx.Beam(start, hot, new Color(1.7f, 0.9f, 0.2f), 0.65f, 0.14f);
                    fx.Beam(hot, end, tint, 0.43f, 0.19f);
                }
                else fx.Beam(start, end, tint, 0.28f, 0.19f);
            }
            foreach (var other in cars)
            {
                if (!Member(other) || owner == other) continue;
                Vector3 delta = other.transform.position - start;
                if (delta.magnitude <= length && Vector3.Dot(axis, delta.normalized) >= dot &&
                    Clear(start, other.transform.position, owner))
                    Hit(other, owner, damage, delta.normalized * push);
            }
            // Seven visual rays still carry a single dose per object.
            foreach (var contact in coneHits)
                contact.Key.ApplyDamage(Mathf.CeilToInt(damage), contact.Value);
        }

        private void FixedUpdate()
        {
            if (active.Count == 0) return;
            GetComponentsInChildren(false, cars);
            for (int i = active.Count - 1; i >= 0; --i)
            {
                var e = active[i];
                if (!Member(e.owner) || !Advance(e, Time.fixedDeltaTime)) active.RemoveAt(i);
            }
        }

        private bool Advance(Effect e, float dt)
        {
            e.age += dt;
            switch (e.pattern)
            {
                case Pattern.Spin:
                case Pattern.Tow:
                case Pattern.Throw:
                    return Cable(e);
                case Pattern.Mine:
                case Pattern.Exhaust:
                case Pattern.Pulse:
                case Pattern.Slash:
                case Pattern.Rush:
                case Pattern.Freeze:
                case Pattern.Column:
                case Pattern.Vortex:
                    return Field(e, dt);
                default:
                    return Fly(e, dt);
            }
        }

        private bool Fly(Effect e, float dt)
        {
            dt = Mathf.Min(dt, e.duration - e.age + dt);
            if ((e.pattern == Pattern.Missile || e.pattern == Pattern.Salvo || e.pattern == Pattern.Magnet) &&
                Member(e.target))
            {
                var desired = (e.target.transform.position - e.position).normalized * e.velocity.magnitude;
                e.velocity = Vector3.RotateTowards(e.velocity, desired, dt * 4.8f, 0f);
            }
            Vector3 next = e.position + e.velocity * dt;
            if (e.pattern == Pattern.Mortar)
            {
                next += Vector3.down * (0.5f * Gravity * dt * dt);
                e.velocity += Vector3.down * (Gravity * dt);
            }
            bool collision = Trace(e.position, next, e.owner, false, out var hit, out var victim);
            if (collision) next = e.position + (next - e.position).normalized * hit.distance;
            bool tracer = e.pattern == Pattern.Burst || e.pattern == Pattern.Primary;
            fx.Beam(e.position, next, e.tint, tracer ? 0.08f : 0.24f, tracer ? 0.045f : 0.1f);
            e.position = next;
            if (e.pattern == Pattern.Airstrike) fx.Ring(next, 1.3f, e.tint, 0.07f);
            if (!collision && e.age < e.duration) return true;
            if (!collision && e.pattern != Pattern.Mortar && e.pattern != Pattern.Airstrike) return false;
            var scenery = collision && victim == null ? hit.collider.GetComponentInParent<ArenaBreakable>() : null;
            switch (e.pattern)
            {
                case Pattern.Primary:
                    if (victim != null) Hit(victim, e.owner, 2f, Vector3.zero);
                    else if (scenery != null) scenery.ApplyDamage(2, hit.point);
                    break;
                case Pattern.Cannon:
                case Pattern.Slug:
                case Pattern.Burst:
                    fx.Ring(next, 0.8f, e.tint);
                    int damage = e.pattern == Pattern.Burst ? 3 : e.pattern == Pattern.Slug ? 41 : 26;
                    if (victim != null) Hit(victim, e.owner, damage, e.velocity.normalized * (damage / 3f));
                    else if (scenery != null) scenery.ApplyDamage(damage, hit.point);
                    break;
                case Pattern.Rocket: Blast(e, 4.2f, 20f, 6f, victim, scenery); break;
                case Pattern.Missile: Blast(e, 3.8f, 23f, 5f, victim, scenery); break;
                case Pattern.Mortar: Blast(e, 7.5f, 34f, 10f, victim, scenery); break;
                case Pattern.Airstrike: Blast(e, 5f, 19f, 5f, victim, scenery); break;
                case Pattern.Salvo: Blast(e, 3.2f, 13f, 3f, victim, scenery); break;
                case Pattern.Magnet: Blast(e, 13f, 34f, -17f, victim, scenery); break;
            }
            return false;
        }

        private void Blast(Effect e, float radius, float damage, float impulse,
            VehicleDrive direct = null, ArenaBreakable scenery = null)
        {
            if (e.pattern is Pattern.Rocket or Pattern.Missile or Pattern.Mine or Pattern.Mortar or
                Pattern.Salvo or Pattern.Airstrike) fx.Flash(e.position, e.tint);
            fx.Ring(e.position, radius, e.tint);
            fx.Ring(e.position + Vector3.up * 0.6f, radius * 0.5f, e.tint, 0.16f, 0.3f);
            foreach (var other in cars)
            {
                if (!Member(other) || other == e.owner) continue;
                Vector3 delta = other.transform.position - e.position;
                float weight = other == direct ? 1f : 1f - delta.magnitude / radius;
                if (weight <= 0f || (other != direct && !Clear(e.position, other.transform.position, e.owner))) continue;
                var direction = e.pattern == Pattern.Magnet && other == direct
                    ? (other.transform.position - e.owner.transform.position).normalized : delta.normalized;
                float lift = e.pattern == Pattern.Exhaust ? 0f : 1.8f;
                Hit(other, e.owner, damage * weight, (direction * impulse + Vector3.up * lift) * weight);
            }
            if (destruction != null || TryGetComponent(out destruction))
                destruction.DamageArea(e.position, radius, damage, scenery);
        }

        private bool Cable(Effect e)
        {
            if (!Member(e.target)) return false;
            var start = e.owner.transform.position;
            var point = e.target.transform.position;
            var pull = start - point;
            if (pull.sqrMagnitude > 45f * 45f || !Clear(start, point, e.owner)) return false;
            if (e.age >= e.nextPulse)
            {
                e.nextPulse += 0.1f;
                fx.Beam(start, point, e.tint, 0.18f, 0.15f);
                Push(e.target, pull.normalized * (e.pattern == Pattern.Tow ? 3.8f : 1.9f));
                if (e.pattern == Pattern.Spin)
                {
                    var body = e.target.GetComponent<Rigidbody>();
                    if (!body.isKinematic) body.AddTorque(Vector3.up * 0.53f, ForceMode.VelocityChange);
                    fx.Ring(point, 1.7f, e.tint);
                }
            }
            if (e.age < e.duration) return true;
            Vector3 release = e.pattern == Pattern.Throw ? Vector3.up * 8f - pull.normalized * 19f : Vector3.zero;
            Hit(e.target, e.owner, e.pattern == Pattern.Throw ? 38f : 26f, release);
            return false;
        }

        private bool Field(Effect e, float dt)
        {
            if (e.pattern == Pattern.Vortex && Member(e.target))
            {
                var next = Vector3.MoveTowards(e.position, e.target.transform.position, 28f * dt);
                if (!Clear(e.position, next, e.owner)) return false;
                e.position = next;
            }
            if (e.age < e.nextPulse) return e.age < e.duration;
            e.nextPulse += 0.16f;
            var source = e.owner.transform.position;
            switch (e.pattern)
            {
                case Pattern.Mine:
                    fx.Ring(e.position, 0.64f, e.age < 0.45f ? Ice : Amber, 0.29f, 0.21f);
                    if (e.age >= 0.45f)
                    {
                        foreach (var car in cars)
                        {
                            if (!Member(car) || car == e.owner || (car.transform.position - e.position).sqrMagnitude > 10f ||
                                !Clear(e.position, car.transform.position, e.owner)) continue;
                            Blast(e, 6f, 39f, 13f, car);
                            return false;
                        }
                    }
                    break;
                case Pattern.Exhaust:
                    e.nextPulse += 0.17f;
                    e.position += Vector3.up * 0.14f;
                    Blast(e, 2.8f + e.age, 2f, 0f);
                    break;
                case Pattern.Slash:
                case Pattern.Rush:
                    var end = source + e.velocity * 5f;
                    if (Trace(source, end, e.owner, true, out var wall, out _)) end = wall.point;
                    fx.Beam(source, end, e.tint, 0.42f);
                    e.position = end;
                    if (e.pattern == Pattern.Slash)
                    {
                        Vector3 side = e.owner.transform.right * 3f;
                        fx.Beam(end - side, end + side, Ice, 0.34f);
                        Blast(e, 4.2f, 14f, 1.6f);
                    }
                    else
                    {
                        fx.Ring(source, 2f, Violet);
                        Blast(e, 6.2f, 13f, 4.5f);
                    }
                    break;
                case Pattern.Pulse:
                    e.position = source;
                    Vector3 ray = Quaternion.AngleAxis(e.age * 460f, Vector3.up) * Vector3.forward * 11f;
                    fx.Beam(source - ray, source + ray, e.tint, 0.19f, 0.22f);
                    Blast(e, 14f, 8f, 0.6f);
                    break;
                case Pattern.Freeze:
                    fx.Ring(e.position, 9f, Ice);
                    if (destruction != null || TryGetComponent(out destruction))
                        destruction.DamageArea(e.position, 9f, 4f);
                    foreach (var car in cars)
                    {
                        if (!Member(car) || car == e.owner || (car.transform.position - e.position).sqrMagnitude > 81f ||
                            !Clear(e.position, car.transform.position, e.owner)) continue;
                        var body = car.GetComponent<Rigidbody>();
                        var velocity = Vector3.ProjectOnPlane(body.linearVelocity, Vector3.up);
                        Hit(car, e.owner, 4f, -velocity * 0.87f);
                        fx.Ring(car.transform.position, 1.9f, Ice);
                    }
                    break;
                case Pattern.Column:
                    fx.Beam(e.position, e.position + Vector3.up * 25f, Amber, 0.9f, 0.22f);
                    Blast(e, 4f, 7f, 1f);
                    break;
                case Pattern.Vortex:
                    for (int n = 1; n <= 4; ++n)
                        fx.Ring(e.position + Vector3.up * n, n * 0.85f, Ice, 0.23f);
                    Blast(e, 5f, 5f, -3.5f);
                    break;
            }
            return e.age < e.duration;
        }
    }
}
