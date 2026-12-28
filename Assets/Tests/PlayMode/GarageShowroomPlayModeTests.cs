using System.Collections;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.TestTools;
using Vigilante8.Content;
using Vigilante8.Gameplay;

namespace Vigilante8.PlayModeTests
{
    public sealed class GarageShowroomPlayModeTests
    {
        private GameObject host;
        private Offence3VehicleShowroom showroom;

        private static VehicleEntry Vehicle(string stem) =>
            CatalogRepository.Load().vehicles.Single(v => v.id == "v82_" + stem);

        private static Mesh LoadBody(string stem)
        {
            var source = Resources.Load<GameObject>("RemodelV82/Models/" + stem);
            Assert.That(source != null, Is.True, stem);
            Assert.That(source.GetComponentInChildren<VehicleDrive>(true) == null, Is.True, stem);
            var body = source.GetComponentsInChildren<MeshFilter>(true)
                .Select(filter => filter.sharedMesh)
                .Where(mesh => mesh != null)
                .OrderByDescending(mesh => mesh.vertexCount).FirstOrDefault();
            Assert.That(body != null && body.vertexCount >= 3, Is.True, stem);
            return body;
        }

        [TestCase("tsunami")]
        [TestCase("blue_burro_bus")]
        public void ModelAndPaletteAreAvailableInPlayerResources(string stem)
        {
            var descriptor = Vehicle(stem);
            Assert.That(descriptor.assetId, Is.EqualTo(descriptor.id));
            var palette = Resources.Load<TextAsset>("RemodelV82/Palettes/" + stem);
            Assert.That(palette != null, Is.True);
            StringAssert.Contains(descriptor.id, palette.text);
            LoadBody(stem);
        }

        private void CreateShowroom()
        {
            // The import checks above also run on -nographics workers.
            if (SystemInfo.graphicsDeviceType == GraphicsDeviceType.Null)
                Assert.Ignore("This test requires a graphics device for the showroom RenderTexture.");

            host = new GameObject("Garage PlayMode fixture");
            showroom = host.AddComponent<Offence3VehicleShowroom>();
            Assert.That(showroom.Texture != null, Is.True);
            Assert.That(showroom.IsRemodel, Is.False);
            showroom.SetRotation(false);
        }

        [UnityTearDown]
        public IEnumerator Cleanup()
        {
            if (host != null) Object.Destroy(host);
            // The showroom schedules its child resources for destruction in OnDestroy.
            yield return null;
            yield return null;
        }

        private Camera PreviewCamera()
        {
            Assert.That(showroom.Texture.IsCreated(), Is.True);
            return Camera.allCameras.Single(camera => camera.targetTexture == showroom.Texture);
        }

        private static MeshFilter PreviewBody(Camera camera, Mesh source)
        {
            var body = camera.transform.root.GetComponentsInChildren<MeshFilter>()
                .Single(filter => filter.sharedMesh == source);
            Assert.That(camera.cullingMask & (1 << body.gameObject.layer), Is.Not.Zero);
            Assert.That(body.GetComponent<Renderer>().enabled, Is.True);
            return body;
        }

        [UnityTest]
        public IEnumerator SwitchingModelsDetachesOldPreviewAndNullClearsSelection()
        {
            CreateShowroom();
            var car = Vehicle("tsunami");
            var bus = Vehicle("blue_burro_bus");
            var carMesh = LoadBody("tsunami");
            var busMesh = LoadBody("blue_burro_bus");
            showroom.SetVisible(true);
            Assert.That(showroom.ShowOfficialVehicle(car), Is.True);
            Assert.That(showroom.IsRemodel, Is.True);
            yield return null;

            var camera = PreviewCamera();
            var body = PreviewBody(camera, carMesh);
            var start = body.transform.rotation;
            showroom.Turn(90f);
            Assert.That(Quaternion.Angle(start, body.transform.rotation), Is.EqualTo(90f).Within(0.1f));
            Assert.That(showroom.ShowOfficialVehicle(car), Is.True);
            Assert.That(PreviewCamera(), Is.SameAs(camera));

            Assert.That(showroom.ShowOfficialVehicle(bus), Is.True);
            Assert.That(showroom.IsRemodel, Is.True);
            yield return null;
            Assert.That(camera == null && body == null, Is.True);
            var replacement = PreviewBody(PreviewCamera(), busMesh);

            Assert.That(showroom.ShowOfficialVehicle(null), Is.False);
            Assert.That(showroom.IsRemodel, Is.False);
            Assert.That(showroom.CanRepaint, Is.False);
            yield return null;
            Assert.That(replacement == null, Is.True);
            Assert.That(Camera.allCameras.Any(c => c.targetTexture == showroom.Texture), Is.False);
            Assert.That(carMesh != null && busMesh != null, Is.True, "Source meshes must survive cleanup");
        }

        [UnityTest]
        public IEnumerator HidingReleasesStorageAndDestroyingReleasesOwnedMaterials()
        {
            CreateShowroom();
            var vehicle = Vehicle("tsunami");
            var target = showroom.Texture;
            Assert.That(showroom.ShowOfficialVehicle(vehicle), Is.True);
            showroom.SetVisible(true);
            yield return null;
            var firstCamera = PreviewCamera();

            showroom.SetVisible(false);
            Assert.That(showroom.IsRemodel, Is.False);
            Assert.That(target.IsCreated(), Is.False);
            yield return null;
            Assert.That(firstCamera == null, Is.True);

            showroom.SetVisible(true);
            Assert.That(showroom.ShowOfficialVehicle(vehicle), Is.True);
            Assert.That(showroom.Texture, Is.SameAs(target));
            Assert.That(showroom.CanRepaint, Is.True);
            yield return null;

            var camera = PreviewCamera();
            var paint = camera.transform.root.GetComponentsInChildren<MeshRenderer>()
                .SelectMany(renderer => renderer.sharedMaterials).First(m => m.name == "tsunami_pearl");
            var colorKey = paint.HasProperty("_BaseColor") ? "_BaseColor" : "_Color";
            var original = paint.GetColor(colorKey);
            showroom.SetPaint(Color.cyan);
            Assert.That(paint.GetColor(colorKey), Is.Not.EqualTo(original));
            showroom.SetPaint(null);
            Assert.That(paint.GetColor(colorKey), Is.EqualTo(original));

            Object.Destroy(host);
            yield return null;
            yield return null;
            Assert.That(camera == null, Is.True);
            Assert.That(paint == null, Is.True);
            Assert.That(target == null, Is.True);
        }
    }
}
