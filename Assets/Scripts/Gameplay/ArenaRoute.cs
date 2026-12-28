using System;

namespace Vigilante8.Gameplay
{
    /// <summary>Native location slots shared by free selection and the Quest preview.</summary>
    public static class ArenaRoute
    {
        // build_loading_cards.py, not the DEBUG scene dropdown or the alphabetical catalog.
        private static readonly string[] Locations =
        {
            "v82_meteor_crater", "v82_winter_games", "v82_ghastly_bayou", "v82_launch_site",
            "v82_steel_mill", "v82_nuclear_plant", "v82_alaskan_pipeline", "v82_pacific_harbor",
            "v8_secret_base", "v8_sand_factory", "v8_oil_fields", "v8_aircraft_graveyard",
            "v8_ghost_town", "v8_hoover_dam", "v8_valley_farms", "v8_casino_city",
            "v8_canyonlands", "v8_ski_resort", "v8_super_dreamland_64"
        };

        private static readonly string[] Regions =
        {
            "Arizona", "Utah", "Louisiana", "Flórida",
            "Pensilvânia", "Minnesota", "Alasca", "Califórnia"
        };

        // Native character slots, in audit_quest_sources.py order. A car without a
        // campaign remains eligible for Arcade and free practice.
        private static readonly string[] CampaignVehicles =
        {
            "v82_wonderwagon", "v82_thunderbolt", "v82_dakota_stunt_cycle",
            "v82_samson_tow_truck", "v82_livingston_truck", null,
            "v82_palomino_xiii", "v82_el_guerrero", "v82_blue_burro_bus",
            "v82_excelsior_stretch", "v82_tsunami", null,
            "v82_moon_trekker", "v82_grubb_dual_loader", "v82_chrono_stinger",
            "v82_vertigo", "v82_goliath_halftrack", null
        };

        public static int Order(string id)
        {
            int slot = Array.IndexOf(Locations, id);
            return slot < 0 ? int.MaxValue : slot;
        }

        public static string Region(string id)
        {
            int slot = Order(id);
            return slot < Regions.Length ? Regions[slot] : null;
        }

        // QuestData.cs stores the arena in byte zero of the 20-byte team route record.
        // sourceMissionIndex is progress along that route. It is never an arena number.
        public static bool TryPreview(OriginalQuestCampaign campaign, int step,
            out string vehicleId, out string arenaId)
        {
            vehicleId = arenaId = null;
            if (campaign == null || campaign.game != "v82" || campaign.missions == null ||
                step < 0 || step >= campaign.missions.Length || campaign.sourceCharacterIndex < 0 ||
                campaign.sourceCharacterIndex >= CampaignVehicles.Length) return false;
            string car = CampaignVehicles[campaign.sourceCharacterIndex];
            var mission = campaign.missions[step];
            if (car == null || mission == null || mission.sourceMissionIndex != step ||
                mission.sourceTeamIndex < 0 || mission.sourceTeamIndex > 2 ||
                mission.sourceRouteRecordHex?.Length != 40) return false;
            var route = mission.sourceRouteRecordHex;
            foreach (char c in route)
                if (!(c >= '0' && c <= '9' || c >= 'a' && c <= 'f')) return false;
            if (route[0] != '0' || route[1] < '0' || route[1] > '7') return false;
            int slot = route[1] - '0';
            if (mission.sourceArenaIndex != -1 && mission.sourceArenaIndex != slot) return false;
            vehicleId = car;
            arenaId = Locations[slot];
            return true;
        }
    }
}
