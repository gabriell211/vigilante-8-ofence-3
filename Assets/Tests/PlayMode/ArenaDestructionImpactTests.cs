using System;
using System.Collections;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using Vigilante8.Gameplay;
using Object = UnityEngine.Object;

namespace Vigilante8.PlayModeTests
{
    public sealed class ArenaDestructionImpactTests
    {
        private ArenaDestruction arena, foreign;

        [SetUp]
        public void Begin()
        {
            arena = new GameObject("Local battle").AddComponent<ArenaDestruction>();
            foreign = new GameObject("Other battle").AddComponent<ArenaDestruction>();
            arena.transform.position = foreign.transform.position = new Vector3(140, 230, 120);
        }

        [UnityTearDown]
        public IEnumerator End()
        {
            Object.Destroy(arena.gameObject);
            Object.Destroy(foreign.gameObject);
            yield return null;
        }

        private static ArenaBreakable Panel(ArenaDestruction parent, float z)
        {
            var part = new GameObject("Test wall").AddComponent<ArenaBreakable>();
            part.transform.SetParent(parent.transform, false);
            part.transform.localPosition = Vector3.forward * z;
            const BindingFlags flags = BindingFlags.Instance | BindingFlags.NonPublic;
            var state = typeof(ArenaBreakable).GetNestedType("State", BindingFlags.NonPublic);
            var variants = Array.CreateInstance(state, 1);
            variants.SetValue(Activator.CreateInstance(state, flags | BindingFlags.Public, null,
                new object[] { null, 1, 0, false }, null), 0);
            typeof(ArenaBreakable).GetMethod("Initialize", flags).Invoke(part, new object[]
            {
                parent, "meteor_crater", "Wall", 0, 1, 0, 0, 0, 0u, 100, variants, null, null,
                new Bounds(Vector3.zero, new Vector3(9, 6, 1))
            });
            return part;
        }

        [Test]
        public void BlastHitsOneStageAndDoesNotCrossCoverOrSessions()
        {
            var front = Panel(arena, 1);
            var rear = Panel(arena, 3);
            var other = Panel(foreign, 1);
            Physics.SyncTransforms();
            var origin = arena.transform.position;
            arena.DamageArea(origin, 6, 20, front);
            Assert.That(front.Health, Is.EqualTo(80));
            Assert.That(other.Health, Is.EqualTo(100));
            Assert.That(rear.Health, Is.EqualTo(100));
            arena.DamageArea(origin, 6, 81, front);
            Assert.That(front.Destroyed, Is.True);
            Assert.That(rear.Health, Is.EqualTo(100));
            Physics.SyncTransforms();
            arena.DamageArea(origin, 5, 20, other);
            Assert.That(other.Health, Is.EqualTo(100));
            Assert.That(rear.Health, Is.EqualTo(90));
        }

        [UnityTest]
        public IEnumerator PrimaryAndCannonStrikeTheFirstWall()
        {
            var front = Panel(arena, 7);
            var rear = Panel(arena, 12);
            var vehicle = new GameObject("Driver");
            vehicle.transform.SetParent(arena.transform, false);
            var body = vehicle.AddComponent<Rigidbody>();
            body.useGravity = false;
            body.constraints = RigidbodyConstraints.FreezeAll;
            var driver = vehicle.AddComponent<VehicleDrive>();
            Physics.SyncTransforms();
            Assert.That(WeaponEffects.TryFirePrimary(driver, arena.transform), Is.True);
            Assert.That(WeaponEffects.TryFire(driver, "v82_thunderbolt", WeaponKind.Cannon, arena.transform), Is.True);
            for (int i = 0; i < 24 && front.Health != 72; i++) yield return new WaitForFixedUpdate();
            Assert.That(front.Health, Is.EqualTo(72));
            Assert.That(rear.Health, Is.EqualTo(100));
        }
    }
}
