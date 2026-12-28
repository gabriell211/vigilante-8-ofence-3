using System;
using System.Collections.Generic;
using UnityEngine;

namespace Vigilante8.Gameplay
{
    /// <summary>Owns pickup groups, availability, drops and the participants of one match.</summary>
    public sealed class WeaponArena : MonoBehaviour
    {
        private const int AllWeapons = 0xfe;
        private const float TickRate = WeaponCatalog.TicksPerSecond;
        private sealed class Site
        {
            public V82PickupPoint Point;
            public Vector3 Position;
        }

        private readonly List<Site> sites = new();
        private readonly Dictionary<int, List<Site>> leaves = new();
        private readonly List<int> candidates = new();
        private readonly Dictionary<int, int> headMasks = new();
        private readonly Dictionary<int, float> groups = new();
        private readonly List<WeaponPickup> items = new();
        private readonly List<VehicleArmament> participants = new();
        private readonly System.Random random = new();
        private V82PickupLayout layout;
        private Transform authoredTerrain;
        private readonly HashSet<int> revealedGroups = new();
        private WeaponMarkers markers;
        private Collider[] surfaces;
        private bool useUpperSurface;
        private float nextCheck;
        private int renewableCount;
        public VehicleArmament Player { get; private set; }
        public bool Running { get; private set; }
        public IReadOnlyList<WeaponPickup> Items => items;
        public int ActiveSupply => renewableCount;

        public VehicleArmament Register(VehicleDrive car, string id, bool human)
        {
            if (Running || car == null || car.transform == transform || transform.IsChildOf(car.transform) ||
                !WeaponCatalog.Supports(id) || (human && Player != null) ||
                car.TryGetComponent<VehicleArmament>(out _)) throw new ArgumentException("Invalid participant");
            car.transform.SetParent(transform, true);
            var rack = car.gameObject.AddComponent<VehicleArmament>();
            rack.Bind(this, id, human);
            participants.Add(rack);
            if (human) Player = rack;
            return rack;
        }

        public void Open(string stageId, Transform terrain, bool course = false)
        {
            if (Running || Player == null || terrain == null || !terrain.IsChildOf(transform) ||
                !V82PickupLayout.TryGet(stageId, out layout)) throw new InvalidOperationException("Invalid weapon arena");
            authoredTerrain = course ? null : terrain;
            Physics.SyncTransforms();
            surfaces = terrain.GetComponentsInChildren<Collider>();
            useUpperSurface = terrain.TryGetComponent<ArenaScenery>(out var scenery) &&
                scenery.WaterSurface != null;
            markers = new WeaponMarkers();
            Vector3 center = Vector3.zero;
            float width = 1f;
            if (course && layout.Points.Count > 0)
            {
                var bounds = new Bounds(layout.Points[0].LocalPosition, Vector3.zero);
                foreach (var point in layout.Points) bounds.Encapsulate(point.LocalPosition);
                foreach (var point in layout.FixedPoints) bounds.Encapsulate(point.LocalPosition);
                center = bounds.center;
                width = Mathf.Max(1f, bounds.size.x, bounds.size.z);
            }

            var reserved = new List<Vector3>();
            bool IsFree(Vector3 spot)
            {
                foreach (var used in reserved)
                    if ((used - spot).sqrMagnitude < 3.5f * 3.5f) return false;
                foreach (var car in participants)
                {
                    if ((car.transform.position - spot).sqrMagnitude < 8f * 8f) return false;
                }
                return true;
            }

            // Only the separate practice track normalizes positions. Authored maps keep their native scale.
            bool Place(V82PickupPoint point, out Vector3 at)
            {
                var local = point.LocalPosition;
                if (course) local = (local - center) * (172f / width);
                if (!Ground(terrain.TransformPoint(local), out at)) return false;
                if (!course) return true;
                // Compressing a large map can overlap sockets. Separate them on the course only.
                var desired = at;
                for (int step = 0; step < 80; step++)
                {
                    if (Mathf.Abs(at.x - terrain.position.x) < 94f && Mathf.Abs(at.z - terrain.position.z) < 94f &&
                        IsFree(at))
                    {
                        reserved.Add(at);
                        return true;
                    }
                    at = desired + Quaternion.Euler(0, step * 137.5f, 0) * Vector3.right *
                        (3.6f * (1 + step / 12));
                }
                return false;
            }

            foreach (var point in layout.Points)
                if (point.IsGroupHead) headMasks[point.GroupId] = point.WeaponMask;
            foreach (var point in layout.Points)
            {
                if (!headMasks.TryGetValue(point.GroupId, out int head) || head == 0) continue;
                if (point.WeaponMask == 0 || point.InitiallyBlocked || !Place(point, out var at)) continue;
                var site = new Site { Point = point, Position = at };
                sites.Add(site);
                if (!leaves.TryGetValue(point.GroupId, out var alternatives))
                    leaves.Add(point.GroupId, alternatives = new List<Site>());
                alternatives.Add(site);
            }
            foreach (var point in layout.FixedPoints)
            {
                if (point.WeaponMask == 0 || point.InitiallyBlocked || !Place(point, out var at)) continue;
                SpawnSite(new Site { Point = point, Position = at }, AllWeapons, false);
            }

            if (layout.WeaponLimit > 0 && layout.TryGetOpeningWeapon(out var opening))
            {
                var start = sites.Find(s => s.Point.GroupId == opening.GroupId && s.Point.IsGroupHead);
                if (start != null) SpawnSite(start, AllWeapons, true);
            }
            if (sites.Count == 0 && items.Count == 0)
                throw new InvalidOperationException("No weapon sites project onto " + stageId);
            Running = true;
            Refill(AllWeapons);
            nextCheck = Time.time + layout.RefillIntervalTicks / TickRate;
        }

        internal bool Ground(Vector3 near, out Vector3 position)
        {
            position = default;
            float best = float.PositiveInfinity;
            foreach (var surface in surfaces)
            {
                if (surface == null || surface.isTrigger || !surface.enabled) continue;
                Bounds b = surface.bounds;
                if (near.x < b.min.x || near.x > b.max.x || near.z < b.min.z || near.z > b.max.z) continue;
                var origin = new Vector3(near.x, b.max.y + 2f, near.z);
                if (!surface.Raycast(new Ray(origin, Vector3.down), out var hit, b.size.y + 4f) ||
                    hit.normal.y < .55f) continue;
                // In training the water collider supports vehicles over submerged ground.
                float gap = useUpperSurface ? -hit.point.y : Mathf.Abs(hit.point.y - near.y);
                if (gap >= best) continue;
                position = hit.point + Vector3.up * .95f;
                best = gap;
            }
            return best < float.PositiveInfinity;
        }

        private void Update()
        {
            if (!Running || Time.timeScale <= 0f || Time.time < nextCheck) return;
            nextCheck = Time.time + layout.RefillIntervalTicks / TickRate;
            int mask = AllWeapons;
            bool demand = false;
            foreach (var rack in participants)
            {
                if (rack == null || !rack.Drive.IsAlive) continue;
                var inventory = rack.Inventory;
                if (rack.IsPlayer)
                {
                    demand |= inventory.Count < WeaponInventory.SlotCount;
                    for (int i = 0; i < inventory.Count; i++)
                    {
                        var stack = inventory.GetSlot(i);
                        if (stack.Ammo >= 2 * WeaponCatalog.Capacity(rack.VehicleId, stack.Kind))
                            mask &= ~(1 << (int)stack.Kind);
                    }
                }
                else demand |= inventory.Count == 0;
            }
            if (demand) Refill(mask == 0 ? AllWeapons : mask);
        }

        private void Refill(int mask)
        {
            while (renewableCount < layout.WeaponLimit)
            {
                candidates.Clear();
                // A group gets one vote regardless of how many alternative sites it has.
                foreach (var group in leaves)
                {
                    if ((headMasks[group.Key] & mask) == 0) continue;
                    if (groups.TryGetValue(group.Key, out float time) && time > Time.time) continue;
                    foreach (var site in group.Value)
                    {
                        if ((site.Point.WeaponMask & mask) == 0) continue;
                        candidates.Add(group.Key);
                        break;
                    }
                }
                if (candidates.Count == 0) return;
                var options = leaves[candidates[random.Next(candidates.Count)]];
                Site selected = null;
                int n = 0;
                foreach (var option in options)
                    if ((option.Point.WeaponMask & mask) != 0 && random.Next(++n) == 0) selected = option;
                SpawnSite(selected, mask, true);
            }
        }

        private void SpawnSite(Site site, int allowed, bool renewable)
        {
            int mask = site.Point.WeaponMask & allowed & AllWeapons;
            if (mask == 0) throw new InvalidOperationException("Empty pickup selection");
            // Reservoir sampling gives every permitted weapon equal odds per roll.
            int selected = 0;
            for (int roll = 0; roll < 2; roll++)
            {
                int n = 0;
                for (int tag = 1; tag <= 7; tag++)
                    if ((mask & (1 << tag)) != 0 && random.Next(++n) == 0) selected = tag;
                if ((mask & 128) == 0 || selected == 7) break;
            }
            int group = site.Point.GroupId;
            if (renewable)
            {
                groups[group] = float.PositiveInfinity;
                renewableCount++;
            }
            Spawn(site.Position, group, (WeaponKind)selected, 0, site.Point.IsSurprise(selected), renewable, null);
        }

        private void Spawn(Vector3 at, int group, WeaponKind kind, int rounds, bool surprise,
            bool renewable, VehicleArmament owner)
        {
            var obj = new GameObject(surprise ? "Caixa surpresa" : kind.ToString());
            obj.transform.SetParent(transform, false);
            obj.transform.position = at;
            var pickup = obj.AddComponent<WeaponPickup>();
            pickup.Initialize(this, group, kind, rounds, surprise, renewable, owner,
                markers.Create(obj.transform, kind, surprise));
            items.Add(pickup);
        }

        internal void Remove(WeaponPickup item)
        {
            if (!items.Remove(item)) return;
            if (item.Renewable)
            {
                groups[item.Group] = Time.time + V82PickupLayout.CooldownTicks / TickRate;
                renewableCount--;
            }
            item.gameObject.SetActive(false);
            Destroy(item.gameObject);
        }

        // As in FUN_327CC a matching group takes precedence over the random drop.
        // A matched group already resolved by another hit must never pay twice.
        internal bool RevealGroup(int id, out int pickup, out Vector3 location)
        {
            pickup = -1;
            location = default;
            if (!Running || authoredTerrain == null || !headMasks.ContainsKey(id)) return false;
            if (!layout.TryGetLockedHead(id, out var point) || revealedGroups.Contains(id)) return true;
            if (!Ground(authoredTerrain.TransformPoint(point.LocalPosition), out location)) return true;
            revealedGroups.Add(id);
            if (point.WeaponMask != 0)
                SpawnSite(new Site { Point = point, Position = location }, AllWeapons, false);
            else if (point.AllowsPickup(0)) pickup = 0;
            else if (point.AllowsPickup(7)) pickup = 7;
            else if (point.AllowsPickup(8)) pickup = 8;
            return true;
        }

        internal void SceneryDrop(Vector3 position)
        {
            if (!Running || !Ground(position, out var at)) return;
            // Limit random salvage to the six regular weapons supported by the training inventory.
            Spawn(at, 0, (WeaponKind)random.Next(1, 7), 0, false, false, null);
        }

        internal void Drop(VehicleArmament car, WeaponStack stack, Vector3 direction)
        {
            if (!Running || stack.Ammo <= 0 || stack.Kind == WeaponKind.Special || stack.Kind == WeaponKind.None) return;
            if (Ground(car.transform.position + direction * 4f, out var at) ||
                Ground(car.transform.position, out at))
                Spawn(at, 0, stack.Kind, stack.Ammo, false, false, car);
        }

        public bool FindClosest(Vector3 origin, bool onlySpecial, out WeaponPickup item)
        {
            item = null;
            float best = float.PositiveInfinity;
            foreach (var candidate in items)
            {
                if (candidate == null || (onlySpecial && (candidate.Kind != WeaponKind.Special || candidate.Surprise))) continue;
                float d = (candidate.transform.position - origin).sqrMagnitude;
                if (d >= best) continue;
                best = d;
                item = candidate;
            }
            return item != null;
        }

        private void OnDestroy()
        {
            Running = false;
            markers?.Release();
        }
    }
}
