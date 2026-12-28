using UnityEngine;

namespace Vigilante8.Gameplay
{
    [DisallowMultipleComponent]
    public sealed class WeaponPickup : MonoBehaviour
    {
        private WeaponArena arena;
        private Transform visual;
        private VehicleArmament lastOwner;
        private bool claimed;
        private float phase;
        private float expires, reclaimAt;
        public int Group { get; private set; }
        public WeaponKind Kind { get; private set; }
        public bool Surprise { get; private set; }
        public int Rounds { get; private set; }
        public bool IsDrop => Rounds > 0;
        public bool Renewable { get; private set; }

        internal void Initialize(WeaponArena source, int group, WeaponKind kind, int ammo,
            bool surprise, bool renewable, VehicleArmament owner, Transform model)
        {
            arena = source;
            Group = group;
            Kind = kind;
            Surprise = surprise;
            Rounds = ammo;
            Renewable = renewable;
            lastOwner = owner;
            visual = model;
            phase = transform.position.x * .123f;
            if (IsDrop)
            {
                expires = Time.time + V82PickupLayout.CooldownTicks / WeaponCatalog.TicksPerSecond;
                reclaimAt = Time.time + 1.25f;
            }
            var trigger = gameObject.AddComponent<SphereCollider>();
            trigger.radius = 1.24f;
            trigger.isTrigger = true;
        }

        private void Update()
        {
            if (arena == null || !arena.Running || claimed) return;
            if (IsDrop && Time.time >= expires)
            {
                claimed = true;
                arena.Remove(this);
                return;
            }
            visual.localRotation = Quaternion.Euler(0f, Time.time * 68f, 0f);
            visual.localPosition = Vector3.up * (.12f * Mathf.Sin(Time.time * 3f + phase));
        }

        private void OnTriggerEnter(Collider other)
        {
            if (other.isTrigger || other.attachedRigidbody == null ||
                !other.attachedRigidbody.TryGetComponent<VehicleArmament>(out var car)) return;
            TryCollect(car);
        }

        public bool TryCollect(VehicleArmament car)
        {
            if (claimed || !isActiveAndEnabled || arena == null || car == null ||
                car.Arena != arena || (car == lastOwner && Time.time < reclaimAt)) return false;
            // The source grants AI vehicles their own special when they open a mystery box.
            var item = Surprise && !car.IsPlayer ? WeaponKind.Special : Kind;
            claimed = true;
            if (!car.Collect(item, Rounds))
            {
                claimed = false;
                return false;
            }
            arena.Remove(this);
            return true;
        }
    }
}
