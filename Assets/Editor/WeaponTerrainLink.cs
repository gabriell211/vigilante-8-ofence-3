#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;
using Vigilante8.Gameplay;

namespace Vigilante8.Editor
{
    [InitializeOnLoad]
    internal static class WeaponTerrainLink
    {
        // Keep legacy inspection optional even in a project where seven imports already exist.
        private const string Option = "Vigilante8.UseLegacyTrainingMesh";
        private const string Item = "Vigilante 8/Treino/Usar terreno importado para inspeção";

        [MenuItem(Item)]
        private static void Toggle() => SessionState.SetBool(Option, !SessionState.GetBool(Option, false));

        [MenuItem(Item, true)]
        private static bool Validate()
        {
            Menu.SetChecked(Item, SessionState.GetBool(Option, false));
            return !EditorApplication.isPlayingOrWillChangePlaymode;
        }

        static WeaponTerrainLink()
        {
            // Reuse a mesh already prepared by the project's terrain importer, if present.
            WeaponPractice.FindImportedSurface = id => SessionState.GetBool(Option, false) &&
                V82PickupLayout.TryGet(id, out var layout) &&
                layout.HasStandaloneTerrain ? AssetDatabase.LoadAssetAtPath<Mesh>(
                    "Assets/GameContent/ImportedOriginalTerrainV82/" + id + ".asset") : null;
        }
    }
}
#endif
