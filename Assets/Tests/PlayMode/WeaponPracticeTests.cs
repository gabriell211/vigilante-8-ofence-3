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
            int totalStructures = 0, rewards = 0;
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
                var structures = root.GetComponentsInChildren<ArenaBreakable>();
                Assert.That(world.StructureCount, Is.InRange(73, 135), maps[i].id);
                Assert.That(structures.Length, Is.EqualTo(world.StructureCount));
                totalStructures += structures.Length;
                Assert.That(structures.Select(item => item.HeadIndex), Is.Unique);
                Assert.That(root.GetComponent<ArenaDestruction>(), Is.Not.Null);
                var extras = new List<MeshRenderer>();
                foreach (var item in structures)
                {
                    Assert.That("v82_" + item.Stage, Is.EqualTo(maps[i].id));
                    Assert.That(item.Solid, Is.Not.Null, item.SourceName);
                    Assert.That(item.Solid.GetComponentInParent<ArenaBreakable>(), Is.SameAs(item));
                    Assert.That(item.Health, Is.EqualTo(item.MaxHealth));
                    Assert.That(item.HitBounds.size.sqrMagnitude, Is.GreaterThan(0f));
                    if (item.Solid is MeshCollider solid)
                    {
                        Assert.That(solid.sharedMesh, Is.SameAs(item.OriginalMesh.sharedMesh));
                        Assert.That(solid.GetComponent<MeshRenderer>().sharedMaterial.GetFloat("_UseAtlas"), Is.EqualTo(1f));
                    }
                    else
                    {
                        Assert.That(item.Solid, Is.TypeOf<BoxCollider>());
                        Assert.That(item.GetComponentInChildren<MeshRenderer>(), Is.Not.Null);
                    }
                    extras.AddRange(item.GetComponentsInChildren<MeshRenderer>()
                        .Where(r => r.sharedMaterial.GetFloat("_UseAtlas") == 0f));
                }
                Assert.That(world.DetailInstanceCount, Is.InRange(1, 2048), maps[i].id);
                Assert.That(extras.Count, Is.EqualTo(world.DetailInstanceCount));
                var finish = extras[0].sharedMaterial;
                Assert.That(finish.shader.name, Is.EqualTo("V82/Landscape"));
                Assert.That(extras.All(r => r.sharedMaterial == finish && r.transform.localScale == Vector3.one
                    && r.GetComponent<Collider>() == null && r.GetComponent<MeshFilter>().sharedMesh != null), Is.True);
                Assert.That(world.Starts.Length, Is.EqualTo(4));
                Assert.That(RenderSettings.skybox.shader.name, Is.EqualTo("V82/Horizon"));
                var floorMaterial = world.Floor.GetComponent<MeshRenderer>().sharedMaterial;
                Assert.That(floorMaterial.shader.name, Is.EqualTo("V82/Landscape"));
                Assert.That(floorMaterial.GetFloat("_UseAtlas"), Is.EqualTo(1f));
                Assert.That(floorMaterial.GetTexture("_BaseMap").wrapMode, Is.EqualTo(TextureWrapMode.Clamp));
                foreach (var socket in layout.Points.Concat(layout.FixedPoints))
                    Assert.That(socket.TryProject(world.Floor, out _), Is.True, maps[i].id);
                if (maps[i].id == "v82_meteor_crater") CheckDamageStages(structures);
                rewards += CheckReveals(structures, layout, arena);
                yield return new WaitForFixedUpdate();
                Object.Destroy(root);
                yield return null;
                Assert.That(RenderSettings.skybox, Is.EqualTo(beforeSky));
                Assert.That(RenderSettings.fogDensity, Is.EqualTo(beforeFog).Within(.00001f));
                Assert.That(RenderSettings.sun, Is.EqualTo(beforeSun));
                Assert.That(arena == null && player == null, Is.True);
            }
            Assert.That(seen.Count, Is.EqualTo(18));
            Assert.That(totalStructures, Is.EqualTo(864));
            Assert.That(rewards, Is.EqualTo(15));
        }

        private static int CheckReveals(ArenaBreakable[] structures, V82PickupLayout layout, WeaponArena arena)
        {
            int count = 0;
            int originalSupply = arena.ActiveSupply;
            foreach (var item in structures)
            {
                if (!layout.TryGetLockedHead(item.ObjectId, out var site)) continue;
                string marker = site.AllowsPickup(0) ? "Reparo" :
                    site.AllowsPickup(8) ? "Rodas marítimas" : "Rodas aéreas";
                int Matches() => site.WeaponMask != 0
                    ? arena.Items.Count(p => p.Group == item.ObjectId && site.AllowsWeapon((int)p.Kind))
                    : arena.transform.Cast<Transform>().Count(t => t.name == marker);
                int before = Matches();
                item.ApplyDamage(item.Health + 1, item.HitBounds.center);
                Assert.That(item.Destroyed, Is.True, item.SourceName);
                Assert.That(Matches(), Is.EqualTo(before + 1), item.SourceName);
                item.ApplyDamage(1, item.transform.position);
                Assert.That(Matches(), Is.EqualTo(before + 1), "Duplicate reward on " + item.SourceName);
                count++;
            }
            Assert.That(arena.ActiveSupply, Is.EqualTo(originalSupply));
            return count;
        }

        private static void CheckDamageStages(ArenaBreakable[] structures)
        {
            var plant = structures.First(item => item.SourceName == "Cactus1");
            var point = plant.HitBounds.center;
            Assert.That(plant.MaxHealth, Is.EqualTo(45));
            Assert.That(plant.OriginalMesh, Is.Null);
            plant.ApplyDamage(45, point);
            Assert.That(plant.Health, Is.Zero);
            Assert.That(plant.Destroyed, Is.False);
            plant.ApplyDamage(1, point);
            Assert.That(plant.Destroyed, Is.True);
            Assert.That(plant.gameObject.activeInHierarchy, Is.True);
            Assert.That(plant.GetComponentsInChildren<Collider>(), Is.Empty);
            Assert.That(plant.GetComponentsInChildren<Renderer>(), Is.Empty);

            var rail = structures.First(item => item.SourceName == "Railing");
            rail.ForceStage();
            Assert.That(rail.DamageStage, Is.EqualTo(1));
            Assert.That(rail.Health, Is.EqualTo(rail.MaxHealth));
            Assert.That(rail.Destroyed, Is.False);
            Assert.That(rail.ActiveMesh.sharedMesh.name, Is.EqualTo("TMD 114"));
            Assert.That(rail.OriginalMesh.gameObject.activeSelf, Is.False);
            rail.ForceStage();
            Assert.That(rail.DamageStage, Is.EqualTo(2));
            Assert.That(rail.Destroyed, Is.True);
            Assert.That(rail.ActiveMesh, Is.Null);
            Assert.That(rail.GetComponentsInChildren<Collider>(), Is.Empty);

            var tunnel = structures.First(item => item.SourceName == "MineEntry");
            tunnel.ApplyDamage(int.MaxValue, tunnel.HitBounds.center);
            Assert.That(tunnel.IsDestructible, Is.False);
            Assert.That(tunnel.Destroyed, Is.False);
            Assert.That(tunnel.Solid.gameObject.activeSelf, Is.True);
        }
    }
}
