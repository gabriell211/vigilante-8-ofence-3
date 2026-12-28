using System.Collections;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.TestTools;
using Vigilante8.Content;
using Vigilante8.Gameplay;

namespace Vigilante8.PlayModeTests
{
    public sealed class WeaponPracticeTests
    {
        private GameObject root;
#if UNITY_EDITOR
        private System.Func<string, Mesh> previousImport;

        [SetUp]
        public void UseAuthoredScenery()
        {
            previousImport = WeaponPractice.FindImportedSurface;
            WeaponPractice.FindImportedSurface = null;
        }
#endif

        [UnityTearDown]
        public IEnumerator TearDown()
        {
#if UNITY_EDITOR
            WeaponPractice.FindImportedSurface = previousImport;
#endif
            if (root != null) Object.Destroy(root);
            yield return null;
        }

        [UnityTest]
        public IEnumerator AllRemodelsDriveAndAllEightLayoutsCanSupplyAMatch()
        {
            if (SystemInfo.graphicsDeviceType == GraphicsDeviceType.Null)
                Assert.Ignore("The garage FBX requires a supported material shader.");
            var roster = CatalogRepository.Load();
            var cars = OfficialMenuSelections.Cars(roster, "v82");
            var maps = OfficialMenuSelections.Arenas(roster, "v82");
            var seen = new HashSet<string>();
            for (int i = 0; i < maps.Length; i++)
            {
                var beforeSky = RenderSettings.skybox;
                var beforeFog = RenderSettings.fogDensity;
                var beforeSun = RenderSettings.sun;
                root = new GameObject("Armament integration");
                var selection = Enumerable.Range(0, 4).Select(j => cars[(i * 3 + j) % cars.Length]).ToArray();
                var opponents = new List<VehicleDrive>();
                var session = root.AddComponent<WeaponPractice>();
                session.Build(maps[i].id, selection, opponents, out var player);
                var arena = root.GetComponent<WeaponArena>();
                Assert.That(arena.Player.Drive, Is.SameAs(player));
                Assert.That(opponents.Count, Is.EqualTo(3));
                Assert.That(V82PickupLayout.TryGet(maps[i].id, out var layout), Is.True);
                Assert.That(arena.ActiveSupply, Is.EqualTo(layout.WeaponLimit), maps[i].id);
                var drivers = opponents.Append(player).ToArray();
                foreach (var drive in drivers)
                {
                    Assert.That(drive.GetComponentInChildren<MeshRenderer>(), Is.Not.Null);
                    Assert.That(drive.GetComponent<BoxCollider>(), Is.Not.Null);
                    Assert.That(drive.GetComponent<Rigidbody>().isKinematic, Is.False);
                    var rack = drive.GetComponent<VehicleArmament>();
                    seen.Add(rack.VehicleId);
                    Assert.That(rack.Arena, Is.SameAs(arena));
                }
                Assert.That(session.Compact, Is.False, maps[i].id);
                var world = session.Scenery;
                Assert.That(world, Is.Not.Null);
                Assert.That(world.Floor.sharedMesh.vertexCount, Is.EqualTo(66049));
                Assert.That(world.InstanceCount, Is.GreaterThan(500));
                Assert.That(world.Starts.Length, Is.EqualTo(4));
                Assert.That(RenderSettings.skybox.shader.name, Is.EqualTo("V82/Horizon"));
                var floorMaterial = world.Floor.GetComponent<MeshRenderer>().sharedMaterial;
                Assert.That(floorMaterial.shader.name, Is.EqualTo("V82/Landscape"));
                foreach (var socket in layout.Points.Concat(layout.FixedPoints))
                    Assert.That(socket.TryProject(world.Floor, out _), Is.True, maps[i].id);
                yield return new WaitForFixedUpdate();
                Object.Destroy(root);
                yield return null;
                Assert.That(RenderSettings.skybox, Is.EqualTo(beforeSky));
                Assert.That(RenderSettings.fogDensity, Is.EqualTo(beforeFog).Within(.00001f));
                Assert.That(RenderSettings.sun, Is.EqualTo(beforeSun));
                Assert.That(arena == null && player == null, Is.True);
            }
            Assert.That(seen.Count, Is.EqualTo(18));
        }
    }
}
