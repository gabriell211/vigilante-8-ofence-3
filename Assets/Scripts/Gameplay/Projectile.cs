using System.Collections.Generic;
using UnityEngine;

namespace Vigilante8.Gameplay
{
    [RequireComponent(typeof(Rigidbody), typeof(Collider))]
    public sealed class Projectile : MonoBehaviour
    {
        [Min(1f)] public float impactDamage = 15f;
        [Min(1f)] public float muzzleVelocity = 80f;
        [Min(0.1f)] public float lifetimeSeconds = 5f;
        [Min(0f)] public float explosionRadius = 0f;
        [SerializeField] private GameObject impactEffect;

        private VehicleDrive owner;
        private bool impacted;

        private void Awake()
        {
            var rigidbody = GetComponent<Rigidbody>();
            rigidbody.useGravity = false;
            rigidbody.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
        }

        public void Launch(VehicleDrive source, Vector3 forward)
        {
            owner = source;
            var ownColliders = source.GetComponentsInChildren<Collider>();
            var projectileCollider = GetComponent<Collider>();
            foreach (var ownCollider in ownColliders)
                if (ownCollider.enabled) Physics.IgnoreCollision(projectileCollider, ownCollider);
            GetComponent<Rigidbody>().linearVelocity = forward.normalized * muzzleVelocity;
            Destroy(gameObject, lifetimeSeconds);
        }

        private void OnCollisionEnter(Collision collision)
        {
            if (impacted || owner == null) return;
            if (collision.collider.transform.IsChildOf(owner.transform)) return;
#if UNITY_EDITOR
            // Missile.Halo ignores legacy type-8 collisions. In our current
            // invisible test, other Projectile colliders are the conservative
            // matching category. Exact PS1 object type mapping is unverified.
            var halo = GetComponent<OriginalMissileSourceFlight>();
            if (halo != null && halo.IgnoreDiagnosticProjectileContact(collision.collider))
            {
                Physics.IgnoreCollision(GetComponent<Collider>(), collision.collider);
                return;
            }
            // Rocket.RoadRunner sticks to an enemy vehicle and suppresses
            // the generic projectile's immediate-hit damage. Delayed damage
            // must happen once, only after the source 360-tick countdown.
            var sticky = GetComponent<OriginalRoadRunnerSourceCharge>();
            if (sticky != null &&
                sticky.TryAttach(collision.collider.GetComponentInParent<VehicleDrive>()))
                return;
#endif
            impacted = true;
            var scene = owner.GetComponentInParent<ArenaDestruction>();
            if (scene != null && collision.collider.transform.IsChildOf(scene.transform))
            {
                var obstacle = collision.collider.GetComponentInParent<ArenaBreakable>();
                if (explosionRadius > 0)
                    scene.DamageArea(transform.position, explosionRadius, impactDamage, obstacle);
                else if (obstacle != null)
                    obstacle.ApplyDamage(Mathf.CeilToInt(impactDamage), transform.position);
            }
            if (explosionRadius <= 0f)
            {
                var victim = collision.collider.GetComponentInParent<VehicleDrive>();
                if (victim != null && victim != owner) victim.TakeDamage(impactDamage, owner);
            }
            else
            {
                var affected = new HashSet<VehicleDrive>();
                foreach (var hit in Physics.OverlapSphere(transform.position, explosionRadius))
                {
                    var victim = hit.GetComponentInParent<VehicleDrive>();
                    if (victim == null || victim == owner || !affected.Add(victim)) continue;
                    float distance = Vector3.Distance(transform.position, victim.transform.position);
                    float falloff = 1f - Mathf.Clamp01(distance / explosionRadius);
                    victim.TakeDamage(impactDamage * falloff, owner);
                }
            }

            if (impactEffect != null)
                Destroy(Instantiate(impactEffect, transform.position, Quaternion.identity), 6f);
            Destroy(gameObject);
        }
    }
}
