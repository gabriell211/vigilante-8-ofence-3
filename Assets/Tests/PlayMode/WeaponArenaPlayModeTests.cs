using System.Collections;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using Vigilante8.Content;
using Vigilante8.Gameplay;

namespace Vigilante8.PlayModeTests
{
    public sealed class WeaponArenaPlayModeTests
    {
        // This course has an isolated common opening group and a guaranteed fixed special.
        private const string Stage = "v82_pacific_harbor";
        private const string PlayerId = "v82_thunderbolt";
        private WeaponArena arena;
        private WeaponArena otherArena;
        private Transform terrain;
        private float previousTimeScale;

        [SetUp]
        public void SetUp()
        {
            previousTimeScale = Time.timeScale;
            Time.timeScale = 1f;
            arena = new GameObject("Practice match").AddComponent<WeaponArena>();
            arena.transform.position = Vector3.up * 150f;
            terrain = new GameObject("Practice surface").transform;
            terrain.SetParent(arena.transform, false);
            var floor = terrain.gameObject.AddComponent<BoxCollider>();
            floor.size = new Vector3(200f, 1f, 200f);
            floor.center = Vector3.down * .5f;
        }

        [UnityTearDown]
        public IEnumerator TearDown()
        {
            Time.timeScale = previousTimeScale;
            Object.Destroy(arena.gameObject);
            if (otherArena != null) Object.Destroy(otherArena.gameObject);
            yield return null;
        }

        private VehicleDrive Car(float z = 0f)
        {
            var go = new GameObject("Participant");
            go.transform.SetParent(arena.transform, false);
            // Course sites lie within +/-86 m. Leave the cars parked clear of every spawn.
            go.transform.localPosition = new Vector3(94f, .95f, z);
            go.AddComponent<BoxCollider>().size = new Vector3(1.8f, 1f, 3.5f);
            var body = go.AddComponent<Rigidbody>();
            body.useGravity = false;
            body.constraints = RigidbodyConstraints.FreezeAll;
            var drive = go.AddComponent<VehicleDrive>();
            body.interpolation = RigidbodyInterpolation.None;
            return drive;
        }

        private static WaitForFixedUpdate MoveTo(VehicleArmament car, Vector3 position)
        {
            var body = car.GetComponent<Rigidbody>();
            body.position = position;
            body.WakeUp();
            Physics.SyncTransforms();
            return new WaitForFixedUpdate();
        }

        private static void Load(VehicleArmament car, WeaponKind kind, int rounds)
        {
            Assert.That(car.Inventory.Collect(kind, rounds, out var dropped), Is.True);
            Assert.That(dropped.Kind, Is.EqualTo(WeaponKind.None));
        }

        [UnityTest]
        public IEnumerator AllRosterVehiclesCanJoinOnceAndOnlyOnePlayerCanJoin()
        {
            var roster = CatalogRepository.Load().vehicles.Where(v => v.game == "v82").ToArray();
            Assert.That(roster.Length, Is.EqualTo(18));
            Assert.Throws<System.InvalidOperationException>(() => arena.Open(Stage, terrain, course: true));
            for (int i = 0; i < roster.Length; i++)
            {
                var car = Car(i * 8f - 72f);
                var rack = arena.Register(car, roster[i].id, i == 0);
                Assert.That(rack.Drive, Is.SameAs(car));
                Assert.That(rack.Arena, Is.SameAs(arena));
                Assert.That(rack.VehicleId, Is.EqualTo(roster[i].id));
                Assert.That(rack.IsPlayer, Is.EqualTo(i == 0));
                Assert.That(rack.Inventory.Count, Is.Zero);
                Assert.Throws<System.ArgumentException>(() => arena.Register(car, roster[i].id, false));
            }
            var extra = Car(80f);
            Assert.Throws<System.ArgumentException>(() => arena.Register(extra, "missing", false));
            Assert.Throws<System.ArgumentException>(() => arena.Register(extra, PlayerId, true));
            arena.Open(Stage, terrain, course: true);
            Assert.Throws<System.ArgumentException>(() => arena.Register(extra, PlayerId, false));
            yield return new WaitForFixedUpdate();
            Assert.That(arena.Player.VehicleId, Is.EqualTo(roster[0].id));
            Assert.That(extra.GetComponent<VehicleArmament>(), Is.Null);
        }

        [UnityTest]
        public IEnumerator AnotherMatchCannotClaimAPickupEvenWhenTheBodiesOverlap()
        {
            var player = arena.Register(Car(), PlayerId, true);
            arena.Open(Stage, terrain, course: true);
            otherArena = new GameObject("Other match").AddComponent<WeaponArena>();
            otherArena.transform.position = arena.transform.position + Vector3.right * 300f;
            var otherFloor = Object.Instantiate(terrain, otherArena.transform, false);
            var visitor = otherArena.Register(Car(12f), PlayerId, true);
            otherArena.Open(Stage, otherFloor, course: true);
            var opening = arena.Items.Single(p => p.Group == 256);
            yield return MoveTo(visitor, opening.transform.position);
            Assert.That(visitor.Inventory.Count, Is.Zero);
            Assert.That(arena.Items.Contains(opening), Is.True);
            yield return MoveTo(visitor, otherArena.transform.position + Vector3.right * 94f + Vector3.up);
            yield return MoveTo(player, opening.transform.position);
            Assert.That(player.Inventory.Count, Is.EqualTo(1));
            Assert.That(arena.Items.Contains(opening), Is.False);
        }

        [UnityTest]
        public IEnumerator PrimaryFireThroughDriveHitsWithoutSpendingTheSelectedWeapon()
        {
            var player = arena.Register(Car(), PlayerId, true);
            var rival = arena.Register(Car(12f), "v82_wonderwagon", false);
            arena.Open(Stage, terrain, course: true);
            Load(player, WeaponKind.Mine, 3);
            player.Drive.SetControls(0f, 0f, 0f, true);
            yield return new WaitForFixedUpdate();
            player.Drive.SetControls(0f, 0f, 0f, false);
            for (int i = 0; i < 25 && rival.Drive.Health == rival.Drive.maximumHealth; i++)
                yield return new WaitForFixedUpdate();
            Assert.That(rival.Drive.Health, Is.LessThan(rival.Drive.maximumHealth));
            Assert.That(player.Inventory.Count, Is.EqualTo(1));
            Assert.That(player.Inventory.Selected, Is.EqualTo(new WeaponStack(WeaponKind.Mine, 3)));
        }

        [UnityTest]
        public IEnumerator FullAmmoLeavesTheTriggerAvailableForAnotherVehicle()
        {
            var player = arena.Register(Car(), PlayerId, true);
            var rival = arena.Register(Car(12f), "v82_chrono_stinger", false);
            arena.Open(Stage, terrain, course: true);
            var item = arena.Items.Single(p => !p.Renewable && p.Kind == WeaponKind.Special);
            int supply = arena.ActiveSupply;
            var parking = player.transform.position;
            Load(player, WeaponKind.Special, WeaponInventory.MaxAmmo);
            yield return MoveTo(player, item.transform.position);
            Assert.That(arena.Items.Contains(item), Is.True);
            Assert.That(player.Inventory.Selected.Ammo, Is.EqualTo(WeaponInventory.MaxAmmo));
            yield return MoveTo(player, parking);
            yield return MoveTo(rival, item.transform.position);
            Assert.That(arena.Items.Contains(item), Is.False);
            Assert.That(rival.Inventory.Selected.Kind, Is.EqualTo(WeaponKind.Special));
            Assert.That(rival.Inventory.Selected.Ammo, Is.EqualTo(1));
            Assert.That(arena.ActiveSupply, Is.EqualTo(supply));
        }

        [UnityTest]
        public IEnumerator RefillWaitsForAnEmptySlotAndSkipsTheCoolingGroup()
        {
            var player = arena.Register(Car(), PlayerId, true);
            arena.Open(Stage, terrain, course: true);
            Assert.That(V82PickupLayout.TryGet(Stage, out var layout), Is.True);
            Assert.That(arena.ActiveSupply, Is.EqualTo(layout.WeaponLimit));
            var opening = arena.Items.Single(p => p.Group == 256);
            var kind = opening.Kind;
            // Keep two distinct weapons, both usable without a lock, regardless of the roll.
            Load(player, kind == WeaponKind.Rocket ? WeaponKind.Flame : WeaponKind.Rocket, 1);
            Load(player, kind == WeaponKind.Cannon ? WeaponKind.Flame : WeaponKind.Cannon, 1);
            yield return MoveTo(player, opening.transform.position);
            Assert.That(player.Inventory.GetSlot(2).Kind, Is.EqualTo(kind));
            Assert.That(player.Inventory.GetSlot(2).Ammo, Is.EqualTo(WeaponCatalog.Capacity(PlayerId, kind)));
            Assert.That(arena.ActiveSupply, Is.EqualTo(layout.WeaponLimit - 1));

            Time.timeScale = 6f;
            float interval = layout.RefillIntervalTicks / 60f;
            yield return new WaitForSeconds(interval + .25f);
            Assert.That(arena.ActiveSupply, Is.EqualTo(layout.WeaponLimit - 1));
            Assert.That(player.FireSelected(), Is.True);
            Assert.That(player.Inventory.Count, Is.EqualTo(2));
            float deadline = Time.time + interval + 1f;
            while (arena.ActiveSupply < layout.WeaponLimit && Time.time < deadline) yield return null;
            var groups = arena.Items.Where(p => p.Renewable).Select(p => p.Group).ToArray();
            Assert.That(arena.ActiveSupply, Is.EqualTo(layout.WeaponLimit));
            Assert.That(groups.Length, Is.EqualTo(layout.WeaponLimit));
            Assert.That(groups, Is.Unique);
            Assert.That(groups, Does.Not.Contain(256));
        }

        [UnityTest]
        public IEnumerator FourthPickupTradesOnlySelectedRoundsAndRivalCanFireTheDrop()
        {
            var player = arena.Register(Car(), PlayerId, true);
            var rival = arena.Register(Car(12f), "v82_wonderwagon", false);
            arena.Open(Stage, terrain, course: true);
            Load(player, WeaponKind.Rocket, 7);
            Load(player, WeaponKind.Cannon, 2);
            Load(player, WeaponKind.Mine, 3);
            player.Cycle(1);
            Assert.That(player.FireSelected(), Is.True);
            Assert.That(player.FireSelected(), Is.False);
            Assert.That(player.Inventory.Selected.Ammo, Is.EqualTo(1));

            var special = arena.Items.Single(p => !p.Renewable && p.Kind == WeaponKind.Special);
            yield return MoveTo(player, special.transform.position);
            Assert.That(player.Inventory.SelectedIndex, Is.EqualTo(1));
            Assert.That(player.Inventory.Selected.Kind, Is.EqualTo(WeaponKind.Special));
            Assert.That(player.Inventory.GetSlot(0), Is.EqualTo(new WeaponStack(WeaponKind.Rocket, 7)));
            Assert.That(player.Inventory.GetSlot(2), Is.EqualTo(new WeaponStack(WeaponKind.Mine, 3)));
            var drop = arena.Items.Single(p => p.IsDrop);
            Assert.That(drop.Kind, Is.EqualTo(WeaponKind.Cannon));
            Assert.That(drop.Rounds, Is.EqualTo(1));
            Assert.That(drop.Renewable, Is.False);
            Assert.That(drop.TryCollect(player), Is.False);
            yield return MoveTo(rival, drop.transform.position);
            Assert.That(rival.Inventory.Selected, Is.EqualTo(new WeaponStack(WeaponKind.Cannon, 1)));
            Assert.That(rival.FireSelected(), Is.True);
            Assert.That(rival.Inventory.Count, Is.Zero);
            Assert.That(arena.Items.Any(p => p.IsDrop), Is.False);
        }

        [UnityTest]
        public IEnumerator DestructionEjectsUnspentCommonWeaponsOnceAndDropsExpire()
        {
            var player = arena.Register(Car(), PlayerId, true);
            arena.Open(Stage, terrain, course: true);
            int supply = arena.ActiveSupply;
            Load(player, WeaponKind.Missile, 4);
            Load(player, WeaponKind.Special, 2);
            Load(player, WeaponKind.Mine, 3);
            Assert.That(player.FireSelected(), Is.False, "No target for the missile");
            player.Drive.TakeDamage(player.Drive.maximumHealth);
            player.Drive.TakeDamage(1f);
            Assert.That(player.Inventory.Count, Is.Zero);
            var drops = arena.Items.Where(p => p.IsDrop).ToArray();
            Assert.That(drops.Length, Is.EqualTo(2));
            Assert.That(drops.Single(p => p.Kind == WeaponKind.Missile).Rounds, Is.EqualTo(4));
            Assert.That(drops.Single(p => p.Kind == WeaponKind.Mine).Rounds, Is.EqualTo(3));
            Assert.That(arena.Items.First(p => p.Renewable).TryCollect(player), Is.False);
            Time.timeScale = 6f;
            yield return new WaitForSeconds(V82PickupLayout.CooldownTicks / 60f + .25f);
            Assert.That(arena.Items.Any(p => p.IsDrop), Is.False);
            Assert.That(arena.ActiveSupply, Is.EqualTo(supply));
        }
    }
}
