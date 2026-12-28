using System;

namespace Vigilante8.Gameplay
{
    /// <summary>A value snapshot. The default value represents an empty slot.</summary>
    public readonly struct WeaponStack
    {
        public WeaponKind Kind { get; }
        public int Ammo { get; }

        public WeaponStack(WeaponKind kind, int ammo)
        {
            Kind = kind;
            Ammo = ammo;
        }
    }

    public sealed class WeaponInventory
    {
        public const int SlotCount = 3;
        public const int MaxAmmo = 99;

        private readonly string vehicleId;
        private readonly WeaponStack[] slots = new WeaponStack[SlotCount];

        public WeaponInventory(string vehicleId)
        {
            this.vehicleId = vehicleId;
        }

        public int Count { get; private set; }
        public int SelectedIndex { get; private set; } = -1;
        public WeaponStack Selected => GetSlot(SelectedIndex);

        public WeaponStack GetSlot(int index) =>
            index >= 0 && index < Count ? slots[index] : default;

        /// <summary>
        /// Zero ammo requests a fresh pickup. On false the pickup stays in the arena.
        /// A replacement returns the exact unspent stack to the caller.
        /// </summary>
        public bool Collect(WeaponKind kind, int ammo, out WeaponStack dropped)
        {
            dropped = default;
            int charges = WeaponCatalog.Capacity(vehicleId, kind);
            if (charges == 0 || ammo < 0) return false;
            int incoming = ammo == 0 ? charges : Math.Min(ammo, MaxAmmo);

            for (int i = 0; i < Count; i++)
            {
                if (slots[i].Kind != kind) continue;
                int current = slots[i].Ammo;
                if (current == MaxAmmo) return false;
                slots[i] = new WeaponStack(kind, Math.Min(MaxAmmo, current + incoming));
                return true;
            }

            var pickup = new WeaponStack(kind, incoming);
            if (Count < SlotCount)
            {
                slots[Count++] = pickup;
                if (Count == 1) SelectedIndex = 0;
            }
            else
            {
                dropped = Selected;
                slots[SelectedIndex] = pickup;
            }
            return true;
        }

        public bool Cycle(int direction)
        {
            if (Count < 2 || direction == 0) return false;
            SelectedIndex = (SelectedIndex + Count + Math.Sign(direction)) % Count;
            return true;
        }

        public bool Spend()
        {
            if (Count == 0) return false;
            var current = Selected;
            if (current.Ammo > 1)
            {
                slots[SelectedIndex] = new WeaponStack(current.Kind, current.Ammo - 1);
                return true;
            }

            // Keep occupied slots contiguous. The successor slides into the current position.
            for (int i = SelectedIndex; i + 1 < Count; i++)
                slots[i] = slots[i + 1];
            slots[--Count] = default;
            if (SelectedIndex == Count) SelectedIndex--;
            return true;
        }

        public void Clear()
        {
            Array.Clear(slots, 0, slots.Length);
            Count = 0;
            SelectedIndex = -1;
        }
    }
}
