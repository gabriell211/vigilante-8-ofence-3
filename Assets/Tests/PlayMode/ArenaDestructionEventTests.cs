using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using Vigilante8.Gameplay;
using Object = UnityEngine.Object;

namespace Vigilante8.PlayModeTests
{
    public sealed class ArenaDestructionEventTests
    {
        private const BindingFlags Private = BindingFlags.Instance | BindingFlags.NonPublic;
        private ArenaDestruction root;
        private List<ArenaBreakable> items;
        private VehicleDrive foreign;

        [SetUp]
        public void Begin()
        {
            root = new GameObject("Events fixture").AddComponent<ArenaDestruction>();
            root.enabled = false;
            items = (List<ArenaBreakable>)typeof(ArenaDestruction).GetField("items", Private).GetValue(root);
        }

        [UnityTearDown]
        public IEnumerator End()
        {
            Object.Destroy(root.gameObject);
            if (foreign != null) Object.Destroy(foreign.gameObject);
            yield return null;
        }

        private ArenaBreakable Head(string stage, string name, int id, Vector3 p = default, int delay = 0)
        {
            var go = new GameObject(name);
            go.transform.SetParent(root.transform, false);
            go.transform.localPosition = p;
            var part = go.AddComponent<ArenaBreakable>();
            var state = typeof(ArenaBreakable).GetNestedType("State", BindingFlags.NonPublic);
            var variants = Array.CreateInstance(state, 1);
            variants.SetValue(Activator.CreateInstance(state, Private | BindingFlags.Public, null,
                new object[] { null, 1, delay, false }, null), 0);
            typeof(ArenaBreakable).GetMethod("Initialize", Private).Invoke(part,
                new object[] { root, stage, name, items.Count, id, 0, 0, 0, 0u, 10, variants, null, null, null });
            items.Add(part);
            return part;
        }

        private void Invoke(string method, params object[] arguments) =>
            typeof(ArenaDestruction).GetMethod(method, Private).Invoke(root, arguments);

        private static void Hit(ArenaBreakable item, bool transition = true) =>
            item.ApplyDamage(transition ? 11 : 1, item.transform.position);

        private void Tick(int ticks) => Invoke("StageTick", ticks / 60f);

        private IList Events => (IList)typeof(ArenaDestruction).GetField("events", Private).GetValue(root);

        private static VehicleDrive Driver(Transform parent)
        {
            var go = new GameObject("Pilot");
            go.transform.SetParent(parent, false);
            go.AddComponent<Rigidbody>().useGravity = false;
            var car = go.AddComponent<VehicleDrive>();
            car.acceleration = 31;
            return car;
        }

        [TestCase(98, 51)]
        [TestCase(99, 53)]
        public void CoreTargetsOnlyItsTwoHalvesAfterSwapAndRestoresIgnition(int id, int first)
        {
            const string map = "nuclear_plant";
            var reactor = Head(map, "Reactor", id, delay: 10);
            var a = Head(map, "ContBuilding", first);
            var b = Head(map, "ContBuilding", first + 1);
            var c = Head(map, "ContBuilding", first == 51 ? 53 : 51);
            var local = Driver(root.transform);
            foreign = Driver(null);
            Hit(reactor);
            Tick(39);
            Assert.That(local.acceleration, Is.EqualTo(31));
            Tick(1);
            Assert.That(local.acceleration, Is.Zero);
            Assert.That(foreign.acceleration, Is.EqualTo(31));
            Tick(59);
            Assert.That(a.Destroyed || b.Destroyed, Is.False);
            Tick(1);
            Assert.That(a.Destroyed && b.Destroyed, Is.True);
            Assert.That(c.Destroyed, Is.False);
            Tick(360);
            Assert.That(local.acceleration, Is.EqualTo(31));
        }

        [Test]
        public void HarborStackChecksIdAndHeightAndAcceptsTheActualSurveyOffset()
        {
            const string map = "pacific_harbor";
            var low = Head(map, "Container_1", 98);
            var upper = Head(map, "Container_1", 98, new Vector3(-.034f, 7.787f, -.03f));
            var beside = Head(map, "Container_1", 98, new Vector3(.06f, 7.787f, 0));
            var unrelated = Head(map, "Container_1", 97, Vector3.up);
            var below = Head(map, "Container_1", 98, Vector3.down);
            Hit(low, false);
            Assert.That(Events, Is.Empty);
            Hit(low);
            Tick(29);
            Assert.That(upper.DamageStage, Is.Zero);
            Tick(1);
            Assert.That(upper.DamageStage, Is.EqualTo(1));
            Assert.That(beside.Destroyed || unrelated.Destroyed || below.Destroyed, Is.False);
            Assert.That(Events, Is.Empty);
        }

        [TestCase("Tomb_1")]
        [TestCase("Tomb_2")]
        [TestCase("Tomb_3")]
        public void GhostIsRestrictedToBayouAndExpiresWithoutACar(string source)
        {
            Hit(Head("winter_games", source, 52));
            Assert.That(Events, Is.Empty);
            Hit(Head("ghastly_bayou", source, 52));
            Tick(479);
            Assert.That(Events.Count, Is.EqualTo(1));
            Tick(1);
            Assert.That(Events, Is.Empty);
        }

        [Test]
        public void ThrusterHasThirtyTickIgnitionAndTwelveSecondFlight()
        {
            Hit(Head("launch_site", "TestThruster", 114));
            Tick(749);
            Assert.That(Events.Count, Is.EqualTo(1));
            Tick(1);
            Assert.That(Events, Is.Empty);
        }

        [Test]
        public void BrokenBobsledGatesStillRegisterInSequence()
        {
            const string map = "winter_games";
            var start = Head(map, "StartSign", 33);
            var gate = Head(map, "BobsledGate", 34, Vector3.right * 50);
            Hit(start);
            Hit(gate);
            var car = Driver(root.transform);
            Tick(1);
            car.transform.position = gate.transform.position + Vector3.down;
            Tick(1);
            var racers = (IDictionary)typeof(ArenaDestruction).GetField("raceRuns", Private).GetValue(root);
            var progress = racers[car];
            Assert.That(progress.GetType().GetField("nextBobsled").GetValue(progress), Is.EqualTo(35));
        }

        [Test]
        public void MeteorKeepsItsArchivedHeadPositionAndWaitsSixSeconds()
        {
            root.transform.position = new Vector3(45, 6, -12);
            Hit(Head("meteor_crater", "Observatory", 33));
            Tick(359);
            var track = Events[0];
            var field = track.GetType().GetField("position");
            var p = (Vector3)field.GetValue(track);
            Assert.That(p.x, Is.EqualTo(5872.0256f + 45).Within(.001));
            Assert.That(p.z, Is.EqualTo(8309.9648f - 12).Within(.001));
            Tick(1);
            Assert.That(((Vector3)field.GetValue(track)).y, Is.LessThan(p.y));
            Tick(240);
            Assert.That(Events, Is.Empty);
        }

        [TestCase("steel_mill", "SheetMetalDrum")]
        [TestCase("meteor_crater", "DonutShop")]
        public void RollingObjectsStopAtTheLimitOfTheirOwnTerrain(string stage, string name)
        {
            var roll = Head(stage, name, 96);
            Hit(roll);
            Assert.That(Events.Count, Is.EqualTo(1));
            Tick(1);
            Assert.That(Events, Is.Empty);
        }

        [Test]
        public void TeardownRestoresPowerAndCancelsPendingLinkedDestruction()
        {
            var other = Driver(root.transform);
            var half = Head("nuclear_plant", "ContBuilding", 51);
            Hit(Head("nuclear_plant", "Reactor", 98));
            Tick(30);
            Assert.That(other.acceleration, Is.Zero);
            Invoke("StageDispose");
            Tick(90);
            Assert.That(other.acceleration, Is.EqualTo(31));
            Assert.That(half.Destroyed, Is.False);
        }

        private ArenaScenery LoadMap(string name)
        {
            if (SystemInfo.graphicsDeviceType == UnityEngine.Rendering.GraphicsDeviceType.Null)
                Assert.Ignore("The packaged arena uses the landscape shader.");
            var surface = new GameObject("Terrain").transform;
            surface.SetParent(root.transform, false);
            var world = ArenaScenery.Create("v82_" + name, surface);
            Physics.SyncTransforms();
            Assert.That(world.UsesSourceGeometry, Is.True);
            Assert.That(items.Count, Is.EqualTo(world.StructureCount));
            return world;
        }

        private T Read<T>(object track, string field) =>
            (T)track.GetType().GetField(field).GetValue(track);

        private void BreakAll(string label, int expected)
        {
            var matches = items.Where(item => item.SourceName == label).ToList();
            Assert.That(matches.Count, Is.EqualTo(expected), label);
            foreach (var part in matches)
            {
                Assert.That(part.IsDestructible, Is.True, label);
                part.ApplyDamage(part.Health + 1, part.HitBounds.center);
                Assert.That(part.Destroyed, Is.True, label);
            }
        }

        private bool Interrupted(int segment) =>
            (bool)typeof(ArenaDestruction).GetMethod("RailInterrupted", Private).Invoke(root, new object[] { segment });

        [TestCase("meteor_crater")]
        [TestCase("winter_games")]
        [TestCase("ghastly_bayou")]
        [TestCase("launch_site")]
        [TestCase("steel_mill")]
        [TestCase("nuclear_plant")]
        [TestCase("alaskan_pipeline")]
        [TestCase("pacific_harbor")]
        public void PackagedHeadPlacementsTriggerTheirOwnEvents(string name)
        {
            var world = LoadMap(name);
            switch (name)
            {
                case "meteor_crater":
                    BreakAll("DonutShop", 2);
                    BreakAll("Observatory", 1);
                    Assert.That(Events.Count, Is.EqualTo(3));
                    var rings = root.GetComponentsInChildren<ArenaBreakable>().Where(b => b.SourceName == "Donut").ToArray();
                    Assert.That(rings.Length, Is.EqualTo(2));
                    foreach (var shop in items.Where(item => item.SourceName == "DonutShop"))
                        Assert.That(shop.OriginalMesh.sharedMesh.triangles.Length, Is.EqualTo(26 * 3));
                    foreach (var ring in rings)
                    {
                        Assert.That(ring.Health, Is.EqualTo(300));
                        Assert.That(ring.GetComponentInChildren<MeshFilter>().sharedMesh.triangles.Length, Is.EqualTo(432));
                    }
                    break;
                case "winter_games":
                    BreakAll("BobsledGate", 5);
                    BreakAll("StartSign", 2);
                    BreakAll("FinishSign", 2);
                    BreakAll("SlalomG_1", 8);
                    BreakAll("SlalomG_2", 8);
                    Tick(1);
                    var gates = (IList)typeof(ArenaDestruction).GetField("winterGates", Private).GetValue(root);
                    Assert.That(gates.Count, Is.EqualTo(25));
                    BreakAll("Scoreboard", 1);
                    break;
                case "ghastly_bayou":
                    BreakAll("Tomb_1", 4);
                    BreakAll("Tomb_2", 4);
                    BreakAll("Tomb_3", 3);
                    Assert.That(Events.Count, Is.EqualTo(11));
                    break;
                case "launch_site":
                    BreakAll("TestThruster", 2);
                    BreakAll("LaunchVehicle", 1);
                    Assert.That(Events.Count, Is.EqualTo(3));
                    foreach (var e in Events)
                    {
                        var part = Read<Transform>(e, "visual").GetComponentInChildren<MeshFilter>(true);
                        int triangles = Read<ArenaBreakable>(e, "source").SourceName == "LaunchVehicle" ? 114 : 48;
                        Assert.That(part.sharedMesh.triangles.Length, Is.EqualTo(3 * triangles));
                    }
                    break;
                case "steel_mill":
                    BreakAll("SheetMetalDrum", 3);
                    var drums = root.GetComponentsInChildren<ArenaBreakable>().Where(b => b.SourceName == "SheetMetalDrum2").ToArray();
                    Assert.That(drums.Length, Is.EqualTo(3));
                    Assert.That(drums.All(part => part.Health == 39 && part.ObjectId == 1000), Is.True);
                    drums[0].ApplyDamage(40, drums[0].transform.position);
                    Assert.That(drums[0].Destroyed, Is.True);
                    BreakAll("BridgeS", 1);
                    BreakAll("BridgeL", 1);
                    Assert.That(Events.Count, Is.EqualTo(4));
                    Assert.That(Interrupted(250133529), Is.True);
                    Tick(19);
                    Assert.That(Interrupted(334329172), Is.False);
                    Tick(1);
                    Assert.That(Interrupted(334329172), Is.True);
                    Assert.That(Interrupted(1941177341), Is.False);
                    break;
                case "nuclear_plant":
                    BreakAll("ForkLift", 1);
                    Assert.That(Read<Transform>(Events[0], "visual").GetComponentInChildren<MeshFilter>()
                        .sharedMesh.triangles.Length, Is.EqualTo(60));
                    BreakAll("Reactor", 2);
                    Tick(100);
                    Assert.That(items.Count(item => item.SourceName == "ContBuilding" && item.Destroyed), Is.EqualTo(4));
                    break;
                case "alaskan_pipeline":
                    var weapons = root.gameObject.AddComponent<WeaponArena>();
                    weapons.Register(Driver(root.transform), "v82_thunderbolt", true);
                    weapons.Open("v82_alaskan_pipeline", world.transform);
                    BreakAll("OilPlatform", 1);
                    Assert.That(Events.Count, Is.EqualTo(1));
                    Assert.That(Read<Transform>(Events[0], "visual").GetComponentInChildren<MeshFilter>()
                        .sharedMesh.triangles.Length, Is.EqualTo(810));
                    Assert.That(root.transform.Find("Rodas aéreas"), Is.Not.Null);
                    break;
                case "pacific_harbor":
                    foreach (var low in items.Where(item => item.SourceName == "Container_1" && item.transform.position.y < -290))
                        low.ApplyDamage(low.MaxHealth + 1, low.transform.position);
                    Assert.That(Events.Count, Is.EqualTo(2));
                    Tick(30);
                    Assert.That(items.Count(item => item.SourceName == "Container_1" && item.Destroyed), Is.EqualTo(16));
                    break;
            }
        }

        [Test]
        public void DonutReleasedFromPackagedShopRicochetsAndAcceptsWeaponDamage()
        {
            LoadMap("meteor_crater");
            var shop = items.First(item => item.SourceName == "DonutShop");
            shop.ApplyDamage(301, shop.transform.position);
            var ring = root.GetComponentsInChildren<ArenaBreakable>().Single(item => item.SourceName == "Donut");
            var velocity = Read<Vector3>(Events[0], "velocity");
            var direction = Vector3.ProjectOnPlane(velocity, Vector3.up).normalized;
            var wall = new GameObject("Ricochet fixture").transform;
            wall.SetParent(root.transform, false);
            wall.SetPositionAndRotation(ring.transform.position + direction * 12.8f, Quaternion.LookRotation(direction));
            wall.gameObject.AddComponent<BoxCollider>().size = new Vector3(20, 20, .12f);
            Physics.SyncTransforms();
            Tick(1);
            Assert.That(Vector3.Dot(Read<Vector3>(Events[0], "velocity"), direction), Is.LessThan(0));

            var arc = ring.GetComponentInChildren<BoxCollider>();
            Physics.SyncTransforms();
            var side = arc.transform.right;
            var shot = new Ray(arc.bounds.center + side * 8, -side);
            Assert.That(arc.Raycast(shot, out var contact, 10), Is.True);
            Assert.That(contact.collider.GetComponentInParent<ArenaBreakable>(), Is.SameAs(ring));
            root.enabled = true;
            root.DamageArea(contact.point, 1, 300, ring);
            Assert.That(ring.Health, Is.Zero);
            Assert.That(ring.Destroyed, Is.False);
            root.DamageArea(contact.point, 1, 1, ring);
            Assert.That(ring.Destroyed, Is.True);
            Tick(1);
            Assert.That(Events.Count, Is.Zero);
        }
    }
}
