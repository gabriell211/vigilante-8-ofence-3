using System.Collections;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using Vigilante8.Content;
using Vigilante8.Gameplay;

namespace Vigilante8.PlayModeTests
{
    public sealed class WeaponEffectsTests
    {
        private const string Id = "v82_thunderbolt";
        private readonly List<GameObject> sessions = new();

        private Transform Arena()
        {
            var root = new GameObject("Weapon fixture");
            root.transform.position = new Vector3(320f * sessions.Count, 150f, 0);
            sessions.Add(root);
            return root.transform;
        }

        private static VehicleDrive Car(Transform arena, float z)
        {
            var go = new GameObject("Target");
            go.transform.SetParent(arena, false);
            go.transform.localPosition = Vector3.forward * z;
            go.AddComponent<BoxCollider>().size = new Vector3(1.8f, 1f, 3.5f);
            var body = go.AddComponent<Rigidbody>();
            body.useGravity = false;
            body.constraints = RigidbodyConstraints.FreezeAll;
            return go.AddComponent<VehicleDrive>();
        }

        [UnityTearDown]
        public IEnumerator TearDown()
        {
            foreach (var root in sessions)
                if (root != null) Object.Destroy(root);
            sessions.Clear();
            yield return null;
        }

        [UnityTest]
        public IEnumerator AllCommonAndVehicleEffectsReachAnExposedOpponent()
        {
            // Parallel, separated fixtures keep the suite independent of the render frame rate.
            var cases = new List<(Transform arena, VehicleDrive owner, VehicleDrive victim, string id, WeaponKind kind)>();
            void Add(string id, WeaponKind kind)
            {
                var arena = Arena();
                bool behind = kind == WeaponKind.Mine || id == "v82_blue_burro_bus";
                cases.Add((arena, Car(arena, 0f), Car(arena, behind ? -3.5f : 7f), id, kind));
            }
            foreach (var kind in new[] { WeaponKind.Rocket, WeaponKind.Missile, WeaponKind.Cannon,
                         WeaponKind.Mortar, WeaponKind.Mine, WeaponKind.Flame }) Add(Id, kind);
            foreach (var car in CatalogRepository.Load().vehicles.Where(v => v.game == "v82"))
                Add(car.id, WeaponKind.Special);
            Assert.That(cases.Count, Is.EqualTo(24));
            Physics.SyncTransforms();
            foreach (var item in cases)
                Assert.That(WeaponEffects.TryFire(item.owner, item.id, item.kind, item.arena),
                    Is.True, item.id + " " + item.kind);
            yield return new WaitForSeconds(1.3f);
            foreach (var item in cases)
            {
                Assert.That(item.owner.Health, Is.EqualTo(item.owner.maximumHealth), item.id);
                Assert.That(item.victim.Health, Is.LessThan(item.victim.maximumHealth), item.id + " " + item.kind);
            }
        }

        [UnityTest]
        public IEnumerator TracersIgnoreOtherSessionsAndRespectArenaWalls()
        {
            var arena = Arena();
            var owner = Car(arena, 0f);
            var foreign = Arena();
            foreign.position = arena.position;
            var outsider = Car(foreign, 5f);
            Assert.That(WeaponEffects.TryFirePrimary(owner, foreign), Is.False);
            Assert.That(WeaponEffects.TryFire(owner, Id, WeaponKind.Missile, arena), Is.False);
            var target = Car(arena, 11f);
            Assert.That(WeaponEffects.TryFire(owner, Id, WeaponKind.None, arena), Is.False);
            Assert.That(WeaponEffects.TryFire(owner, "unknown", WeaponKind.Special, arena), Is.False);
            Physics.SyncTransforms();
            Assert.That(WeaponEffects.TryFirePrimary(owner, arena), Is.True);
            yield return new WaitForSeconds(0.25f);
            Assert.That(target.Health, Is.EqualTo(target.maximumHealth - 2f));
            Assert.That(outsider.Health, Is.EqualTo(outsider.maximumHealth));

            var wall = new GameObject("Cover");
            wall.transform.SetParent(arena, false);
            wall.transform.localPosition = Vector3.forward * 8f;
            wall.AddComponent<BoxCollider>().size = new Vector3(6f, 6f, 0.2f);
            Physics.SyncTransforms();
            Assert.That(WeaponEffects.TryFire(owner, Id, WeaponKind.Rocket, arena), Is.True);
            Assert.That(WeaponEffects.TryFirePrimary(owner, arena), Is.True);
            yield return new WaitForSeconds(0.4f);
            Assert.That(target.Health, Is.EqualTo(target.maximumHealth - 2f));
            Assert.That(outsider.Health, Is.EqualTo(outsider.maximumHealth));
        }

        [UnityTest]
        public IEnumerator EliminationsCreditOnlyTheOwnerAndMovedTargetsLoseTheirTether()
        {
            var arena = Arena();
            var owner = Car(arena, 0f);
            var target = Car(arena, 7f);
            var replacement = Car(arena, 11f);
            Physics.SyncTransforms();
            Assert.That(WeaponEffects.TryFire(owner, "v82_samson_tow_truck", WeaponKind.Special, arena), Is.True);
            target.transform.SetParent(Arena(), true);
            replacement.TakeDamage(replacement.Health - 1f);
            int kills = 0;
            replacement.Eliminated += (_, killer) =>
            {
                Assert.That(killer, Is.SameAs(owner));
                kills++;
            };
            Assert.That(WeaponEffects.TryFire(owner, Id, WeaponKind.Cannon, arena), Is.True);
            yield return new WaitForSeconds(0.6f);
            Assert.That(kills, Is.EqualTo(1));
            Assert.That(target.Health, Is.EqualTo(target.maximumHealth));
            Assert.That(WeaponEffects.TryFire(owner, Id, WeaponKind.Missile, arena), Is.False);
        }

        [UnityTest]
        public IEnumerator FreeAimOnlyRequiresALiveShooter()
        {
            var arena = Arena();
            var owner = Car(arena, 0f);
            Assert.That(WeaponEffects.TryFirePrimary(owner, arena), Is.True);
            foreach (var kind in new[] { WeaponKind.Rocket, WeaponKind.Cannon, WeaponKind.Mortar,
                         WeaponKind.Mine, WeaponKind.Flame })
                Assert.That(WeaponEffects.TryFire(owner, Id, kind, arena), Is.True, kind.ToString());
            Assert.That(WeaponEffects.TryFire(owner, Id, WeaponKind.Missile, arena), Is.False);
            yield return new WaitForSeconds(0.3f);
            Assert.That(owner.Health, Is.EqualTo(owner.maximumHealth));
            owner.TakeDamage(owner.Health);
            Assert.That(WeaponEffects.TryFirePrimary(owner, arena), Is.False);
        }
    }
}
