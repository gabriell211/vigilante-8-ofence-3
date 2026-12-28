using UnityEngine;
using UnityEngine.Rendering;

namespace Vigilante8.Gameplay
{
    /// <summary>Restore the garage rig synchronously before loading another round.</summary>
    [DisallowMultipleComponent]
    public sealed class ArenaLight : MonoBehaviour
    {
        private Material oldSky;
        private Camera view;
        private CameraClearFlags oldFlags;
        private float oldClip;
        private bool oldHdr, oldFog, changed;
        private Color oldFogColor, oldAmbient, oldTint;
        private FogMode oldMode;
        private AmbientMode oldAmbientMode;
        private float oldDensity, oldIntensity;
        private Light key, oldSun;
        private LightShadows oldShadows;
        private Quaternion oldRotation;
        private bool created;

        internal void Apply(Material sky, Color horizon, Color zenith, Color solar,
            int altitude, int azimuth, bool swamp)
        {
            float a = Mathf.Deg2Rad * azimuth;
            var direction = new Vector3(Mathf.Cos(a), Mathf.Tan(altitude * Mathf.Deg2Rad), Mathf.Sin(a)).normalized;
            sky.SetVector("_SunDir", direction);
            sky.SetColor("_SunTint", solar);
            sky.SetColor("_Horizon", horizon);
            sky.SetColor("_Zenith", zenith);
            sky.SetFloat("_Cover", swamp ? .68f : .43f);

            oldSky = RenderSettings.skybox;
            oldFog = RenderSettings.fog;
            oldFogColor = RenderSettings.fogColor;
            oldMode = RenderSettings.fogMode;
            oldDensity = RenderSettings.fogDensity;
            oldAmbientMode = RenderSettings.ambientMode;
            oldAmbient = RenderSettings.ambientLight;
            oldSun = RenderSettings.sun;
            key = oldSun;
            if (key == null || !key.isActiveAndEnabled || key.type != LightType.Directional)
            {
                key = null;
                foreach (var light in FindObjectsByType<Light>(FindObjectsSortMode.None))
                    if (light.isActiveAndEnabled && light.type == LightType.Directional)
                    {
                        key = light;
                        break;
                    }
            }
            if (key == null)
            {
                key = new GameObject("Sol da arena").AddComponent<Light>();
                key.transform.SetParent(transform, false);
                key.type = LightType.Directional;
                created = true;
            }
            oldRotation = key.transform.rotation;
            oldTint = key.color;
            oldIntensity = key.intensity;
            oldShadows = key.shadows;
            view = Camera.main;
            if (view != null)
            {
                oldFlags = view.clearFlags;
                oldClip = view.farClipPlane;
                oldHdr = view.allowHDR;
                view.clearFlags = CameraClearFlags.Skybox;
                view.farClipPlane = Mathf.Max(3200, oldClip);
                view.allowHDR = true;
            }
            changed = true;
            RenderSettings.skybox = sky;
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.Exponential;
            RenderSettings.fogDensity = swamp ? .0028f : .00125f;
            RenderSettings.fogColor = horizon * .87f;
            RenderSettings.ambientMode = AmbientMode.Flat;
            RenderSettings.ambientLight = Color.Lerp(zenith, horizon, .42f) * .64f;
            key.transform.rotation = Quaternion.LookRotation(-direction);
            key.color = solar;
            key.intensity = altitude < 13 ? 1.28f : 1.66f;
            key.shadows = LightShadows.Soft;
            RenderSettings.sun = key;
        }

        private void OnDisable()
        {
            if (!changed) return;
            changed = false;
            RenderSettings.skybox = oldSky;
            RenderSettings.fog = oldFog;
            RenderSettings.fogColor = oldFogColor;
            RenderSettings.fogMode = oldMode;
            RenderSettings.fogDensity = oldDensity;
            RenderSettings.ambientLight = oldAmbient;
            RenderSettings.ambientMode = oldAmbientMode;
            RenderSettings.sun = oldSun;
            if (view != null)
            {
                view.clearFlags = oldFlags;
                view.farClipPlane = oldClip;
                view.allowHDR = oldHdr;
            }
            if (key == null || created) return;
            key.transform.rotation = oldRotation;
            key.color = oldTint;
            key.intensity = oldIntensity;
            key.shadows = oldShadows;
        }
    }
}
