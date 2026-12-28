using NUnit.Framework;
using Vigilante8.Gameplay;

namespace Vigilante8.EditorTests
{
    public sealed class ArenaRouteTests
    {
        private static OriginalQuestCampaign Campaign(string prefix, int pilot = 1) =>
            new OriginalQuestCampaign
            {
                game = "v82",
                sourceCharacterIndex = pilot,
                missions = new[]
                {
                    new OriginalQuestMission
                    {
                        sourceTeamIndex = 1, sourceArenaIndex = -1, sourceMissionIndex = 0,
                        sourceRouteRecordHex = prefix + new string('0', 38)
                    }
                }
            };

        [TestCase("00", "v82_meteor_crater")]
        [TestCase("01", "v82_winter_games")]
        [TestCase("02", "v82_ghastly_bayou")]
        [TestCase("03", "v82_launch_site")]
        [TestCase("04", "v82_steel_mill")]
        [TestCase("05", "v82_nuclear_plant")]
        [TestCase("06", "v82_alaskan_pipeline")]
        [TestCase("07", "v82_pacific_harbor")]
        public void RouteAndFreeSelectionResolveTheSameStableLocation(string prefix, string expected)
        {
            Assert.That(ArenaRoute.TryPreview(Campaign(prefix), 0, out var car, out var id), Is.True);
            Assert.That(car, Is.EqualTo("v82_thunderbolt"));
            Assert.That(id, Is.EqualTo(expected));
            Assert.That(ArenaRoute.Order(id), Is.EqualTo(int.Parse(prefix)));
            Assert.That(ArenaRoute.Region(id), Is.Not.Empty);
            Assert.That(V82PickupLayout.TryGet(id, out _), Is.True);
        }

        [TestCase(-1)]
        [TestCase(5)]
        [TestCase(11)]
        [TestCase(17)]
        [TestCase(18)]
        public void NoPreviewForAnIneligiblePilot(int pilot)
        {
            Assert.That(ArenaRoute.TryPreview(Campaign("01", pilot), 0, out _, out _), Is.False);
        }

        [TestCase("08")]
        [TestCase("ff")]
        [TestCase("b2")]
        [TestCase("0")]
        [TestCase("0-")]
        public void CannotGuessUnknownSlotsOrReadPartialRecords(string value)
        {
            Assert.That(ArenaRoute.TryPreview(Campaign(value), 0, out var car, out var id), Is.False);
            Assert.That(car, Is.Null);
            Assert.That(id, Is.Null);
        }

        [Test]
        public void NoImplicitRouteOrFallbackToTheLastArena()
        {
            Assert.That(ArenaRoute.TryPreview(null, 0, out _, out _), Is.False);
            var campaign = Campaign("02");
            Assert.That(ArenaRoute.TryPreview(campaign, 1, out _, out _), Is.False);
            campaign.missions[0].sourceArenaIndex = 3;
            Assert.That(ArenaRoute.TryPreview(campaign, 0, out _, out _), Is.False);
            campaign.missions[0].sourceArenaIndex = -1;
            campaign.game = "v8";
            Assert.That(ArenaRoute.TryPreview(campaign, 0, out _, out _), Is.False);
            Assert.That(ArenaRoute.Region("v8_secret_base"), Is.Null);
            Assert.That(ArenaRoute.Region(null), Is.Null);
            Assert.That(ArenaRoute.Order("v8_super_dreamland_64"), Is.EqualTo(18));
        }
    }
}
