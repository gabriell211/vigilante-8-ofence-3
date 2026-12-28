using System;
using System.Collections.Generic;

namespace Vigilante8.Gameplay
{
    /// <summary>
    /// Garage comparison scores, in points. They do not set VehicleDrive physics.
    /// Each row doubles the four DAT_2C bytes of the corresponding V82 VehicleData
    /// entry. The archive and mapping are checked by test_garage_vehicle_stats.py.
    /// </summary>
    public readonly struct GarageVehicleStats
    {
        public const int MaxRating = 400;
        public int Acceleration { get; }
        public int TopSpeed { get; }
        public int Armor { get; }
        public int TargetAvoidance { get; }

        private GarageVehicleStats(int acceleration, int topSpeed, int armor, int targetAvoidance)
        {
            Acceleration = acceleration;
            TopSpeed = topSpeed;
            Armor = armor;
            TargetAvoidance = targetAvoidance;
        }

        private static readonly Dictionary<string, GarageVehicleStats> Ratings =
            new Dictionary<string, GarageVehicleStats>(StringComparer.Ordinal)
            {
                ["v82_blue_burro_bus"] = new GarageVehicleStats(128, 92, 352, 112),
                ["v82_chrono_stinger"] = new GarageVehicleStats(374, 330, 98, 224),
                ["v82_dakota_stunt_cycle"] = new GarageVehicleStats(336, 204, 50, 348),
                ["v82_el_guerrero"] = new GarageVehicleStats(336, 260, 206, 136),
                ["v82_excelsior_stretch"] = new GarageVehicleStats(270, 260, 280, 74),
                ["v82_goliath_halftrack"] = new GarageVehicleStats(322, 120, 328, 50),
                ["v82_grubb_dual_loader"] = new GarageVehicleStats(180, 50, 376, 78),
                ["v82_livingston_truck"] = new GarageVehicleStats(50, 148, 400, 62),
                ["v82_marathon"] = new GarageVehicleStats(218, 120, 74, 400),
                ["v82_moon_trekker"] = new GarageVehicleStats(322, 64, 134, 308),
                ["v82_palomino_xiii"] = new GarageVehicleStats(362, 316, 232, 72),
                ["v82_samson_tow_truck"] = new GarageVehicleStats(310, 204, 256, 110),
                ["v82_thunderbolt"] = new GarageVehicleStats(400, 344, 182, 104),
                ["v82_tsunami"] = new GarageVehicleStats(400, 400, 62, 228),
                ["v82_vertigo"] = new GarageVehicleStats(388, 372, 110, 186),
                ["v82_wapiti_4wd"] = new GarageVehicleStats(374, 232, 158, 190),
                ["v82_wonderwagon"] = new GarageVehicleStats(348, 176, 86, 310),
                ["v82_xanadu_rv"] = new GarageVehicleStats(114, 176, 304, 142),
            };

        /// <summary>Returns false for unsupported IDs, including first-game vehicles.</summary>
        public static bool TryGet(string vehicleId, out GarageVehicleStats stats)
        {
            stats = default;
            return !string.IsNullOrWhiteSpace(vehicleId) && Ratings.TryGetValue(vehicleId, out stats);
        }
    }
}
