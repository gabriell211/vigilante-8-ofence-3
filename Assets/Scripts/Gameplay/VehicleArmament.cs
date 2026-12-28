using UnityEngine;

namespace Vigilante8.Gameplay
{
    /// <summary>One inventory per participant. The permanent gun never consumes a slot.</summary>
    [DisallowMultipleComponent, RequireComponent(typeof(VehicleDrive))]
    public sealed class VehicleArmament : MonoBehaviour
    {
        public WeaponArena Arena { get; private set; }
        public WeaponInventory Inventory { get; private set; }
        public string VehicleId { get; private set; }
        public bool IsPlayer { get; private set; }
        public VehicleDrive Drive { get; private set; }
        public string Notice { get; private set; }
        public float NoticeUntil { get; private set; }
        private readonly float[] readyAt = new float[8];
        private int heat = 1280;
        private float nextBullet;
        private float nextDecision;

        internal void Bind(WeaponArena arena, string id, bool human)
        {
            Drive = GetComponent<VehicleDrive>();
            Arena = arena;
            VehicleId = id;
            IsPlayer = human;
            Inventory = new WeaponInventory(id);
            Drive.Armament = this;
            Drive.Destroyed += Eject;
        }

        private bool Usable => isActiveAndEnabled && Arena != null && Arena.Running &&
            Drive != null && Drive.IsAlive && Time.timeScale > 0f;

        internal bool Collect(WeaponKind kind, int amount)
        {
            if (!Usable || !Inventory.Collect(kind, amount, out var dropped)) return false;
            if (dropped.Kind != WeaponKind.None && dropped.Kind != WeaponKind.Special)
                Arena.Drop(this, dropped, -transform.forward);
            Flash("+  " + WeaponCatalog.Label(VehicleId, kind));
            return true;
        }

        public void Cycle(int direction)
        {
            if (Usable && Inventory.Cycle(direction))
                Flash(WeaponCatalog.Label(VehicleId, Inventory.Selected.Kind));
        }

        private void Flash(string message)
        {
            Notice = message;
            NoticeUntil = Time.time + 1.35f;
        }

        public bool FireSelected()
        {
            if (!Usable) return false;
            var selected = Inventory.Selected;
            if (selected.Kind == WeaponKind.None || selected.Ammo < 1 ||
                Time.time < readyAt[(int)selected.Kind]) return false;
            if (!WeaponEffects.TryFire(Drive, VehicleId, selected.Kind, Arena.transform))
            {
                if (IsPlayer) Flash("Sem alvo ao alcance ou disparo bloqueado");
                return false;
            }
            readyAt[(int)selected.Kind] = Time.time + WeaponCatalog.Cooldown(VehicleId, selected.Kind, IsPlayer);
            return Inventory.Spend();
        }

        // Legacy heat units, with one source tick approximated at 1/60 s.
        internal void Primary(bool held)
        {
            if (!Usable) return;
            if (!held)
            {
                heat = Mathf.Max(1280, heat - Mathf.RoundToInt(Time.fixedDeltaTime * 60f * 64f));
                return;
            }
            if (Time.time < nextBullet || !WeaponEffects.TryFirePrimary(Drive, Arena.transform)) return;
            nextBullet = Time.time + (1 + (heat >> 8)) / 60f;
            heat = Mathf.Min(8192, heat + 32);
        }

        internal void BotFire(float distance, bool clear, bool behind)
        {
            if (!Usable || IsPlayer || Inventory.Count == 0 || Time.time < nextDecision) return;
            nextDecision = Time.time + .35f;
            for (int i = 0; i < Inventory.Count; i++)
            {
                var kind = Inventory.Selected.Kind;
                bool use = kind switch
                {
                    WeaponKind.Mine => behind && distance < 23f,
                    WeaponKind.Flame => clear && distance < 13f,
                    WeaponKind.Mortar => distance > 16f && distance < 65f,
                    WeaponKind.Special when VehicleId == "v82_blue_burro_bus" => behind && distance < 28f,
                    _ => clear && distance < 60f
                };
                if (use && FireSelected()) return;
                Inventory.Cycle(1);
            }
        }

        private void Eject(VehicleDrive vehicle)
        {
            if (Arena == null || Inventory == null) return;
            for (int i = 0; i < Inventory.Count; i++)
            {
                var stack = Inventory.GetSlot(i);
                if (stack.Kind != WeaponKind.Special)
                    Arena.Drop(this, stack, Quaternion.Euler(0f, i * 120f, 0f) * -transform.forward);
            }
            Inventory.Clear();
        }

        private void OnDestroy()
        {
            if (Drive == null) return;
            Drive.Destroyed -= Eject;
            if (Drive.Armament == this) Drive.Armament = null;
        }
    }
}
