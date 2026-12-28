using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UIElements;
using Vigilante8.Content;

namespace Vigilante8.Gameplay
{
    /// <summary>Selection and inspection only. Match readiness is owned by MatchBootstrap.</summary>
    internal sealed class GarageSelectionView
    {
        private const string Folder = "RemodelV82/";
        private static readonly string[] RatingNames = { "ACELERAÇÃO", "VELOCIDADE", "BLINDAGEM", "EVASÃO" };
        private static readonly string[] PaintNames = { "Original", "Vermelho", "Azul", "Âmbar", "Prata", "Grafite" };
        private static readonly Color?[] Paints =
        {
            null, new Color32(202, 37, 28, 255), new Color32(38, 99, 193, 255),
            new Color32(255, 166, 30, 255), new Color32(210, 215, 219, 255), new Color32(52, 58, 66, 255)
        };
        private readonly Offence3VehicleShowroom showroom;
        private readonly DropdownField selector;
        private readonly VehicleEntry[] vehicles;
        private readonly Action refresh;
        private readonly Dictionary<string, int> finishes = new Dictionary<string, int>();
        private readonly Label faction, driver, counter, vehicleName;
        private readonly Label[] scores = new Label[4];
        private readonly VisualElement[] fills = new VisualElement[4];
        private readonly VisualElement ratings, controls, arenaGroup, bay;
        private readonly Button inspect, auto, paint, previous, next, chooseArena, series;
        private readonly Image badge, poster, location;
        private readonly Label region;
        private readonly VisualElement preview;
        private string locationId;
        private readonly DropdownField arena;
        private readonly ScrollView page;
        private bool inspecting;
        private bool spinning = true;
        private string currentId;
        private VehicleEntry[] group = Array.Empty<VehicleEntry>();
        private int slot;
        private float lastPointerX;
        private int pointer = -1;
        private int arenaCancelFrame = -1;
        public bool Live { get; private set; }
        public VisualElement FocusTarget => next;
        public bool PickingArena => arenaGroup.style.display.value == DisplayStyle.Flex;
        public bool ArenaHandledCancel => arenaCancelFrame == Time.frameCount;

        internal GarageSelectionView(VisualElement menu, ScrollView page, VehicleEntry[] vehicles,
            DropdownField selector, DropdownField arena, Offence3VehicleShowroom showroom,
            Image live, Label status, Button start, Button practice, Label readiness, Action refresh, Action catalog, Action back)
        {
            this.page = page;
            this.arena = arena;
            this.selector = selector;
            this.showroom = showroom;
            this.vehicles = vehicles;
            this.refresh = refresh;
            var styles = Resources.Load<StyleSheet>(Folder + "Garage");
            if (styles != null) menu.styleSheets.Add(styles);
            menu.AddToClassList("garage");
            var header = Add(menu, "row header");
            var logo = Add(header, "row mark");
            for (int i = 0; i < 3; i++) Add(logo, "slash");
            Text(header, "GARAGEM", "display heading");
            Text(header, "SELECIONE SEU CARRO", "tag kicker");
            Add(header, "space");
            series = ActionButton(header, "2ND OFFENSE", ChangeSeries, "switch");
            counter = Text(header, "", "display counter");

            var stage = Add(menu, "row stage");
            var driverCard = Add(stage, "driver");
            badge = Picture(driverCard, "badge");
            var identity = Add(driverCard, "identity");
            faction = Text(identity, "", "tag faction");
            driver = Text(identity, "", "display pilot");
            bay = Add(stage, "bay");
            bay.name = "original-vehicle-3d-showroom";
            poster = Picture(bay, "vehicle");
            live.AddToClassList("vehicle");
            live.AddToClassList("studio");
            bay.Add(live);
            status.AddToClassList("unavailable");
            bay.Add(status);
            var title = Add(bay, "row caption");
            previous = ActionButton(title, "‹", () => Step(-1), "arrow");
            vehicleName = Text(title, "", "display vehicle-name");
            next = ActionButton(title, "›", () => Step(1), "arrow");
            previous.tooltip = "Carro anterior";
            next.tooltip = "Próximo carro";
            RegisterNavigation(previous);
            RegisterNavigation(next);
            live.RegisterCallback<PointerDownEvent>(e =>
            {
                if (pointer != -1 || e.button != 0) return;
                pointer = e.pointerId;
                live.CapturePointer(pointer);
                lastPointerX = e.position.x;
                SetSpin(false);
            });
            live.RegisterCallback<PointerMoveEvent>(e =>
            {
                if (pointer != e.pointerId || !live.HasPointerCapture(pointer)) return;
                showroom.Turn((e.position.x - lastPointerX) * 0.42f);
                lastPointerX = e.position.x;
            });
            live.RegisterCallback<PointerUpEvent>(e =>
            {
                if (e.pointerId == pointer) live.ReleasePointer(pointer);
            });
            live.RegisterCallback<PointerCaptureOutEvent>(_ => pointer = -1);

            ratings = Add(menu, "row ratings");
            for (int i = 0; i < scores.Length; i++)
            {
                var metric = Add(ratings, "metric");
                var line = Add(metric, "row");
                Text(line, RatingNames[i], "tag");
                Add(line, "space");
                scores[i] = Text(line, "", "display score");
                fills[i] = Add(Add(metric, "track"), "fill");
            }

            controls = Add(menu, "row tools");
            auto = ActionButton(controls, "PAUSAR GIRO", () => SetSpin(!spinning), "");
            ActionButton(controls, "GIRAR −", () => Rotate(-22.5f), "");
            ActionButton(controls, "GIRAR +", () => Rotate(22.5f), "");
            paint = ActionButton(controls, "PINTURA", CyclePaint, "");
            controls.style.display = DisplayStyle.None;
            var footer = Add(menu, "row footer");
            ActionButton(footer, "VOLTAR", back, "");
            ActionButton(footer, "CATÁLOGO", catalog, "");
            inspect = ActionButton(footer, "VER EM 3D", () =>
            {
                inspecting = !inspecting;
                refresh();
            }, "");
            Add(footer, "space");
            chooseArena = ActionButton(footer, "ESCOLHER ARENA", ToggleArena, "primary");
            arenaGroup = Add(menu, "arena");
            arenaGroup.style.display = DisplayStyle.None;
            arenaGroup.Add(selector);
            arenaGroup.Add(arena);
            preview = Add(arenaGroup, "location");
            location = Picture(preview, "location-image");
            region = Text(preview, "", "tag location-label");
            preview.style.display = DisplayStyle.None;
            arenaGroup.Add(readiness);
            arenaGroup.Add(practice);
            arenaGroup.Add(start);
            // A dropdown creates its own popup outside this subtree. Escape there
            // should dismiss only that popup, leaving the choice panel open.
            arenaGroup.RegisterCallback<NavigationCancelEvent>(e =>
            {
                if (!PickingArena) return;
                arenaCancelFrame = Time.frameCount;
                e.StopPropagation();
                ToggleArena();
            });
            menu.RegisterCallback<GeometryChangedEvent>(e =>
            {
                float w = e.newRect.width;
                if (w <= 0) return;
                bool small = w < 770;
                menu.EnableInClassList("compact", small);
                float h = Mathf.Clamp(w * (small ? .56f : .406f), 213, 600);
                bay.style.height = h + (small ? 48 : 62);
                driverCard.style.height = small ? 96 : h + 62;
            });
        }

        private static T Attach<T>(VisualElement parent, T node, string classes) where T : VisualElement
        {
            foreach (string item in classes.Split(' '))
                if (item.Length > 0) node.AddToClassList(item);
            parent.Add(node);
            return node;
        }

        private static VisualElement Add(VisualElement parent, string classes) =>
            Attach(parent, new VisualElement(), classes);
        private static Image Picture(VisualElement parent, string classes) =>
            Attach(parent, new Image { scaleMode = ScaleMode.ScaleToFit, pickingMode = PickingMode.Ignore }, classes);
        private static Label Text(VisualElement parent, string value, string classes) =>
            Attach(parent, new Label(value), classes);
        private static Button ActionButton(VisualElement parent, string text, Action activate, string classes) =>
            Attach(parent, new Button(activate) { text = text }, "command " + classes);

        private void RegisterNavigation(Button arrow)
        {
            arrow.RegisterCallback<NavigationMoveEvent>(e =>
            {
                if (e.direction != NavigationMoveEvent.Direction.Left &&
                    e.direction != NavigationMoveEvent.Direction.Right) return;
                e.StopPropagation();
                Step(e.direction == NavigationMoveEvent.Direction.Left ? -1 : 1);
            });
        }

        public void Step(int delta)
        {
            if (group.Length < 2) return;
            int i = ((slot + delta) % group.Length + group.Length) % group.Length;
            selector.index = Array.IndexOf(vehicles, group[i]);
        }

        private void ChangeSeries()
        {
            if (group.Length == 0) return;
            var index = Array.FindIndex(vehicles, v => v.game != group[0].game);
            if (index >= 0) selector.index = index;
        }

        private void SetSpin(bool enabled)
        {
            spinning = enabled;
            showroom.SetRotation(enabled);
            auto.text = enabled ? "PAUSAR GIRO" : "GIRAR AUTO";
        }

        private void Rotate(float degrees)
        {
            SetSpin(false);
            showroom.Turn(degrees);
        }

        private void CyclePaint()
        {
            if (currentId == null || !Live || !showroom.CanRepaint) return;
            finishes.TryGetValue(currentId, out int i);
            finishes[currentId] = (i + 1) % Paints.Length;
            ApplyPaint();
        }

        private void ApplyPaint()
        {
            paint.style.display = showroom.CanRepaint ? DisplayStyle.Flex : DisplayStyle.None;
            if (!showroom.CanRepaint) return;
            finishes.TryGetValue(currentId, out int i);
            paint.text = "PINTURA  /  " + PaintNames[i].ToUpperInvariant();
            showroom.SetPaint(Paints[i]);
        }

        public void ShowLocation(string id, string name)
        {
            if (locationId == id) return;
            locationId = id;
            string state = ArenaRoute.Region(id);
            location.image = state == null ? null :
                Resources.Load<Texture2D>("Scenery/Views/" + id.Substring(4));
            preview.style.display = location.image == null ? DisplayStyle.None : DisplayStyle.Flex;
            region.text = state == null ? "" :
                $"{ArenaRoute.Order(id) + 1:00}   /   {name.ToUpperInvariant()}   ·   {state.ToUpperInvariant()}";
        }

        public void ToggleArena()
        {
            bool opening = !PickingArena;
            arenaGroup.style.display = opening ? DisplayStyle.Flex : DisplayStyle.None;
            chooseArena.text = opening ? "FECHAR ARENAS" : "ESCOLHER ARENA";
            if (opening)
                arena.schedule.Execute(() =>
                {
                    if (!PickingArena || arena.panel == null) return;
                    arena.Focus();
                    page.ScrollTo(arenaGroup);
                });
            else
            {
                next.Focus();
                page.scrollOffset = Vector2.zero;
            }
        }

        public void Leave()
        {
            if (PickingArena)
            {
                arenaGroup.style.display = DisplayStyle.None;
                chooseArena.text = "ESCOLHER ARENA";
            }
            page.scrollOffset = Vector2.zero;
            inspecting = Live = false;
            badge.image = poster.image = null;
            currentId = null;
        }

        /// <summary>Returns true only when the user wants the runtime renderer or the still is missing.</summary>
        public bool Select(VehicleEntry vehicle, CharacterEntry character)
        {
            if (currentId != vehicle.id)
            {
                currentId = vehicle.id;
                group = vehicles.Where(v => v.game == vehicle.game).ToArray();
                slot = Array.IndexOf(group, vehicle);
                string tag = character?.factions?.FirstOrDefault(f => f.game == vehicle.game)?.name;
                faction.text = (tag ?? "PILOTO").ToUpperInvariant();
                driver.text = (character?.name ?? vehicle.characterId).ToUpperInvariant();
                driver.style.fontSize = driver.text.Length > 14 ? 26 : 35;
                series.text = vehicle.game == "v82" ? "2ND OFFENSE  /  TROCAR" : "VIGILANTE 8  /  TROCAR";
                counter.text = $"{slot + 1:00}  /  {group.Length:00}";
                vehicleName.text = vehicle.officialName.ToUpperInvariant();
                string key = vehicle.game == "v82" && vehicle.id.StartsWith("v82_", StringComparison.Ordinal)
                    ? vehicle.id.Substring(4) : null;
                poster.image = key == null ? null : Resources.Load<Texture2D>(Folder + "Renders/" + key);
                badge.image = key == null ? null : Resources.Load<Texture2D>(Folder + "Helmets/" + key);
                badge.style.display = badge.image != null ? DisplayStyle.Flex : DisplayStyle.None;
                bool rated = GarageVehicleStats.TryGet(vehicle.id, out var data);
                ratings.style.display = rated ? DisplayStyle.Flex : DisplayStyle.None;
                if (rated)
                {
                    var values = new[] { data.Acceleration, data.TopSpeed, data.Armor, data.TargetAvoidance };
                    for (int i = 0; i < scores.Length; i++)
                    {
                        scores[i].text = values[i].ToString();
                        fills[i].style.width = Length.Percent(100f * values[i] / GarageVehicleStats.MaxRating);
                    }
                }
            }
            return inspecting || poster.image == null;
        }

        public void Display(bool liveAvailable, bool requested, Label status)
        {
            Live = requested && liveAvailable;
            bool hasPhoto = poster.image != null;
            poster.style.display = !Live && hasPhoto ? DisplayStyle.Flex : DisplayStyle.None;
            inspect.style.display = hasPhoto ? DisplayStyle.Flex : DisplayStyle.None;
            inspect.text = Live ? "VER FOTO" : "VER EM 3D";
            controls.style.display = Live ? DisplayStyle.Flex : DisplayStyle.None;
            status.style.display = !Live && requested ? DisplayStyle.Flex : DisplayStyle.None;
            if (!Live)
            {
                if (requested && hasPhoto)
                {
                    status.text = "Inspeção 3D indisponível. Exibindo a imagem da garagem.";
                    inspecting = false;
                }
                showroom.SetVisible(false);
                return;
            }
            SetSpin(spinning);
            ApplyPaint();
        }
    }
}
