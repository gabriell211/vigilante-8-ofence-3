using NUnit.Framework;
using Vigilante8.Content;
using Vigilante8.Gameplay;

namespace Vigilante8.EditorTests
{
    public sealed class GarageVehicleStatsTests
    {
        [Test]
        public void OnlyTheEighteenSequelVehiclesHaveGarageScores()
        {
            int count = 0;
            foreach (var vehicle in CatalogRepository.Load().vehicles)
            {
                bool available = GarageVehicleStats.TryGet(vehicle.id, out var scores);
                Assert.That(available, Is.EqualTo(vehicle.game == "v82"), vehicle.id);
                if (!available) continue;

                count++;
                Assert.That(scores.Acceleration, Is.InRange(1, GarageVehicleStats.MaxRating), vehicle.id);
                Assert.That(scores.TopSpeed, Is.InRange(1, GarageVehicleStats.MaxRating), vehicle.id);
                Assert.That(scores.Armor, Is.InRange(1, GarageVehicleStats.MaxRating), vehicle.id);
                Assert.That(scores.TargetAvoidance, Is.InRange(1, GarageVehicleStats.MaxRating), vehicle.id);
            }
            Assert.That(count, Is.EqualTo(18));
        }

        [TestCase("v82_thunderbolt", 400, 344, 182, 104)]
        [TestCase("v82_wapiti_4wd", 374, 232, 158, 190)]
        [TestCase("v82_livingston_truck", 50, 148, 400, 62)]
        [TestCase("v82_marathon", 218, 120, 74, 400)]
        public void UsesMenuOrderAndScale(string id, int acceleration, int speed, int armor, int avoidance)
        {
            Assert.That(GarageVehicleStats.MaxRating, Is.EqualTo(400));
            Assert.That(GarageVehicleStats.TryGet(id, out var scores), Is.True);
            Assert.That(scores.Acceleration, Is.EqualTo(acceleration));
            Assert.That(scores.TopSpeed, Is.EqualTo(speed));
            Assert.That(scores.Armor, Is.EqualTo(armor));
            Assert.That(scores.TargetAvoidance, Is.EqualTo(avoidance));
        }

        [TestCase(null)]
        [TestCase("")]
        [TestCase(" ")]
        [TestCase("V82_THUNDERBOLT")]
        [TestCase("v82_thunderbolt ")]
        [TestCase("v82_missing")]
        [TestCase("v8_thunderbolt")]
        public void UnknownIdClearsThePreviousSelection(string badId)
        {
            Assert.That(GarageVehicleStats.TryGet("v82_tsunami", out var scores), Is.True);
            Assert.That(GarageVehicleStats.TryGet(badId, out scores), Is.False);
            Assert.That(scores, Is.EqualTo(default(GarageVehicleStats)));
        }
    }
}
