using System.Collections;
using UnityEngine;

namespace Vigilante8.Gameplay
{
    /// <summary>One persistent scene pivot, including its linked Blender attachments.</summary>
    [DisallowMultipleComponent]
    public sealed class ArenaBreakable : MonoBehaviour
    {
        internal readonly struct State
        {
            internal readonly Mesh Mesh;
            internal readonly int Config, Delay;
            internal readonly bool Collides;

            internal State(Mesh mesh, int config, int delay, bool collides)
            {
                Mesh = mesh;
                Config = config;
                Delay = delay;
                Collides = collides;
            }
        }

        public string Stage { get; private set; }
        public string SourceName { get; private set; }
        public int HeadIndex { get; private set; }
        public int ObjectId { get; private set; }
        public int ConfigIndex { get; private set; }
        public uint SourceFlags { get; private set; }
        public int SourceTag { get; private set; }
        public int SourceKind { get; private set; }
        public int MaxHealth { get; private set; }
        public int Health { get; private set; }
        public bool Destroyed { get; private set; }
        public int DamageStage { get; private set; }
        public int TransitionDelay => DamageStage > 0 && DamageStage <= states.Length ?
            states[DamageStage - 1].Delay : 0;
        public bool StageAdvanced { get; private set; }
        public Collider Solid { get; private set; }
        public MeshFilter OriginalMesh { get; private set; }
        public MeshFilter ActiveMesh { get; private set; }
        public bool IsDestructible => !Destroyed && (flags & ArenaDamageRules.Protected) == 0 &&
            (DamageStage < states.Length || (flags & ArenaDamageRules.DropOnce) != 0);

        public Bounds HitBounds
        {
            get
            {
                if (Solid != null && Solid.enabled && Solid.gameObject.activeInHierarchy) return Solid.bounds;
                var renderers = GetComponentsInChildren<Renderer>();
                if (renderers.Length == 0) return new Bounds(transform.position, Vector3.zero);
                var result = renderers[0].bounds;
                for (int i = 1; i < renderers.Length; i++) result.Encapsulate(renderers[i].bounds);
                return result;
            }
        }

        internal Transform Intact { get; private set; }
        private ArenaDestruction events;
        private Material finish;
        private State[] states = System.Array.Empty<State>();
        private uint flags;

        internal void Initialize(ArenaDestruction owner, string stage, string label, int head, int id,
            int config, int kind, int tag, uint raw, int health, State[] variants, Material material,
            Mesh original, Bounds? trunk)
        {
            events = owner;
            Stage = stage;
            SourceName = label;
            HeadIndex = head;
            ObjectId = id;
            ConfigIndex = config;
            SourceKind = kind;
            SourceTag = tag;
            SourceFlags = raw;
            // HEAD import clears transient protection. Only a delayed change sets it again.
            flags = raw & 0xfffc67fcU;
            if (kind == 4) flags &= 0xffff;
            MaxHealth = Health = health;
            states = variants;
            finish = material;
            Intact = new GameObject("Original").transform;
            Intact.SetParent(transform, false);
            if (original != null) OriginalMesh = ActiveMesh = Display(Intact.gameObject, original, !trunk.HasValue);
            if (trunk.HasValue)
            {
                var box = Intact.gameObject.AddComponent<BoxCollider>();
                box.center = trunk.Value.center;
                box.size = trunk.Value.size;
                Solid = box;
            }
        }

        private MeshFilter Display(GameObject target, Mesh mesh, bool collides)
        {
            var filter = target.AddComponent<MeshFilter>();
            filter.sharedMesh = mesh;
            var renderer = target.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = finish;
            renderer.lightProbeUsage = UnityEngine.Rendering.LightProbeUsage.Off;
            renderer.reflectionProbeUsage = UnityEngine.Rendering.ReflectionProbeUsage.Off;
            if (collides)
            {
                var shape = target.AddComponent<MeshCollider>();
                shape.sharedMesh = mesh;
                Solid = shape;
            }
            return filter;
        }

        public void ApplyDamage(int amount, Vector3 hitPosition)
        {
            if (Destroyed || !isActiveAndEnabled) return;
            StageAdvanced = false;
            switch (ArenaDamageRules.Resolve(Health, amount, flags, DamageStage < states.Length))
            {
                case DamageResponse.Ignore: return;
                case DamageResponse.Wound:
                    Health -= amount;
                    break;
                case DamageResponse.Drop:
                    flags &= ~ArenaDamageRules.DropOnce;
                    Health = MaxHealth;
                    events.DropAt(transform.position);
                    break;
                case DamageResponse.Advance:
                    Advance(false);
                    break;
            }
            events.OnDamaged(this, amount, hitPosition, Destroyed);
        }

        // Scripts can trigger linked transitions without dispatching another damage event.
        public void ForceStage()
        {
            if (DamageStage >= states.Length) return;
            StopAllCoroutines();
            Advance(true);
        }

        private void Advance(bool immediate)
        {
            var next = states[DamageStage++];
            StageAdvanced = true;
            Destroyed = DamageStage == states.Length;
            Health = Destroyed ? 0 : MaxHealth;
            if (immediate || next.Delay == 0) ShowState(next);
            else StartCoroutine(DelayedChange(next));
        }

        private IEnumerator DelayedChange(State next)
        {
            flags |= 0x8000;
            yield return new WaitForSeconds(next.Delay / 60f);
            ShowState(next);
        }

        private void ShowState(State next)
        {
            flags &= ~0x8000U;
            Intact.gameObject.SetActive(false);
            if (ActiveMesh != null) ActiveMesh.gameObject.SetActive(false);
            Solid = null;
            ActiveMesh = null;
            if (next.Mesh == null) return;
            var replacement = new GameObject("Config " + next.Config);
            replacement.transform.SetParent(transform, false);
            ActiveMesh = Display(replacement, next.Mesh, next.Collides);
        }
    }
}
