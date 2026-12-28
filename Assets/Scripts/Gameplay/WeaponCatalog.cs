using System;
using System.Collections.Generic;

namespace Vigilante8.Gameplay
{
    // Stable pickup identifiers. The built-in machine gun uses no inventory slot.
    public enum WeaponKind
    {
        None = 0,
        Rocket = 1,
        Missile = 2,
        Cannon = 3,
        Mortar = 4,
        Mine = 5,
        Flame = 6,
        Special = 7
    }

    public static class WeaponCatalog
    {
        private readonly struct Definition
        {
            public readonly string Label;
            public readonly int Charges;
            public readonly int PlayerTicks;
            public readonly int RivalTicks;

            public Definition(string label, int charges, int playerTicks, int rivalTicks = 0)
            {
                Label = label;
                Charges = charges;
                PlayerTicks = playerTicks;
                RivalTicks = rivalTicks > 0 ? rivalTicks : playerTicks;
            }
        }

        // Charge counts and successful activation delays from the archived UpdateW handlers.
        // Conversion to wall-clock time is provisional. Some AI bursts use an extra pause.
        internal const float TicksPerSecond = 60f;
        private static readonly Dictionary<string, Definition> Specials =
            new Dictionary<string, Definition>(StringComparer.Ordinal)
            {
                ["v82_blue_burro_bus"] = new Definition("Cortina ácida", 40, 10),
                ["v82_chrono_stinger"] = new Definition("Geada súbita", 1, 720),
                ["v82_dakota_stunt_cycle"] = new Definition("Trinca celeste", 3, 390, 780),
                ["v82_el_guerrero"] = new Definition("Isca magnética", 3, 540, 780),
                ["v82_excelsior_stretch"] = new Definition("Arco em cadeia", 2, 360, 540),
                ["v82_goliath_halftrack"] = new Definition("Aríete abissal", 3, 480, 900),
                ["v82_grubb_dual_loader"] = new Definition("Garra de ferro", 6, 480, 900),
                ["v82_livingston_truck"] = new Definition("Rugido diesel", 6, 300),
                ["v82_marathon"] = new Definition("Pulso de neon", 3, 360, 540),
                ["v82_moon_trekker"] = new Definition("Giro lunar", 6, 600, 900),
                ["v82_palomino_xiii"] = new Definition("Lança solar", 3, 360),
                ["v82_samson_tow_truck"] = new Definition("Guincho voraz", 6, 480, 780),
                ["v82_thunderbolt"] = new Definition("Martelo azul", 6, 60),
                ["v82_tsunami"] = new Definition("Corte rasante", 3, 240),
                ["v82_vertigo"] = new Definition("Raio zenital", 6, 600, 900),
                ["v82_wapiti_4wd"] = new Definition("Vórtice errante", 3, 600, 900),
                ["v82_wonderwagon"] = new Definition("Rajada de aço", 50, 12),
                ["v82_xanadu_rv"] = new Definition("Cerco orbital", 3, 840, 1200)
            };

        public static bool Supports(string vehicleId) =>
            vehicleId != null && Specials.ContainsKey(vehicleId);

        public static string Label(string vehicleId, WeaponKind kind) =>
            Lookup(vehicleId, kind).Label ?? string.Empty;

        /// <summary>Number of charges in a fresh pickup. Duplicate pickups can exceed this.</summary>
        public static int Capacity(string vehicleId, WeaponKind kind) => Lookup(vehicleId, kind).Charges;

        public static float Cooldown(string vehicleId, WeaponKind kind, bool human = true)
        {
            var value = Lookup(vehicleId, kind);
            return (human ? value.PlayerTicks : value.RivalTicks) / TicksPerSecond;
        }

        private static Definition Lookup(string vehicleId, WeaponKind kind)
        {
            if (vehicleId == null || !Specials.TryGetValue(vehicleId, out var special))
                return default;

            return kind switch
            {
                WeaponKind.Rocket => new Definition("Foguete", 10, 30),
                WeaponKind.Missile => new Definition("Míssil guiado", 12, 90),
                WeaponKind.Cannon => new Definition("Canhão", 12, 60),
                WeaponKind.Mortar => new Definition("Morteiro", 10, 120),
                WeaponKind.Mine => new Definition("Mina", 6, 60),
                WeaponKind.Flame => new Definition("Lança-chamas", 20, 8, 24),
                WeaponKind.Special => special,
                _ => default
            };
        }
    }
}
