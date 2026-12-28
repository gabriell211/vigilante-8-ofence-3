using System;

namespace Vigilante8.Gameplay
{
    public enum DamageResponse { Ignore, Wound, Drop, Advance }

    /// <summary>Pure damage decisions, independent of rendering and the Unity physics clock.</summary>
    public static class ArenaDamageRules
    {
        public const uint Protected = 0x8000;
        public const uint DropOnce = 0x40000;

        // VigObject.FUN_32B90 compares strictly. Zero HP alone is not a stage change.
        public static DamageResponse Resolve(int hp, int amount, uint flags, bool canAdvance)
        {
            if (hp < 0 || amount <= 0 || (flags & Protected) != 0) return DamageResponse.Ignore;
            bool drops = (flags & DropOnce) != 0;
            if (!canAdvance && !drops) return DamageResponse.Ignore;
            if (amount <= hp) return DamageResponse.Wound;
            return drops ? DamageResponse.Drop : DamageResponse.Advance;
        }

        // Gameplay adaptation for practice cars using SI units. Remove low-speed
        // contact energy before scaling to the structure's HP.
        public static int Impact(float normalSpeed, float verticalNormal, float mass)
        {
            if (!(normalSpeed > 5f) || !(mass > 0f) || !(Math.Abs(verticalNormal) <= .84f) ||
                float.IsInfinity(normalSpeed) || float.IsInfinity(mass)) return 0;
            double energy = .5 * mass * ((double)normalSpeed * normalSpeed - 25);
            return (int)Math.Min(450, Math.Max(1, energy / 2800));
        }

        public static int Splash(float damage, float gap, float radius)
        {
            if (!(gap >= 0f && gap < radius && damage > 0f) ||
                float.IsInfinity(radius) || float.IsInfinity(damage)) return 0;
            return (int)Math.Min(int.MaxValue, Math.Ceiling(damage * (1.0 - (double)gap / radius)));
        }
    }
}
