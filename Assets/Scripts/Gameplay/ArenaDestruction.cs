using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Vigilante8.Gameplay
{
    /// <summary>One damage dispatcher per running arena. No state survives a match.</summary>
    [DisallowMultipleComponent]
    public sealed partial class ArenaDestruction : MonoBehaviour
    {
        private readonly List<ArenaBreakable> items = new();
        private readonly HashSet<ArenaBreakable> affected = new();
        private readonly List<(ArenaBreakable item, int damage, Vector3 point)> pending = new();
        private readonly System.Random supply = new();
        private Collider[] overlap = new Collider[32];
        private RaycastHit[] blockers = new RaycastHit[16];
        private PhysicsScene physicsScene;
        private WeaponEffectsVisuals fx;
        private WeaponArena arena;

        private void Awake()
        {
            physicsScene = gameObject.scene.GetPhysicsScene();
            fx = new WeaponEffectsVisuals(transform);
        }

        internal void Register(ArenaBreakable item)
        {
            if (item != null && item.transform.IsChildOf(transform) && !items.Contains(item)) items.Add(item);
        }

        internal void DropAt(Vector3 position)
        {
            if (arena == null) arena = GetComponent<WeaponArena>();
            if (arena != null) arena.SceneryDrop(position);
        }

        internal void OnDamaged(ArenaBreakable item, int amount, Vector3 hitPosition, bool destroyed)
        {
            if (item == null || amount <= 0 || !item.transform.IsChildOf(transform)) return;
            if (item.StageAdvanced)
            {
                if (destroyed && item.SourceKind == 0 && items.Contains(item))
                    ResolveReward(item);
                Burst(hitPosition, new Color(1.35f, .62f, .23f), destroyed ? 2.4f : 1.4f);
                ThrowChips(hitPosition, item, destroyed ? 13 : 6);
            }
            else if (amount >= 2)
            {
                fx.Beam(hitPosition, hitPosition + Vector3.up * .34f, new Color(1.5f, .8f, .24f), .11f, .08f);
            }
            StageDamage(item, amount, hitPosition, destroyed, item.StageAdvanced);
        }

        private void ResolveReward(ArenaBreakable item)
        {
            if (arena == null && !TryGetComponent(out arena)) return;
            if (!arena.Running) return;
            if (arena.RevealGroup(item.ObjectId, out int pickup, out var at))
            {
                switch (pickup)
                {
                    case 0: RepairAt(at); break;
                    case 7: AirWheelsAt(at); break;
                    case 8: SeaWheelsAt(at); break;
                }
            }
            else if (item.MaxHealth > 120 && supply.Next(4) == 0)
                DropAt(item.transform.position);
        }

        private void Burst(Vector3 point, Color color, float size)
        {
            fx.Flash(point, color);
            fx.Ring(point, size, color, .26f, Mathf.Clamp(size * .09f, .09f, .68f));
        }

        // Evaluate visibility on the intact scene first. Breaking a wall must not let
        // the same explosion pass through it and damage something behind it.
        private bool Occluded(Vector3 origin, Vector3 to, ArenaBreakable target)
        {
            var ray = to - origin;
            float reach = ray.magnitude - .04f;
            if (reach <= 0) return false;
            int count;
            while ((count = physicsScene.Raycast(origin, ray.normalized, blockers, reach,
                Physics.AllLayers, QueryTriggerInteraction.Ignore)) == blockers.Length)
                System.Array.Resize(ref blockers, blockers.Length * 2);
            for (int i = 0; i < count; i++)
            {
                var wall = blockers[i].collider;
                if (wall.transform.IsChildOf(transform) && wall.attachedRigidbody == null &&
                    wall.GetComponentInParent<ArenaBreakable>() != target) return true;
            }
            return false;
        }

        /// <summary>World damage only. WeaponEffectsSession already resolves occupants.</summary>
        public void DamageArea(Vector3 point, float radius, float damage, ArenaBreakable direct = null)
        {
            if (!(radius > 0) || !(damage > 0) || float.IsInfinity(radius) || float.IsInfinity(damage) ||
                !isActiveAndEnabled || !physicsScene.IsValid()) return;
            affected.Clear();
            pending.Clear();
            if (direct != null && direct.IsDestructible && direct.transform.IsChildOf(transform))
            {
                affected.Add(direct);
                pending.Add((direct, ArenaDamageRules.Splash(damage, 0, radius), point));
            }
            int count;
            while ((count = physicsScene.OverlapSphere(point, radius, overlap, Physics.AllLayers,
                QueryTriggerInteraction.Ignore)) == overlap.Length)
                System.Array.Resize(ref overlap, overlap.Length * 2);
            for (int i = 0; i < count; i++)
            {
                var solid = overlap[i];
                if (!solid.transform.IsChildOf(transform)) continue;
                var item = solid.GetComponentInParent<ArenaBreakable>();
                if (item == null || !item.IsDestructible || !affected.Add(item)) continue;
                // ClosestPoint is not available on non-convex MeshColliders.
                var contact = solid.bounds.ClosestPoint(point);
                if (solid is MeshCollider)
                {
                    var ray = new Ray(point, (solid.bounds.center - point).normalized);
                    if (solid.Raycast(ray, out var hit, radius)) contact = hit.point;
                }
                else contact = solid.ClosestPoint(point);
                float gap = Vector3.Distance(point, contact);
                if (gap >= radius || Occluded(point, contact, item)) continue;
                pending.Add((item, ArenaDamageRules.Splash(damage, gap, radius), contact));
            }
            foreach (var hit in pending)
                if (hit.item != null) hit.item.ApplyDamage(hit.damage, hit.point);
        }

        private void FixedUpdate()
        {
            StageTick(Time.fixedDeltaTime);
            AirTick(Time.fixedDeltaTime);
        }

        private void Update()
        {
            fx.Tick();
            MoveChips(Time.deltaTime);
        }

        private void OnDestroy()
        {
            StageDispose();
            AirDispose();
            ReleaseChips();
            fx?.Release();
            items.Clear();
        }
    }
}
