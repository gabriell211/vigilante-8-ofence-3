using UnityEngine;

namespace Vigilante8.Gameplay
{
    [RequireComponent(typeof(Camera))]
    public sealed class ChaseCamera : MonoBehaviour
    {
        public Transform target;
        public Vector3 offset = new Vector3(0f, 5f, -11f);
        [Min(0.1f)] public float smoothSpeed = 8f;
        // Only authored practice arenas opt in. Cars and supply triggers must not pull the camera in.
        internal bool AvoidScenery { get; set; }
        private readonly RaycastHit[] cameraHits = new RaycastHit[24];

        private Vector3 Unobstructed(Vector3 pivot, Vector3 destination)
        {
            var offsetToEye = destination - pivot;
            float distance = offsetToEye.magnitude;
            if (distance < .01f) return destination;
            var direction = offsetToEye / distance;
            int hits = Physics.SphereCastNonAlloc(pivot, .28f, direction, cameraHits, distance,
                Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < hits; i++)
            {
                var hit = cameraHits[i];
                if (hit.rigidbody == null && !hit.collider.transform.IsChildOf(target))
                    distance = Mathf.Min(distance, Mathf.Max(.34f, hit.distance - .16f));
            }
            return pivot + direction * distance;
        }

        private void LateUpdate()
        {
            if (target == null) return;
            Vector3 desired = target.TransformPoint(offset);
            float ratio = 1f - Mathf.Exp(-smoothSpeed * Time.deltaTime);
            var pivot = target.position + Vector3.up * 1.4f;
            var next = Vector3.Lerp(transform.position, desired, ratio);
            transform.position = AvoidScenery ? Unobstructed(pivot, next) : next;
            Vector3 aim = pivot - transform.position;
            if (aim.sqrMagnitude > 0.001f)
                transform.rotation = Quaternion.Slerp(transform.rotation,
                    Quaternion.LookRotation(aim), ratio);
        }
    }
}
