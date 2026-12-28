using UnityEngine;
using UnityEngine.UIElements;

namespace Vigilante8.Gameplay
{
    internal sealed class WeaponHud
    {
        private static readonly Color Gold = new Color32(255, 187, 49, 255);
        private readonly Label[] slots = new Label[WeaponInventory.SlotCount];
        private readonly Label notice, nearest, special;
        private readonly VisualElement panel;
        private float nextCompass;

        internal WeaponHud(VisualElement parent)
        {
            panel = new VisualElement();
            parent.Add(panel);
            panel.style.display = DisplayStyle.None;
            Line("ESPAÇO / RB   •   METRALHADORA   ∞", Gold);
            for (int i = 0; i < slots.Length; i++) slots[i] = Line("", Color.white);
            Line("Q E   /   TROCAR      CTRL ou LB   /   DISPARAR", new Color32(168, 191, 214, 255));
            nearest = Line("", Color.white);
            special = Line("", new Color32(74, 249, 165, 255));
            notice = Line("", Gold);
        }

        private Label Line(string text, Color color)
        {
            var label = new Label(text);
            label.style.color = color;
            label.style.fontSize = 14;
            label.style.marginBottom = 5;
            panel.Add(label);
            return label;
        }

        internal void Draw(VehicleArmament rack)
        {
            bool visible = rack != null && rack.Arena != null && rack.Arena.Running;
            panel.style.display = visible ? DisplayStyle.Flex : DisplayStyle.None;
            if (!visible) return;
            var inv = rack.Inventory;
            for (int i = 0; i < slots.Length; i++)
            {
                var stack = inv.GetSlot(i);
                bool selected = inv.SelectedIndex == i;
                slots[i].style.color = selected ? Gold : Color.white;
                slots[i].text = stack.Ammo > 0
                    ? (selected ? "▶  " : "    ") + (i + 1) + "   " +
                        WeaponCatalog.Label(rack.VehicleId, stack.Kind) + "    × " + stack.Ammo
                    : $"    {i + 1}   —";
            }
            notice.text = Time.time < rack.NoticeUntil ? rack.Notice : "";
            if (Time.time < nextCompass) return;
            nextCompass = Time.time + .12f;
            nearest.text = Guide(rack, false);
            special.text = Guide(rack, true);
        }

        private static string Guide(VehicleArmament rack, bool green)
        {
            if (!rack.Arena.FindClosest(rack.transform.position, green, out var pickup)) return "";
            if (!green && pickup.Kind == WeaponKind.Special && !pickup.Surprise) return "";
            var delta = rack.transform.InverseTransformPoint(pickup.transform.position);
            float heading = Mathf.Atan2(delta.x, delta.z) * Mathf.Rad2Deg;
            string arrow = Mathf.Abs(heading) > 145f ? "↓" :
                Mathf.Abs(heading) < 20f ? "↑" : heading > 0 ? "→" : "←";
            string label = green ? "ESPECIAL" : pickup.Surprise ? "SURPRESA" :
                WeaponCatalog.Label(rack.VehicleId, pickup.Kind);
            return $"{arrow}   {label}   {Mathf.RoundToInt(delta.magnitude)} m";
        }
    }
}
