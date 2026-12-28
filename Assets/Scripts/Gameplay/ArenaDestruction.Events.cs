using System.Collections.Generic;
using UnityEngine;

namespace Vigilante8.Gameplay
{
    public sealed partial class ArenaDestruction
    {
        // Timers in LEVELS are simulation ticks, independent of Unity's fixedDeltaTime.
        private const float StageRate = 60f;
        private const float NativeScale = 1f / 10000f;
        private static readonly Color Steam = new(.79f, .92f, 1f);
        private static readonly Color Plasma = new(1f, .39f, .06f);
        private static readonly Color Spectral = new(.26f, 1f, .61f);

        private enum EventKind
        {
            Container, Reactor, ForkLoad, Ghost, Doughnut, Drum, Thruster, Rocket, Meteor, Orca, Bridge
        }

        private sealed class StageEvent
        {
            public ArenaBreakable source;
            public EventKind kind;
            public int tick, cooldown, waypoint;
            public bool submerged;
            public Vector3 position, velocity;
            public VehicleDrive target;
            public ArenaBreakable wheel;
            public Transform visual;
            public Mesh cutout;
            public float spin, referenceY;
        }

        private readonly List<StageEvent> events = new();
        private readonly List<VehicleDrive> stageCars = new();
        private readonly System.Random eventRandom = new();
        private readonly List<(VehicleDrive car, float power, int time)> stalled = new();
        private ArenaScenery stageTerrain;
        private double stageTime;
        private readonly HashSet<int> brokenRail = new();

        // RSEG fileIDs from STEELMIL.unity. Bridge.UpdateW(9,1) assigns
        // 0xffff to the segment nearest its pivot, leaving adjacent links alone.
        internal bool RailInterrupted(int segmentFileId) => brokenRail.Contains(segmentFileId);

        private void StageDamage(ArenaBreakable item, int amount, Vector3 hitPosition, bool destroyed, bool advanced)
        {
            if (item == null || amount <= 0 || !item.transform.IsChildOf(transform)) return;
            if (!destroyed && !advanced)
            {
                if (item.Stage == "nuclear_plant" && item.SourceName == "Reactor")
                {
                    // Reactor.DAT_19 increases from 0 to 5 as the core loses health.
                    int intensity = (item.MaxHealth - item.Health) * 5 / Mathf.Max(1, item.MaxHealth);
                    if (intensity > 0) Burst(hitPosition, Plasma, intensity * .55f);
                }
                return;
            }

            // HEAD IDs repeat between classes and stages. Never select by ID alone.
            switch (item.Stage, item.SourceName)
            {
                case ("meteor_crater", "DonutShop"):
                    var wheel = BeginEvent(item, EventKind.Doughnut, new Vector3(-.1876f, 17.9415f, -.3219f));
                    wheel.velocity = item.transform.rotation * Quaternion.Euler(0, 45, 0) *
                        new Vector3(0, 3051, 4577) * NativeScale;
                    AttachPart(wheel, item, new Bounds(Vector3.zero, new Vector3(21, 26.3f, 21)));
                    if (wheel.visual != null) PrepareRoller(wheel);
                    break;
                case ("meteor_crater", "Observatory"):
                    // Non-rendered HEAD 49 (Meteor_Ant) is the destination, not the observatory pivot.
                    var meteor = BeginEvent(item, EventKind.Meteor);
                    meteor.position = transform.TransformPoint(5872.0256f, -284.8112f, 8309.9648f);
                    meteor.referenceY = meteor.position.y;
                    meteor.position.y += 4096 * 1750 * NativeScale;
                    break;
                case ("winter_games", "Scoreboard"):
                    scorePulse = 0;
                    break;
                case ("ghastly_bayou", "Tomb_1"):
                case ("ghastly_bayou", "Tomb_2"):
                case ("ghastly_bayou", "Tomb_3"):
                    BeginEvent(item, EventKind.Ghost, Vector3.up * (0x14000 * NativeScale));
                    break;
                case ("launch_site", "TestThruster"):
                    var motor = BeginEvent(item, EventKind.Thruster, new Vector3(.0022f, 7.386f, 7.5936f));
                    motor.velocity = item.transform.rotation * Quaternion.Euler(-11.95f, 0, 0) *
                        Vector3.forward * (3814 * NativeScale);
                    AttachPart(motor, item, new Bounds(new Vector3(0, -.9f, -.9f), new Vector3(9.6f, 14.6f, 27f)));
                    break;
                case ("launch_site", "LaunchVehicle"):
                    var rocket = BeginEvent(item, EventKind.Rocket, new Vector3(0, 67.3063f, -18.0378f));
                    rocket.tick = -item.TransitionDelay;
                    AttachPart(rocket, item, new Bounds(new Vector3(0, .6f, 1.35f), new Vector3(13, 100, 12.5f)));
                    break;
                case ("steel_mill", "SheetMetalDrum"):
                    var drum = BeginEvent(item, EventKind.Drum, Vector3.up * DrumRadius);
                    drum.velocity = Vector3.forward;
                    drum.cooldown = 240;
                    AttachPart(drum, item);
                    if (drum.visual != null) PrepareRoller(drum);
                    break;
                case ("steel_mill", "BridgeS") when item.ObjectId == 112:
                case ("steel_mill", "BridgeL") when item.ObjectId == 117:
                    if (item.TransitionDelay == 0) BreakRail(item);
                    else BeginEvent(item, EventKind.Bridge).tick = -item.TransitionDelay;
                    break;
                case ("nuclear_plant", "Reactor") when item.ObjectId == 98 || item.ObjectId == 99:
                    BeginEvent(item, EventKind.Reactor).tick = -item.TransitionDelay;
                    Burst(item.transform.position, Plasma, 11);
                    break;
                case ("nuclear_plant", "ForkLift"):
                    // Child 4 is the uppermost canister, the first to come free.
                    var load = BeginEvent(item, EventKind.ForkLoad, new Vector3(.0059f, 6.1884f, 6.2147f));
                    load.velocity = item.transform.rotation * new Vector3(
                        eventRandom.Next(2) == 0 ? -390528 : 390528, 195200, 0) * (NativeScale / 128);
                    AttachPart(load, item, new Bounds(Vector3.zero, new Vector3(5, 2.8f, 4)));
                    break;
                case ("alaskan_pipeline", "OilPlatform"):
                    AirWheelsAt(item.transform.position - Vector3.up * (0x36000 * NativeScale));
                    var orca = BeginEvent(item, EventKind.Orca);
                    orca.position.z -= 0x1000000 * NativeScale;
                    orca.velocity = Vector3.forward;
                    orca.submerged = true;
                    var animal = FindHead(item.Stage, "Orca", 0);
                    if (animal != null) AttachPart(orca, animal);
                    break;
                case ("pacific_harbor", "Container_1"):
                    QueueUpperContainer(item);
                    break;
            }
        }

        private void BreakRail(ArenaBreakable item)
        {
            int segment = item.ObjectId == 117 ? 250133529 : 334329172;
            if (!brokenRail.Add(segment)) return;
            float halfSpan = item.ObjectId == 117 ? 65.06f : 39.45f;
            for (int n = -1; n <= 1; n++)
                Burst(item.transform.TransformPoint(0, 0, n * halfSpan), Steam, 5);
        }

        private StageEvent BeginEvent(ArenaBreakable source, EventKind kind, Vector3 offset = default)
        {
            var e = new StageEvent { kind = kind, source = source, position = source.transform.TransformPoint(offset) };
            events.Add(e);
            return e;
        }

        private ArenaBreakable FindHead(string stage, string name, int id)
        {
            foreach (var other in items)
                if (other != null && !other.Destroyed && other.Stage == stage && other.SourceName == name &&
                    other.ObjectId == id && other.transform.IsChildOf(transform)) return other;
            return null;
        }

        private void QueueUpperContainer(ArenaBreakable bottom)
        {
            // The second stack in HARBOR is offset by 34 mm in the source coordinates.
            ArenaBreakable next = null;
            float height = float.PositiveInfinity;
            foreach (var other in items)
            {
                if (other == null || other.Destroyed || other == bottom || other.Stage != bottom.Stage ||
                    other.SourceName != bottom.SourceName || other.ObjectId != bottom.ObjectId ||
                    !other.transform.IsChildOf(transform)) continue;
                Vector3 d = other.transform.position - bottom.transform.position;
                if (d.y <= 0 || d.y >= height || d.x * d.x + d.z * d.z > .05f * .05f) continue;
                next = other;
                height = d.y;
            }
            if (next != null) BeginEvent(next, EventKind.Container);
        }

        private void StageTick(float dt)
        {
            if (!(dt > 0f) || float.IsInfinity(dt)) return;
            if (winterGates == null && items.Count > 0) ReadWinterGates();
            if (events.Count == 0 && stalled.Count == 0 && (winterGates == null || winterGates.Count == 0))
            {
                stageTime = 0;
                return;
            }
            if (stageTerrain == null) stageTerrain = GetComponentInChildren<ArenaScenery>();
            if (stageCars.Count == 0) GetComponentsInChildren(false, stageCars);
            stageTime += Mathf.Min(dt, 60f) * StageRate;
            while (stageTime >= .999999)
            {
                stageTime -= 1;
                ResumeMotors();
                if (winterGates != null && winterGates.Count != 0) CheckWinterGates();
                // Blast may enqueue secondary effects. They start on the next source tick.
                for (int i = events.Count - 1; i >= 0; --i)
                {
                    var e = events[i];
                    e.tick++;
                    if (e.tick < 0) continue;
                    if (e.tick == 0 && e.visual != null) e.visual.gameObject.SetActive(true);
                    if (e.source != null && e.source.transform.IsChildOf(transform) && AdvanceEvent(e)) continue;
                    ReleasePart(e);
                    events.RemoveAt(i);
                }
            }
        }

        private bool AdvanceEvent(StageEvent e)
        {
            switch (e.kind)
            {
                case EventKind.Bridge:
                    BreakRail(e.source);
                    return false;
                case EventKind.Container:
                    if (e.source.Destroyed) return false;
                    if (e.tick < 30) return true;
                    e.source.ForceStage();
                    Burst(e.position, Steam, 3);
                    QueueUpperContainer(e.source);
                    return false;
                case EventKind.Reactor:
                    if (e.tick == 30)
                    {
                        Burst(e.position, Spectral, 32);
                        foreach (var car in stageCars)
                        {
                            if (!ActiveCar(car)) continue;
                            bool off = false;
                            foreach (var ignition in stalled)
                                if (ignition.car == car) { off = true; break; }
                            if (!off)
                            {
                                stalled.Add((car, car.acceleration, eventRandom.Next(180, 360)));
                                car.acceleration = 0;
                            }
                        }
                        // ForkLift3 is a vehicle-only collision volume, not a chain explosion.
                        Radiation(e.position, 0x10e995 * NativeScale);
                    }
                    if (e.tick < 90) return true;
                    int first = e.source.ObjectId == 98 ? 51 : 53;
                    for (int id = first; id <= first + 1; id++)
                    {
                        var shell = FindHead(e.source.Stage, "ContBuilding", id);
                        if (shell == null) continue;
                        shell.ForceStage();
                        Burst(shell.transform.position, Plasma, 15);
                    }
                    return false;
                default:
                    return MoveHazard(e);
            }
        }

        private void ResumeMotors(bool all = false)
        {
            for (int i = stalled.Count - 1; i >= 0; i--)
            {
                var (car, power, time) = stalled[i];
                if (car != null && !all && time > 1 && car.transform.IsChildOf(transform))
                {
                    stalled[i] = (car, power, time - 1);
                    continue;
                }
                if (car != null && car.acceleration == 0) car.acceleration = power;
                stalled.RemoveAt(i);
            }
        }

        private void Radiation(Vector3 point, float reach)
        {
            foreach (var car in stageCars)
            {
                if (!ActiveCar(car)) continue;
                var delta = car.transform.position - point;
                if (Mathf.Max(Mathf.Abs(delta.x), Mathf.Abs(delta.y), Mathf.Abs(delta.z)) > reach) continue;
                Strike(car, (delta.normalized + Vector3.up) * 8, 0);
                Burst(car.transform.position, Spectral, 3);
            }
        }

        private bool ActiveCar(VehicleDrive car) => car != null && car.IsAlive && car.isActiveAndEnabled &&
            car.transform.IsChildOf(transform);

        private static void Strike(VehicleDrive car, Vector3 impulse, float damage)
        {
            if (car.TryGetComponent<Rigidbody>(out var body) && !body.isKinematic)
                body.AddForce(impulse, ForceMode.VelocityChange);
            if (damage > 0) car.TakeDamage(damage);
        }

        private void StageDispose()
        {
            ResumeMotors(true);
            foreach (var e in events) ReleasePart(e);
            events.Clear();
            stageCars.Clear();
            winterGates?.Clear();
            raceRuns.Clear();
            brokenRail.Clear();
        }
    }
}
