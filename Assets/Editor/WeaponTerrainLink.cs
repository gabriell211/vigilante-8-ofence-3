#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;
using Vigilante8.Gameplay;

namespace Vigilante8.Editor
{
    [InitializeOnLoad]
    internal static class WeaponTerrainLink
    {
        static WeaponTerrainLink()
        {
            // Reuse a mesh already prepared by the project's terrain importer, if present.
            WeaponPractice.FindImportedSurface = id => V82PickupLayout.TryGet(id, out var layout) &&
                layout.HasArchivedTerrain ? AssetDatabase.LoadAssetAtPath<Mesh>(
                    "Assets/GameContent/ImportedOriginalTerrainV82/" + id + ".asset") : null;
        }
    }
}
#endif
