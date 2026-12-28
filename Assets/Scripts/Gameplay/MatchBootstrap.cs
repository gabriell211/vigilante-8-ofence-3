using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UIElements;
using Vigilante8.Content;

namespace Vigilante8.Gameplay
{
    [RequireComponent(typeof(UIDocument))]
    public sealed class MatchBootstrap : MonoBehaviour
    {
        private enum ScreenPage { Home, Garage, Catalog, Missions, Options, Controls, About, Playing, Pause, Results }
        private ScreenPage activePage;
        private ScreenPage optionsReturn = ScreenPage.Home;
        private ScreenPage catalogReturn = ScreenPage.Home;
        private readonly GameMenuSettings preferences = new GameMenuSettings();
        private VisualElement homePage, catalogPage, missionArchivePage, optionsPage, controlsPage, aboutPage, pausePage, resultsPage;
        private VisualElement missionArchiveEntries;
        private DropdownField originalQuestGameFilter;
        private OriginalQuestArchiveData originalQuestData;
        private ScrollView garagePage;
        private VisualElement catalogEntries;
        private DropdownField catalogCategory;
        private DropdownField catalogOrigin;
        private GarageSelectionView garage;
        private Offence3VehicleShowroom showroom;
        private Image showroomImage;
        private Label showroomStatus;
        private Label readinessLabel, resultsTitle, resultsDetails;
        private Button startCombat, practiceWeapons;
        private WeaponHud weapons;
        private GameObject battleRoot;
        private bool practicing;
        private bool finished;
        private bool restoringSelections;
        private string matchVehicle = "";
        private string matchArena = "";
        private static readonly Color Accent = Offence3MenuTheme.Bronze;
        private static readonly Color Ink = Offence3MenuTheme.Background;
        private static readonly Color Surface = Offence3MenuTheme.Surface;
        private static readonly Color Muted = Offence3MenuTheme.Subtle;
        private GameCatalog catalog;
        private VisualElement root;
        private VisualElement hud;
        private DropdownField vehicleSelector;
        private DropdownField arenaSelector;
        private Label healthLabel;
        private Label enemiesLabel;
        private Label statusLabel;
        private readonly List<VehicleDrive> enemies = new List<VehicleDrive>();
        private VehicleDrive player;
        private ChaseCamera chase;
        private GameObject arenaInstance;
        private string[] vehicleIds;
        private string[] arenaIds;

        private void Start()
        {
            catalog = CatalogRepository.Load();
            preferences.Load();
            root = GetComponent<UIDocument>().rootVisualElement;
            if (root == null) throw new InvalidOperationException("Missing UI Toolkit panel");
            root.style.flexGrow = 1;
            root.style.backgroundColor = Ink;
            showroom = GetComponent<Offence3VehicleShowroom>();
            if (showroom == null) showroom = gameObject.AddComponent<Offence3VehicleShowroom>();
            restoringSelections = true;
            try
            {
                BuildMenu();
                RestoreLastOfficialSelections();
            }
            finally { restoringSelections = false; }
            UpdateAvailability();
            BuildHud();
            BuildMainMenu();
            BuildCatalogBrowser();
            BuildOriginalQuestArchive();
            BuildOptionsMenu();
            BuildControlsMenu();
            BuildAboutMenu();
            BuildPauseMenu();
            BuildResultsMenu();
            Show(ScreenPage.Home);
        }

        private void BuildMenu()
        {
            var menu = new VisualElement();
            garagePage = new ScrollView(ScrollViewMode.Vertical);
            garagePage.name = "garage-page";
            garagePage.style.flexGrow = 1;
            garagePage.style.backgroundColor = (Color)new Color32(10, 16, 23, 255);
            root.Add(garagePage);
            garagePage.Add(menu);

            // Start the V82 collection on the Thunderbolt unless a saved choice exists.
            var vehicles = OfficialMenuSelections.Cars(catalog)
                .OrderBy(v => v.id == "v82_thunderbolt" ? 0 : v.game == "v82" ? 1 : 2)
                .ToArray();
            vehicleIds = vehicles.Select(v => v.id).ToArray();
            vehicleSelector = new DropdownField("CARRO", vehicles.Select(v =>
                v.officialName + "   /   " +
                (OfficialMenuSelections.PilotForCar(catalog, v)?.name ?? "PILOTO INDISPONÍVEL") +
                "   /   " + (v.game == "v82" ? "2ND OFFENSE" : "V8")).ToList(), 0);
            StyleDropdown(vehicleSelector);
            vehicleSelector.RegisterValueChangedCallback(_ =>
            {
                if (restoringSelections) return;
                SaveOfficialChoice(GameMenuSettings.VehicleKey, vehicleIds, vehicleSelector.index);
                UpdateAvailability();
            });

            var arenas = OfficialMenuSelections.Arenas(catalog)
                .OrderBy(a => ArenaRoute.Order(a.id)).ToArray();
            arenaIds = arenas.Select(a => a.id).ToArray();
            arenaSelector = new DropdownField("ARENA", arenas.Select(a =>
                (a.game == "v82" ? "V82  /  " : "V8  /  ") + a.name + (a.bonus ? "   ·   BÔNUS N64" : "")).ToList(), 0);
            StyleDropdown(arenaSelector);
            arenaSelector.RegisterValueChangedCallback(_ =>
            {
                if (restoringSelections) return;
                SaveOfficialChoice(GameMenuSettings.ArenaKey, arenaIds, arenaSelector.index);
                UpdateAvailability();
            });

            showroomImage = new Image { image = showroom.Texture, scaleMode = ScaleMode.ScaleToFit };
            showroomStatus = new Label();
            readinessLabel = new Label();
            readinessLabel.style.whiteSpace = WhiteSpace.Normal;
            startCombat = CreateButton("ENTRAR NA ARENA  /  COMBATE ARCADE", StartMatch, true);
            practiceWeapons = CreateButton("TREINO DE ARMAS", StartPractice, true);
            garage = new GarageSelectionView(menu, garagePage, vehicles, vehicleSelector, arenaSelector,
                showroom, showroomImage, showroomStatus, startCombat, practiceWeapons, readinessLabel, UpdateAvailability,
                () => OpenCatalog(ScreenPage.Garage), () => Show(ScreenPage.Home));
        }

        private static void AddHeading(VisualElement parent, string content, int size)
        {
            var label = new Label(content);
            label.style.color = Color.white;
            label.style.fontSize = size;
            label.style.unityFontStyleAndWeight = FontStyle.Bold;
            label.style.marginBottom = 10;
            parent.Add(label);
        }

        private static void StyleDropdown(DropdownField dropdown)
        {
            Offence3MenuTheme.Selector(dropdown);
        }

        private void BuildHud()
        {
            hud = new VisualElement();
            hud.style.position = Position.Absolute;
            hud.style.left = 24;
            hud.style.top = 24;
            hud.style.paddingLeft = 16;
            hud.style.paddingRight = 16;
            hud.style.paddingTop = 12;
            hud.style.paddingBottom = 12;
            hud.style.backgroundColor = new Color(0.03f, 0.035f, 0.06f, 0.75f);
            hud.style.display = DisplayStyle.None;
            root.Add(hud);
            healthLabel = new Label();
            enemiesLabel = new Label();
            statusLabel = new Label();
            foreach (var label in new[] {healthLabel, enemiesLabel, statusLabel})
            {
                label.style.color = Color.white;
                label.style.fontSize = 17;
                label.style.marginBottom = 8;
                hud.Add(label);
            }
            weapons = new WeaponHud(hud);
            var quit = new Button(PauseGame) { text = "PAUSAR  /  ESC" };
            Offence3MenuTheme.Action(quit, false);
            quit.style.minHeight = 37;
            hud.Add(quit);
        }

        private void StartPractice()
        {
            if (vehicleSelector.index < 0 || vehicleSelector.index >= vehicleIds.Length ||
                arenaSelector.index < 0 || arenaSelector.index >= arenaIds.Length) return;
            var chosenId = vehicleIds[vehicleSelector.index];
            var stageId = arenaIds[arenaSelector.index];
            if (!WeaponCatalog.Supports(chosenId) || !V82PickupLayout.TryGet(stageId, out _)) return;
            var lineup = OfficialMenuSelections.Cars(catalog, "v82");
            int start = Array.FindIndex(lineup, v => v.id == chosenId);
            if (start < 0 || lineup.Length < 4) return;
            var cars = Enumerable.Range(0, 4).Select(i => lineup[(start + i) % lineup.Length]).ToArray();
            string label = catalog.arenas.Single(a => a.id == stageId).name;
            CleanupMatch();
            try
            {
                practicing = true;
                battleRoot = new GameObject("Treino de armamento");
                var session = battleRoot.AddComponent<WeaponPractice>();
                session.Build(stageId, cars, enemies, out player);
                BeginRound(cars[0].officialName, (session.Compact ? "PÁTIO / " : "TREINO / ") + label);
            }
            catch (Exception error)
            {
                Debug.LogException(error);
                CleanupMatch();
                Show(ScreenPage.Garage);
                readinessLabel.text = "Treino indisponível. " + error.Message;
            }
        }

        private void StartMatch()
        {
            if (!IsMatchAvailable(out string reason))
            {
                Debug.LogWarning("Combate indisponível: " + reason);
                UpdateAvailability();
                return;
            }
            CleanupMatch();
            var selected = catalog.vehicles.First(v => v.id == vehicleIds[vehicleSelector.index]);
            var arena = catalog.arenas.First(a => a.id == arenaIds[arenaSelector.index]);
            var arenaAsset = CatalogRepository.LoadArenaPrefab(arena);
            var playerAsset = CatalogRepository.LoadVehiclePrefab(selected);
            if (arenaAsset == null || playerAsset == null)
            {
                Debug.LogError("Missing authored content: " + arena.assetId + " / " + selected.assetId);
                return;
            }
            battleRoot = new GameObject("Combate");
            arenaInstance = Instantiate(arenaAsset, battleRoot.transform);
            var spawns = arenaInstance.GetComponentInChildren<ArenaSpawnPoints>();
            if (spawns == null || !spawns.HasValidSpawns(4))
            {
                Debug.LogError("Incomplete arena spawn configuration: " + arena.assetId);
                CleanupMatch();
                return;
            }
            player = SpawnVehicle(selected, spawns.GetSpawn(0), true);
            if (player == null) { BackToMenu(); return; }
            var opponents = catalog.vehicles.Where(v => v.characterId != selected.characterId &&
                IsVehicleReady(v)).OrderBy(v => v.id).ToArray();
            int cursor = Array.FindIndex(opponents, v => v.id.CompareTo(selected.id) > 0);
            if (cursor < 0) cursor = 0;
            var usedDrivers = new HashSet<string> {selected.characterId};
            for (int n = 0; n < 3; n++)
            {
                VehicleEntry opponent = null;
                for (int attempt = 0; attempt < opponents.Length; attempt++)
                {
                    var candidate = opponents[(cursor + attempt) % opponents.Length];
                    if (usedDrivers.Add(candidate.characterId))
                    {
                        opponent = candidate;
                        cursor = (cursor + attempt + 1) % opponents.Length;
                        break;
                    }
                }
                if (opponent == null) break;
                var enemy = SpawnVehicle(opponent, spawns.GetSpawn(n + 1), false);
                if (enemy == null) { BackToMenu(); return; }
                enemy.gameObject.AddComponent<BotVehicleInput>().target = player.transform;
                enemies.Add(enemy);
            }
            if (enemies.Count != 3)
            {
                Debug.LogError("Match setup requires three distinct opponent characters.");
                BackToMenu();
                return;
            }
            if (WeaponCatalog.Supports(selected.id) && V82PickupLayout.TryGet(arena.id, out _))
            {
                try
                {
                    var supply = battleRoot.AddComponent<WeaponArena>();
                    supply.Register(player, selected.id, true);
                    foreach (var opponent in enemies)
                    {
                        var id = opponent.GetComponent<OfficialAssetIdentity>()?.CanonicalId;
                        if (WeaponCatalog.Supports(id)) supply.Register(opponent, id, false);
                    }
                    supply.Open(arena.id, arenaInstance.transform);
                }
                catch (Exception error)
                {
                    Debug.LogException(error);
                    CleanupMatch();
                    Show(ScreenPage.Garage);
                    readinessLabel.text = "Falha ao preparar os pontos de armas nesta arena.";
                    return;
                }
            }
            BeginRound(selected.officialName, arena.name);
        }

        private void BeginRound(string vehicleTitle, string arenaTitle)
        {
            chase = Camera.main != null ? Camera.main.GetComponent<ChaseCamera>() : null;
            if (chase == null)
            {
                Debug.LogError("Camera has no ChaseCamera component.");
                BackToMenu();
                return;
            }
            chase.AvoidScenery = practicing && battleRoot != null &&
                battleRoot.GetComponent<WeaponPractice>()?.Scenery != null;
            chase.target = player.transform;
            finished = false;
            matchVehicle = vehicleTitle;
            matchArena = arenaTitle;
            chase.transform.position = player.transform.TransformPoint(chase.offset);
            chase.transform.LookAt(player.transform.position + Vector3.up * 1.4f);
            weapons.Draw(player.Armament);
            Time.timeScale = 1f;
            Show(ScreenPage.Playing);
        }

        private VehicleDrive SpawnVehicle(VehicleEntry descriptor, Transform spawn, bool controlled)
        {
            var asset = CatalogRepository.LoadVehiclePrefab(descriptor);
            if (asset == null) { Debug.LogError("Missing authored vehicle: " + descriptor.assetId); return null; }
            var instance = Instantiate(asset, spawn.position, spawn.rotation, battleRoot.transform);
            instance.name = descriptor.name;
            var drive = instance.GetComponent<VehicleDrive>();
            if (drive == null) { Debug.LogError("Missing VehicleDrive: " + descriptor.assetId); return null; }
            if (controlled) instance.AddComponent<PlayerVehicleInput>();
            return drive;
        }

        private void Update()
        {
            bool pressedStart = (Keyboard.current != null && Keyboard.current.escapeKey.wasPressedThisFrame) ||
                (Gamepad.current != null && Gamepad.current.startButton.wasPressedThisFrame);
            bool pressedCancel = Gamepad.current != null && Gamepad.current.buttonEast.wasPressedThisFrame;
            if (pressedStart || (pressedCancel && activePage != ScreenPage.Playing))
            {
                switch (activePage)
                {
                    case ScreenPage.Playing: PauseGame(); return;
                    case ScreenPage.Pause: ResumeGame(); return;
                    case ScreenPage.Options: Show(optionsReturn); return;
                    case ScreenPage.Catalog: Show(catalogReturn); return;
                    case ScreenPage.Missions: Show(ScreenPage.Home); return;
                    case ScreenPage.Results: BackToMenu(); return;
                    case ScreenPage.Garage:
                        if (garage.ArenaHandledCancel) return;
                        if (!garage.PickingArena) Show(ScreenPage.Home);
                        else if (Gamepad.current?.startButton.wasPressedThisFrame == true)
                            garage.ToggleArena();
                        return;
                    case ScreenPage.Controls:
                    case ScreenPage.About: Show(ScreenPage.Home); return;
                }
            }
            if (activePage == ScreenPage.Garage && !garage.PickingArena)
            {
                var keyboard = Keyboard.current;
                var pad = Gamepad.current;
                if (keyboard?.qKey.wasPressedThisFrame == true || pad?.leftShoulder.wasPressedThisFrame == true)
                    garage.Step(-1);
                else if (keyboard?.eKey.wasPressedThisFrame == true || pad?.rightShoulder.wasPressedThisFrame == true)
                    garage.Step(1);
                return;
            }
            if (activePage != ScreenPage.Playing || player == null) return;
            int alive = enemies.Count(enemy => enemy != null && enemy.IsAlive);
            healthLabel.text = "INTEGRIDADE   " + Mathf.RoundToInt(player.Health) +
                " / " + Mathf.RoundToInt(player.maximumHealth);
            enemiesLabel.text = "ADVERSÁRIOS   " + alive + " / 3";
            weapons.Draw(player.Armament);
            statusLabel.text = matchVehicle + "   /   " + matchArena;
            if (!finished && (!player.IsAlive || alive == 0))
            {
                finished = true;
                resultsTitle.text = player.IsAlive ? "VITÓRIA" : "DERROTA";
                resultsDetails.text = (player.IsAlive ? "TODOS OS INIMIGOS DERROTADOS" :
                    "SEU VEÍCULO FOI DESTRUÍDO") + "  ·  " + matchVehicle + "  ·  " + matchArena;
                player.SetControls(0f, 0f, 1f, false);
                Time.timeScale = 0f;
                Show(ScreenPage.Results);
            }
        }

        private void BackToMenu()
        {
            CleanupMatch();
            Show(ScreenPage.Home);
        }

        private void CleanupMatch()
        {
            Time.timeScale = 1f;
            if (chase != null)
            {
                chase.target = null;
                chase.AvoidScenery = false;
            }
            chase = null;
            player = null;
            enemies.Clear();
            if (battleRoot != null)
            {
                battleRoot.SetActive(false);
                Destroy(battleRoot);
                battleRoot = null;
            }
            practicing = false;
            arenaInstance = null;
            finished = false;
        }


        private static void SaveOfficialChoice(string key, string[] ids, int index)
        {
            if (ids == null || index < 0 || index >= ids.Length) return;
            GameMenuSettings.StoreSelection(key, ids[index], ids);
        }

        private void RestoreLastOfficialSelections()
        {
            // The car identifies its own pilot. Restore only car and arena choices.
            string originalVehicle = GameMenuSettings.RestoreSelection(
                GameMenuSettings.VehicleKey, vehicleIds);
            string originalArena = GameMenuSettings.RestoreSelection(
                GameMenuSettings.ArenaKey, arenaIds);
            int vehicleIndex = Array.IndexOf(vehicleIds, originalVehicle);
            if (vehicleIndex >= 0) vehicleSelector.index = vehicleIndex;
            int arenaIndex = Array.IndexOf(arenaIds, originalArena);
            if (arenaIndex >= 0) arenaSelector.index = arenaIndex;
            UpdateAvailability();
        }

        private static Button CreateButton(string caption, Action clicked, bool highlighted = false)
        {
            var button = new Button(() => clicked()) { text = caption };
            Offence3MenuTheme.Action(button, highlighted);
            return button;
        }

        private VisualElement CreateScreen(string heading, string description, out VisualElement panel)
        {
            var overlay = new ScrollView(ScrollViewMode.Vertical);
            overlay.style.flexGrow = 1;
            overlay.style.width = Length.Percent(100);
            overlay.style.height = Length.Percent(100);
            overlay.style.backgroundColor = Ink;
            root.Add(overlay);

            panel = new VisualElement();
            panel.style.width = Length.Percent(94);
            panel.style.maxWidth = 920;
            panel.style.alignSelf = Align.Center;
            panel.style.marginTop = 45;
            panel.style.marginBottom = 40;
            panel.style.paddingTop = 30;
            panel.style.paddingLeft = 28;
            panel.style.paddingRight = 28;
            panel.style.paddingBottom = 28;
            Offence3MenuTheme.Card(panel);
            overlay.Add(panel);
            Offence3MenuTheme.AddHazardStripe(panel);
            Offence3MenuTheme.AddIdentity(panel);
            AddHeading(panel, heading, 24);
            var subtitle = new Label(description);
            subtitle.style.color = Muted;
            subtitle.style.fontSize = 14;
            subtitle.style.whiteSpace = WhiteSpace.Normal;
            subtitle.style.marginBottom = 18;
            panel.Add(subtitle);
            return overlay;
        }

        private void BuildMainMenu()
        {
            homePage = CreateScreen("SELECIONE O SEU DESTINO.",
                "O legado de duas gerações de combate veicular. Uma nova edição criada para PC.",
                out var panel);
            var collection = new Label(catalog.characters.Length + " PILOTOS   /   " +
                catalog.vehicles.Length + " VEÍCULOS   /   " + catalog.arenas.Length + " ARENAS");
            collection.style.color = Muted;
            collection.style.fontSize = 15;
            collection.style.marginBottom = 25;
            panel.Add(collection);
            var pillars = new VisualElement();
            pillars.style.flexDirection = FlexDirection.Row;
            pillars.style.flexWrap = Wrap.Wrap;
            pillars.style.marginBottom = 22;
            pillars.Add(Offence3MenuTheme.Chip("VIGILANTE 8  /  1998", Offence3MenuTheme.Gold));
            pillars.Add(Offence3MenuTheme.Chip("2ND OFFENSE  /  1999", Offence3MenuTheme.ElectricBlue));
            pillars.Add(Offence3MenuTheme.Chip("OFFENCE 3  /  UNITY 6", Offence3MenuTheme.Bronze));
            panel.Add(pillars);
            panel.Add(CreateButton("UM JOGADOR  /  MODO ARCADE", () => Show(ScreenPage.Garage), true));
            panel.Add(CreateButton("GARAGEM  /  SELECIONE SEU CARRO", () => Show(ScreenPage.Garage)));
            panel.Add(CreateButton("CATÁLOGO  /  " + catalog.vehicles.Length + " CARROS E " + catalog.arenas.Length + " ARENAS",
                () => OpenCatalog(ScreenPage.Home)));
            panel.Add(CreateButton("MISSÕES ORIGINAIS / QUEST  ·  V8 + 2ND OFFENSE",
                () => Show(ScreenPage.Missions)));
            var coming = Offence3MenuTheme.ContentPanel();
            panel.Add(coming);
            AddHeading(coming, "MODOS CLÁSSICOS DO 2ND OFFENSE", 16);
            var comingDescription = new Label("ARCADE · CAMPANHA / QUEST · SOBREVIVÊNCIA · MULTIJOGADOR");
            comingDescription.style.color = Muted;
            comingDescription.style.whiteSpace = WhiteSpace.Normal;
            coming.Add(comingDescription);
            var notReady = new Label("Quest original: arquivo de missões e tradução PT-BR precisam estar verificados. " +
                "A consulta às missões não desbloqueia combate; sobrevivência e multiplayer seguem pendentes.");
            notReady.style.color = Offence3MenuTheme.Gold;
            notReady.style.whiteSpace = WhiteSpace.Normal;
            coming.Add(notReady);
            panel.Add(CreateButton("OPÇÕES GRÁFICAS E ÁUDIO", () => OpenOptions(ScreenPage.Home)));
            panel.Add(CreateButton("CONTROLES", () => Show(ScreenPage.Controls)));
            panel.Add(CreateButton("SOBRE O ACERVO", () => Show(ScreenPage.About)));
            panel.Add(CreateButton("SAIR DO JOGO", ExitGame));
        }

        /// <summary>
        /// Read-only mission source browser. No invented Quest routes, no
        /// gameplay launch, and NO implicit English fallback for briefings.
        /// </summary>
        private void BuildOriginalQuestArchive()
        {
            missionArchivePage = CreateScreen("MISSÕES ORIGINAIS / QUEST",
                "Vigilante 8 (1998) + 2nd Offense (1999). Textos traduzidos para português do Brasil, " +
                "sem alterar as missões nem as regras de origem.", out var panel);

            originalQuestGameFilter = new DropdownField("JOGO DE ORIGEM",
                new List<string> { "AMBOS OS JOGOS", "VIGILANTE 8", "2ND OFFENSE" }, 0);
            StyleDropdown(originalQuestGameFilter);
            panel.Add(originalQuestGameFilter);
            originalQuestGameFilter.RegisterValueChangedCallback(_ => RefreshOriginalQuestArchive());

            missionArchiveEntries = new VisualElement();
            panel.Add(missionArchiveEntries);
            panel.Add(CreateButton("VOLTAR AO MENU", () => Show(ScreenPage.Home)));

            try { originalQuestData = OriginalQuestArchive.TryLoad(); }
            catch (Exception exception)
            {
                // A malformed or tampered source file is never presented as genuine Quest.
                Debug.LogError("Acervo de missões originais não confiável: " + exception.Message);
                originalQuestData = null;
            }
            RefreshOriginalQuestArchive();
        }

        private void RefreshOriginalQuestArchive()
        {
            if (missionArchiveEntries == null) return;
            missionArchiveEntries.Clear();
            if (originalQuestData == null)
            {
                var missing = new Label(
                    "MISSÕES ORIGINAIS AINDA NÃO IMPORTADAS. O acervo de código confirma " +
                    "48 missões no V8 e 120 no 2nd Offense, mas não contém os dois " +
                    "QUEST.BIN com os textos completos. Nenhuma história ou objetivo será inventado.");
                missing.style.color = Offence3MenuTheme.Gold;
                missing.style.whiteSpace = WhiteSpace.Normal;
                missionArchiveEntries.Add(missing);
                return;
            }

            string game = originalQuestGameFilter.index == 1 ? "v8" :
                originalQuestGameFilter.index == 2 ? "v82" : null;
            var campaigns = OriginalQuestArchive.Campaigns(originalQuestData, game);
            missionArchiveEntries.Add(Offence3MenuTheme.Chip(
                campaigns.Length + " CAMPANHAS ORIGINAIS   /   " +
                campaigns.Sum(c => c.missions.Length) + " MISSÕES TRADUZIDAS",
                Offence3MenuTheme.ElectricBlue));
            foreach (OriginalQuestCampaign campaign in campaigns)
            {
                var group = Offence3MenuTheme.ContentPanel();
                missionArchiveEntries.Add(group);
                AddHeading(group,
                    (campaign.game == "v8" ? "VIGILANTE 8" : "2ND OFFENSE") +
                    "  ·  " + campaign.sourceCharacter, 18);
                for (int i = 0; i < campaign.missions.Length; i++)
                {
                    OriginalQuestMission mission = campaign.missions[i];
                    var row = new Label("MISSÃO " + (mission.sourceMissionIndex + 1) +
                        "  /  TEXTO ORIGINAL TRADUZIDO\n" + mission.briefingPtBr);
                    row.style.color = Offence3MenuTheme.White;
                    row.style.whiteSpace = WhiteSpace.Normal;
                    row.style.marginBottom = 12;
                    row.style.paddingBottom = 10;
                    row.style.borderBottomWidth = 1;
                    row.style.borderBottomColor = Offence3MenuTheme.Raised;
                    group.Add(row);
                    if (ArenaRoute.TryPreview(campaign, i, out var carId, out var locationId))
                    {
                        var location = catalog.arenas.FirstOrDefault(a => a.id == locationId);
                        if (location == null || Array.IndexOf(vehicleIds, carId) < 0) continue;
                        group.Add(CreateButton("VER ARENA DE TREINO  /  " + location.name,
                            () => SelectArenaFromCatalog(locationId, carId)));
                    }
                }
            }
            var info = new Label(
                "CONSULTA DO ACERVO — as condições, os inimigos, o progresso e as " +
                "transições da campanha original ainda não estão integrados ao combate Unity.");
            info.style.whiteSpace = WhiteSpace.Normal;
            info.style.color = Offence3MenuTheme.Gold;
            missionArchiveEntries.Add(info);
        }

        private void OpenCatalog(ScreenPage origin)
        {
            catalogReturn = origin;
            Show(ScreenPage.Catalog);
        }

        private void BuildCatalogBrowser()
        {
            catalogPage = CreateScreen("SELECIONE SEU CARRO",
                "Os carros das duas gerações aparecem juntos; cada veículo acompanha seu piloto original.",
                out var panel);
            var catalogTop = Offence3MenuTheme.ContentPanel();
            panel.Add(catalogTop);
            var note = new Label("MODO DE SELEÇÃO   /   A = CONFIRMAR   ·   B = VOLTAR");
            note.style.color = Offence3MenuTheme.ElectricBlue;
            catalogTop.Add(note);
            catalogOrigin = new DropdownField("VERSÃO", new List<string> {
                "TODAS AS VERSÕES", "VIGILANTE 8", "2ND OFFENSE"
            }, 0);
            StyleDropdown(catalogOrigin);
            catalogTop.Add(catalogOrigin);
            catalogCategory = new DropdownField("MOSTRAR", new List<string> {
                "CARROS", "ARENAS"
            }, 0);
            StyleDropdown(catalogCategory);
            catalogTop.Add(catalogCategory);
            catalogEntries = new VisualElement();
            catalogEntries.style.marginTop = 14;
            panel.Add(catalogEntries);
            panel.Add(CreateButton("VOLTAR", () => Show(catalogReturn)));
            catalogOrigin.RegisterValueChangedCallback(_ => RefreshCatalogBrowser());
            catalogCategory.RegisterValueChangedCallback(_ => RefreshCatalogBrowser());
            RefreshCatalogBrowser();
        }

        private void RefreshCatalogBrowser()
        {
            if (catalogEntries == null || catalogCategory == null || catalogOrigin == null)
                return;
            catalogEntries.Clear();
            string game = catalogOrigin.index switch
            {
                1 => "v8",
                2 => "v82",
                _ => null
            };
            int count = 0;
            switch (catalogCategory.index)
            {
                case 0:
                    foreach (VehicleEntry car in OfficialMenuSelections.Cars(catalog, game))
                    {
                        CharacterEntry pilot = catalog.characters.First(c => c.id == car.characterId);
                        string status = IsVehicleReady(car) ? "DISPONÍVEL" : "MIGRAÇÃO PENDENTE";
                        catalogEntries.Add(CreateButton(
                            car.officialName + "   /   " + pilot.name + "   /   " + status,
                            () => SelectVehicleFromCatalog(car.id)));
                        count++;
                    }
                    break;
                case 1:
                    foreach (ArenaEntry arena in OfficialMenuSelections.Arenas(catalog, game))
                    {
                        string status = IsArenaReady(arena) ? "DISPONÍVEL" :
                            V82PickupLayout.TryGet(arena.id, out _) ? "TREINO DE ARMAS" : "MIGRAÇÃO PENDENTE";
                        catalogEntries.Add(CreateButton(arena.name +
                            (arena.bonus ? "   /   EXCLUSIVA N64" : "") +
                            "   /   " + status, () => SelectArenaFromCatalog(arena.id)));
                        count++;
                    }
                    break;
            }
            var info = Offence3MenuTheme.Chip(
                count + " OPÇÕES OFICIAIS NESTA CATEGORIA", Offence3MenuTheme.ElectricBlue);
            info.style.marginBottom = 14;
            catalogEntries.Insert(0, info);
        }

        private void SelectVehicleFromCatalog(string requestedVehicleId)
        {
            int index = Array.IndexOf(vehicleIds, requestedVehicleId);
            if (index < 0)
                throw new InvalidOperationException("Carro não encontrado no catálogo oficial");
            bool previous = restoringSelections;
            restoringSelections = true;
            try { vehicleSelector.index = index; }
            finally { restoringSelections = previous; }
            SaveOfficialChoice(GameMenuSettings.VehicleKey, vehicleIds, index);
            Show(ScreenPage.Garage);
        }

        private void SelectArenaFromCatalog(string officialArenaId, string campaignCar = null)
        {
            int index = Array.IndexOf(arenaIds, officialArenaId);
            if (index < 0) throw new InvalidOperationException("Arena não encontrada no catálogo oficial");
            int car = campaignCar == null ? -1 : Array.IndexOf(vehicleIds, campaignCar);
            if (campaignCar != null && car < 0) return;
            bool previous = restoringSelections;
            restoringSelections = true;
            try
            {
                if (car >= 0) vehicleSelector.index = car;
                arenaSelector.index = index;
            }
            finally { restoringSelections = previous; }
            // A visit from the mission archive must not overwrite free-play choices.
            if (campaignCar == null) SaveOfficialChoice(GameMenuSettings.ArenaKey, arenaIds, index);
            Show(ScreenPage.Garage);
            if (!garage.PickingArena) garage.ToggleArena();
        }

        private void BuildOptionsMenu()
        {
            optionsPage = CreateScreen("OPÇÕES",
                "Alterações aplicadas ao Unity e armazenadas neste computador.", out var panel);
            AddHeading(panel, "ÁUDIO", 19);
            var volume = new Slider("VOLUME GERAL", 0f, 1f) { value = preferences.MasterVolume };
            volume.style.marginBottom = 22;
            volume.RegisterValueChangedCallback(evt => preferences.SetVolume(evt.newValue));
            panel.Add(volume);
            AddHeading(panel, "GRÁFICOS", 19);
            var qualityNames = QualitySettings.names;
            if (qualityNames.Length != 0)
            {
                var quality = new DropdownField("QUALIDADE", qualityNames.ToList(),
                    GameMenuSettings.NormalizeQuality(preferences.QualityLevel, qualityNames.Length));
                StyleDropdown(quality);
                quality.RegisterValueChangedCallback(_ =>
                {
                    if (quality.index >= 0) preferences.SetQuality(quality.index);
                });
                panel.Add(quality);
            }
            else panel.Add(new Label("Nenhum perfil de qualidade está configurado no Unity."));
            var fullscreen = new Toggle("TELA CHEIA") { value = preferences.Fullscreen };
            fullscreen.style.marginTop = 15;
            fullscreen.style.marginBottom = 22;
            fullscreen.RegisterValueChangedCallback(evt => preferences.SetFullscreen(evt.newValue));
            panel.Add(fullscreen);
            panel.Add(CreateButton("VOLTAR", () => Show(optionsReturn), true));
        }

        private void OpenOptions(ScreenPage returnTo)
        {
            optionsReturn = returnTo;
            Show(ScreenPage.Options);
        }

        private void BuildControlsMenu()
        {
            controlsPage = CreateScreen("CONTROLES",
                "Comandos já conectados aos scripts reais de direção e combate.", out var panel);
            AddHeading(panel, "GARAGEM", 19);
            AddHeading(panel, "Q / E OU OMBROS DO CONTROLE     TROCAR CARRO", 14);
            AddHeading(panel, "VER EM 3D     ARRASTE PARA GIRAR O CARRO", 14);
            AddHeading(panel, "TECLADO", 19);
            AddHeading(panel, "W / S ou SETAS ↑ ↓     ACELERAR / RÉ", 14);
            AddHeading(panel, "A / D ou SETAS ← →     VIRAR", 14);
            AddHeading(panel, "SHIFT ESQUERDO     FREAR", 14);
            AddHeading(panel, "ESPAÇO     METRALHADORA", 14);
            AddHeading(panel, "Q / E OU RODA DO MOUSE     TROCAR ARMA", 14);
            AddHeading(panel, "CTRL ESQUERDO OU CLIQUE     ARMA SELECIONADA", 14);
            AddHeading(panel, "ESC     PAUSAR / RETOMAR / VOLTAR", 14);
            AddHeading(panel, "GAMEPAD", 19);
            AddHeading(panel, "GATILHOS DIREITO / ESQUERDO     ACELERAR / RÉ", 14);
            AddHeading(panel, "ANALÓGICO ESQUERDO     VIRAR", 14);
            AddHeading(panel, "BOTÃO INFERIOR     FREAR", 14);
            AddHeading(panel, "OMBRO DIREITO     METRALHADORA", 14);
            AddHeading(panel, "DIRECIONAL ← / →     TROCAR ARMA", 14);
            AddHeading(panel, "OMBRO ESQUERDO     ARMA SELECIONADA", 14);
            AddHeading(panel, "START     PAUSAR / RETOMAR", 14);
            panel.Add(CreateButton("MENU PRINCIPAL", () => Show(ScreenPage.Home), true));
        }

        private void BuildAboutMenu()
        {
            aboutPage = CreateScreen("CONTEÚDO OFICIAL",
                "Identidades consolidadas dos dois títulos, sem repetir pilotos ou carros.",
                out var panel);
            AddHeading(panel, catalog.characters.Length + " PERSONAGENS  /  " +
                catalog.vehicles.Length + " VEÍCULOS  /  " + catalog.arenas.Length + " ARENAS", 18);
            var note = new Label("Entradas ainda não migradas aparecem na garagem como indisponíveis. " +
                "O jogo não cria modelos, armas ou cenários fictícios para substituir recursos ausentes.");
            note.style.color = Muted;
            note.style.whiteSpace = WhiteSpace.Normal;
            note.style.marginBottom = 18;
            panel.Add(note);
            panel.Add(CreateButton("CONSULTAR TODOS OS CARROS E FASES",
                () => OpenCatalog(ScreenPage.About)));
            panel.Add(CreateButton("MENU PRINCIPAL", () => Show(ScreenPage.Home), true));
        }

        private void BuildPauseMenu()
        {
            pausePage = CreateScreen("JOGO PAUSADO",
                "Continue a partida ou retorne ao menu sem deixar objetos de uma rodada anterior.",
                out var panel);
            panel.Add(CreateButton("CONTINUAR", ResumeGame, true));
            panel.Add(CreateButton("OPÇÕES", () => OpenOptions(ScreenPage.Pause)));
            panel.Add(CreateButton("VOLTAR AO MENU", BackToMenu));
        }

        private void BuildResultsMenu()
        {
            resultsPage = CreateScreen("RESULTADO DA PARTIDA",
                "Resultado determinado pelos veículos destruídos na rodada.", out var panel);
            resultsTitle = new Label();
            resultsTitle.style.color = Accent;
            resultsTitle.style.fontSize = 30;
            resultsTitle.style.unityFontStyleAndWeight = FontStyle.Bold;
            panel.Add(resultsTitle);
            resultsDetails = new Label();
            resultsDetails.style.whiteSpace = WhiteSpace.Normal;
            resultsDetails.style.color = Muted;
            resultsDetails.style.marginBottom = 15;
            panel.Add(resultsDetails);
            panel.Add(CreateButton("JOGAR NOVAMENTE", () =>
            {
                if (practicing) StartPractice();
                else StartMatch();
            }, true));
            panel.Add(CreateButton("SELECIONAR OUTRO VEÍCULO", () =>
            {
                CleanupMatch();
                Show(ScreenPage.Garage);
            }));
            panel.Add(CreateButton("MENU PRINCIPAL", BackToMenu));
        }

        private void Show(ScreenPage target)
        {
            if (activePage == ScreenPage.Garage && target != ScreenPage.Garage) garage?.Leave();
            activePage = target;
            if (target == ScreenPage.Garage) UpdateAvailability();
            if (garagePage != null) garagePage.style.display = target == ScreenPage.Garage ?
                DisplayStyle.Flex : DisplayStyle.None;
            if (hud != null) hud.style.display = target == ScreenPage.Playing ?
                DisplayStyle.Flex : DisplayStyle.None;
            var pages = new[] {
                homePage, catalogPage, missionArchivePage, optionsPage, controlsPage,
                aboutPage, pausePage, resultsPage
            };
            var ids = new[] {
                ScreenPage.Home, ScreenPage.Catalog, ScreenPage.Missions, ScreenPage.Options,
                ScreenPage.Controls, ScreenPage.About, ScreenPage.Pause, ScreenPage.Results
            };
            for (int i = 0; i < pages.Length; i++)
                if (pages[i] != null) pages[i].style.display =
                    target == ids[i] ? DisplayStyle.Flex : DisplayStyle.None;
            root.style.backgroundColor = target == ScreenPage.Playing ? Color.clear : Ink;
            if (showroom != null && target != ScreenPage.Garage) showroom.SetVisible(false);

            // Keep focus on an actionable element when navigating by keyboard/gamepad.
            VisualElement focusTarget = target switch
            {
                ScreenPage.Home => homePage?.Q<Button>(),
                ScreenPage.Garage => garage.FocusTarget,
                ScreenPage.Catalog => catalogPage?.Q<Button>(),
                ScreenPage.Missions => originalQuestGameFilter,
                ScreenPage.Options => optionsPage?.Q<Slider>() ?? (VisualElement)optionsPage?.Q<Button>(),
                ScreenPage.Controls => controlsPage?.Q<Button>(),
                ScreenPage.About => aboutPage?.Q<Button>(),
                ScreenPage.Pause => pausePage?.Q<Button>(),
                ScreenPage.Results => resultsPage?.Q<Button>(),
                _ => null,
            };
            if (focusTarget != null)
                focusTarget.schedule.Execute(() =>
                {
                    if (activePage == target && focusTarget.panel != null && focusTarget.enabledInHierarchy)
                        focusTarget.Focus();
                });
        }

        private static bool IsVehicleReady(VehicleEntry vehicle)
        {
            var prefab = CatalogRepository.LoadVehiclePrefab(vehicle);
            if (prefab == null || prefab.GetComponent<LegacyVehiclePlaytest>() != null)
                return false;

            var identity = prefab.GetComponent<OfficialAssetIdentity>();
            var drive = prefab.GetComponent<VehicleDrive>();
            bool hasRealMesh = prefab.GetComponentsInChildren<MeshFilter>(true)
                .Any(m => m.sharedMesh != null && m.sharedMesh.vertexCount > 2) ||
                prefab.GetComponentsInChildren<SkinnedMeshRenderer>(true)
                .Any(m => m.sharedMesh != null && m.sharedMesh.vertexCount > 2);
            Renderer[] renderers = prefab.GetComponentsInChildren<Renderer>(true);
            bool materialsValid = renderers.Length > 0 && renderers.All(r =>
                r.sharedMaterials.Length > 0 && r.sharedMaterials.All(m => m != null));
            return identity != null && identity.Matches(vehicle.id, vehicle.game) &&
                drive != null && drive.HasWeapon && hasRealMesh && materialsValid &&
                prefab.GetComponent<Rigidbody>() != null &&
                prefab.GetComponentsInChildren<Collider>(true).Length > 0;
        }

        private static bool IsArenaReady(ArenaEntry arena)
        {
            var prefab = CatalogRepository.LoadArenaPrefab(arena);
            if (prefab == null || prefab.GetComponentInChildren<LegacyVehiclePlaytest>(true) != null ||
                prefab.GetComponentInChildren<OriginalStageObjectPreviewIdentity>(true) != null ||
                prefab.GetComponentInChildren<OriginalTerrainPreviewIdentity>(true) != null)
                return false;
            var identity = prefab.GetComponent<OfficialAssetIdentity>();
            var spawns = prefab.GetComponentInChildren<ArenaSpawnPoints>(true);
            bool hasRealMesh = prefab.GetComponentsInChildren<MeshFilter>(true)
                .Any(m => m.sharedMesh != null && m.sharedMesh.vertexCount > 2) ||
                prefab.GetComponentsInChildren<SkinnedMeshRenderer>(true)
                .Any(m => m.sharedMesh != null && m.sharedMesh.vertexCount > 2);
            Renderer[] renderers = prefab.GetComponentsInChildren<Renderer>(true);
            return identity != null && identity.Matches(arena.id, arena.game) &&
                spawns != null && spawns.HasValidSpawns(4) && hasRealMesh &&
                renderers.Length > 0 && renderers.All(r =>
                    r.sharedMaterials.Length > 0 && r.sharedMaterials.All(m => m != null)) &&
                prefab.GetComponentsInChildren<Collider>(true).Length > 0;
        }

        private bool IsMatchAvailable(out string reason)
        {
            if (vehicleIds == null || arenaIds == null || vehicleSelector == null ||
                vehicleSelector.index < 0 || arenaSelector == null || arenaSelector.index < 0 ||
                vehicleSelector.index >= vehicleIds.Length ||
                arenaSelector.index >= arenaIds.Length)
            {
                reason = "Escolha um carro e uma arena.";
                return false;
            }
            var selected = catalog.vehicles.First(v => v.id == vehicleIds[vehicleSelector.index]);
            var arena = catalog.arenas.First(a => a.id == arenaIds[arenaSelector.index]);
            if (OfficialMenuSelections.PilotForCar(catalog, selected) == null)
            {
                reason = "Este carro não possui um piloto oficial válido.";
                return false;
            }
            if (!IsVehicleReady(selected))
            {
                reason = "Este carro oficial ainda não possui mesh, física e armas prontas no Unity.";
                return false;
            }
            if (!IsArenaReady(arena))
            {
                reason = "Esta fase oficial ainda não tem geometria, colisão e pontos de partida validados.";
                return false;
            }
            int validDrivers = catalog.vehicles.Where(v =>
                    v.characterId != selected.characterId && IsVehicleReady(v))
                .Select(v => v.characterId).Distinct().Count();
            if (validDrivers < 3)
            {
                reason = "São necessários outros três pilotos distintos com veículos oficiais homologados.";
                return false;
            }
            reason = "Pronto: arena, veículo e três adversários oficiais disponíveis.";
            return true;
        }

        private void UpdateAvailability()
        {
            if (readinessLabel == null || startCombat == null) return;
            if (activePage == ScreenPage.Garage && garage != null &&
                vehicleSelector.index >= 0 && vehicleSelector.index < vehicleIds.Length)
            {
                string vehicleId = vehicleIds[vehicleSelector.index];
                VehicleEntry chosen = catalog.vehicles.First(v => v.id == vehicleId);
                CharacterEntry pilot = OfficialMenuSelections.PilotForCar(catalog, chosen);
                bool request3D = garage.Select(chosen, pilot);
                bool hasRealModel = request3D && showroom.ShowOfficialVehicle(chosen);
                if (hasRealModel)
                {
                    showroom.SetVisible(true);
                    hasRealModel = showroom.Texture != null && showroom.Texture.IsCreated();
                }
                showroomImage.style.display = hasRealModel ? DisplayStyle.Flex : DisplayStyle.None;
                showroomStatus.text = hasRealModel ? "" :
                    "Modelo 3D indisponível para este carro. Nenhum veículo substituto será exibido.";
                garage.Display(hasRealModel, request3D, showroomStatus);
            }
            bool supportsPractice = vehicleSelector.index >= 0 && vehicleSelector.index < vehicleIds.Length &&
                WeaponCatalog.Supports(vehicleIds[vehicleSelector.index]) &&
                arenaSelector.index >= 0 && arenaSelector.index < arenaIds.Length &&
                V82PickupLayout.TryGet(arenaIds[arenaSelector.index], out _);
            if (garage != null && activePage == ScreenPage.Garage)
            {
                string location = arenaSelector.index >= 0 && arenaSelector.index < arenaIds.Length ?
                    arenaIds[arenaSelector.index] : null;
                garage.ShowLocation(location, catalog.arenas.FirstOrDefault(a => a.id == location)?.name ?? "");
            }
            practiceWeapons.style.display = supportsPractice ? DisplayStyle.Flex : DisplayStyle.None;
            bool available = IsMatchAvailable(out string reason);
            if (supportsPractice)
                reason += "  O treino tem cenário próprio, quatro carros e os pontos de coleta da fase.";
            readinessLabel.text = reason;
            Offence3MenuTheme.Emphasize(readinessLabel, available);
            startCombat.SetEnabled(available);
        }

        private void PauseGame()
        {
            if (activePage != ScreenPage.Playing) return;
            if (player != null) player.SetControls(0f, 0f, 1f, false);
            Time.timeScale = 0f;
            Show(ScreenPage.Pause);
        }

        private void ResumeGame()
        {
            if (activePage != ScreenPage.Pause) return;
            Time.timeScale = 1f;
            Show(ScreenPage.Playing);
        }

        private void ExitGame()
        {
            CleanupMatch();
            Application.Quit();
        }

        private void OnDestroy() => CleanupMatch();
    }
}
