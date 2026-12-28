using System;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using Vigilante8.Gameplay;

namespace Vigilante8.EditorTests
{
    public sealed class V82PickupLayoutTests
    {
        [TestCase(null)]
        [TestCase("")]
        [TestCase("v8_meteor_crater")]
        [TestCase("v82_launch_site ")]
        public void UnsupportedArenaClearsTheLayout(string id)
        {
            Assert.That(V82PickupLayout.TryGet(id, out var result), Is.False);
            Assert.That(result, Is.Null);
        }

        [Test]
        public void OpeningWeaponUsesOnlyTheGroupHead()
        {
            Assert.That(V82PickupLayout.TryGet("v82_launch_site", out var launch), Is.True);
            Assert.That(launch.Points.Any(p => p.GroupId == 256 && p.WeaponMask != 0), Is.True);
            Assert.That(launch.TryGetOpeningWeapon(out _), Is.False);

            Assert.That(V82PickupLayout.TryGet("v82_meteor_crater", out var crater), Is.True);
            Assert.That(crater.HasArchivedTerrain, Is.True);
            Assert.That(crater.HasEmbeddedTerrain, Is.True);
            Assert.That(crater.HasStandaloneTerrain, Is.False);
            Assert.That(launch.HasStandaloneTerrain, Is.True);
            Assert.That(launch.HasEmbeddedTerrain, Is.False);
            Assert.That(crater.TryGetOpeningWeapon(out var opening), Is.True);
            Assert.That(opening.IsGroupHead, Is.True);
            Assert.That(opening.GroupId, Is.EqualTo(256));
            Assert.That(opening.WeaponMask, Is.EqualTo(0x7e));
        }

        [TestCase("v82_alaskan_pipeline", 32, 8, 2)]
        [TestCase("v82_ghastly_bayou", 39, 11, 0)]
        [TestCase("v82_launch_site", 37, 22, 2)]
        [TestCase("v82_meteor_crater", 24, 10, 1)]
        [TestCase("v82_nuclear_plant", 34, 14, 3)]
        [TestCase("v82_pacific_harbor", 55, 18, 1)]
        [TestCase("v82_steel_mill", 34, 6, 0)]
        [TestCase("v82_winter_games", 36, 11, 1)]
        public void SeparateRenewableCandidatesFromFixedItems(string id, int weapons, int mixed, int specials)
        {
            Assert.That(V82PickupLayout.TryGet(id, out var map), Is.True);
            Assert.That(map.Points.Count(p => p.WeaponMask != 0), Is.EqualTo(weapons));
            Assert.That(map.Points.Count(p => p.CanBeSurprise), Is.EqualTo(mixed));
            Assert.That(map.FixedPoints.Count(p => p.IsSpecialOnly), Is.EqualTo(specials));
            Assert.That(map.FixedPoints.All(p => p.IsFixed && !p.CanBeSurprise), Is.True);
            Assert.That(map.RefillIntervalTicks, Is.EqualTo(240));
            Assert.That(V82PickupLayout.CooldownTicks, Is.EqualTo(600));
        }

        [Test]
        public void SurpriseDependsOnTheChosenItem()
        {
            V82PickupLayout.TryGet("v82_alaskan_pipeline", out var data);
            var mixed = data.Points.First(p => p.CanBeSurprise);
            Assert.That(mixed.AllowsWeapon(1), Is.True);
            Assert.That(mixed.IsSurprise(1), Is.False);
            Assert.That(mixed.IsSurprise(2), Is.True);
            Assert.That(mixed.IsSurprise(7), Is.True);
            Assert.That(mixed.IsSurprise(34), Is.False);
            Assert.That(mixed.AllowsPickup(5), Is.False);
            Assert.That(mixed.AllowsPickup(-1), Is.False);
            Assert.That(mixed.AllowsPickup(6), Is.True);
            Assert.That(data.Points.First(p => p.IsSpecialOnly).IsSurprise(7), Is.False);
            Assert.That(data.FixedPoints.Count(p => p.IsFixed && p.AllowsWeapon(7)), Is.EqualTo(2));
        }

        [Test]
        public void ProjectionUsesOnlyTheSuppliedSurfaceInItsOwnCoordinateFrame()
        {
            V82PickupLayout.TryGet("v82_alaskan_pipeline", out var data);
            var point = data.Points[0];
            Assert.Throws<ArgumentOutOfRangeException>(() => point.LocalPositionAtScale(float.NaN));
            Assert.That(point.TryProject(null, out _), Is.False);
            Assert.That(point.LocalPosition.x, Is.EqualTo(8382.2176f).Within(.002f));
            Assert.That(point.LocalPosition.y, Is.EqualTo(-300.2163f).Within(.002f));
            Assert.That(Quaternion.Angle(point.LocalRotation, Quaternion.Euler(0f, 90f, 0f)),
                Is.LessThan(.1f));

            var root = new GameObject("Pickup projection fixture");
            try
            {
                root.transform.rotation = Quaternion.Euler(0f, 55f, 0f);
                root.transform.position = new Vector3(45f, 22f, -70f);
                root.transform.localScale = new Vector3(1.5f, 2f, .5f);
                var surface = root.AddComponent<BoxCollider>();
                surface.size = new Vector3(8f, 2f, 8f);
                surface.center = point.LocalPosition + Vector3.down * 5f;
                Physics.SyncTransforms();
                var expected = root.transform.TransformPoint(surface.center + Vector3.up);
                Assert.That(point.TryProject(surface, out var position), Is.True);
                Assert.That(Vector3.Distance(expected, position), Is.LessThan(.01f));
                surface.isTrigger = true;
                Assert.That(point.TryProject(surface, out _), Is.False);
                surface.isTrigger = false;
                surface.enabled = false;
                Assert.That(point.TryProject(surface, out _), Is.False);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(root);
            }
        }
    }
}
