using NUnit.Framework;
using Vigilante8.Gameplay;

namespace Vigilante8.EditorTests
{
    public sealed class ArenaDamageRulesTests
    {
        [TestCase("meteor_crater", 62, 6)]
        [TestCase("alaskan_pipeline", 120, 12)]
        [TestCase("ghastly_bayou", 81, 8)]
        [TestCase("ghastly_bayou", 82, 8)]
        [TestCase("ghastly_bayou", 83, 8)]
        [TestCase("ghastly_bayou", 33, 0)]
        [TestCase("ghastly_bayou", 34, 0)]
        [TestCase("ghastly_bayou", 35, 6)]
        [TestCase("steel_mill", 33, 7)]
        [TestCase("steel_mill", 34, 7)]
        [TestCase("steel_mill", 35, 7)]
        [TestCase("steel_mill", 36, 7)]
        [TestCase("launch_site", 117, 0)]
        [TestCase("launch_site", 118, 0)]
        [TestCase("launch_site", 101, 6)]
        public void BreakRevealsTheLocalLockedHead(string map, int id, int pickup)
        {
            Assert.That(V82PickupLayout.TryGet("v82_" + map, out var layout), Is.True);
            Assert.That(layout.TryGetLockedHead(id, out var site), Is.True);
            Assert.That(site.GroupId, Is.EqualTo(id));
            Assert.That(site.AllowsPickup(pickup), Is.True);
            Assert.That(site.IsGroupHead && site.InitiallyBlocked, Is.True);
            Assert.That(layout.TryGetLockedHead(256, out _), Is.False);
        }

        [TestCase(45, 45, 0, true, DamageResponse.Wound)]
        [TestCase(0, 1, 0, true, DamageResponse.Advance)]
        [TestCase(45, 46, 0, true, DamageResponse.Advance)]
        [TestCase(45, 46, 0, false, DamageResponse.Ignore)]
        [TestCase(45, 46, 0x40000, true, DamageResponse.Drop)]
        [TestCase(45, 46, 0x40000, false, DamageResponse.Drop)]
        [TestCase(45, 46, 0x48000, true, DamageResponse.Ignore)]
        [TestCase(45, int.MaxValue, 0x8000, true, DamageResponse.Ignore)]
        [TestCase(10, -1, 0, true, DamageResponse.Ignore)]
        [TestCase(0, 0, 0, true, DamageResponse.Ignore)]
        public void SourceDamage(int hp, int amount, int flags, bool next, DamageResponse expected) =>
            Assert.That(ArenaDamageRules.Resolve(hp, amount, (uint)flags, next), Is.EqualTo(expected));

        [TestCase(5f, 0f, 1400f, 0)]
        [TestCase(28f, .9f, 1400f, 0)]
        [TestCase(15f, 0f, 1400f, 50)]
        [TestCase(15f, 0f, 2800f, 100)]
        [TestCase(140f, 0f, 4600f, 450)]
        [TestCase(float.NaN, 0f, 1400f, 0)]
        public void ContactEnergy(float speed, float y, float weight, int expected) =>
            Assert.That(ArenaDamageRules.Impact(speed, y, weight), Is.EqualTo(expected));

        [TestCase(0f, 4f, 20)]
        [TestCase(1f, 4f, 15)]
        [TestCase(3.9f, 4f, 1)]
        [TestCase(4f, 4f, 0)]
        [TestCase(0f, 0f, 0)]
        [TestCase(0f, float.PositiveInfinity, 0)]
        public void BlastBoundary(float gap, float radius, int expected) =>
            Assert.That(ArenaDamageRules.Splash(20, gap, radius), Is.EqualTo(expected));
    }
}
