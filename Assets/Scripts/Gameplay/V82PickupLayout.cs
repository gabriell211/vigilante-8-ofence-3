using System;
using System.Collections.Generic;
using UnityEngine;

namespace Vigilante8.Gameplay
{
    /// <summary>One eligible location, or one non-replenishing item. No scene dependency.</summary>
    public readonly struct V82PickupPoint
    {
        // The preserved Geo meshes use a 65536 / 10000 world-unit grid.
        // The separate DEBUG scene used a different translation scale.
        public const float NativeTerrainDivisor = 10000f;
        private const float DegreesPerStep = 360f / 4096f;
        private readonly int x, y, z;
        private readonly short pitch, yaw, roll;

        public int GroupId { get; }
        public bool IsGroupHead { get; }
        public bool InitiallyBlocked { get; }
        public bool IsFixed { get; }
        public int PickupMask { get; }
        public int WeaponMask { get; }

        internal V82PickupPoint(int groupId, int x, int y, int z, int pickups, int weapons,
            short pitch = 0, short yaw = 0, short roll = 0, bool alternative = false,
            bool blocked = false, bool fixedItem = false)
        {
            GroupId = groupId;
            this.x = x;
            this.y = y;
            this.z = z;
            this.pitch = pitch;
            this.yaw = yaw;
            this.roll = roll;
            PickupMask = pickups;
            WeaponMask = weapons;
            InitiallyBlocked = blocked;
            IsGroupHead = !alternative && !fixedItem;
            IsFixed = fixedItem;
        }

        /// <summary>Pickup IDs 0, 2–4, 6–9 and 10–15. The surprise model (5) hides an item.</summary>
        public bool AllowsPickup(int pickupId) =>
            pickupId >= 0 && pickupId <= 15 && (PickupMask & (1 << pickupId)) != 0;

        /// <summary>1 rockets, 2 missiles, 3 cannon, 4 mortar, 5 mines, 6 flames, 7 special.</summary>
        public bool AllowsWeapon(int tag) =>
            tag >= 1 && tag <= 7 && (WeaponMask & (1 << tag)) != 0;

        public bool IsSpecialOnly => WeaponMask == (1 << 7);
        public bool CanBeSurprise => !IsFixed && AllowsWeapon(7) && (WeaponMask & 0x7e) != 0;

        // The source checks draw index > 7. Rockets have index 7 even when
        // this location supports both regular and special weapons.
        public bool IsSurprise(int weaponTag) =>
            CanBeSurprise && weaponTag > 1 && AllowsWeapon(weaponTag);

        public Vector3 LocalPosition => LocalPositionAtScale(NativeTerrainDivisor);
        public Vector3 LocalPositionAtScale(float divisor)
        {
            if (!(divisor > 0f) || float.IsInfinity(divisor))
                throw new ArgumentOutOfRangeException(nameof(divisor));
            return new Vector3(x / divisor, y / divisor, z / divisor);
        }

        // Initial orientation only. A visual can rotate independently of its trigger.
        public Quaternion LocalRotation => Quaternion.Euler(
            -pitch * DegreesPerStep, yaw * DegreesPerStep, -roll * DegreesPerStep);

        /// <summary>
        /// Project onto the supplied terrain only. Returns a world-space surface hit,
        /// without hover offset. A missing collider or hole yields false.
        /// </summary>
        public bool TryProject(Collider terrain, out Vector3 position) =>
            TryProject(terrain, NativeTerrainDivisor, out position);

        public bool TryProject(Collider terrain, float divisor, out Vector3 position)
        {
            position = default;
            if (GroupId <= 0 || terrain == null || !terrain.enabled || terrain.isTrigger ||
                !terrain.gameObject.activeInHierarchy || !(divisor > 0f) || float.IsInfinity(divisor))
                return false;

            var frame = terrain.transform;
            Vector3 anchor = frame.TransformPoint(LocalPositionAtScale(divisor));
            Vector3 up = frame.up;
            Bounds bounds = terrain.bounds;
            float reach = bounds.extents.magnitude + 1f;
            Vector3 start = anchor + up * (Vector3.Dot(bounds.center - anchor, up) + reach);
            if (!terrain.Raycast(new Ray(start, -up), out RaycastHit hit, 2f * reach))
                return false;

            position = hit.point;
            return true;
        }
    }

    /// <summary>
    /// Source distribution rules. A group can have several alternative coordinates
    /// but only one active item. Quotas are per category, not per weapon.
    /// </summary>
    public sealed partial class V82PickupLayout
    {
        // Weapon and powerup collection releases the group after this delay.
        // Wheel collection releases it immediately. A refill pass may choose another group.
        public const int CooldownTicks = 600;
        public int RefillIntervalTicks { get; }
        public int WeaponLimit { get; }
        public int PowerupLimit { get; }
        public int WheelLimit { get; }
        public bool HasStandaloneTerrain { get; }
        public bool HasEmbeddedTerrain { get; }
        public bool HasArchivedTerrain => HasStandaloneTerrain || HasEmbeddedTerrain;
        public IReadOnlyList<V82PickupPoint> Points { get; }
        public IReadOnlyList<V82PickupPoint> FixedPoints { get; }

        private V82PickupLayout(int weapons, int powerups, int wheels, int interval,
            bool standalone, bool embedded, V82PickupPoint[] points, V82PickupPoint[] fixedPoints)
        {
            WeaponLimit = weapons;
            PowerupLimit = powerups;
            WheelLimit = wheels;
            RefillIntervalTicks = interval;
            HasStandaloneTerrain = standalone;
            HasEmbeddedTerrain = embedded;
            Points = Array.AsReadOnly(points);
            FixedPoints = Array.AsReadOnly(fixedPoints);
        }

        public static bool TryGet(string stageId, out V82PickupLayout layout)
        {
            layout = null;
            return !string.IsNullOrEmpty(stageId) && Stages.TryGetValue(stageId, out layout);
        }

        /// <summary>Find the authored locked group, never an alternative or fixed item.</summary>
        public bool TryGetLockedHead(int objectId, out V82PickupPoint point)
        {
            for (int i = 0; i < Points.Count; i++)
            {
                var candidate = Points[i];
                if (candidate.GroupId == objectId && candidate.IsGroupHead && candidate.InitiallyBlocked)
                {
                    point = candidate;
                    return true;
                }
            }
            point = default;
            return false;
        }

        /// <summary>Only the head of group 256 is tried before normal replenishment.</summary>
        public bool TryGetOpeningWeapon(out V82PickupPoint point)
        {
            for (int i = 0; i < Points.Count; i++)
            {
                var candidate = Points[i];
                if (candidate.GroupId == 256 && candidate.IsGroupHead &&
                    candidate.WeaponMask != 0 && !candidate.InitiallyBlocked)
                {
                    point = candidate;
                    return true;
                }
            }
            point = default;
            return false;
        }
    }
}
