using UnityEngine;

namespace Vigilante8.Gameplay
{
    /// <summary>One activation. Inventory and cadence belong to the caller.</summary>
    public static class WeaponEffects
    {
        internal enum Pattern
        {
            Invalid, Primary, Rocket, Missile, Cannon, Mortar, Mine, Flame,
            Burst, Slug, Salvo, Tow, Pressure, Airstrike, Lance, Magnet, Exhaust,
            Chain, Slash, Pulse, Spin, Throw, Freeze, Column, Rush, Vortex
        }

        private static Pattern Resolve(WeaponKind kind, string id) => kind switch
        {
            WeaponKind.Rocket => Pattern.Rocket,
            WeaponKind.Missile => Pattern.Missile,
            WeaponKind.Cannon => Pattern.Cannon,
            WeaponKind.Mortar => Pattern.Mortar,
            WeaponKind.Mine => Pattern.Mine,
            WeaponKind.Flame => Pattern.Flame,
            WeaponKind.Special => id switch
            {
                "v82_wonderwagon" => Pattern.Burst,
                "v82_thunderbolt" => Pattern.Slug,
                "v82_dakota_stunt_cycle" => Pattern.Salvo,
                "v82_samson_tow_truck" => Pattern.Tow,
                "v82_livingston_truck" => Pattern.Pressure,
                "v82_xanadu_rv" => Pattern.Airstrike,
                "v82_palomino_xiii" => Pattern.Lance,
                "v82_el_guerrero" => Pattern.Magnet,
                "v82_blue_burro_bus" => Pattern.Exhaust,
                "v82_excelsior_stretch" => Pattern.Chain,
                "v82_tsunami" => Pattern.Slash,
                "v82_marathon" => Pattern.Pulse,
                "v82_moon_trekker" => Pattern.Spin,
                "v82_grubb_dual_loader" => Pattern.Throw,
                "v82_chrono_stinger" => Pattern.Freeze,
                "v82_vertigo" => Pattern.Column,
                "v82_goliath_halftrack" => Pattern.Rush,
                "v82_wapiti_4wd" => Pattern.Vortex,
                _ => Pattern.Invalid
            },
            _ => Pattern.Invalid
        };

        public static bool TryFire(VehicleDrive owner, string vehicleId, WeaponKind kind, Transform battleRoot)
            => WeaponCatalog.Supports(vehicleId) && Activate(owner, battleRoot, Resolve(kind, vehicleId));

        public static bool TryFirePrimary(VehicleDrive owner, Transform battleRoot)
            => Activate(owner, battleRoot, Pattern.Primary);

        private static bool Activate(VehicleDrive owner, Transform battleRoot, Pattern pattern)
        {
            if (!Application.isPlaying || Time.timeScale <= 0f || battleRoot == null ||
                owner == null || !owner.isActiveAndEnabled || !owner.IsAlive ||
                owner.transform == battleRoot || !owner.transform.IsChildOf(battleRoot)) return false;

            if (pattern == Pattern.Invalid) return false;
            if (!battleRoot.TryGetComponent<WeaponEffectsSession>(out var session))
                session = battleRoot.gameObject.AddComponent<WeaponEffectsSession>();
            return session.isActiveAndEnabled && session.Fire(owner, pattern);
        }
    }
}
