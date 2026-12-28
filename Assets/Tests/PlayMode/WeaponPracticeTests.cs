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
        public void UsePackagedScenery()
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
                Assert.That(world.UsesSourceGeometry, Is.True, maps[i].id);
                Assert.That(world.Floor.sharedMesh.vertexCount, Is.GreaterThan(1000));
                Assert.That(world.InstanceCount, Is.InRange(1, 23));
                bool wet = maps[i].id != "v82_meteor_crater" && maps[i].id != "v82_winter_games";
                Assert.That(world.WaterSurface != null, Is.EqualTo(wet), maps[i].id);
                var surfaces = wet ? new[] { world.Floor, world.WaterSurface } : new[] { world.Floor };
                Assert.That(world.GetComponentsInChildren<Collider>(), Is.EquivalentTo(surfaces));
                if (wet)
                {
                    var water = world.WaterSurface;
                    Assert.That(water.sharedMesh.bounds.size.y, Is.Zero);
                    Assert.That(water.Raycast(new Ray(water.bounds.center + Vector3.up * 2, Vector3.down),
                        out var sample, 4), Is.True);
                    Assert.That(sample.normal.y, Is.GreaterThan(.99f));
                }
                var structures = root.GetComponentsInChildren<MeshCollider>()
                    .Where(c => !surfaces.Contains(c) && c.GetComponent<MeshRenderer>() != null).ToArray();
                Assert.That(structures, Is.Not.Empty, maps[i].id);
                foreach (var block in structures)
                {
                    Assert.That(block.sharedMesh, Is.SameAs(block.GetComponent<MeshFilter>().sharedMesh));
                    Assert.That(block.GetComponent<MeshRenderer>().sharedMaterial.GetFloat("_UseAtlas"), Is.EqualTo(1f));
                }
                var details = structures[0].transform.parent.Find("Detalhes");
                Assert.That(world.DetailInstanceCount, Is.InRange(1, 2048), maps[i].id);
                Assert.That(details, Is.Not.Null);
                Assert.That(details.childCount, Is.EqualTo(world.DetailInstanceCount));
                Assert.That(details.GetComponentsInChildren<Collider>(), Is.Empty);
                var renderers = details.GetComponentsInChildren<MeshRenderer>();
                Assert.That(renderers.Length, Is.EqualTo(world.DetailInstanceCount));
                var finish = renderers[0].sharedMaterial;
                Assert.That(finish.shader.name, Is.EqualTo("V82/Landscape"));
                Assert.That(finish.GetFloat("_UseAtlas"), Is.Zero);
                Assert.That(renderers.All(r => r.sharedMaterial == finish && r.transform.localScale == Vector3.one
                    && r.GetComponent<MeshFilter>().sharedMesh != null), Is.True);
                Assert.That(world.Starts.Length, Is.EqualTo(4));
                Assert.That(RenderSettings.skybox.shader.name, Is.EqualTo("V82/Horizon"));
                var floorMaterial = world.Floor.GetComponent<MeshRenderer>().sharedMaterial;
                Assert.That(floorMaterial.shader.name, Is.EqualTo("V82/Landscape"));
                Assert.That(floorMaterial.GetFloat("_UseAtlas"), Is.EqualTo(1f));
                Assert.That(floorMaterial.GetTexture("_BaseMap").wrapMode, Is.EqualTo(TextureWrapMode.Clamp));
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
