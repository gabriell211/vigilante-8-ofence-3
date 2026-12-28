using NUnit.Framework;
using Vigilante8.Gameplay;

namespace Vigilante8.EditorTests
{
    public sealed class WeaponInventoryTests
    {
        private const string Car = "v82_wonderwagon";

        [TestCase(Car, WeaponKind.Rocket, 30, 30)]
        [TestCase(Car, WeaponKind.Missile, 90, 90)]
        [TestCase(Car, WeaponKind.Cannon, 60, 60)]
        [TestCase(Car, WeaponKind.Mortar, 120, 120)]
        [TestCase(Car, WeaponKind.Mine, 60, 60)]
        [TestCase(Car, WeaponKind.Flame, 8, 24)]
        [TestCase(Car, WeaponKind.Special, 12, 12)]
        [TestCase("v82_dakota_stunt_cycle", WeaponKind.Special, 390, 780)]
        [TestCase("v82_grubb_dual_loader", WeaponKind.Special, 480, 900)]
        [TestCase("v82_thunderbolt", WeaponKind.Special, 60, 60)]
        [TestCase("v82_xanadu_rv", WeaponKind.Special, 840, 1200)]
        public void DelaysUseSourceActivationTicks(string id, WeaponKind kind, int player, int opponent)
        {
            Assert.That(WeaponCatalog.Cooldown(id, kind), Is.EqualTo(player / 60f).Within(.0001f));
            Assert.That(WeaponCatalog.Cooldown(id, kind, false), Is.EqualTo(opponent / 60f).Within(.0001f));
        }

        [TestCase(WeaponKind.Rocket, 1, 10)]
        [TestCase(WeaponKind.Missile, 2, 12)]
        [TestCase(WeaponKind.Cannon, 3, 12)]
        [TestCase(WeaponKind.Mortar, 4, 10)]
        [TestCase(WeaponKind.Mine, 5, 6)]
        [TestCase(WeaponKind.Flame, 6, 20)]
        public void StandardPickupsHaveStableIdsAndChargeCounts(WeaponKind kind, int id, int charges)
        {
            Assert.That((int)kind, Is.EqualTo(id));
            CheckPickup(Car, kind, charges);
        }

        [TestCase("v82_blue_burro_bus", 40)]
        [TestCase("v82_chrono_stinger", 1)]
        [TestCase("v82_dakota_stunt_cycle", 3)]
        [TestCase("v82_el_guerrero", 3)]
        [TestCase("v82_excelsior_stretch", 2)]
        [TestCase("v82_goliath_halftrack", 3)]
        [TestCase("v82_grubb_dual_loader", 6)]
        [TestCase("v82_livingston_truck", 6)]
        [TestCase("v82_marathon", 3)]
        [TestCase("v82_moon_trekker", 6)]
        [TestCase("v82_palomino_xiii", 3)]
        [TestCase("v82_samson_tow_truck", 6)]
        [TestCase("v82_thunderbolt", 6)]
        [TestCase("v82_tsunami", 3)]
        [TestCase("v82_vertigo", 6)]
        [TestCase("v82_wapiti_4wd", 3)]
        [TestCase("v82_wonderwagon", 50)]
        [TestCase("v82_xanadu_rv", 3)]
        public void SpecialPickupBelongsToTheCurrentVehicle(string id, int charges)
        {
            Assert.That((int)WeaponKind.Special, Is.EqualTo(7));
            CheckPickup(id, WeaponKind.Special, charges);
        }

        private static void CheckPickup(string id, WeaponKind kind, int charges)
        {
            Assert.That(WeaponCatalog.Supports(id), Is.True);
            Assert.That(WeaponCatalog.Capacity(id, kind), Is.EqualTo(charges));
            Assert.That(WeaponCatalog.Label(id, kind), Is.Not.Empty);
            Assert.That(WeaponCatalog.Cooldown(id, kind), Is.GreaterThan(0f).And.LessThan(float.PositiveInfinity));
            var inventory = new WeaponInventory(id);
            Assert.That(inventory.Collect(kind, 0, out var dropped), Is.True);
            Assert.That(dropped, Is.EqualTo(default(WeaponStack)));
            Assert.That(inventory.SelectedIndex, Is.Zero);
            Assert.That(inventory.Selected.Kind, Is.EqualTo(kind));
            for (int i = charges; i > 0; i--)
            {
                Assert.That(inventory.Selected.Ammo, Is.EqualTo(i));
                Assert.That(inventory.Spend(), Is.True);
            }
            AssertEmpty(inventory);
        }

        [Test]
        public void CyclingWrapsAcrossOnlyOccupiedSlots()
        {
            var inventory = new WeaponInventory(Car);
            AssertEmpty(inventory);
            inventory.Collect(WeaponKind.Cannon, 2, out _);
            Assert.That(inventory.Cycle(1), Is.False);
            inventory.Collect(WeaponKind.Flame, 6, out _);
            Assert.That(inventory.Selected.Kind, Is.EqualTo(WeaponKind.Cannon));
            Assert.That(inventory.Cycle(0), Is.False);
            Assert.That(inventory.Cycle(-1), Is.True);
            Assert.That(inventory.Selected.Kind, Is.EqualTo(WeaponKind.Flame));
            Assert.That(inventory.Cycle(1), Is.True);
            Assert.That(inventory.SelectedIndex, Is.Zero);
            Assert.That(inventory.GetSlot(2), Is.EqualTo(default(WeaponStack)));
        }

        [Test]
        public void FullInventoryReturnsOnlyTheSelectedStackWithRemainingCharges()
        {
            var inventory = new WeaponInventory(Car);
            inventory.Collect(WeaponKind.Mortar, 0, out _);
            inventory.Collect(WeaponKind.Special, 4, out _);
            inventory.Collect(WeaponKind.Flame, 0, out _);
            inventory.Cycle(1);
            inventory.Spend();
            Assert.That(inventory.Collect(WeaponKind.Missile, 2, out var dropped), Is.True);
            Assert.That(dropped.Kind, Is.EqualTo(WeaponKind.Special));
            Assert.That(dropped.Ammo, Is.EqualTo(3));
            Assert.That(inventory.Count, Is.EqualTo(3));
            Assert.That(inventory.SelectedIndex, Is.EqualTo(1));
            Assert.That(inventory.Selected.Kind, Is.EqualTo(WeaponKind.Missile));
            Assert.That(inventory.Selected.Ammo, Is.EqualTo(2));
            Assert.That(inventory.GetSlot(0).Kind, Is.EqualTo(WeaponKind.Mortar));
            Assert.That(inventory.GetSlot(2).Kind, Is.EqualTo(WeaponKind.Flame));
        }

        [Test]
        public void DuplicateRefillsInPlaceWithoutConsumingAnotherPickupAtTheLimit()
        {
            var inventory = new WeaponInventory(Car);
            inventory.Collect(WeaponKind.Rocket, 1, out _);
            inventory.Collect(WeaponKind.Special, 0, out _);
            inventory.Collect(WeaponKind.Mine, 2, out _);
            Assert.That(inventory.Collect(WeaponKind.Mine, 0, out var dropped), Is.True);
            Assert.That(dropped.Kind, Is.EqualTo(WeaponKind.None));
            Assert.That(inventory.GetSlot(2).Ammo, Is.EqualTo(8));
            Assert.That(inventory.Collect(WeaponKind.Special, 0, out _), Is.True);
            Assert.That(inventory.GetSlot(1).Ammo, Is.EqualTo(99));
            Assert.That(inventory.Collect(WeaponKind.Special, 1, out dropped), Is.False);
            Assert.That(dropped, Is.EqualTo(default(WeaponStack)));
            Assert.That(inventory.GetSlot(1).Ammo, Is.EqualTo(99));
            Assert.That(inventory.Selected.Kind, Is.EqualTo(WeaponKind.Rocket));
            Assert.That(inventory.Count, Is.EqualTo(3));
        }

        [Test]
        public void LargePickupCannotOverflowAndOneFreeChargeAllowsRefill()
        {
            var inventory = new WeaponInventory(Car);
            Assert.That(inventory.Collect(WeaponKind.Mine, int.MaxValue, out _), Is.True);
            Assert.That(inventory.Selected.Ammo, Is.EqualTo(99));
            inventory.Spend();
            Assert.That(inventory.Collect(WeaponKind.Mine, int.MaxValue, out _), Is.True);
            Assert.That(inventory.Selected.Ammo, Is.EqualTo(99));
        }

        [Test]
        public void DepletionSelectsTheSuccessorOrPreviousLastWeaponAndClearsTheTail()
        {
            var inventory = new WeaponInventory(Car);
            inventory.Collect(WeaponKind.Rocket, 1, out _);
            inventory.Collect(WeaponKind.Mortar, 1, out _);
            inventory.Collect(WeaponKind.Mine, 1, out _);
            inventory.Cycle(1);
            inventory.Spend();
            Assert.That(inventory.Selected.Kind, Is.EqualTo(WeaponKind.Mine));
            Assert.That(inventory.SelectedIndex, Is.EqualTo(1));
            Assert.That(inventory.GetSlot(2), Is.EqualTo(default(WeaponStack)));
            inventory.Spend();
            Assert.That(inventory.Selected.Kind, Is.EqualTo(WeaponKind.Rocket));
            Assert.That(inventory.SelectedIndex, Is.Zero);
            inventory.Clear();
            AssertEmpty(inventory);
            Assert.That(inventory.Collect(WeaponKind.Flame, 1, out _), Is.True);
            Assert.That(inventory.SelectedIndex, Is.Zero);
        }

        [TestCase(null)]
        [TestCase("")]
        [TestCase(" ")]
        [TestCase("v8_thunderbolt")]
        [TestCase("V82_THUNDERBOLT")]
        [TestCase("v82_thunderbolt ")]
        [TestCase("v82_missing")]
        public void InvalidVehicleHasNoUsableWeapons(string id)
        {
            Assert.That(WeaponCatalog.Supports(id), Is.False);
            Assert.That(WeaponCatalog.Label(id, WeaponKind.Special), Is.Empty);
            Assert.That(WeaponCatalog.Capacity(id, WeaponKind.Special), Is.Zero);
            Assert.That(WeaponCatalog.Cooldown(id, WeaponKind.Special), Is.Zero);
            var inventory = new WeaponInventory(id);
            Assert.That(inventory.Collect(WeaponKind.Rocket, 3, out _), Is.False);
            Assert.That(inventory.Collect(WeaponKind.Special, 0, out _), Is.False);
            AssertEmpty(inventory);
        }

        [TestCase(WeaponKind.None, 0)]
        [TestCase((WeaponKind)8, 1)]
        [TestCase((WeaponKind)(-1), 1)]
        [TestCase(WeaponKind.Mortar, -1)]
        public void InvalidPickupDoesNotAlterSelectionOrAmmo(WeaponKind kind, int ammo)
        {
            var inventory = new WeaponInventory(Car);
            inventory.Collect(WeaponKind.Mortar, 2, out _);
            var before = inventory.Selected;
            Assert.That(inventory.Collect(kind, ammo, out var dropped), Is.False);
            Assert.That(dropped, Is.EqualTo(default(WeaponStack)));
            Assert.That(inventory.Count, Is.EqualTo(1));
            Assert.That(inventory.Selected, Is.EqualTo(before));
        }

        private static void AssertEmpty(WeaponInventory inventory)
        {
            Assert.That(inventory.Count, Is.Zero);
            Assert.That(inventory.SelectedIndex, Is.EqualTo(-1));
            Assert.That(inventory.Selected, Is.EqualTo(default(WeaponStack)));
            Assert.That(inventory.GetSlot(-1), Is.EqualTo(default(WeaponStack)));
            Assert.That(inventory.GetSlot(3), Is.EqualTo(default(WeaponStack)));
            Assert.That(inventory.Spend(), Is.False);
            Assert.That(inventory.Cycle(1), Is.False);
        }
    }
}
